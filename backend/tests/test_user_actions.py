"""Assistant connecté au compte : détection, voyages, budget du mois, charge mensuelle (sans Supabase)."""

import datetime as dt

from app import user_actions as ua

TODAY = dt.date(2026, 12, 6)


def test_detecte_les_demandes_sur_le_compte():
    assert ua.detect("Liste mes voyages") == "trips"
    assert ua.detect("Quelles sont mes activités en cours ?") == "trips"
    assert ua.detect("Qui sont les partenaires du voyage Marrakech ?") == "trip"
    assert ua.detect("Les dépenses de Marrakech") == "trip"
    assert ua.detect("Ouvre mon voyage Marrakech") == "open"
    assert ua.detect("Emmène-moi vers la page d'Agadir") == "open"
    assert ua.detect("Combien j'ai dépensé ce mois-ci ?") == "budget"
    assert ua.detect("Ouvre mon budget") == "open_budget"
    assert ua.detect("Ajoute Netflix 65 MAD chaque mois le 5") == "add_recurring"


def test_laisse_les_questions_d_utilisation_a_l_assistant():
    for q in ["Comment ajouter une charge fixe ?", "Comment créer une activité ?", "Qui peut modifier une dépense ?",
              "Bonjour", "C'est quoi un spectateur ?"]:
        assert ua.detect(q) is None, q


def _trip(id="t1", name="Marrakech", archived=False):
    return ua.Trip(id=id, name=name, type="voyage", currency="MAD", start="2026-12-01", end="2026-12-04",
                   city="Marrakech", country="Maroc", archived=archived,
                   roles={"me": "owner", "sara": "member", "omar": "viewer"},
                   balances={"me": -40.0, "sara": 40.0, "omar": 0.0},
                   paid={"me": 60.0, "sara": 140.0, "omar": 0.0},
                   owed={"me": 100.0, "sara": 100.0, "omar": 0.0})


NAMES = {"me": "Alae", "sara": "Sara", "omar": "Omar"}


def test_liste_des_voyages_avec_boutons():
    reply = ua.trips_reply("me", [_trip(), _trip("t2", "Agadir", archived=True)], TODAY)
    assert "« Marrakech »" in reply.text and "Agadir" not in reply.text.split("\n")[1]
    assert "1 archivée" in reply.text
    assert reply.actions == [{"type": "open_activity", "id": "t1", "name": "Marrakech", "auto": False}]


def test_voyage_retrouve_dans_la_question_ou_l_historique():
    trips = [_trip(), _trip("t2", "Agadir")]
    assert ua.find_trip("les dépenses d'agadir", [], trips).id == "t2"
    history = [{"role": "assistant", "content": "« Marrakech » (voyage)"}]
    assert ua.find_trip("ouvre-le", history, trips).id == "t1"
    assert ua.find_trip("ouvre le voyage", [], trips) is None


def test_fiche_d_un_voyage():
    expenses = [{"name": "Riad", "amount": 200, "currency": "MAD", "expense_date": "2026-12-02", "paid_by": "sara"}]
    reply = ua.trip_reply("me", _trip(), NAMES, expenses, 1)
    assert "Participants (3) : Toi (créateur), Sara, Omar (spectateur)" in reply.text
    assert "Total des dépenses : 200,00 MAD" in reply.text
    assert "tu dois 40,00 MAD à Sara" in reply.text
    assert "Riad — 200,00 MAD, payé par Sara" in reply.text
    assert reply.actions[0]["type"] == "open_activity"


def test_budget_du_mois():
    entries = [
        {"kind": "income", "name": "Salaire", "amount": 9000, "category": "salaire", "recurring_id": "r0"},
        {"kind": "expense", "name": "Courses", "amount": 1500, "category": "courses", "recurring_id": None},
        {"kind": "expense", "name": "Loyer", "amount": 3000, "category": "logement", "recurring_id": "r1"},
    ]
    recurring = [
        {"id": "r0", "kind": "income", "name": "Salaire", "amount": 9000, "category": "salaire", "day": 28},
        {"id": "r1", "kind": "expense", "name": "Loyer", "amount": 3000, "category": "logement", "day": 5},
        {"id": "r2", "kind": "expense", "name": "Internet", "amount": 300, "category": "factures", "day": 10},
    ]
    reply = ua.budget_reply(TODAY, "MAD", entries, recurring, {"courses": 1000}, {"courses": "Supermarché"})
    assert "décembre 2026" in reply.text
    assert "Dépenses du mois : 4 500,00 MAD" in reply.text
    assert "Charges fixes pas encore payées : 300,00 MAD (1)" in reply.text
    assert "Reste à vivre : 4 200,00 MAD" in reply.text  # 9000 − 4500 − 300
    assert "Supermarché : 1 500,00 MAD / 1 000,00 MAD (150 %) ⚠️ dépassé" in reply.text
    assert "Internet 300,00 MAD le 10" in reply.text
    assert reply.actions == [{"type": "open_budget"}]
    assert "vide" in ua.budget_reply(TODAY, "MAD", [], [], {}, {}).text


def test_lit_une_charge_mensuelle():
    item = ua.parse_recurring("Ajoute Netflix 65 MAD chaque mois le 5", TODAY)
    assert (item["name"], item["amount"], item["day"], item["kind"], item["category"]) == \
        ("Netflix", 65.0, 5, "expense", "abonnements")
    item = ua.parse_recurring("ajoute mon loyer de 3 000 dh le 1er de chaque mois", TODAY)
    assert (item["name"], item["amount"], item["day"], item["category"]) == ("Loyer", 3000.0, 1, "logement")
    item = ua.parse_recurring("Ajoute mon salaire 9000 MAD tous les mois le 28", TODAY)
    assert (item["kind"], item["category"], item["day"]) == ("income", "salaire", 28)
    item = ua.parse_recurring("ajoute une charge mensuelle salle de sport 250", TODAY)
    assert (item["name"], item["amount"], item["day"], item["category"]) == ("Salle sport", 250.0, 6, "loisirs")
    assert ua.parse_recurring("ajoute une charge mensuelle", TODAY) is None


def test_proposition_a_confirmer_dans_l_app():
    reply = ua.recurring_reply("Ajoute Spotify 60 MAD chaque mois le 12", TODAY, "MAD")
    assert "Ajouter au budget" in reply.text
    assert reply.actions == [{"type": "add_recurring", "kind": "expense", "name": "Spotify", "amount": 60.0,
                              "category": "abonnements", "day": 12, "currency": "MAD"}]
    assert ua.recurring_reply("ajoute une charge fixe", TODAY, "MAD").actions == []


class FakeDb:
    user_id = "me"

    def trips(self):
        return [_trip()], NAMES

    def latest_expenses(self, activity_id, limit=5):
        return [], 0

    def budget_currency(self):
        return "MAD"


def test_ouvre_un_voyage_automatiquement_ou_laisse_passer():
    reply = ua.respond("open", "Ouvre Marrakech", [], FakeDb(), lambda: TODAY)
    assert reply.actions == [{"type": "open_activity", "id": "t1", "name": "Marrakech", "auto": True}]
    # « dépenses » sans voyage reconnu ni mot « voyage » : question ordinaire
    assert ua.respond("trip", "Combien de dépenses au maximum ?", [], FakeDb(), lambda: TODAY) is None
    assert ua.respond("trip", "les dépenses du voyage", [], FakeDb(), lambda: TODAY).actions[0]["id"] == "t1"
