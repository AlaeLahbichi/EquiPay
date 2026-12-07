"""Base de connaissances de l'assistant (RAG) et routeur par plus proches voisins.

Fichiers construits par ml/scripts/build_kb.py dans model/equipay-assistant/kb/ :
  entries.json   une ligne par question d'entraînement (et ses variantes « téléphone ») :
                 sujet, comportement attendu (in_scope / support / off_topic)
  answers.json   réponse de référence de chaque sujet
  docs.json      passages de la documentation de l'app (ml/knowledge/equipay.md)
  vectors.npy, doc_vectors.npy   embeddings normalisés (multilingual-e5-small)
  router.json    seuils de décision, réglés sur le jeu de validation (jamais sur le test)

Ce module ne dépend ni de FastAPI ni de la configuration : le script d'évaluation l'importe aussi.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
KINDS = ("in_scope", "support", "off_topic")

# Mots qui montrent qu'une question dépend de la précédente (« et pour la supprimer ? »)
_FOLLOW_UP = re.compile(
    r"^(et|mais|alors|donc|ok|d'accord|aussi|sinon|du coup)\b"
    r"|\b(ça|ca|cela|celle-ci|celui-ci|il|elle|ils|elles|la|le|les|lui|leur|y|en)\s*\??$",
    re.I,
)


@dataclass
class Analysis:
    """Ce que la base de connaissances dit d'une question."""

    query: str
    scores: dict[str, float]          # part des voisins proches de chaque comportement
    best: dict[str, float]            # similarité du voisin le plus proche, par comportement
    topics: list[tuple[str, float]]   # sujets les plus proches (in_scope), du meilleur au moins bon
    docs: list[tuple[str, float]] = field(default_factory=list)
    probs: dict[str, float] = field(default_factory=dict)  # classifieur du routeur


