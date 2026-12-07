"""Construit la base de connaissances du RAG et règle le routeur.

Entrées : data/processed/knowledge.jsonl (questions d'entraînement uniquement, jamais le test),
          knowledge/equipay.md, data/source/qa.yaml.
Sortie  : model/equipay-assistant/kb/ (lu par l'API et par eval_pipeline.py).

    ml/.venv/bin/python ml/scripts/build_kb.py
"""

import json
import os
import random
import re
import sys
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT.parent / "backend"))

from build_dataset import clean, variants  # noqa: E402

from app.knowledge import EMBEDDING_MODEL, embed  # noqa: E402

DATA = ROOT / "data" / "processed"
ASSISTANT_DIR = Path(os.environ.get(
    "EQUIPAY_ASSISTANT_DIR", str(ROOT.parent / "model" / "equipay-assistant")
))
OUT = ASSISTANT_DIR / "kb"


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def doc_passages(path: Path) -> list[str]:
    """Découpe la documentation en passages courts : « Section : point »."""
    passages, section, current = [], "EquiPay", ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            if current:
                passages.append(current)
            current = ""
            section = line.lstrip("# ").strip()
        elif line.startswith("- "):
            if current:
                passages.append(current)
            current = f"{section} : {line[2:].strip()}"
        elif line.strip():
            current = f"{current} {line.strip()}" if current else f"{section} : {line.strip()}"
        elif current:
            passages.append(current)
            current = ""
    if current:
        passages.append(current)
    clean_text = lambda p: re.sub(r"\*\*|`", "", p)  # noqa: E731
    return [clean_text(p) for p in passages if len(p) > 40 and "base de connaissances" not in p]


def main() -> None:
    from sentence_transformers import SentenceTransformer

    src = yaml.safe_load((ROOT / "data" / "source" / "qa.yaml").read_text(encoding="utf-8"))
    contact = src["support_contact"]
    texts = {k: clean(src[k], contact) for k in ("system", "refusal", "support")}

    rng = random.Random(42)
    knowledge = read_jsonl(DATA / "knowledge.jsonl")
    entries, answers = [], {}
    for k in knowledge:
        if k["kind"] == "in_scope":
            answers[k["topic"]] = k["answer"]
        for v in variants(k["question"], rng):
            entries.append({"question": v, "topic": k["topic"], "kind": k["kind"], "source": k["question"]})
    docs = doc_passages(ROOT / "knowledge" / "equipay.md")
    print(f"{len(knowledge)} questions → {len(entries)} entrées, {len(answers)} sujets, {len(docs)} passages")

    # Modèle d'embeddings affiné par train_retriever.py s'il existe, sinon le modèle de base
    retriever = ASSISTANT_DIR / "retriever"
    encoder = SentenceTransformer(str(retriever) if retriever.exists() else EMBEDDING_MODEL, device="cpu")
    print("Embeddings :", retriever if retriever.exists() else EMBEDDING_MODEL)
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(OUT / "vectors.npy", embed(encoder, [e["question"] for e in entries]))
    np.save(OUT / "doc_vectors.npy", embed(encoder, docs))
    passages = encoder.encode([f"passage: {a}" for a in answers.values()], normalize_embeddings=True)
    np.save(OUT / "answer_vectors.npy", passages.astype(np.float32))
    for name, obj in [("entries", entries), ("answers", answers), ("docs", docs), ("texts", texts)]:
        (OUT / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "router.json").write_text(json.dumps({"k": 5}, indent=1), encoding="utf-8")

    # ---- poids de la recherche, réglés sur la validation (bon sujet en tête / dans les 3 premiers)
    from app.knowledge import KnowledgeBase
    from metrics import route as route_answer

    kb = KnowledgeBase(OUT, encoder=encoder)
    topic_of = {}
    for topic, answer in answers.items():
        topic_of.setdefault(answer, topic)
    valid = [(r["messages"][1]["content"], topic_of[r["messages"][2]["content"]])
             for r in read_jsonl(DATA / "valid.jsonl") if route_answer(r["messages"][2]["content"]) == "in_scope"]
    vectors = embed(encoder, [q for q, _ in valid])
    best = None
    for nearest, centroid, answer in [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 1, 1), (1, 1, 0.5),
                                      (2, 1, 1), (1, 2, 1), (1, 1, 2), (0, 1, 1), (1, 0, 1)]:
        kb.router = {"k": 5, "weights": {"nearest": nearest, "centroid": centroid, "answer": answer}}
        ranked = [[t for t, _ in kb.rank_topics(v, kb.vectors @ v, n=3)] for v in vectors]
        top1 = np.mean([r[0] == t for r, (_, t) in zip(ranked, valid)])
        top3 = np.mean([t in r for r, (_, t) in zip(ranked, valid)])
        if best is None or top1 + top3 > best[0]:
            best = (top1 + top3, kb.router["weights"], top1, top3)
    _, weights, top1, top3 = best

    # ---- seuil du passage de secours : quand le modèle dit ne pas savoir, on donne la réponse du
    # 1er sujet si sa note dépasse ce seuil (bon sujet ≥ 90 % des cas, ≤ 10 % des questions support)
    kb.router = {"k": 5, "weights": weights}
    scored = [kb.rank_topics(v, kb.vectors @ v, n=1)[0] for v in vectors]
    support_q = [r["messages"][1]["content"] for r in read_jsonl(DATA / "valid.jsonl")
                 if route_answer(r["messages"][2]["content"]) == "support"]
    support_scores = [kb.rank_topics(v, kb.vectors @ v, n=1)[0][1] for v in embed(encoder, support_q)] \
        if support_q else []
    fallback_min = 1.01  # désactivé si aucun seuil ne convient
    for th in np.arange(0.30, 0.90, 0.02):
        kept = [t == truth for (t, s), (_, truth) in zip(scored, valid) if s >= th]
        false_support = sum(s >= th for s in support_scores) / max(1, len(support_scores))
        if kept and np.mean(kept) >= 0.9 and false_support <= 0.10:
            fallback_min = round(float(th), 2)
            break

    router = {"k": 5, "weights": weights, "context_gap": 1.0, "doc_min": 0.9, "fallback_min": fallback_min,
              "valid_topic_top1": round(float(top1), 4), "valid_topic_top3": round(float(top3), 4)}
    (OUT / "router.json").write_text(json.dumps(router, indent=1), encoding="utf-8")
    print("Recherche (validation) :", router)


if __name__ == "__main__":
    main()
