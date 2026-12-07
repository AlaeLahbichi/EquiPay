from app.kb_flow import _normalize, fallback_draft

RAW = ("Pour archiver une activité, elle est retirée de l'accueil et apparaît dans Profil > Activités "
       "archivées avec son logo. Tu peux la réactiver plus tard avec « Désarchiver ».")
QUESTIONS = ["Comment archiver une activité ?", "Où sont mes activités archivées ?", "Comment archiver une activité ?"]


def test_fallback_keeps_free_text_answer():
    draft = fallback_draft(RAW, QUESTIONS, set())
    assert draft["answer"] == RAW
    assert draft["questions"] == QUESTIONS[:2]  # doublon retiré
    assert 3 <= len(draft["keywords"]) <= 5
    assert all(_normalize(k) in _normalize(draft["answer"]) for k in draft["keywords"])
    assert draft["id"].startswith("kb_") and draft["id"].replace("_", "").isalnum()


def test_fallback_avoids_existing_id():
    first = fallback_draft(RAW, QUESTIONS, set())["id"]
    assert fallback_draft(RAW, QUESTIONS, {first})["id"] == first + "_2"


def test_fallback_refuses_empty_output():
    assert fallback_draft("```json\nok\n```", QUESTIONS, set()) is None
