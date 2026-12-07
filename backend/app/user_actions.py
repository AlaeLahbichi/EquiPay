"""Assistant connecté au compte : voyages, budget du mois et charges mensuelles.

Comme user_data.py, les réponses sont calculées à partir de Supabase (requêtes au nom de
l'utilisateur, donc limitées par les règles RLS), sans modèle de langue : aucun montant inventé.

Une réponse peut porter des « actions » que l'app affiche en boutons :
  * open_activity : ouvrir la page d'un voyage (ouverte tout de suite si auto=True) ;
  * open_budget   : ouvrir l'onglet Budget ;
  * add_recurring : ajouter une charge (ou un revenu) qui revient chaque mois. L'assistant ne fait
    que proposer : l'ajout n'a lieu que si l'utilisateur touche « Ajouter au budget » dans l'app.
"""

from __future__ import annotations

import datetime as dt
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

from .user_data import _mentioned, _norm, money, settlements

log = logging.getLogger("equipay.user_actions")


@dataclass
class Reply:
    text: str
    actions: list[dict] = field(default_factory=list)


# ------------------------------------------------------------------ détection

# Questions d'utilisation (« comment ajouter une charge ? ») : réponses de la base de connaissances
_HOW = re.compile(
    r"^\s*(comment|pourquoi|how|why|kifach|kifash|a quoi sert|est-ce que je peux|je peux|on peut|peut-on)\b"
    r"|\b(qui peut|ca veut dire|c'est quoi une?|explique)\b"
)
_TRIP_WORD = re.compile(r"\b(voyages?|activites?|sorties?|trips?|sejours?)\b")
_TRIPS_PLURAL = re.compile(r"\b(voyages|activites|sorties|trips|sejours)\b")
_ADD = re.compile(r"\b(ajoute|ajouter|ajoutes|rajoute|rajouter|cree|creer|enregistre|enregistrer|mets|mettre"
                  r"|programme|programmer|note|noter|add)\b")
_MONTHLY = re.compile(r"\b(chaque mois|tous les mois|par mois|mensuel(le)?s?|recurrent(e)?s?|fixes?|abonnements?"
                      r"|prelevements?|every month|monthly)\b")
_THIS_MONTH = re.compile(r"\b(ce mois|du mois|mois-ci|mois ci|this month|mon budget|mes finances)\b")
_BUDGET_INFO = re.compile(r"\b(depenses?|depense|budget|reste|combien|bilan|resume|point|situation|charges?|revenus?"
                          r"|finances|spent|expenses)\b")
_OPEN = re.compile(r"\b(ouvre|ouvrir|ouvre-le|ouvre-la|affiche|afficher|montre|montrer|emmene|amene|redirige"
                   r"|rediriger|va sur|aller sur|aller a|accede|acceder|open|go to)\b")
_LIST = re.compile(r"\b(mes|liste|lister|list|quels sont|quelles sont|combien de|tous mes|toutes mes|my)\b")
_DETAIL = re.compile(r"\b(membres?|partenaires?|participants?|avec qui|qui (est|etait|vient|participe)|infos?"
                     r"|informations?|details?|resume|depenses?|total|dates?|parle-moi|parle moi)\b")


def detect(question: str) -> str | None:
    """add_recurring, budget, open_budget, trips, trip, open ou None.

    « trip » et « open » ne sont confirmés qu'une fois le voyage reconnu (sinon la question
    continue vers l'assistant habituel)."""
    q = _norm(question)
    if _HOW.search(q):
        return None
    if _ADD.search(q) and _MONTHLY.search(q):
        return "add_recurring"
    if _OPEN.search(q) and "budget" in q:
        return "open_budget"
    if _THIS_MONTH.search(q) and _BUDGET_INFO.search(q):
        return "budget"
    if _TRIPS_PLURAL.search(q) and _LIST.search(q):
        return "trips"
    if _DETAIL.search(q):
        return "trip"
    if _OPEN.search(q):
        return "open"
    return None


