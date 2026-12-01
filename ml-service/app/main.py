"""ML Service FastAPI: /health, /predict, /explain, /models, /reload (ML_SERVICE_CONTRACT)."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.artifact_store import ArtifactStore, ScorerLoader, default_scorer_loader
from app.config import Settings, load_settings
from app.errors import ApiError, input_invalid, model_not_available, run_mismatch
from app.llm.service import LlmExplainer
from app.observability import TRACE_HEADER, bind_trace_id, configure_logging, current_trace_id
from app.schemas import ExplainRequest, ExplainResponse, PredictRequest, ReloadRequest

logger = logging.getLogger("ml_service")


def _problem(error: ApiError) -> JSONResponse:
    body = {
        "code": error.code,
        "status": error.status,
        "message": error.message,
        "details": error.details,
        "traceId": current_trace_id(),
    }
    return JSONResponse(body, status_code=error.status, headers=error.headers)


def _validation_details(exc: RequestValidationError) -> list[dict[str, Any]]:
    # Không trả lại "input" để tránh phản chiếu dữ liệu sự kiện thô.
    return [{"loc": list(err.get("loc", ())), "msg": err.get("msg"), "type": err.get("type")} for err in exc.errors()]


def _register_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return _problem(exc)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        return _problem(input_invalid("Request không hợp lệ", _validation_details(exc)))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error")
        return _problem(ApiError("INTERNAL_ERROR", 500, "Lỗi nội bộ ML Service"))

    @app.middleware("http")
    async def _trace(request: Request, call_next):  # noqa: ANN001, ANN202
        trace_id = bind_trace_id(request.headers.get(TRACE_HEADER))
        started = time.perf_counter()
        response = await call_next(request)
        response.headers[TRACE_HEADER] = trace_id
        logger.info(
            "request",
            extra={
                "method": request.method,
                "endpoint": request.url.path,
                "status": response.status_code,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            },
        )
        return response


def _register_routes(app: FastAPI) -> None:
    @app.get("/health")
    def health() -> dict[str, Any]:
        active = app.state.store.active
        primary = app.state.settings.llm_primary
        return {
            "status": "UP",
            "run_id": active.run_id if active else None,
            "artifact": active.run_id if active else None,
            "tracks": list(active.tracks) if active else [],
            "llm": {"provider": primary.provider or None, "configured": app.state.explainer.configured},
        }

    @app.post("/predict")
    def predict(body: PredictRequest) -> dict[str, Any]:
        active = app.state.store.active
        if active is None or body.track not in active.tracks:
            raise model_not_available(body.track)
        if body.run_id and body.run_id != active.run_id:
            raise run_mismatch(body.run_id, active.run_id)
        loaded = active.tracks[body.track]
        predictions = loaded.predict([event.model_dump() for event in body.events])
        return {
            "run_id": active.run_id,
            "track": body.track,
            "tau_ens": loaded.scorer.tau_ens,
            "predictions": predictions,
        }

    @app.post("/explain", response_model=ExplainResponse)
    async def explain(body: ExplainRequest) -> ExplainResponse:
        return await app.state.explainer.explain(body)

    @app.get("/models")
    def models() -> dict[str, Any]:
        active = app.state.store.active
        if active is None:
            return {"run_id": None, "contract_version": None, "synthetic": None, "registry": [], "loaded": {}}
        return {
            "run_id": active.run_id,
            "contract_version": active.manifest.get("contract_version"),
            "synthetic": active.manifest.get("synthetic"),
            "registry": active.registry,
            "loaded": active.loaded_models(),
        }

    @app.post("/reload")
    async def reload(body: ReloadRequest) -> dict[str, Any]:
        loaded = await run_in_threadpool(app.state.store.reload, body.run_id)
        return {"status": "OK", "run_id": loaded.run_id, "loaded": loaded.loaded_models()}


def create_app(
    settings: Settings | None = None,
    scorer_loader: ScorerLoader = default_scorer_loader,
    explainer: LlmExplainer | None = None,
) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await run_in_threadpool(app.state.store.load_initial, settings.active_run_id)
        yield

    app = FastAPI(title="EndpointAD ML Service", version="1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.store = ArtifactStore(settings.artifact_dir, scorer_loader)
    app.state.explainer = explainer or LlmExplainer.from_settings(settings)
    _register_handlers(app)
    _register_routes(app)
    return app


def build_default_app() -> FastAPI:
    configure_logging()
    return create_app()


app = build_default_app()
