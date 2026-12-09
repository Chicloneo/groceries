"""Endpoint de estado del API."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request
from proyecto_2.clasificador.classifier import DEFAULT_MODEL_PATH
from proyecto_2.compras.catalog_search import DEFAULT_CATALOG_PATH

from ..config import get_provider_name
from ..request_context import get_request_id
from ..schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Informa si el catálogo, el modelo y el proveedor están preparados."""
    catalog_exists = Path(DEFAULT_CATALOG_PATH).is_file()
    model_exists = Path(DEFAULT_MODEL_PATH).is_file()
    provider = get_provider_name()

    if provider == "mock":
        provider_status = "mock"
    elif provider == "groq" and os.getenv("GROQ_API_KEY"):
        provider_status = "configured"
    elif provider == "groq":
        provider_status = "missing_api_key"
    else:
        provider_status = "unsupported"

    catalog_status = "missing"
    if catalog_exists:
        catalog_status = "ok"

    model_status = "missing"
    if model_exists:
        model_status = "ok"

    checks = {
        "catalog": catalog_status,
        "model": model_status,
        "provider": provider_status,
    }

    valid_statuses = {"ok", "mock", "configured"}
    all_checks_pass = all(value in valid_statuses for value in checks.values())

    if all_checks_pass:
        status: Literal["ok", "degraded"] = "ok"
    else:
        status = "degraded"

    return HealthResponse(
        request_id=get_request_id(request),
        status=status,
        checks=checks,
    )
