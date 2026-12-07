import datetime as dt
import hmac
import json
import logging
import threading
import time
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import chat_store, config, quota
from .assistant import Assistant, AssistantBusy
from .auth import User, current_user, optional_user
from .describe import ExpenseDescriber
from .receipts import ReceiptScanner
from .trips import Stop, TripWriter, optimize

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Le modèle est chargé une fois, au démarrage du serveur
    app.state.assistant.load()
    # Le scanner de reçus (≈ 9 Go) se charge en arrière-plan : l'assistant répond déjà pendant ce temps
    app.state.receipts.load_in_background()
    # Décrire la dépense (≈ 2,3 Go) : chargé à la première phrase
    yield


app = FastAPI(title="EquiPay API", lifespan=lifespan)
app.state.assistant = Assistant()
app.state.receipts = ReceiptScanner()
app.state.describer = ExpenseDescriber()
app.state.trip_writer = TripWriter()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_assistant(request: Request) -> Assistant:
    return request.app.state.assistant


def get_receipts(request: Request) -> ReceiptScanner:
    return request.app.state.receipts


def get_describer(request: Request) -> ExpenseDescriber:
    return request.app.state.describer


def get_trip_writer(request: Request) -> TripWriter:
    return request.app.state.trip_writer


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    activity_id: UUID | None = None
    # Derniers messages de la conversation (mémoire) : envoyés par l'app, 6 gardés par le modèle
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class FeedbackRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=4000)
    rating: Literal[1, -1]
    comment: str | None = Field(default=None, max_length=500)


class ChatResponse(BaseModel):
    answer: str
    model_version: str | None
    latency_ms: int
    # Boutons proposés par l'assistant : open_activity, open_budget, add_recurring
    actions: list[dict] = Field(default_factory=list)


class KBFlowClassifyRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class KBFlowFeedbackItem(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=1000)
    answer: str | None = Field(default=None, max_length=4000)


class KBFlowGroupRequest(BaseModel):
    feedback: list[KBFlowFeedbackItem] = Field(max_length=200)


class KBFlowDraftRequest(BaseModel):
    feedback: list[KBFlowFeedbackItem] = Field(min_length=1, max_length=20)


def require_kb_flow_key(x_kb_flow_key: str | None = Header(default=None)) -> None:
    """Protège les routes internes appelées par n8n ; sans clé configurée, elles restent fermées."""
    expected = config.KB_FLOW_API_KEY
    if not expected or not x_kb_flow_key or not hmac.compare_digest(x_kb_flow_key, expected):
        raise HTTPException(status_code=401, detail="Accès interne non autorisé.")


@app.get("/")
def hello():
    return {"message": "Hello World"}


@app.get("/health")
def health(
    assistant: Assistant = Depends(get_assistant),
    receipts: ReceiptScanner = Depends(get_receipts),
    describer: ExpenseDescriber = Depends(get_describer),
):
    return {
        "status": "ok",
        "assistant": {"ready": assistant.ready, "version": assistant.version, "error": assistant.error},
        "receipts": {"ready": receipts.ready, "version": receipts.version, "error": receipts.error},
        "describe": {"ready": describer.ready, "version": describer.version, "error": describer.error},
    }


