"""Affine le modèle d'embeddings du RAG (intfloat/multilingual-e5-small) par apprentissage contrastif.

Paires : (question d'entraînement ou variante « téléphone », réponse de son sujet). La perte
MultipleNegativesRanking rapproche chaque question de sa réponse et l'éloigne des réponses des
autres questions du lot. Entraînement sur le GPU du Mac (MPS) ; validation : la bonne réponse
est-elle en tête (top 1) / dans les 3 premières (top 3) ? Le test n'est jamais utilisé.
Sortie : model/equipay-assistant/retriever/ (puis relancer build_kb.py pour recalculer l'index).

    ml/.venv/bin/python ml/scripts/train_retriever.py
"""

import json
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from metrics import route as route_answer  # noqa: E402

ROOT = HERE.parents[1]
KB = ROOT / "model" / "equipay-assistant" / "kb"
OUT = ROOT / "model" / "equipay-assistant" / "retriever"
BASE = "intfloat/multilingual-e5-small"
EPOCHS, BATCH, LR, SEED = 3, 32, 5e-5, 42


def valid_pairs(answers: dict[str, str]) -> list[tuple[str, str]]:
    topic_of = {}
    for topic, answer in answers.items():
        topic_of.setdefault(answer, topic)
    out = []
    for line in open(ROOT / "ml" / "data" / "processed" / "valid.jsonl", encoding="utf-8"):
        r = json.loads(line)
        q, a = r["messages"][1]["content"], r["messages"][2]["content"]
        if route_answer(a) == "in_scope":
            out.append((q, topic_of[a]))
    return out


def evaluate(model, answers: dict[str, str], valid: list[tuple[str, str]]) -> tuple[float, float]:
    topics = list(answers)
    a = model.encode([f"passage: {answers[t]}" for t in topics], normalize_embeddings=True)
    q = model.encode([f"query: {x}" for x, _ in valid], normalize_embeddings=True)
    order = np.argsort(-(q @ a.T), axis=1)
    top1 = np.mean([topics[o[0]] == t for o, (_, t) in zip(order, valid)])
    top3 = np.mean([t in [topics[i] for i in o[:3]] for o, (_, t) in zip(order, valid)])
    return float(top1), float(top3)


def main() -> None:
    import torch
    import torch.nn.functional as F
    from sentence_transformers import SentenceTransformer

    random.seed(SEED)
    torch.manual_seed(SEED)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    answers = json.loads((KB / "answers.json").read_text(encoding="utf-8"))
    entries = json.loads((KB / "entries.json").read_text(encoding="utf-8"))
    pairs = [(e["question"], e["topic"]) for e in entries if e["kind"] == "in_scope"]
    valid = valid_pairs(answers)

    model = SentenceTransformer(BASE, device=device)
    model.max_seq_length = 128
    print(f"{len(pairs)} paires, {len(valid)} questions de validation, appareil : {device}")
    print("avant : top1 %.3f top3 %.3f" % evaluate(model, answers, valid), flush=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    steps = EPOCHS * (len(pairs) // BATCH)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=LR, total_steps=steps, pct_start=0.1)

    def encode(texts):
        features = {k: v.to(device) if hasattr(v, "to") else v for k, v in model.tokenize(texts).items()}
        return F.normalize(model(features)["sentence_embedding"], dim=-1)

    best = (-1.0, 0)
    for epoch in range(1, EPOCHS + 1):
        model.train()
        random.shuffle(pairs)
        total = 0.0
        for i in range(0, len(pairs) - BATCH + 1, BATCH):
            chunk = pairs[i:i + BATCH]
            q = encode([f"query: {x}" for x, _ in chunk])
            p = encode([f"passage: {answers[t]}" for _, t in chunk])
            logits = q @ p.T / 0.05  # négatifs : les réponses des autres questions du lot
            topics = [t for _, t in chunk]
            same = torch.tensor([[a == b for b in topics] for a in topics], device=device)
            logits = logits.masked_fill(same & ~torch.eye(len(chunk), dtype=torch.bool, device=device), -1e4)
            loss = F.cross_entropy(logits, torch.arange(len(chunk), device=device))
            loss.backward()
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
            total += loss.item()
            if device == "mps" and (i // BATCH) % 50 == 0:
                torch.mps.empty_cache()
        model.eval()
        top1, top3 = evaluate(model, answers, valid)
        print(f"époque {epoch} : perte {total / (len(pairs) // BATCH):.3f}, top1 {top1:.3f} top3 {top3:.3f}",
              flush=True)
        if top1 + top3 > best[0]:
            best = (top1 + top3, epoch)
            model.save(str(OUT))
            (OUT / "training.json").write_text(json.dumps(
                {"base": BASE, "epoch": epoch, "valid_top1": round(top1, 4), "valid_top3": round(top3, 4),
                 "pairs": len(pairs), "batch": BATCH, "lr": LR, "temperature": 0.05}, indent=1))
    print(f"Modèle gardé (époque {best[1]}) → {OUT}")


if __name__ == "__main__":
    main()
