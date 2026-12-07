"""Entraîne le classifieur du filtre de l'assistant : répondre (in_scope), support ou hors sujet.

  - P(hors sujet) élevée → refus (texte fixe), sans appeler le modèle de langue
  - P(support) élevée    → redirection vers le support (seulement si le classifieur est fiable)
Les sujets du contexte viennent du moteur de recherche (train_retriever.py) : un essai avec un
classifieur à 198 étiquettes (196 sujets) faisait moins bien (33 % de bons sujets en tête).

Modèle : intfloat/multilingual-e5-small affiné (≈ 118 M paramètres) sur le GPU du Mac (MPS).
Données : questions d'entraînement et leurs variantes « téléphone » (kb/entries.json) ;
époque et seuils choisis sur la validation, jamais sur le test.
Sortie : model/equipay-assistant/router/ (chargé par l'API, sans MLflow).

    ml/.venv/bin/python ml/scripts/train_router.py           # entraînement + seuils
    ml/.venv/bin/python ml/scripts/train_router.py --tune    # seuils seulement
"""

import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from metrics import CLASSES, route as route_answer  # noqa: E402

ROOT = HERE.parents[1]
KB = ROOT / "model" / "equipay-assistant" / "kb"
OUT = ROOT / "model" / "equipay-assistant" / "router"
VALID = ROOT / "ml" / "data" / "processed" / "valid.jsonl"
BASE = "intfloat/multilingual-e5-small"
EPOCHS, BATCH, LR, SEED = 4, 32, 3e-5, 42


def labels_and_valid() -> tuple[list[str], list[tuple[str, str]]]:
    """Étiquettes (les 3 comportements) et validation (question, comportement attendu)."""
    valid = []
    for line in open(VALID, encoding="utf-8"):
        r = json.loads(line)
        valid.append((r["messages"][1]["content"], route_answer(r["messages"][2]["content"])))
    return ["off_topic", "support", "in_scope"], valid


def kind_of(label: str) -> str:
    return label if label in ("off_topic", "support") else "in_scope"


def report(expected: list[str], predicted: list[str], top3: list[list[str]]) -> dict:
    """F1 macro des 3 comportements."""
    f1s = {}
    for c in CLASSES:
        tp = sum(1 for e, p in zip(expected, predicted) if kind_of(e) == c and kind_of(p) == c)
        pred = sum(1 for p in predicted if kind_of(p) == c)
        act = sum(1 for e in expected if kind_of(e) == c)
        prec, rec = (tp / pred if pred else 0), (tp / act if act else 0)
        f1s[c] = 2 * prec * rec / (prec + rec) if prec + rec else 0
    return {"macro_f1": sum(f1s.values()) / len(f1s), **{f"f1_{c}": v for c, v in f1s.items()}}


def main() -> None:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    random.seed(SEED)
    torch.manual_seed(SEED)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    labels, valid = labels_and_valid()
    index = {label: i for i, label in enumerate(labels)}

    entries = json.loads((KB / "entries.json").read_text(encoding="utf-8"))
    train = [(e["question"], index[e["kind"]]) for e in entries]

    tokenizer = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE, num_labels=len(labels), id2label=dict(enumerate(labels)), label2id=index,
    ).to(device)

    # Pas de poids de classe : « support » et « hors sujet » ont déjà bien plus d'exemples que chaque
    # sujet ; le déséquilibre entre comportements est corrigé ensuite par les seuils (tune).
    loss_fn = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    steps = EPOCHS * ((len(train) + BATCH - 1) // BATCH)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=LR, total_steps=steps, pct_start=0.1)

    def predict(questions):
        model.eval()
        top1, top3 = [], []
        with torch.no_grad():
            for i in range(0, len(questions), 128):
                batch = tokenizer([f"query: {q}" for q in questions[i:i + 128]], padding=True,
                                  truncation=True, max_length=64, return_tensors="pt").to(device)
                logits = model(**batch).logits
                for row in logits.topk(3, dim=-1).indices.tolist():
                    top1.append(labels[row[0]])
                    top3.append([labels[j] for j in row])
        return top1, top3

    print(f"{len(train)} exemples, {len(labels)} étiquettes, {len(valid)} en validation, appareil : {device}")
    best = -1.0
    for epoch in range(1, EPOCHS + 1):
        model.train()
        random.shuffle(train)
        start, total = time.perf_counter(), 0.0
        for i in range(0, len(train), BATCH):
            chunk = train[i:i + BATCH]
            batch = tokenizer([f"query: {t}" for t, _ in chunk], padding=True, truncation=True,
                              max_length=64, return_tensors="pt").to(device)
            loss = loss_fn(model(**batch).logits, torch.tensor([y for _, y in chunk], device=device))
            loss.backward()
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
            total += loss.item() * len(chunk)
        top1, top3 = predict([q for q, _ in valid])
        r = report([e for _, e in valid], top1, top3)
        print(f"époque {epoch} : perte {total / len(train):.3f} | F1 macro {r['macro_f1']:.3f} "
              f"(support {r['f1_support']:.2f}, hors sujet {r['f1_off_topic']:.2f}) | "
              f"{time.perf_counter() - start:.0f} s",
              flush=True)
        # Critère : bon comportement et bon sujet dans le contexte
        score = r["macro_f1"]
        if score > best:
            best = score
            OUT.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(OUT)
            tokenizer.save_pretrained(OUT)
            (OUT / "training.json").write_text(json.dumps(
                {"base": BASE, "epoch": epoch, "valid": {k: round(v, 4) for k, v in r.items()},
                 "epochs": EPOCHS, "batch": BATCH, "lr": LR, "train_examples": len(train),
                 "labels": len(labels)}, indent=1))
    print(f"Modèle gardé → {OUT}")
    tune()


def tune() -> None:
    """Seuils de court-circuit : le classifieur ne décide seul que s'il est fiable (précision ≥ 90 %
    sur la validation) ; en dessous, la question passe au modèle avec le contexte du RAG."""
    sys.path.insert(0, str(ROOT / "backend"))
    from app.knowledge import Router

    router = Router(OUT)
    _, valid = labels_and_valid()
    probs = router.probs([q for q, _ in valid])
    expected = [kind_of(e) for _, e in valid]
    thresholds = {}
    for kind in ("off_topic", "support"):
        best = (0.0, 1.01, 0.0, 0.0)  # (f1, seuil, précision, rappel) ; 1.01 = ne décide jamais seul
        for t in np.arange(0.30, 0.995, 0.01):
            picked = [e for e, p in zip(expected, probs) if p[kind] >= t]
            tp = sum(1 for e in picked if e == kind)
            prec = tp / len(picked) if picked else 0
            rec = tp / expected.count(kind)
            f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
            if prec >= 0.9 and f1 > best[0]:
                best = (f1, round(float(t), 2), prec, rec)
        thresholds[kind] = best[1]
        print(f"{kind} : seuil {best[1]} (précision {best[2]:.2f}, rappel {best[3]:.2f} sur la validation)")
    (OUT / "thresholds.json").write_text(json.dumps(thresholds, indent=1))


if __name__ == "__main__":
    tune() if "--tune" in sys.argv else main()
