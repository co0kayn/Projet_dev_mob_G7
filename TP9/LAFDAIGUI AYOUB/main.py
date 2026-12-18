"""API MaintAI : le modèle de prédiction de panne et, depuis le TP9, l'assistant de maintenance.

Lancement : uvicorn maintai.api.main:app --reload
"""
import time
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from maintai import __version__
from maintai.api.schemas import (
    HealthOut,
    MessageIn,
    PredictionOut,
    QuestionIn,
    SensorReading,
)
from maintai.api.security import require_admin, require_api_key
from maintai.config import get_settings
from maintai.llm import LLM, Incident, extraire_incident, ollama_incident
from maintai.monitoring import RequestStats, log_prediction, logger
from maintai.predict import Predictor
from maintai.rag.answer import Reponse, ollama_reponse, repondre
from maintai.rag.index import Embedder, Index, construire_index, ollama_embed

state: dict = {}
stats = RequestStats()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Le modèle est chargé une seule fois, au démarrage, et non à chaque requête
    try:
        state["predictor"] = Predictor.load(get_settings())
    except FileNotFoundError:
        state["predictor"] = None  # l'API démarre quand même ; /health le signale
    try:
        state["index"] = Index.charger(get_settings().index_dir)   # TP9 : l'index aussi, une fois
    except FileNotFoundError:
        state["index"] = None
    yield
    state.clear()


app = FastAPI(
    title="MaintAI API",
    version=__version__,
    description="Prédiction de panne à partir de relevés de capteurs.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().cors_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Chaque requête : une ligne dans le journal et un passage dans les compteurs."""
    start = time.perf_counter()
    code = 500                      # une exception non rattrapée deviendra un 500 : on la compte aussi
    try:
        response = await call_next(request)
        code = response.status_code
        return response
    finally:
        ms = (time.perf_counter() - start) * 1000
        stats.record(code, ms)
        logger.info("%s %s %d %.1f ms", request.method, request.url.path, code, ms)


router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])


# TP9 : les modèles derrière des fonctions ; les tests les remplacent par des faux (dependency_overrides)
def get_embed() -> Embedder:
    return ollama_embed


def get_llm_reponse() -> LLM:
    return ollama_reponse


def get_llm_incident() -> LLM:
    return ollama_incident


Role = Annotated[str, Depends(require_api_key)]                  # « technicien » ou « admin »
Embed = Annotated[Embedder, Depends(get_embed)]
LlmReponse = Annotated[LLM, Depends(get_llm_reponse)]
LlmIncident = Annotated[LLM, Depends(get_llm_incident)]


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(status="ok", model_loaded=state.get("predictor") is not None)


@app.get("/stats")
def get_stats() -> dict:
    """Compteurs depuis le démarrage : nombre de requêtes, erreurs 5xx, durée moyenne."""
    return stats.summary()


@router.post("/predict", response_model=PredictionOut)
def predict(reading: SensorReading) -> PredictionOut:
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API",
        )
    result = predictor.predict(reading.model_dump())
    log_prediction(get_settings().predictions_log, reading.model_dump(), result)
    return PredictionOut(**result)


@router.post("/question", response_model=Reponse)
def question(body: QuestionIn, role: Role, embed: Embed, llm: LlmReponse) -> Reponse:
    """La réponse à partir des documents que ce rôle a le droit de lire, avec ses sources."""
    index = state.get("index")
    if index is None:
        raise HTTPException(
            status_code=503,
            detail="Index absent : lancez python -m maintai.rag.index puis redémarrez l'API",
        )
    try:
        return repondre(body.question, index, embed, llm, role=role)
    except httpx.HTTPError as e:    # Ollama arrêté ou en erreur : 502, comme /incident
        raise HTTPException(status_code=502, detail="Le serveur de modèles ne répond pas") from e


@router.post("/incident", response_model=Incident)
def incident(body: MessageIn, llm: LlmIncident) -> Incident:
    """Le message libre d'un technicien, rendu en incident vérifié (TP8, sprint 1)."""
    try:
        return extraire_incident(body.message, llm)
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@router.post("/reindex", dependencies=[Depends(require_admin)])
def reindex(embed: Embed) -> dict:
    """Reconstruit l'index à partir de corpus/ : réservé à l'administrateur."""
    s = get_settings()
    index = construire_index(s.corpus_dir, embed)
    index.enregistrer(s.index_dir)
    state["index"] = index
    return {"morceaux": len(index.morceaux), "phrases_retirees": index.retirees}


app.include_router(router)
