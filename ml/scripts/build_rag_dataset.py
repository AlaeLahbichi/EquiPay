"""Jeu d'entraînement du modèle de langue au format RAG (le modèle voit les passages retrouvés).

Pourquoi : le modèle v16 a été entraîné sans contexte. Avec le RAG, il doit apprendre à
  - répondre à partir du bon passage, même entouré de passages voisins (distracteurs) ;
  - rediriger vers le support quand aucun passage ne répond (questions « support ») ;
  - garder le bon comportement avec un historique de conversation (mémoire).

Exemples construits uniquement à partir des questions d'entraînement (knowledge.jsonl) ; les
passages voisins sont retrouvés par la vraie recherche, en excluant la question elle-même.
La validation reprend data/processed/valid.jsonl avec le contexte retrouvé.
Sortie : ml/data/rag/{train,valid}.jsonl (format chat de mlx-lm).

    ml/.venv/bin/python ml/scripts/build_rag_dataset.py
"""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "backend"))

from build_dataset import variants  # noqa: E402


from app.knowledge import EMBEDDING_MODEL, KnowledgeBase  # noqa: E402
from app.pipeline import build_messages  # noqa: E402

ASSISTANT = ROOT / "model" / "equipay-assistant"
OUT = ROOT / "ml" / "data" / "rag"
SEED = 42
VARIANTS_PER_QUESTION = 3   # la question d'origine + 2 variantes « téléphone »
HISTORY_SHARE = 0.25        # part des exemples précédés d'un échange (mémoire)
MISSING_SHARE = 0.10        # questions EquiPay dont le bon passage manque (le modèle garde ses connaissances)


def chat(messages: list[dict], answer: str) -> dict:
    return {"messages": [*messages, {"role": "assistant", "content": answer}]}


def main() -> None:
    from sentence_transformers import SentenceTransformer

    rng = random.Random(SEED)
    retriever = ASSISTANT / "retriever"
    encoder = SentenceTransformer(str(retriever) if retriever.exists() else EMBEDDING_MODEL, device="cpu")
    kb = KnowledgeBase(ASSISTANT / "kb", encoder=encoder)
    texts = json.loads((ASSISTANT / "kb" / "texts.json").read_text(encoding="utf-8"))
    knowledge = [json.loads(line) for line in open(ROOT / "ml" / "data" / "processed" / "knowledge.jsonl")]
    in_scope = [k for k in knowledge if k["kind"] == "in_scope"]

    def context_for(question: str, source: str, topic: str | None) -> list[str]:
        """Passages retrouvés sans la question elle-même ; le bon passage est assuré (sauf MISSING_SHARE)."""
        analysis = kb.analyse(question, exclude=source)
        passages = kb.context(analysis)
        if topic is None:  # support / hors sujet : uniquement des passages voisins (aucun ne répond)
            return passages[:3]
        right = kb.answers[topic]
        others = [kb.answers[t] for t, _ in analysis.topics if t != topic][:2]
        if rng.random() < MISSING_SHARE:
            return others or [right]
        chosen = [right, *others[: rng.choice([0, 1, 2])]]
        rng.shuffle(chosen)
        return chosen

    def history() -> list[dict]:
        if rng.random() >= HISTORY_SHARE:
            return []
        prev = rng.choice(in_scope)
        return [{"role": "user", "content": prev["question"]}, {"role": "assistant", "content": prev["answer"]}]

    train = []
    for k in knowledge:
        questions = variants(k["question"], rng)
        picked = [questions[0], *rng.sample(questions[1:], min(VARIANTS_PER_QUESTION - 1, len(questions) - 1))]
        for q in picked:
            topic = k["topic"] if k["kind"] == "in_scope" else None
            answer = k["answer"] if topic else texts["refusal" if k["kind"] == "off_topic" else "support"]
            messages = build_messages(texts["system"], context_for(q, k["question"], topic), history(), q)
            train.append(chat(messages, answer))
    rng.shuffle(train)

    valid = []
    for line in open(ROOT / "ml" / "data" / "processed" / "valid.jsonl", encoding="utf-8"):
        r = json.loads(line)
        q, a = r["messages"][1]["content"], r["messages"][2]["content"]
        context = kb.context(kb.analyse(q))
        valid.append(chat(build_messages(texts["system"], context, [], q), a))

    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in [("train", train), ("valid", valid)]:
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    kinds = {}
    for k in knowledge:
        kinds[k["kind"]] = kinds.get(k["kind"], 0) + 1
    print(f"train {len(train)} exemples (questions sources : {kinds}), valid {len(valid)} → {OUT}")


if __name__ == "__main__":
    main()
