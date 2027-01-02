"""Configuración de la aplicación HTTP para el asistente de compra."""

from __future__ import annotations

import logging
from time import perf_counter
from uuid import uuid4

# Configura el proveedor predeterminado antes de importar la lógica de compra.
from .config import get_provider_name

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from .shopping.contracts import LLMError

# Se importan los schemas aquí para facilitar su uso desde el módulo de API.
from .request_context import get_request_id
from .schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    CatalogSearchResult,
    HealthResponse,
    SelectionBody,
    SelectionResponse,
)
from .routers import (
    analyze_router,
    health_router,
    selection_router,
    taxonomy_router,
)

__all__ = [
    "app",
    "AnalyzeRequest",
    "AnalyzeResponse",
    "CatalogSearchResult",
    "HealthResponse",
    "SelectionBody",
    "SelectionResponse",
    "get_provider_name",
    "get_request_id",
]

logger = logging.getLogger("groceries_backend.api")

app = FastAPI(
    title="groceries.ai API",
    description="La API que rastrea el catálogo para groceries.ai.",
    version="0.1.0",
)


@app.middleware("http")
async def add_request_id_and_log(request: Request, call_next):
    request_id = str(uuid4())
    request.state.request_id = request_id
    started_at = perf_counter()

    response = await call_next(request)
    latency_ms = (perf_counter() - started_at) * 1000
    response.headers["X-Request-ID"] = request_id

    logger.info(
        "request_complete request_id=%s method=%s path=%s status=%s latency_ms=%.1f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        latency_ms,
    )
    return response


@app.exception_handler(RequestValidationError)
async def handle_invalid_request(
    request: Request,
    error: RequestValidationError,
) -> JSONResponse:
    request_id = get_request_id(request)
    logger.warning(
        "invalid_request request_id=%s error_count=%d",
        request_id,
        len(error.errors()),
    )
    return JSONResponse(
        status_code=422,
        content={
            "error": "Esa petición viene con datos que no me cuadran.",
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(LLMError)
async def handle_ai_error(request: Request, error: LLMError) -> JSONResponse:
    request_id = get_request_id(request)
    logger.error(
        "ai_provider_error request_id=%s error_type=%s",
        request_id,
        type(error).__name__,
    )
    return JSONResponse(
        status_code=503,
        content={
            "error": "la IA se ha quedado pensando y no ha respondido",
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(FileNotFoundError)
async def handle_missing_file(
    request: Request,
    error: FileNotFoundError,
) -> JSONResponse:
    request_id = get_request_id(request)
    logger.error(
        "required_file_missing request_id=%s",
        request_id,
    )
    return JSONResponse(
        status_code=503,
        content={
            "error": "me falta un archivo para poder trabajar; no es cosa tuya",
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(
    request: Request,
    error: Exception,
) -> JSONResponse:
    request_id = get_request_id(request)
    logger.exception(
        "unexpected_error request_id=%s",
        request_id,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "algo se ha roto por dentro; no es cosa tuya",
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )


app.include_router(health_router)
app.include_router(analyze_router)
app.include_router(selection_router)
app.include_router(taxonomy_router)
