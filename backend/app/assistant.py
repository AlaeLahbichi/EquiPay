"""Assistant EquiPay : décision (filtre, RAG, données de l'utilisateur) puis génération MLX en flux.

Chaîne d'une question :
  0. Voyages, budget du mois, charge mensuelle à ajouter (user_actions.py) : réponse calculée
     depuis Supabase, avec des actions pour l'app (boutons « Ouvrir », « Ajouter au budget »).
  1. Question sur ses propres données (« combien je dois à Karim ? ») et utilisateur connecté
     → soldes lus dans Supabase et réponse calculée (user_data.py), sans modèle de langue.
  2. Classifieur + base de connaissances (pipeline.py) → refus ou redirection support (textes fixes),
     ou passages de la base pour répondre.
  3. Génération par le modèle affiné (MLX, GPU du Mac) avec les passages et l'historique récent,
     envoyée mot par mot (streaming).

Fichiers (model/equipay-assistant/, construits par ml/scripts/) : mlx_model/ (modèle de langue),
kb/ (base de connaissances), retriever/ (embeddings affinés), router/ (classifieur).
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from . import config, user_actions, user_data
from .pipeline import SUPPORT_PREFIX, build_messages, decide, fallback_answer

log = logging.getLogger("equipay.assistant")


class AssistantBusy(RuntimeError):
    """Le modèle répond déjà à d'autres questions depuis trop longtemps."""


class Assistant:
    def __init__(self) -> None:
        self._model = None
        self._tokenizer = None
        self.kb = None
        self.texts: dict[str, str] = {}
        # MLX traite une génération à la fois : les suivantes attendent dans la file, au plus QUEUE_TIMEOUT s
        self._slot = threading.Semaphore(1)
        self._load_lock = threading.Lock()
        self.version: str | None = None
        self.error: str | None = None

    @property
    def ready(self) -> bool:
        return self._model is not None and self.kb is not None

    def load(self) -> None:
        """Charge le modèle et la base. En cas d'échec, l'erreur est gardée et l'API répond 503."""
        with self._load_lock:
            if self.ready:
                return
            try:
                from mlx_lm import load
                from sentence_transformers import SentenceTransformer

                from .knowledge import EMBEDDING_MODEL, KnowledgeBase, Router

                start = time.perf_counter()
                root = Path(config.ASSISTANT_DIR)
                retriever = root / "retriever"
                encoder = SentenceTransformer(str(retriever) if retriever.exists() else EMBEDDING_MODEL, device="cpu")
                router = root / "router"
                classifier = Router(router, device="cpu") if router.exists() else None
                self.kb = KnowledgeBase(root / "kb", encoder=encoder, classifier=classifier)
                self.texts = json.loads((root / "kb" / "texts.json").read_text(encoding="utf-8"))
                self._model, self._tokenizer = load(config.ASSISTANT_MODEL_DIR)
                self.version = config.ASSISTANT_MODEL_VERSION
                self.error = None
                log.info("Assistant prêt : %s (%.1fs)", self.version, time.perf_counter() - start)
            except Exception as e:  # fichiers absents, mémoire insuffisante…
                self._model = self.kb = None
                self.error = f"{type(e).__name__}: {e}"
                log.error("Assistant indisponible : %s", self.error)

    def reload_knowledge(self) -> None:
        """Recharge l'index RAG après reconstruction, sans recharger les poids du modèle de langue."""
        if not self.ready:
            self.load()
        if not self.ready:
            raise RuntimeError(self.error or "Assistant indisponible")
        from .knowledge import KnowledgeBase

        root = Path(config.ASSISTANT_DIR)
        fresh_kb = KnowledgeBase(root / "kb", encoder=self.kb._encoder, classifier=self.kb.classifier)
        fresh_texts = json.loads((root / "kb" / "texts.json").read_text(encoding="utf-8"))
        self.kb, self.texts = fresh_kb, fresh_texts
        log.info("Base de connaissances rechargée")

    # ------------------------------------------------------------------ réponse

    def reply(self, question: str, history: list[dict] | None = None, user=None) -> Iterator[str | dict]:
        """Réponse en morceaux de texte (le premier arrive dès que possible). Un dict est une action
        pour l'app (ouvrir un voyage, le budget, ajouter une charge mensuelle), jamais du texte."""
        if not self.ready:
            self.load()
        if not self.ready:
            raise RuntimeError(self.error or "Assistant indisponible")
        history = history or []

        # Voyages, budget du mois, charge mensuelle : texte puis actions (dict) pour les boutons de l'app
        action = user_actions.detect(question)
        if action and user is None and user_actions.needs_account(action, question):
            yield ("Connecte-toi (onglet Profil) pour que je puisse consulter tes voyages et ton budget, "
                   "ouvrir un voyage ou ajouter une charge mensuelle.")
            return
        if action and user is not None:
            db = user_actions.Supabase(config.SUPABASE_URL, config.SUPABASE_PUBLISHABLE_KEY, user.token, user.id)
            try:
                result = user_actions.respond(action, question, history, db)
            except Exception as e:  # Supabase injoignable : on retombe sur l'assistant
                log.warning("Données du compte indisponibles : %s", e)
                result = None
            finally:
                db.close()
            if result is not None:
                log.info("Route compte (%s)", action)
                yield result.text
                yield from result.actions
                return

        intent = user_data.detect(question)
        if intent and user is None:
            yield ("Connecte-toi pour que je puisse consulter tes activités : je calcule alors exactement qui doit "
                   "combien à qui. Tu peux aussi voir les soldes dans la liste des membres de chaque activité.")
            return
        if intent:
            try:
                activities, names = user_data.fetch(config.SUPABASE_URL, config.SUPABASE_PUBLISHABLE_KEY,
                                                    user.id, user.token)
            except Exception as e:  # Supabase injoignable : on retombe sur l'assistant
                log.warning("Données utilisateur indisponibles : %s", e)
            else:
                log.info("Route data (%s)", intent)
                yield user_data.answer(intent, question, user.id, activities, names)
                return

        decision = decide(self.kb, question, history)
        log.info("Route %s : %s", decision.route, decision.reason)
        if decision.route == "refusal":
            yield self.texts["refusal"]
            return
        if decision.route == "support":
            yield self.texts["support"]
            return

        messages = build_messages(self.texts["system"], decision.context, history, question)
        fallback = fallback_answer(self.kb, decision.analysis)
        yield from replace_support(self._generate(messages), self.texts["support"], fallback)

    def answer(self, question: str, history: list[dict] | None = None, user=None) -> str:
        return "".join(p for p in self.reply(question, history, user) if isinstance(p, str)).strip()

    def _generate(self, messages: list[dict], max_tokens: int | None = None) -> Iterator[str]:
        from mlx_lm import stream_generate

        if not self._slot.acquire(timeout=config.ASSISTANT_QUEUE_TIMEOUT):
            raise AssistantBusy("L'assistant est très sollicité. Réessaie dans un instant.")
        try:
            prompt = self._tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
            yield from strip_thinking(
                chunk.text for chunk in stream_generate(self._model, self._tokenizer, prompt=prompt,
                                                        max_tokens=max_tokens or config.ASSISTANT_MAX_TOKENS)
            )
        finally:
            self._slot.release()


