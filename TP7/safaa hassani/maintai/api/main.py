"""API MaintAI : expose le modèle de prédiction de panne.

Lancement : uvicorn maintai.api.main:app --reload
"""
import time
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from maintai import __version__
from maintai.api.schemas import HealthOut, PredictionOut, SensorReading
from maintai.api.security import require_api_key
from maintai.config import get_settings
from maintai.monitoring import RequestStats, log_prediction, logger
from maintai.predict import Predictor

state: dict = {}
stats = RequestStats()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Le modèle est chargé une seule fois, au démarrage, et non à chaque requête
    try:
        state["predictor"] = Predictor.load(get_settings())
    except FileNotFoundError:
        state["predictor"] = None  # l'API démarre quand même ; /health le signale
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
    try:
        response = await call_next(request)
    except Exception:
        elapsed_ms = (time.perf_counter() - start) * 1000
        stats.record(500, elapsed_ms)
        logger.info("%s %s 500 %.1f ms", request.method, request.url.path, elapsed_ms)
        raise
    elapsed_ms = (time.perf_counter() - start) * 1000
    stats.record(response.status_code, elapsed_ms)
    logger.info("%s %s %s %.1f ms", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])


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


app.include_router(router)
