"""Questions sur les données de l'utilisateur (« combien je dois à Karim ? », « combien j'ai payé ? »).

Les montants ne sont jamais générés par le modèle : ils sont lus dans Supabase (vue
activity_balances, au nom de l'utilisateur, donc limités par les règles RLS) et calculés ici,
de façon déterministe. Le modèle de langue n'intervient pas : un montant inventé serait pire
qu'une absence de réponse.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass

import httpx

log = logging.getLogger("equipay.user_data")

# Questions d'utilisation, d'explication ou hypothétiques : réponses de la base de connaissances
_NOT_DATA = re.compile(
    r"^\s*(comment|ou|pourquoi|kifach|kifash|fin|how|where|why|est-ce que je peux|je peux|on peut)\b"
    r"|\b(si|ca veut dire|veut dire|normal|faux|erreur|comprends|voit|voir|exemple|imaginons)\b"
    # « qui doit accepter ma demande ? » : devoir + infinitif = obligation, pas une dette (sauf verbes d'argent)
    r"|\b(dois|doit|doivent)\s+(?!payer|rembourser|donner|verser|rendre|envoyer|virer)\w+(er|ir|re|oir)\b"
)
_ME = r"(je|j'|me|moi|mon|ma|mes|on me)"
_DEBTS = re.compile(
    rf"\b(combien|qui|a qui|ch7al|chhal)\b.*{_ME}.*\b(dois|doit|doivent)\b"
    rf"|\b(combien|qui|a qui)\b.*\b(dois|doit|doivent)\b.*\b{_ME}\b"
    r"|\bqui doit combien a qui\b"
    r"|\b(quel est|c'est quoi|combien fait|donne-moi|montre-moi)\s+(mon|mes)\s+soldes?\b"
    r"|\b(mes dettes|on me doit|je dois combien)\b"
)
_SPENT = re.compile(
    r"\b(combien|total|ch7al|chhal)\b.*\b(j'ai|j ai|jai|ai-je)\s+(paye|depense|avance|mis)\b"
    r"|\b(total de mes depenses|mes depenses totales|quelle est ma part)\b"
)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower().replace("’", "'"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def detect(question: str) -> str | None:
    """« debts », « spent » ou None (question ordinaire, traitée par l'assistant)."""
    q = _norm(question)
    if _NOT_DATA.search(q):
        return None
    if _DEBTS.search(q):
        return "debts"
    if _SPENT.search(q):
        return "spent"
    return None


@dataclass
class Activity:
    id: str
    name: str
    currency: str
    balances: dict[str, float]   # user_id → solde (payé − part due)
    paid: dict[str, float]
    owed: dict[str, float]


def settlements(balances: dict[str, float]) -> list[tuple[str, str, float]]:
    """Remboursements qui soldent l'activité : (débiteur, créancier, montant), le moins de virements possible."""
    debtors = sorted(((u, -b) for u, b in balances.items() if b < -0.005), key=lambda x: -x[1])
    creditors = sorted(((u, b) for u, b in balances.items() if b > 0.005), key=lambda x: -x[1])
    out, i, j = [], 0, 0
    debtors, creditors = [list(d) for d in debtors], [list(c) for c in creditors]
    while i < len(debtors) and j < len(creditors):
        amount = min(debtors[i][1], creditors[j][1])
        out.append((debtors[i][0], creditors[j][0], round(amount, 2)))
        debtors[i][1] -= amount
        creditors[j][1] -= amount
        if debtors[i][1] < 0.005:
            i += 1
        if creditors[j][1] < 0.005:
            j += 1
    return out


def money(amount: float, currency: str) -> str:
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",") + f" {currency}"


def _mentioned(question: str, candidates: dict[str, str]) -> set[str]:
    """Identifiants dont le nom (ou le prénom) apparaît dans la question."""
    q = f" {_norm(question)} "
    found = set()
    for key, name in candidates.items():
        words = {_norm(name)} | {w for w in _norm(name).replace("_", " ").split() if len(w) >= 3}
        if any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", q) for w in words):
            found.add(key)
    return found


def answer(intent: str, question: str, me: str, activities: list[Activity], names: dict[str, str]) -> str:
    """Réponse en français à partir des soldes (fonction pure : testée sans Supabase)."""
    if not activities:
        return "Tu n'as encore aucune activité : crée ou rejoins une activité pour voir tes soldes."
    chosen = _mentioned(question, {a.id: a.name for a in activities})
    scope = [a for a in activities if a.id in chosen] or activities
    people = _mentioned(question, {u: n for u, n in names.items() if u != me})

    lines = []
    for a in scope:
        if intent == "spent":
            lines.append(f"« {a.name} » : tu as payé {money(a.paid.get(me, 0), a.currency)}, ta part est de "
                         f"{money(a.owed.get(me, 0), a.currency)} (solde {a.balances.get(me, 0):+.2f} {a.currency}).")
            continue
        mine = [(d, c, x) for d, c, x in settlements(a.balances) if me in (d, c)]
        if people:
            mine = [(d, c, x) for d, c, x in mine if (c if d == me else d) in people]
        if not mine:
            if not people:
                lines.append(f"« {a.name} » : tu es à l'équilibre.")
            continue
        parts = [f"tu dois {money(x, a.currency)} à {names.get(c, 'un membre')}" if d == me
                 else f"{names.get(d, 'un membre')} te doit {money(x, a.currency)}" for d, c, x in mine]
        lines.append(f"« {a.name} » : " + ", ".join(parts) + ".")

    if not lines:
        who = ", ".join(names[p] for p in people)
        return f"Tu n'as aucune dette en cours avec {who}."
    if len(lines) > 8:
        lines = lines[:8] + [f"… et {len(lines) - 8} autre(s) activité(s) : ouvre l'onglet Soldes pour le détail."]
    head = "Voici tes soldes :" if intent == "debts" else "Voici tes dépenses :"
    return head + "\n" + "\n".join(f"• {line}" for line in lines)


def fetch(supabase_url: str, apikey: str, user_id: str, token: str) -> tuple[list[Activity], dict[str, str]]:
    """Activités de l'utilisateur, soldes et noms des membres (requêtes au nom de l'utilisateur)."""
    headers = {"apikey": apikey, "Authorization": f"Bearer {token}"}
    with httpx.Client(base_url=f"{supabase_url}/rest/v1", headers=headers, timeout=10) as http:
        members = http.get("/activity_members", params={
            "user_id": f"eq.{user_id}", "select": "activity_id,activities(name,default_currency)"}).raise_for_status().json()
        if not members:
            return [], {}
        ids = ",".join(m["activity_id"] for m in members)
        balances = http.get("/activity_balances", params={
            "activity_id": f"in.({ids})", "select": "activity_id,user_id,total_paid,total_owed,balance"}).raise_for_status().json()
        users = ",".join(sorted({b["user_id"] for b in balances} | {user_id}))
        profiles = http.get("/profiles", params={"id": f"in.({users})", "select": "id,username,full_name"}).raise_for_status().json()

    names = {p["id"]: (p.get("full_name") or p["username"]) for p in profiles}
    activities = []
    for m in members:
        rows = [b for b in balances if b["activity_id"] == m["activity_id"]]
        info = m.get("activities") or {}
        activities.append(Activity(
            id=m["activity_id"], name=info.get("name", "Activité"), currency=info.get("default_currency", "EUR"),
            balances={b["user_id"]: float(b["balance"]) for b in rows},
            paid={b["user_id"]: float(b["total_paid"]) for b in rows},
            owed={b["user_id"]: float(b["total_owed"]) for b in rows},
        ))
    return activities, names