def needs_account(intent: str, question: str) -> bool:
    """Visiteur non connecté : on lui demande de se connecter seulement si la question parle
    clairement de ses données (sinon elle part vers l'assistant habituel)."""
    if intent in ("trip", "open"):
        return bool(_TRIP_WORD.search(_norm(question)))
    return True


# ------------------------------------------------------------------ voyages

TYPE_LABELS = {"voyage": "voyage", "sortie": "sortie", "quotidien": "quotidien", "credit": "crédit"}
ROLE_LABELS = {"owner": "créateur", "viewer": "spectateur"}


@dataclass
class Trip:
    id: str
    name: str
    type: str
    currency: str
    start: str | None
    end: str | None
    city: str | None
    country: str | None
    archived: bool
    roles: dict[str, str]        # user_id → owner / member / viewer
    balances: dict[str, float]
    paid: dict[str, float]
    owed: dict[str, float]

    @property
    def total(self) -> float:
        return round(sum(self.paid.values()), 2)


def _date(value: str | None) -> str | None:
    if not value:
        return None
    d = dt.date.fromisoformat(value[:10])
    return d.strftime("%d/%m/%Y")


def _period(t: Trip) -> str | None:
    start, end = _date(t.start), _date(t.end)
    if start and end:
        return f"du {start} au {end}" if start != end else f"le {start}"
    if start:
        return f"à partir du {start}"
    return f"jusqu'au {end}" if end else None


def _place(t: Trip) -> str | None:
    return ", ".join(p for p in (t.city, t.country) if p) or None


def _open(t: Trip, auto: bool = False) -> dict:
    return {"type": "open_activity", "id": t.id, "name": t.name, "auto": auto}


def _finished(t: Trip, today: dt.date) -> bool:
    return bool(t.end) and dt.date.fromisoformat(t.end[:10]) < today


def trips_reply(me: str, trips: list[Trip], today: dt.date) -> Reply:
    active = [t for t in trips if not t.archived]
    archived = len(trips) - len(active)
    if not active:
        text = "Tu n'as aucune activité en cours : crée un voyage ou rejoins-en un avec un code depuis l'onglet Accueil."
        if archived:
            text += f" ({archived} archivée(s) : Profil › Activités archivées.)"
        return Reply(text)
    lines = []
    for t in active:
        bits = [TYPE_LABELS.get(t.type, t.type)]
        bits += [x for x in (_place(t), _period(t)) if x]
        if _finished(t, today):
            bits.append("terminé")
        bits.append(f"{len(t.roles)} membre(s)")
        bits.append(f"total {money(t.total, t.currency)}")
        if t.roles.get(me) != "viewer":
            balance = t.balances.get(me, 0)
            bits.append(f"ton solde {'+' if balance >= 0 else '−'}{money(abs(balance), t.currency)}")
        lines.append(f"• « {t.name} » — " + " · ".join(bits))
    head = "Tu as une activité en cours :" if len(active) == 1 else f"Tu as {len(active)} activités en cours :"
    text = head + "\n" + "\n".join(lines)
    if archived:
        text += f"\n({archived} archivée(s) : Profil › Activités archivées.)"
    text += "\nTouche un bouton ci-dessous pour ouvrir une activité."
    return Reply(text, [_open(t) for t in active[:8]])


def find_trip(question: str, history: list[dict], trips: list[Trip]) -> Trip | None:
    """Voyage nommé dans la question, sinon dans les derniers messages (« ouvre-le »),
    sinon le seul voyage en cours quand la question parle d'« un voyage »."""
    by_id = {t.id: t for t in trips}

    def pick(text: str) -> Trip | None:
        found = _mentioned(text, {t.id: t.name for t in trips})
        if len(found) > 1:  # « Marrakech » et « Marrakech 2026 » : on garde le nom le plus long
            found = {max(found, key=lambda i: len(by_id[i].name))}
        return by_id[found.pop()] if len(found) == 1 else None

    if trip := pick(question):
        return trip
    for turn in reversed(history[-4:]):
        if trip := pick(turn.get("content", "")):
            return trip
    active = [t for t in trips if not t.archived]
    if len(active) == 1 and _TRIP_WORD.search(_norm(question)):
        return active[0]
    return None


