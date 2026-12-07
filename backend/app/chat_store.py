"""Historique des conversations dans Supabase (table chat_messages), au nom de l'utilisateur."""

import logging

import httpx

from . import config
from .auth import User

log = logging.getLogger("equipay.chat_store")


def _headers(user: User) -> dict:
    return {
        "apikey": config.SUPABASE_PUBLISHABLE_KEY,
        "Authorization": f"Bearer {user.token}",
        "Content-Type": "application/json",
    }


def save_exchange(user: User, question: str, answer: str, activity_id: str | None) -> None:
    """Enregistre la question et la réponse. Un échec n'empêche pas de répondre."""
    rows = [
        {"user_id": user.id, "activity_id": activity_id, "role": role, "content": content}
        for role, content in [("user", question), ("assistant", answer)]
    ]
    try:
        r = httpx.post(f"{config.SUPABASE_URL}/rest/v1/chat_messages", json=rows,
                       headers=_headers(user), timeout=10)
        r.raise_for_status()
    except httpx.HTTPError as e:
        log.warning("Historique non enregistré : %s", e)


def history(user: User, limit: int = 50) -> list[dict]:
    """Derniers messages de l'utilisateur, du plus ancien au plus récent."""
    r = httpx.get(
        f"{config.SUPABASE_URL}/rest/v1/chat_messages",
        params={"select": "id,role,content,created_at", "order": "created_at.desc", "limit": limit},
        headers=_headers(user), timeout=10,
    )
    r.raise_for_status()
    return list(reversed(r.json()))


def save_feedback(user: User | None, question: str, answer: str, rating: int, comment: str | None) -> None:
    """Avis 👍 / 👎 : toujours ajouté au journal local (prochain entraînement), et dans Supabase
    (table chat_feedback) pour un utilisateur connecté. Un échec n'empêche pas de répondre."""
    import datetime as dt
    import json
    from pathlib import Path

    row = {"question": question, "answer": answer, "rating": rating, "comment": comment}
    try:
        path = Path(config.FEEDBACK_LOG)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({**row, "at": dt.datetime.now(dt.UTC).isoformat(), "user": bool(user)},
                               ensure_ascii=False) + "\n")
    except OSError as e:
        log.warning("Avis non journalisé : %s", e)
    if user is None:
        return
    try:
        r = httpx.post(f"{config.SUPABASE_URL}/rest/v1/chat_feedback", json={**row, "user_id": user.id},
                       headers=_headers(user), timeout=10)
        r.raise_for_status()
    except httpx.HTTPError as e:
        log.warning("Avis non enregistré dans Supabase : %s", e)