# Fonctions « def » (et non async) : FastAPI les exécute dans un thread,
# le calcul du modèle ne bloque donc pas le serveur.
# Connexion facultative : l'historique n'est enregistré que pour un utilisateur connecté.
@app.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    user: User | None = Depends(optional_user),
    assistant: Assistant = Depends(get_assistant),
):
    question = body.message.strip()
    history = [t.model_dump() for t in body.history]
    start = time.perf_counter()
    parts, actions = [], []
    try:
        for part in assistant.reply(question, history, user):
            (actions if isinstance(part, dict) else parts).append(part)
    except AssistantBusy as e:
        raise HTTPException(503, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(503, "L'assistant est momentanément indisponible. Réessaie plus tard.") from e
    answer = "".join(parts).strip()
    latency_ms = int((time.perf_counter() - start) * 1000)
    if user:
        chat_store.save_exchange(user, question, answer, str(body.activity_id) if body.activity_id else None)
    return ChatResponse(answer=answer, model_version=assistant.version, latency_ms=latency_ms, actions=actions)


@app.post("/chat/stream")
def chat_stream(
    body: ChatRequest,
    user: User | None = Depends(optional_user),
    assistant: Assistant = Depends(get_assistant),
):
    """Même réponse que /chat, envoyée au fil de l'eau : une ligne JSON par morceau
    ({"delta": "…"}) ou action ({"action": {…}}), puis {"done": true, …} ou {"error": "…"}."""
    question = body.message.strip()
    history = [t.model_dump() for t in body.history]

    def lines():
        start, parts, actions = time.perf_counter(), [], []
        try:
            for delta in assistant.reply(question, history, user):
                if isinstance(delta, dict):
                    actions.append(delta)
                    yield json.dumps({"action": delta}, ensure_ascii=False) + "\n"
                    continue
                parts.append(delta)
                yield json.dumps({"delta": delta}, ensure_ascii=False) + "\n"
        except AssistantBusy as e:
            yield json.dumps({"error": str(e)}, ensure_ascii=False) + "\n"
            return
        except RuntimeError:
            yield json.dumps({"error": "L'assistant est momentanément indisponible. Réessaie plus tard."},
                             ensure_ascii=False) + "\n"
            return
        answer = "".join(parts).strip()
        if user:
            chat_store.save_exchange(user, question, answer, str(body.activity_id) if body.activity_id else None)
        yield json.dumps({"done": True, "answer": answer, "actions": actions, "model_version": assistant.version,
                          "latency_ms": int((time.perf_counter() - start) * 1000)}, ensure_ascii=False) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.post("/chat/feedback", status_code=204)
def chat_feedback(body: FeedbackRequest, user: User | None = Depends(optional_user)):
    """Avis 👍 / 👎 sur une réponse : gardé pour améliorer la base de connaissances et le prochain entraînement."""
    chat_store.save_feedback(user, body.question.strip(), body.answer.strip(), body.rating, body.comment)


@app.post("/internal/kb-flow/classify")
def kb_flow_classify(
    body: KBFlowClassifyRequest,
    _: None = Depends(require_kb_flow_key),
    assistant: Assistant = Depends(get_assistant),
):
    """Classe un avis négatif pour KB-Flow sans générer ni publier de contenu."""
    if not assistant.ready:
        assistant.load()
    if not assistant.ready:
        raise HTTPException(status_code=503, detail="Le modèle de classification est indisponible.")
    from .pipeline import decide

    decision = decide(assistant.kb, body.question.strip(), [])
    if decision.route == "refusal":
        category = "off_topic"
    elif decision.route == "support":
        category = "unresolved"
    else:
        category = "in_scope"
    return {
        "category": category,
        "route": decision.route,
        "reason": decision.reason,
        "topic": decision.analysis.topics[0][0] if decision.analysis.topics else None,
    }


@app.post("/internal/kb-flow/group")
def kb_flow_group(
    body: KBFlowGroupRequest,
    _: None = Depends(require_kb_flow_key),
    assistant: Assistant = Depends(get_assistant),
):
    """Regroupe les avis similaires ; les groupes de moins de trois restent en attente."""
    if not assistant.ready:
        assistant.load()
    if not assistant.ready:
        raise HTTPException(status_code=503, detail="Le modèle de recherche est indisponible.")
    from .kb_flow import group_feedback

    return group_feedback([item.model_dump() for item in body.feedback], assistant)


@app.post("/internal/kb-flow/draft")
def kb_flow_draft(
    body: KBFlowDraftRequest,
    _: None = Depends(require_kb_flow_key),
    assistant: Assistant = Depends(get_assistant),
):
    """Produit un brouillon documentaire ; il doit toujours être validé avant intégration."""
    if not assistant.ready:
        assistant.load()
    if not assistant.ready:
        raise HTTPException(status_code=503, detail="Le modèle de rédaction est indisponible.")
    from .kb_flow import draft_topic

    try:
        return draft_topic([item.model_dump() for item in body.feedback], assistant)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail="Impossible de générer le brouillon pour le moment.") from e