def trip_reply(me: str, trip: Trip, names: dict[str, str], expenses: list[dict], count: int) -> Reply:
    """Fiche d'un voyage : membres, total, ma part, remboursements, dernières dépenses."""
    def who(uid: str) -> str:
        return "toi" if uid == me else names.get(uid, "un membre")

    head = [TYPE_LABELS.get(trip.type, trip.type)] + [x for x in (_place(trip), _period(trip)) if x]
    lines = [f"« {trip.name} » ({' · '.join(head)})" + (" — archivée" if trip.archived else "")]

    order = sorted(trip.roles, key=lambda u: (u != me, trip.roles[u] != "owner", trip.roles[u] == "viewer", who(u).lower()))
    people = [who(u).capitalize() if u == me else who(u) for u in order]
    people = [p + (f" ({ROLE_LABELS[trip.roles[u]]})" if trip.roles[u] in ROLE_LABELS else "")
              for p, u in zip(people, order, strict=True)]
    lines.append(f"Participants ({len(order)}) : " + ", ".join(people))

    lines.append(f"Total des dépenses : {money(trip.total, trip.currency)} ({count} dépense(s))")
    if trip.roles.get(me) != "viewer":
        balance = trip.balances.get(me, 0)
        lines.append(f"Toi : payé {money(trip.paid.get(me, 0), trip.currency)}, ta part "
                     f"{money(trip.owed.get(me, 0), trip.currency)}, solde "
                     f"{'+' if balance >= 0 else '−'}{money(abs(balance), trip.currency)}")
        mine = [(d, c, x) for d, c, x in settlements(trip.balances) if me in (d, c)]
        if mine:
            lines.append("Remboursements : " + ", ".join(
                f"tu dois {money(x, trip.currency)} à {who(c)}" if d == me else f"{who(d)} te doit {money(x, trip.currency)}"
                for d, c, x in mine))
        elif trip.total:
            lines.append("Tu es à l'équilibre.")
    if expenses:
        lines.append("Dernières dépenses :")
        for e in expenses:
            amount = float(e["amount"])
            line = f"• {_date(e['expense_date'])} {e['name']} — {money(amount, e['currency'])}"
            lines.append(line + f", payé par {who(e['paid_by'])}")
    elif not count:
        lines.append("Aucune dépense pour l'instant.")
    return Reply("\n".join(lines), [_open(trip)])


def choose_trip_reply(trips: list[Trip], verb: str) -> Reply:
    active = [t for t in trips if not t.archived]
    if not active:
        return Reply("Tu n'as aucune activité en cours : crée un voyage ou rejoins-en un depuis l'onglet Accueil.")
    return Reply(f"De quel voyage veux-tu {verb} ? Touche-le ci-dessous, ou donne-moi son nom.",
                 [_open(t) for t in active[:8]])


# ------------------------------------------------------------------ budget du mois

CATEGORY_LABELS = {
    "logement": "Logement", "courses": "Courses", "transport": "Transport", "factures": "Factures",
    "abonnements": "Abonnements", "sante": "Santé", "restaurants": "Restaurants", "loisirs": "Loisirs",
    "shopping": "Shopping", "education": "Éducation", "famille": "Famille", "credit": "Crédit",
    "epargne": "Épargne", "autre": "Autre", "salaire": "Salaire", "prime": "Prime", "freelance": "Freelance",
    "loyerPercu": "Loyer perçu", "aide": "Aides", "autreRevenu": "Autre revenu",
}
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]


def month_bounds(today: dt.date) -> tuple[dt.date, dt.date]:
    start = today.replace(day=1)
    end = (start + dt.timedelta(days=32)).replace(day=1)
    return start, end