class Router:
    """Classifieur affiné (e5-small, ml/scripts/train_router.py) : sujet de la question parmi les
    sujets connus, « support » ou « off_topic ». Sert de routeur et de recherche du RAG."""

    def __init__(self, directory: str | Path, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        d = Path(directory)
        self.device = device or ("mps" if torch.backends.mps.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(d)
        self.model = AutoModelForSequenceClassification.from_pretrained(d).to(self.device).eval()
        self.labels = [self.model.config.id2label[i] for i in range(self.model.config.num_labels)]
        thresholds = d / "thresholds.json"
        self.thresholds = json.loads(thresholds.read_text()) if thresholds.exists() else {}

    def classify(self, questions: list[str]) -> list[tuple[dict[str, float], list[tuple[str, float]]]]:
        """Pour chaque question : probabilités des 3 comportements et 5 sujets les plus probables."""
        import torch

        out = []
        with torch.no_grad():
            for i in range(0, len(questions), 64):
                batch = self.tokenizer([f"query: {q}" for q in questions[i:i + 64]], padding=True,
                                       truncation=True, max_length=64, return_tensors="pt").to(self.device)
                for row in torch.softmax(self.model(**batch).logits.float(), -1).cpu().numpy():
                    by_label = dict(zip(self.labels, row.tolist()))
                    kinds = {"off_topic": by_label.pop("off_topic", 0.0), "support": by_label.pop("support", 0.0)}
                    kinds["in_scope"] = 1.0 - kinds["off_topic"] - kinds["support"]
                    topics = sorted(by_label.items(), key=lambda kv: -kv[1])[:5]
                    out.append((kinds, topics))
        return out

    def probs(self, questions: list[str]) -> list[dict[str, float]]:
        return [kinds for kinds, _ in self.classify(questions)]


class KnowledgeBase:
    def __init__(self, directory: str | Path, encoder=None, classifier: Router | None = None):
        d = Path(directory)
        self.entries = json.loads((d / "entries.json").read_text(encoding="utf-8"))
        self.answers: dict[str, str] = json.loads((d / "answers.json").read_text(encoding="utf-8"))
        self.docs: list[str] = json.loads((d / "docs.json").read_text(encoding="utf-8"))
        self.vectors = np.load(d / "vectors.npy")
        self.doc_vectors = np.load(d / "doc_vectors.npy")
        answer_vectors = d / "answer_vectors.npy"
        self.answer_vectors = np.load(answer_vectors) if answer_vectors.exists() else None
        router = d / "router.json"
        self.router = json.loads(router.read_text(encoding="utf-8")) if router.exists() else {}
        self._kinds = np.array([e["kind"] for e in self.entries])
        self._sources = np.array([e.get("source", e["question"]) for e in self.entries])
        self._encoder = encoder
        self.classifier = classifier

    # ------------------------------------------------------------ embeddings

    def _model(self):
        if self._encoder is None:
            from sentence_transformers import SentenceTransformer

            self._encoder = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
        return self._encoder

    def embed(self, texts: list[str]) -> np.ndarray:
        return embed(self._model(), texts)

    # ------------------------------------------------------------ recherche

    def analyse(self, question: str, exclude: str | None = None, vector=None) -> Analysis:
        """Voisins de la question. `exclude` retire une question source et ses variantes
        (sert à construire le jeu d'entraînement sans que la question se retrouve elle-même)."""
        k = int(self.router.get("k", 8))
        q = self.embed([question])[0] if vector is None else vector
        sims = self.vectors @ q
        if exclude is not None:
            sims = np.where(self._sources == exclude, -1.0, sims)
        order = np.argsort(-sims)
        top = order[:k]
        weights = np.clip(sims[top], 0, None)
        total = float(weights.sum()) or 1.0
        scores = {kind: float(weights[self._kinds[top] == kind].sum()) / total for kind in KINDS}
        best = {kind: float(sims[self._kinds == kind].max()) for kind in KINDS}

        topics = self.rank_topics(q, sims)
        doc_sims = self.doc_vectors @ q
        docs = [(self.docs[i], float(doc_sims[i])) for i in np.argsort(-doc_sims)[:3]]
        # Le classifieur sert au filtre (hors sujet / support) ; les sujets viennent de la recherche
        probs = self.classifier.probs([question])[0] if self.classifier else {}
        return Analysis(query=question, scores=scores, best=best, topics=topics, docs=docs, probs=probs)

    def rank_topics(self, q: np.ndarray, sims: np.ndarray, n: int = 5) -> list[tuple[str, float]]:
        """Note de chaque sujet = moyenne pondérée de 3 similarités (poids réglés sur la validation) :
        question connue la plus proche, centroïde des questions du sujet, réponse du sujet."""
        if not hasattr(self, "_topic_index"):
            self._topic_names = list(self.answers)
            index = {t: i for i, t in enumerate(self._topic_names)}
            self._topic_index = np.array([index.get(e["topic"], -1) if e["kind"] == "in_scope" else -1
                                          for e in self.entries])
            centroids = np.stack([self.vectors[self._topic_index == i].mean(0) for i in range(len(index))])
            self._centroids = centroids / np.linalg.norm(centroids, axis=1, keepdims=True)
        w = self.router.get("weights", {"nearest": 1.0, "centroid": 0.0, "answer": 0.0})
        mask = self._topic_index >= 0
        nearest = np.full(len(self._topic_names), -1.0)
        np.maximum.at(nearest, self._topic_index[mask], sims[mask])
        score = w["nearest"] * nearest + w["centroid"] * (self._centroids @ q)
        if self.answer_vectors is not None and w["answer"]:
            score = score + w["answer"] * (self.answer_vectors @ q)
        score = score / sum(w.values())
        best = np.argsort(-score)[:n]
        return [(self._topic_names[i], float(score[i])) for i in best]

    def context(self, analysis: Analysis, n_topics: int = 3) -> list[str]:
        """Passages donnés au modèle : réponses des sujets les plus proches + documentation utile."""
        r = self.router
        top = analysis.topics[0][1] if analysis.topics else 0.0
        # Sujets gardés s'ils sont presque aussi proches que le meilleur (évite le bruit)
        passages = [self.answers[t] for t, s in analysis.topics[:n_topics] if s >= top - r.get("context_gap", 0.05)]
        if not passages and analysis.topics:
            passages = [self.answers[analysis.topics[0][0]]]
        passages += [d for d, s in analysis.docs[:1] if s >= r.get("doc_min", 1.0)]
        return passages


def embed(encoder, texts: list[str], batch_size: int = 64) -> np.ndarray:
    """Embeddings e5 (préfixe « query: » pour une recherche symétrique question ↔ question)."""
    vectors = encoder.encode([f"query: {t}" for t in texts], normalize_embeddings=True,
                             convert_to_numpy=True, show_progress_bar=False, batch_size=batch_size)
    return vectors.astype(np.float32)


def is_follow_up(question: str) -> bool:
    """Question courte ou qui renvoie à la précédente (« et pour la supprimer ? »)."""
    words = re.findall(r"\w+", question)
    return len(words) <= 4 or bool(_FOLLOW_UP.search(question.strip()))
