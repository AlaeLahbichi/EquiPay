"""Décision de l'assistant avant toute génération : refuser, rediriger vers le support ou répondre.

1. Filtre hors sujet / support : les plus proches voisins de la question dans la base de
   connaissances votent ; refus et redirection sont des textes fixes (pas de génération).
2. Seuil de confiance : si aucune question connue n'est assez proche, on redirige vers le
   support au lieu de laisser le modèle inventer.
3. Sinon : le modèle répond à partir des passages retrouvés (RAG) et de l'historique récent.

Utilisé par l'API (app/assistant.py) et par l'évaluation (ml/scripts/eval_pipeline.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .knowledge import Analysis, KnowledgeBase, is_follow_up

HISTORY_MESSAGES = 6  # derniers messages (3 échanges) donnés au modèle
SUPPORT_PREFIX = "Je n'ai pas cette information"  # début du texte « support » (kb/texts.json)


@dataclass
class Decision:
    route: str                      # "refusal" | "support" | "generate"
    analysis: Analysis
    context: list[str] = field(default_factory=list)
    reason: str = ""


def analyse_with_history(kb: KnowledgeBase, question: str, history: list[dict]) -> Analysis:
    """Pour une question qui dépend de la précédente, cherche aussi avec la question d'avant."""
    analysis = kb.analyse(question)
    previous = [m["content"] for m in history if m.get("role") == "user"]
    if previous and is_follow_up(question):
        merged = kb.analyse(f"{previous[-1]} {question}")
        if merged.best["in_scope"] > analysis.best["in_scope"]:
            return merged
    return analysis


def route(analysis: Analysis, thresholds: dict) -> tuple[str, str]:
    """Le classifieur ne court-circuite le modèle que lorsqu'il est sûr de lui (seuils réglés
    sur la validation) ; sinon le modèle répond à partir du contexte retrouvé."""
    p, b = analysis.probs, analysis.best
    if p.get("off_topic", 0) >= thresholds.get("off_topic", 1.01):
        return "refusal", f"hors sujet (p={p['off_topic']:.2f})"
    if p.get("support", 0) >= thresholds.get("support", 1.01):
        return "support", f"support (p={p['support']:.2f})"
    if b["in_scope"] < thresholds.get("in_scope_min", 0.0):
        return "support", f"aucune question connue assez proche ({b['in_scope']:.2f})"
    return "generate", f"sujet {analysis.topics[0][0]} ({analysis.topics[0][1]:.2f})"


def decide(kb: KnowledgeBase, question: str, history: list[dict] | None = None) -> Decision:
    analysis = analyse_with_history(kb, question, history or [])
    thresholds = kb.classifier.thresholds if kb.classifier else {}
    choice, reason = route(analysis, thresholds)
    context = kb.context(analysis) if choice == "generate" else []
    return Decision(route=choice, analysis=analysis, context=context, reason=reason)


def fallback_answer(kb: KnowledgeBase, analysis: Analysis) -> str | None:
    """Passage vérifié à donner quand le modèle dit ne pas savoir alors que la recherche est sûre
    du sujet (seuil `fallback_min` réglé sur la validation : bon sujet en tête dans ≥ 90 % des cas)."""
    if not analysis.topics:
        return None
    topic, score = analysis.topics[0]
    return kb.answers[topic] if score >= kb.router.get("fallback_min", 1.01) else None


def system_with_context(system: str, context: list[str]) -> str:
    if not context:
        return system
    facts = "\n".join(f"- {c}" for c in context)
    return (f"{system}\n\nInformations EquiPay vérifiées (réponds uniquement à partir d'elles ; "
            f"si elles ne contiennent pas la réponse, redirige vers le support) :\n{facts}")


def build_messages(system: str, context: list[str], history: list[dict], question: str) -> list[dict]:
    recent = [m for m in history if m.get("role") in ("user", "assistant") and m.get("content")]
    recent = recent[-HISTORY_MESSAGES:]
    return [
        {"role": "system", "content": system_with_context(system, context)},
        *({"role": m["role"], "content": m["content"]} for m in recent),
        {"role": "user", "content": question},
    ]