@app.post("/internal/kb-flow/prepare")
def kb_flow_prepare(
    body: KBFlowGroupRequest,
    _: None = Depends(require_kb_flow_key),
    assistant: Assistant = Depends(get_assistant),
):
    """Cycle préparatoire : filtre, regroupe et propose des brouillons, sans écriture ni publication."""
    if not assistant.ready:
        assistant.load()
    if not assistant.ready:
        raise HTTPException(status_code=503, detail="Les modèles KB-Flow sont indisponibles.")
    from .kb_flow import prepare_feedback

    try:
        return prepare_feedback([item.model_dump() for item in body.feedback], assistant)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail="La préparation KB-Flow a échoué temporairement.") from e


@app.post("/internal/kb-flow/run", status_code=202)
def kb_flow_run(_: None = Depends(require_kb_flow_key)):
    """Déclenche le workflow n8n à la demande ; le planning hebdomadaire reste géré par n8n."""
    if not config.KB_FLOW_N8N_WEBHOOK_URL:
        raise HTTPException(status_code=503, detail="URL du webhook n8n non configurée.")
    try:
        response = httpx.post(
            config.KB_FLOW_N8N_WEBHOOK_URL,
            headers={"X-KB-Flow-Trigger": config.KB_FLOW_API_KEY},
            json={"source": "backend", "requested_at": dt.datetime.now(dt.UTC).isoformat()},
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPError as e:
        logging.getLogger("equipay.kb_flow").exception("Déclenchement n8n impossible")
        raise HTTPException(status_code=502, detail="Le workflow n8n n'a pas pu être déclenché.") from e
    return {"status": "accepted", "workflow": "kb-flow"}


@app.post("/internal/kb-flow/reload")
def kb_flow_reload(
    _: None = Depends(require_kb_flow_key),
    assistant: Assistant = Depends(get_assistant),
):
    """Recharge l'index RAG après déploiement d'une nouvelle base de connaissances."""
    try:
        assistant.reload_knowledge()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail="La base de connaissances n'a pas pu être rechargée.") from e
    return {"status": "reloaded", "model_version": assistant.version}


@app.get("/chat/history")
def chat_history(user: User = Depends(current_user)):
    return chat_store.history(user)


MAX_RECEIPT_BYTES = 12 * 1024 * 1024


@app.post("/receipts/scan")
def scan_receipt(
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    receipts: ReceiptScanner = Depends(get_receipts),
):
    """Lit la photo d'un ticket et renvoie les champs détectés. Ne crée rien : l'app pré-remplit le formulaire."""
    data = file.file.read(MAX_RECEIPT_BYTES + 1)
    if len(data) > MAX_RECEIPT_BYTES:
        raise HTTPException(413, "Photo trop lourde (12 Mo maximum).")
    quota.check(user, "scan")
    start = time.perf_counter()
    try:
        result = receipts.scan(data)
    except RuntimeError as e:
        raise HTTPException(503, "Le scanner de reçus est momentanément indisponible. Réessaie plus tard.") from e
    except OSError as e:  # PIL : fichier qui n'est pas une image
        raise HTTPException(400, "Ce fichier n'est pas une image lisible.") from e
    quota.record(user, "scan")
    result["model_version"] = receipts.version
    result["latency_ms"] = int((time.perf_counter() - start) * 1000)
    logging.getLogger("equipay.receipts").info(
        "Ticket lu pour %s en %d ms (total=%s %s)", user.id, result["latency_ms"], result["amount"], result["currency"]
    )
    return result


class Member(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=80)


class DescribeRequest(BaseModel):
    sentence: str = Field(min_length=1, max_length=500)
    members: list[Member] = Field(min_length=1, max_length=50)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    # Date du téléphone (fuseau de l'utilisateur), pour « hier », « samedi dernier »…
    today: dt.date | None = None