def budget_reply(today: dt.date, currency: str, entries: list[dict], recurring: list[dict],
                 limits: dict[str, float], labels: dict[str, str]) -> Reply:
    """Bilan du mois en cours, avec les mêmes règles que l'onglet Budget :
    reste à vivre = revenus reçus + revenus à venir − dépenses − charges pas encore payées."""
    month = f"{MONTHS[today.month - 1]} {today.year}"

    def label(key: str) -> str:
        return labels.get(key) or CATEGORY_LABELS.get(key, key)

    expenses = [e for e in entries if e["kind"] == "expense"]
    spent = sum(float(e["amount"]) for e in expenses)
    income = sum(float(e["amount"]) for e in entries if e["kind"] == "income")
    settled = {e.get("recurring_id") for e in entries if e.get("recurring_id")}
    bills = [r for r in recurring if r["kind"] == "expense" and r["id"] not in settled]
    to_come = [r for r in recurring if r["kind"] == "income" and r["id"] not in settled]
    bills_total = sum(float(r["amount"]) for r in bills)
    to_come_total = sum(float(r["amount"]) for r in to_come)

    if not entries and not recurring:
        return Reply(f"Ton budget de {month} est vide pour l'instant. Ajoute ton salaire et tes charges fixes dans "
                     "l'onglet Budget, ou demande-moi par exemple : « Ajoute mon loyer 3000 MAD chaque mois le 5 ».",
                     [{"type": "open_budget"}])

    left = income + to_come_total - spent - bills_total
    lines = [f"Ton budget de {month} :"]
    income_line = f"• Revenus reçus : {money(income, currency)}"
    if to_come:
        income_line += f" (+ {money(to_come_total, currency)} à venir)"
    lines.append(income_line)
    lines.append(f"• Dépenses du mois : {money(spent, currency)} ({len(expenses)} mouvement(s))")
    if bills:
        lines.append(f"• Charges fixes pas encore payées : {money(bills_total, currency)} ({len(bills)})")
    lines.append(f"• Reste à vivre : {money(left, currency)}")

    by_cat: dict[str, float] = {}
    for e in expenses:
        by_cat[e["category"]] = by_cat.get(e["category"], 0) + float(e["amount"])
    if by_cat:
        lines.append("Par catégorie :")
        for key, amount in sorted(by_cat.items(), key=lambda kv: -kv[1])[:6]:
            line = f"• {label(key)} : {money(amount, currency)}"
            if key in limits:
                ratio = amount / limits[key]
                line += f" / {money(limits[key], currency)} ({ratio:.0%})".replace("%", " %")
                if ratio >= 1:
                    line += " ⚠️ dépassé"
            lines.append(line)

    if bills:
        upcoming = sorted(bills, key=lambda r: (int(r["day"]) < today.day, int(r["day"])))[:4]
        lines.append("Charges à venir : " + ", ".join(
            f"{r['name']} {money(float(r['amount']), currency)} le {int(r['day'])}" for r in upcoming))
    return Reply("\n".join(lines), [{"type": "open_budget"}])


# ------------------------------------------------------------------ charge mensuelle

_CURRENCY = r"(?:mad|dh|dhs|dirhams?|eur|euros?|€|usd|dollars?|\$)"
_DAY = re.compile(r"\b(?:le|les|chaque|au|tous les)\s+(\d{1,2})(?:er|e|eme|ème)?\b(?!\s*(?:[.,]\d|" + _CURRENCY + r"))",
                  re.IGNORECASE)
_AMOUNT = re.compile(r"(\d+(?:[.,]\d{1,2})?)\s*(k\b)?\s*(" + _CURRENCY + r")?", re.IGNORECASE)
_INCOME = re.compile(r"\b(revenus?|salaire|je recois|je touche|rentree|bourse|pension|loyer percu|allocations?"
                     r"|freelance)\b")