def replace_support(chunks: Iterator[str], support: str, fallback: str | None) -> Iterator[str]:
    """Si le modèle commence par la phrase du support alors qu'un passage vérifié est sûr
    (`fallback`), on arrête la génération et on donne ce passage. Sinon le flux passe tel quel."""
    if fallback is None:
        yield from chunks
        return
    prefix = support[: len(SUPPORT_PREFIX)]
    buffer = ""
    for text in chunks:
        buffer += text
        head = buffer.lstrip()
        if len(head) < len(prefix) and prefix.startswith(head):
            continue  # on ne sait pas encore : on attend la suite
        if head.startswith(prefix):
            close = getattr(chunks, "close", None)
            if close:
                close()  # libère le modèle tout de suite
            yield fallback
            return
        yield buffer
        yield from chunks
        return
    if buffer:
        yield buffer


def strip_thinking(chunks) -> Iterator[str]:
    """Retire les blocs <think>…</think> d'un flux de texte, sans retarder le reste."""
    buffer, thinking = "", False
    for text in chunks:
        buffer += text
        while True:
            if thinking:
                end = buffer.find("</think>")
                if end < 0:
                    buffer = buffer[-8:]  # garde de quoi reconnaître « </think> » à cheval sur deux morceaux
                    break
                buffer, thinking = buffer[end + len("</think>"):].lstrip(), False
                continue
            start = buffer.find("<think>")
            if start >= 0:
                if start:
                    yield buffer[:start]
                buffer, thinking = buffer[start + len("<think>"):], True
                continue
            # « <th… » peut être le début d'une balise : on garde la fin, on envoie le reste
            cut = buffer.rfind("<")
            safe = buffer if cut < 0 or "<think>".startswith(buffer[cut:]) is False else buffer[:cut]
            if safe:
                yield safe
            buffer = buffer[len(safe):]
            break
    if buffer and not thinking:
        yield buffer