@app.post("/expenses/describe")
def describe_expense(
    body: DescribeRequest,
    user: User = Depends(current_user),
    describer: ExpenseDescriber = Depends(get_describer),
):
    """Phrase libre → champs de la dépense (membres par identifiant, répartition en %). Ne crée rien."""
    members = [m.model_dump() for m in body.members]
    if user.id not in {m["id"] for m in members}:
        raise HTTPException(403, "Tu ne fais pas partie de cette activité.")
    quota.check(user, "describe")
    start = time.perf_counter()
    try:
        result = describer.describe(
            body.sentence.strip(), members, user.id, body.today or dt.date.today(), body.currency
        )
    except RuntimeError as e:
        raise HTTPException(503, "La saisie par phrase est momentanément indisponible. Réessaie plus tard.") from e
    quota.record(user, "describe")
    result["model_version"] = describer.version
    result["latency_ms"] = int((time.perf_counter() - start) * 1000)
    logging.getLogger("equipay.describe").info(
        "Phrase décrite pour %s en %d ms (montant=%s)", user.id, result["latency_ms"], result.get("amount")
    )
    return result


class TripStop(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    place: str | None = Field(default=None, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    date: dt.date | None = None
    time: dt.time | None = None
    up: int = Field(default=0, ge=0)
    down: int = Field(default=0, ge=0)


class TripRequest(BaseModel):
    mode: Literal["walking", "cycling", "driving"] = "walking"
    max_per_day: int | None = Field(default=None, ge=1, le=12)
    notes: str | None = Field(default=None, max_length=300)
    stops: list[TripStop] = Field(min_length=1, max_length=40)


def _log_trip_run(body: TripRequest, result: dict, latency_ms: int) -> None:
    """Essai enregistré dans MLflow (expérience « Equipay-trips »), en arrière-plan : comparer les modèles plus tard."""
    try:
        import mlflow

        mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
        mlflow.set_experiment(config.TRIP_EXPERIMENT)
        with mlflow.start_run(run_name=f"trajet-{body.mode}-{len(body.stops)}lieux"):
            mlflow.log_params({"model": result.get("model_version") or config.TRIP_MODEL, "mode": body.mode,
                               "stops": len(body.stops), "days": len(result["days"]),
                               "max_per_day": body.max_per_day, "has_notes": bool(body.notes)})
            mlflow.log_metrics({"latency_ms": latency_ms, "saved_seconds": result["saved_seconds"],
                                "total_seconds": result["total_seconds"], "estimated": int(result["estimated"]),
                                "summary_chars": len(result["summary"] or "")})
            if result["summary"]:
                mlflow.log_text(result["summary"], "programme.txt")
    except Exception as e:  # MLflow arrêté : l'organisation du trajet marche quand même
        logging.getLogger("equipay.trips").warning("Essai non enregistré dans MLflow : %s", e)


@app.post("/trips/optimize")
def optimize_trip(
    body: TripRequest,
    user: User = Depends(current_user),
    writer: TripWriter = Depends(get_trip_writer),
):
    """Lieux du programme → meilleur ordre jour par jour, temps de trajet et texte de l'IA. Ne modifie rien."""
    quota.check(user, "trip")
    start = time.perf_counter()
    stops = [Stop(**s.model_dump()) for s in body.stops]
    try:
        result = optimize(stops, body.mode, body.max_per_day, (body.notes or "").strip() or None, writer)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    quota.record(user, "trip")
    latency_ms = int((time.perf_counter() - start) * 1000)
    result["latency_ms"] = latency_ms
    logging.getLogger("equipay.trips").info(
        "Trajet organisé pour %s : %d lieux, %d s gagnées, %d ms", user.id, len(stops), result["saved_seconds"], latency_ms
    )
    threading.Thread(target=_log_trip_run, args=(body, result, latency_ms), daemon=True).start()
    return result