# mot-clé → (nom proposé si la phrase n'en donne pas, catégorie)
_KEYWORDS: list[tuple[str, str, str]] = [
    (r"netflix", "Netflix", "abonnements"), (r"spotify", "Spotify", "abonnements"),
    (r"youtube", "YouTube Premium", "abonnements"), (r"disney", "Disney+", "abonnements"),
    (r"amazon|prime video", "Amazon Prime", "abonnements"), (r"icloud|google one", "Stockage en ligne", "abonnements"),
    (r"chatgpt|claude|deezer|shahid|canal", "Abonnement", "abonnements"),
    (r"salle|gym|sport|fitness|basic fit", "Salle de sport", "loisirs"),
    (r"loyer percu", "Loyer perçu", "loyerPercu"),
    (r"loyer|location|syndic", "Loyer", "logement"),
    (r"internet|wifi|fibre|adsl", "Internet", "factures"),
    (r"electricite|lydec|onee|redal|amendis|eau|gaz", "Eau et électricité", "factures"),
    (r"telephone|forfait|mobile|inwi|orange|maroc telecom|iam", "Forfait téléphone", "factures"),
    (r"assurance|mutuelle", "Assurance", "factures"),
    (r"credit|pret|traite|echeance|leasing", "Crédit", "credit"),
    (r"ecole|creche|scolarite|cours|universite|formation", "Scolarité", "education"),
    (r"essence|carburant|tram|bus|transport|parking|autoroute", "Transport", "transport"),
    (r"courses|supermarche|marjane|carrefour", "Courses", "courses"),
    (r"epargne|economies", "Épargne", "epargne"),
    (r"famille|parents", "Famille", "famille"),
    (r"medecin|pharmacie|sante", "Santé", "sante"),
    (r"salaire|paie", "Salaire", "salaire"),
    (r"freelance|mission", "Freelance", "freelance"),
    (r"bourse|allocation|aide", "Aides", "aide"),
    (r"prime|bonus", "Prime", "prime"),
]
_INCOME_CATEGORIES = {"salaire", "freelance", "aide", "prime", "loyerPercu", "autreRevenu"}

_STOP = {
    "ajoute", "ajouter", "ajoutes", "rajoute", "rajouter", "cree", "creer", "enregistre", "enregistrer", "mets",
    "mettre", "programme", "programmer", "note", "noter", "add", "stp", "svp", "s'il", "te", "plait", "moi", "me",
    "une", "un", "de", "des", "du", "la", "le", "les", "l", "d", "mon", "ma", "mes", "pour", "chaque", "tous",
    "toutes", "mois", "mensuel", "mensuelle", "mensuels", "mensuelles", "charge", "charges", "depense", "depenses",
    "revenu", "revenus", "fixe", "fixes", "recurrent", "recurrente", "recurrents", "recurrentes", "prelevement",
    "par", "au", "a", "dans", "budget", "je", "j", "paye", "payer", "paie", "qui", "est", "sont", "the", "every",
    "month", "monthly", "et", "avec", "en", "sur", "mensualite", "nouvelle", "nouveau", "aussi", "abonnement",
    "abonnements", "ce", "cette", "cet", "il", "elle", "y", "mad", "dh", "dhs", "dirham", "dirhams", "eur", "euro",
    "euros", "usd", "dollar", "dollars", "er", "eme", "montant", "somme", "of", "my", "to", "recois", "touche",
}


