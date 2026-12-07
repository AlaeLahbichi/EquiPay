"""Tests de la chaîne de l'assistant sans modèle : données utilisateur, décision, mémoire, flux."""

from app import user_data
from app.assistant import replace_support, strip_thinking
from app.knowledge import Analysis, is_follow_up
from app.pipeline import HISTORY_MESSAGES, build_messages, fallback_answer, route

# ------------------------------------------------------------------ questions sur ses données


def test_detecte_les_questions_sur_ses_donnees():
    assert user_data.detect("Combien je dois à Karim ?") == "debts"
    assert user_data.detect("qui me doit de l'argent") == "debts"
    assert user_data.detect("Quel est mon solde dans Marrakech ?") == "debts"
    assert user_data.detect("Combien j'ai payé pour le voyage ?") == "spent"
    assert user_data.detect("Combien je dois payer à Sara ?") == "debts"  # verbe d'argent : reste une dette


def test_ne_detecte_pas_les_questions_d_utilisation():
    for q in ["Comment voir combien je dois ?", "Mon solde est positif, ça veut dire quoi ?",
              "Qui doit combien si un ami paie tout pour trois ?", "Comment ajouter une dépense ?",
              "Et qui doit accepter ma demande ?", "Qui doit valider mon inscription ?"]:
        assert user_data.detect(q) is None, q


def test_remboursements_minimum_de_virements():
    # Sara a avancé 90, Alae 0, Omar 30 ; parts égales de 40
    moves = user_data.settlements({"sara": 50.0, "alae": -40.0, "omar": -10.0})
    assert sorted(moves) == [("alae", "sara", 40.0), ("omar", "sara", 10.0)]
    assert user_data.settlements({"a": 0.0, "b": 0.0}) == []


def _voyage():
    return user_data.Activity(id="a1", name="Marrakech", currency="EUR",
                              balances={"me": -23.5, "karim": 23.5, "sara": 0.0},
                              paid={"me": 10.0, "karim": 57.0, "sara": 33.5},
                              owed={"me": 33.5, "karim": 33.5, "sara": 33.5})


NAMES = {"me": "Alae", "karim": "Karim Benali", "sara": "Sara"}


def test_reponse_dette_envers_une_personne():
    text = user_data.answer("debts", "Combien je dois à Karim ?", "me", [_voyage()], NAMES)
    assert "tu dois 23,50 EUR à Karim Benali" in text
    assert "Marrakech" in text


def test_reponse_aucune_dette_avec_la_personne():
    text = user_data.answer("debts", "Combien je dois à Sara ?", "me", [_voyage()], NAMES)
    assert text == "Tu n'as aucune dette en cours avec Sara."


def test_reponse_depenses_et_sans_activite():
    text = user_data.answer("spent", "Combien j'ai payé ?", "me", [_voyage()], NAMES)
    assert "tu as payé 10,00 EUR" in text and "ta part est de 33,50 EUR" in text
    assert "aucune activité" in user_data.answer("debts", "Combien je dois ?", "me", [], {})


# ------------------------------------------------------------------ décision et mémoire


def _analysis(probs, best_in_scope=0.95):
    return Analysis(query="q", scores={}, best={"in_scope": best_in_scope, "support": 0.0, "off_topic": 0.0},
                    topics=[("creer_activite", 0.9)], probs=probs)


def test_route_refus_support_ou_generation():
    thresholds = {"off_topic": 0.6, "support": 1.01}
    assert route(_analysis({"off_topic": 0.9, "support": 0.0}), thresholds)[0] == "refusal"
    assert route(_analysis({"off_topic": 0.1, "support": 0.99}), thresholds)[0] == "generate"  # support jamais seul
    assert route(_analysis({"off_topic": 0.1, "support": 0.1}), thresholds)[0] == "generate"
    assert route(_analysis({}, best_in_scope=0.2), {"in_scope_min": 0.5})[0] == "support"


def test_prompt_avec_contexte_et_historique_limite():
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(10)]
    messages = build_messages("Système", ["Passage A", "Passage B"], history, "Et après ?")
    assert messages[0]["role"] == "system" and "- Passage A" in messages[0]["content"]
    assert [m["content"] for m in messages[1:-1]] == [f"m{i}" for i in range(10 - HISTORY_MESSAGES, 10)]
    assert messages[-1] == {"role": "user", "content": "Et après ?"}


def test_question_de_suivi():
    assert is_follow_up("Et pour la modifier ?")
    assert is_follow_up("et mon email ?")
    assert not is_follow_up("Comment ajouter une dépense dans une activité ?")


# ------------------------------------------------------------------ flux


def test_retire_les_blocs_de_reflexion_meme_coupes():
    chunks = ["Bon", "jour <thi", "nk>calcul", " secret</th", "ink> Voici", " la réponse"]
    assert "".join(strip_thinking(iter(chunks))) == "Bonjour Voici la réponse"
    assert "".join(strip_thinking(iter(["a < b", " et c"]))) == "a < b et c"


SUPPORT = "Je n'ai pas cette information. Pour cette question, contacte le support EquiPay."


class _KB:
    answers = {"creer_activite": "Appuie sur « + » puis « Créer une activité »."}
    router = {"fallback_min": 0.68}


def test_passage_de_secours_seulement_si_la_recherche_est_sure():
    assert fallback_answer(_KB(), _analysis({})) == _KB.answers["creer_activite"]  # note 0.9 ≥ 0.68
    unsure = Analysis(query="q", scores={}, best={}, topics=[("creer_activite", 0.5)], probs={})
    assert fallback_answer(_KB(), unsure) is None


def test_remplace_la_reponse_support_par_le_passage_verifie():
    closed = []

    def gen():
        try:
            yield from ["Je n'ai", " pas cette ", "information. Pour", " cette question…"]
        finally:
            closed.append(True)

    assert "".join(replace_support(gen(), SUPPORT, "Passage vérifié")) == "Passage vérifié"
    assert closed  # la génération est arrêtée tout de suite


def test_laisse_passer_les_autres_reponses():
    chunks = ["Je ", "peux t'aider : appuie", " sur « + »."]
    assert "".join(replace_support(iter(chunks), SUPPORT, "Passage")) == "Je peux t'aider : appuie sur « + »."
    assert "".join(replace_support(iter([SUPPORT]), SUPPORT, None)) == SUPPORT  # pas de passage sûr
    assert "".join(replace_support(iter(["Je n'ai"]), SUPPORT, "Passage")) == "Je n'ai"  # flux coupé court
