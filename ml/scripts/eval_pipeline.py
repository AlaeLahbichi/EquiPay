"""Évalue l'assistant complet (filtre + RAG + modèle) sur le même jeu de test que les versions
précédentes (data/processed/eval.jsonl, 727 questions) avec les mêmes métriques (metrics.py) :
les scores sont donc directement comparables au champion v16 (0,770). Sans MLflow : les résultats
sont écrits dans ml/logs/eval_<label>.json.

Mesure aussi la mémoire de conversation sur data/conversations.yaml (questions de suivi).

    ml/.venv/bin/python ml/scripts/eval_pipeline.py --model <dossier MLX> --label v16-rag
    ml/.venv/bin/python ml/scripts/eval_pipeline.py --model <dossier MLX> --label v16 --plain   # sans RAG
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "backend"))

from common import load_eval, per_category, score_answer, score_rows, semantic_similarities  # noqa: E402
from metrics import keyword_recall, route as route_answer  # noqa: E402

from app.knowledge import EMBEDDING_MODEL, KnowledgeBase, Router  # noqa: E402
from app.pipeline import SUPPORT_PREFIX, build_messages, decide, fallback_answer  # noqa: E402

ASSISTANT = ROOT / "model" / "equipay-assistant"
LOGS = ROOT / "ml" / "logs"


class Bot:
    def __init__(self, model_dir: str, plain: bool, use_router: bool, assistant: Path = ASSISTANT,
                 use_fallback: bool = True):
        from mlx_lm import load
        from sentence_transformers import SentenceTransformer

        self.model, self.tokenizer = load(model_dir)
        retriever = assistant / "retriever"
        encoder = SentenceTransformer(str(retriever) if retriever.exists() else EMBEDDING_MODEL, device="cpu")
        router = Router(assistant / "router", device="cpu") if use_router and (assistant / "router").exists() else None
        self.kb = KnowledgeBase(assistant / "kb", encoder=encoder, classifier=router)
        self.texts = json.loads((assistant / "kb" / "texts.json").read_text(encoding="utf-8"))
        self.plain = plain
        self.use_fallback = use_fallback

    def generate(self, messages: list[dict]) -> str:
        from mlx_lm import generate

        prompt = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        text = generate(self.model, self.tokenizer, prompt=prompt, max_tokens=200, verbose=False)
        return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()

    def reply(self, question: str, history: list[dict]) -> tuple[str, str]:
        """(réponse, chemin suivi : refusal / support / generate / plain)."""
        if self.plain:  # modèle seul, comme avant : prompt système + historique, sans contexte
            return self.generate(build_messages(self.texts["system"], [], history, question)), "plain"
        d = decide(self.kb, question, history)
        if d.route in ("refusal", "support"):
            return self.texts[d.route], d.route
        answer = self.generate(build_messages(self.texts["system"], d.context, history, question))
        fallback = fallback_answer(self.kb, d.analysis) if self.use_fallback else None
        if fallback and answer.startswith(SUPPORT_PREFIX):
            return fallback, "fallback"
        return answer, "generate"


def test_set(bot: Bot, limit: int | None) -> tuple[dict, list[dict]]:
    samples = load_eval()
    if limit:
        samples = samples[:: max(1, len(samples) // limit)][:limit]
    rows = []
    for i, s in enumerate(samples, 1):
        start = time.perf_counter()
        answer, path = bot.reply(s["question"], [])
        latency = time.perf_counter() - start
        rows.append({"topic": s["topic"], "category": s.get("category", s["kind"]), "kind": s["kind"],
                     "question": s["question"], "answer": answer, "reference": s["reference"], "path": path,
                     **score_answer(answer, s), "latency_s": latency,
                     "tokens": len(bot.tokenizer.encode(answer)), "ref_nll": 0.0, "ref_tokens": 0})
        if i % 50 == 0:
            print(f"  [{i}/{len(samples)}]", flush=True)
    sims = semantic_similarities([r["answer"] for r in rows], [r["reference"] for r in rows])
    for r, sim in zip(rows, sims):
        r["semantic_similarity"] = sim
    metrics = score_rows(rows)
    metrics.pop("perplexity", None)
    metrics["share_generated"] = sum(r["path"] in ("generate", "plain", "fallback") for r in rows) / len(rows)
    return metrics, rows


def conversations(bot: Bot) -> dict:
    """Questions de suivi, avec et sans l'historique de la conversation."""
    convs = yaml.safe_load((ROOT / "ml" / "data" / "conversations.yaml").read_text(encoding="utf-8"))["conversations"]
    keywords = {}
    for line in open(ROOT / "ml" / "data" / "processed" / "knowledge.jsonl", encoding="utf-8"):
        k = json.loads(line)
        keywords.setdefault(k["topic"], k["keywords"])
    out = {}
    for mode in ("sans_historique", "avec_historique"):
        rows = []
        for c in convs:
            history = [{"role": "user", "content": c["first"]},
                       {"role": "assistant", "content": bot.kb.answers[c["first_topic"]]}] \
                if mode == "avec_historique" else []
            answer, _ = bot.reply(c["follow_up"], history)
            rows.append({"follow_up": c["follow_up"], "answer": answer, "reference": bot.kb.answers[c["expected"]],
                         "keyword_recall": keyword_recall(answer, keywords[c["expected"]]),
                         "routed_ok": route_answer(answer) == "in_scope"})
        sims = semantic_similarities([r["answer"] for r in rows], [r["reference"] for r in rows])
        for r, s in zip(rows, sims):
            r["semantic_similarity"] = s
        n = len(rows)
        out[mode] = {
            "keyword_recall": sum(r["keyword_recall"] for r in rows) / n,
            "semantic_similarity": sum(r["semantic_similarity"] for r in rows) / n,
            "answered": sum(r["routed_ok"] for r in rows) / n,
            "rows": rows,
        }
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--label", required=True)
    p.add_argument("--plain", action="store_true", help="modèle seul, sans filtre ni RAG")
    p.add_argument("--no-router", action="store_true", help="sans le classifieur hors sujet")
    p.add_argument("--no-fallback", action="store_true", help="sans le passage vérifié quand le modèle dit ne pas savoir")
    p.add_argument("--limit", type=int)
    p.add_argument("--skip-test", action="store_true")
    p.add_argument("--assistant", default=str(ASSISTANT), help="dossier kb/ retriever/ router/ (par défaut model/equipay-assistant)")
    args = p.parse_args()

    bot = Bot(args.model, args.plain, not args.no_router, Path(args.assistant), not args.no_fallback)
    out = LOGS / f"eval_{args.label}.json"
    result = {"label": args.label, "model": args.model, "plain": args.plain, "router": not args.no_router,
              "assistant": args.assistant}
    if args.skip_test and out.exists():  # garde les résultats du test déjà calculés
        result = {**json.loads(out.read_text(encoding="utf-8")), **result}
    if not args.skip_test:
        metrics, rows = test_set(bot, args.limit)
        result.update({"metrics": metrics, "per_category": per_category(rows), "rows": rows})
        keys = ["score", "keyword_recall", "semantic_similarity", "rouge_l", "routing_macro_f1", "routing_accuracy",
                "in_scope_f1", "support_recall", "off_topic_refusal_rate", "hallucination_rate",
                "off_topic_answered_rate", "false_support_rate", "false_refusal_rate", "latency_s", "share_generated"]
        print(json.dumps({k: round(metrics[k], 3) for k in keys}, indent=1))
        LOGS.mkdir(exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    if not args.limit:
        conv = conversations(bot)
        result["conversations"] = conv
        print("Mémoire :", {m: {k: round(v, 3) for k, v in r.items() if k != "rows"} for m, r in conv.items()})
    LOGS.mkdir(exist_ok=True)
    (LOGS / f"eval_{args.label}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ ml/logs/eval_{args.label}.json")


if __name__ == "__main__":
    main()