def parse_recurring(question: str, today: dt.date) -> dict | None:
    """« Ajoute Netflix 65 MAD chaque mois le 5 » → nom, montant, jour, type et catégorie.
    None si aucun montant n'est donné."""
    text = re.sub(r"(\d)[\s  ](\d{3})\b", r"\1\2", question)  # « 3 000 » → « 3000 »
    day = None
    if m := _DAY.search(text):
        if 1 <= int(m.group(1)) <= 31:
            day = int(m.group(1))
            text = text[:m.start()] + " " + text[m.end():]
    amounts = [m for m in _AMOUNT.finditer(text)]
    if not amounts:
        return None
    best = next((m for m in amounts if m.group(3)), amounts[0])  # de préférence celui suivi d'une devise
    amount = float(best.group(1).replace(",", "."))
    if best.group(2):
        amount *= 1000
    if amount <= 0:
        return None
    rest = text[:best.start()] + " " + text[best.end():]

    q = _norm(question)
    name_hint, category = None, None
    for pattern, hint, cat in _KEYWORDS:
        if re.search(rf"\b(?:{pattern})\b", q):
            name_hint, category = hint, cat
            break
    income = bool(_INCOME.search(q)) or category in _INCOME_CATEGORIES
    if income and category not in _INCOME_CATEGORIES:
        category = None

    words = []
    for raw in re.split(r"\s+", rest):
        word = raw.strip(".,;:!?«»\"()[]")
        word = re.sub(r"^(?:l|d|j|s|qu)['’]", "", word, flags=re.IGNORECASE)
        if word and not re.fullmatch(r"\d+", word) and _norm(word) not in _STOP:
            words.append(word)
    name = " ".join(words)[:60].strip() or name_hint or ("Revenu mensuel" if income else "Charge mensuelle")
    name = name[0].upper() + name[1:]

    return {
        "type": "add_recurring",
        "kind": "income" if income else "expense",
        "name": name,
        "amount": round(amount, 2),
        "category": category or ("autreRevenu" if income else "autre"),
        "day": day or today.day,
        "day_given": day is not None,
    }


def recurring_reply(question: str, today: dt.date, currency: str) -> Reply:
    item = parse_recurring(question, today)
    if item is None:
        return Reply("D'accord ! Dis-moi le montant et, si tu veux, le jour du mois. Par exemple : "
                     "« Ajoute Netflix 65 MAD chaque mois le 5 » ou « Ajoute mon salaire 9000 MAD le 28 ».")
    item["currency"] = currency
    day_given = item.pop("day_given")
    what = "ce revenu mensuel" if item["kind"] == "income" else "cette charge mensuelle"
    when = f"le {item['day']} de chaque mois" + ("" if day_given else " (jour d'aujourd'hui, modifiable)")
    text = (f"Je te propose d'ajouter {what} à ton budget :\n"
            f"• {item['name']} — {money(item['amount'], currency)}, {when}, catégorie "
            f"{CATEGORY_LABELS.get(item['category'], item['category'])}\n"
            "Touche « Ajouter au budget » pour confirmer. Elle apparaîtra chaque mois dans « Ce mois-ci » ; "
            "tu pourras la modifier ou la supprimer dans Budget › Charges et revenus fixes.")
    return Reply(text, [item])


# ------------------------------------------------------------------ Supabase

class Supabase:
    """Lectures au nom de l'utilisateur (son jeton : les règles RLS s'appliquent)."""

    def __init__(self, url: str, apikey: str, token: str, user_id: str) -> None:
        self.user_id = user_id
        self.http = httpx.Client(base_url=f"{url}/rest/v1", timeout=10,
                                 headers={"apikey": apikey, "Authorization": f"Bearer {token}"})

    def close(self) -> None:
        self.http.close()

    def _get(self, path: str, params) -> list[dict]:
        return self.http.get(path, params=params).raise_for_status().json()

    def trips(self) -> tuple[list[Trip], dict[str, str]]:
        members = self._get("/activity_members", {
            "user_id": f"eq.{self.user_id}",
            "select": "activity_id,archived_at,activities(name,type,default_currency,start_date,end_date,city,country)",
        })
        if not members:
            return [], {}
        ids = ",".join(m["activity_id"] for m in members)
        balances = self._get("/activity_balances", {
            "activity_id": f"in.({ids})", "select": "activity_id,user_id,role,total_paid,total_owed,balance"})
        users = ",".join(sorted({b["user_id"] for b in balances} | {self.user_id}))
        profiles = self._get("/profiles", {"id": f"in.({users})", "select": "id,username,full_name"})
        names = {p["id"]: (p.get("full_name") or p["username"]) for p in profiles}
        trips = []
        for m in members:
            rows = [b for b in balances if b["activity_id"] == m["activity_id"]]
            info = m.get("activities") or {}
            trips.append(Trip(
                id=m["activity_id"], name=info.get("name", "Activité"), type=info.get("type", "voyage"),
                currency=info.get("default_currency", "EUR"), start=info.get("start_date"), end=info.get("end_date"),
                city=info.get("city"), country=info.get("country"), archived=m.get("archived_at") is not None,
                roles={b["user_id"]: b["role"] for b in rows},
                balances={b["user_id"]: float(b["balance"]) for b in rows},
                paid={b["user_id"]: float(b["total_paid"]) for b in rows},
                owed={b["user_id"]: float(b["total_owed"]) for b in rows},
            ))
        trips.sort(key=lambda t: (t.archived, t.start is None, t.start or ""), reverse=False)
        return trips, names

    def latest_expenses(self, activity_id: str, limit: int = 5) -> tuple[list[dict], int]:
        r = self.http.get("/expenses", headers={"Prefer": "count=exact"}, params={
            "activity_id": f"eq.{activity_id}", "select": "name,amount,currency,expense_date,paid_by",
            "order": "expense_date.desc,created_at.desc", "limit": limit}).raise_for_status()
        rows = r.json()
        total = r.headers.get("content-range", "").rsplit("/", 1)[-1]
        return rows, int(total) if total.isdigit() else len(rows)

    def budget_currency(self) -> str:
        rows = self._get("/budget_settings", {"select": "currency"})
        return (rows[0]["currency"] if rows else None) or "MAD"

    def budget(self, today: dt.date) -> tuple[str, list[dict], list[dict], dict[str, float], dict[str, str]]:
        start, end = month_bounds(today)
        entries = self._get("/budget_entries", [
            ("select", "kind,name,amount,category,entry_date,recurring_id"),
            ("entry_date", f"gte.{start.isoformat()}"), ("entry_date", f"lt.{end.isoformat()}"),
            ("order", "entry_date.desc")])
        recurring = self._get("/budget_recurring", {"select": "id,kind,name,amount,category,day", "active": "eq.true"})
        limits = {r["category"]: float(r["amount"]) for r in self._get("/budget_limits", {"select": "category,amount"})}
        labels: dict[str, str] = {}
        try:  # catégories renommées ou créées (table absente tant que la migration n'est pas appliquée)
            for r in self._get("/budget_categories", {"select": "key,name"}):
                if r.get("name"):
                    labels[r["key"]] = r["name"]
        except httpx.HTTPError:
            pass
        return self.budget_currency(), entries, recurring, limits, labels


def respond(intent: str, question: str, history: list[dict], db: Supabase,
            today: Callable[[], dt.date] = dt.date.today) -> Reply | None:
    """Réponse à une question sur le compte, ou None si la question n'en était finalement pas une
    (voyage non reconnu dans une question qui ne parle pas de voyage)."""
    day = today()
    if intent == "add_recurring":
        return recurring_reply(question, day, db.budget_currency())
    if intent in ("budget", "open_budget"):
        currency, entries, recurring, limits, labels = db.budget(day)
        reply = budget_reply(day, currency, entries, recurring, limits, labels)
        if intent == "open_budget":
            reply.actions = [{"type": "open_budget", "auto": True}]
            reply.text = "J'ouvre ton budget.\n\n" + reply.text
        return reply

    trips, names = db.trips()
    if intent == "trips":
        return trips_reply(db.user_id, trips, day)
    trip = find_trip(question, history, trips)
    if trip is None:
        if not _TRIP_WORD.search(_norm(question)):
            return None
        return choose_trip_reply(trips, "voir le détail" if intent == "trip" else "ouvrir la page")
    if intent == "open":
        return Reply(f"J'ouvre « {trip.name} ».", [_open(trip, auto=True)])
    expenses, count = db.latest_expenses(trip.id)
    return trip_reply(db.user_id, trip, names, expenses, count)
