"""Regresiones de robustez: contratos, reintentos y validación del API."""

import pytest
from fastapi.testclient import TestClient

from groceries_backend.api import app
from groceries_backend import groq
from groceries_backend.groq import _call_with_retries
from groceries_backend.shopping.contracts import (
    LLMError,
    Producto,
    _ShoppingRequestPayload,
)
from groceries_backend.shopping.interpreter import _clean_payload


def _producto(**overrides) -> Producto:
    values = {
        "original_text": "pienso para perro",
        "pseudo_name": "pienso perro",
        "search_terms": ["pienso perro", "comida perro", "alimento perro"],
        "requested_quantity": None,
        "requested_unit": None,
        "features": [],
        "categoria": None,
        "subcategoria": None,
    }
    values.update(overrides)
    return Producto(**values)


def test_invented_category_hint_is_dropped_not_fatal():
    product = _producto(categoria="Inventada", subcategoria="También inventada")

    assert product.categoria is None
    assert product.subcategoria is None


def test_clean_payload_survives_four_alternatives_plus_pseudo_name():
    # El prompt pide 2-4 alternativas y _clean_payload antepone el
    # pseudo_name: con 4 distintas no debe superar el máximo del contrato.
    payload = _ShoppingRequestPayload(
        products=[
            _producto(
                pseudo_name="comida para perros",
                search_terms=[
                    "pienso perro",
                    "comida perro",
                    "alimento perro",
                    "croquetas perro",
                ],
            )
        ]
    )

    cleaned = _clean_payload(payload)

    assert len(cleaned.products[0].search_terms) == 5


def test_clean_payload_falls_back_when_pseudo_name_is_blank():
    payload = _ShoppingRequestPayload(products=[_producto(pseudo_name="   ")])

    cleaned = _clean_payload(payload)

    assert cleaned.products[0].pseudo_name == "pienso para perro"


def test_retries_tolerate_invalid_max_attempts(monkeypatch):
    monkeypatch.setenv("LLM_MAX_ATTEMPTS", "no-es-un-numero")

    assert _call_with_retries(lambda: "ok") == "ok"


def test_unknown_provider_error_becomes_llm_error(monkeypatch):
    monkeypatch.setenv("LLM_MAX_ATTEMPTS", "1")

    def boom():
        raise RuntimeError("fallo raro del proveedor")

    with pytest.raises(LLMError):
        _call_with_retries(boom)


def test_analyze_rejects_unknown_category():
    client = TestClient(app)

    response = client.post(
        "/analyze", json={"text": "leche", "category": "Inventada"}
    )

    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == response.json()["request_id"]


def test_analyze_treats_blank_category_as_no_filter(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    client = TestClient(app)

    response = client.post(
        "/analyze", json={"text": "leche semidesnatada", "category": "  "}
    )

    assert response.status_code == 200


def test_unknown_provider_error_is_retried_before_giving_up(monkeypatch):
    # Un fallo raro del proveedor puede ser transitorio: antes tumbaba
    # la petición a la primera («El proveedor de IA no pudo procesar
    # la petición») sin reintentar.
    monkeypatch.setenv("LLM_MAX_ATTEMPTS", "3")
    monkeypatch.setattr(groq.time, "sleep", lambda seconds: None)
    calls = {"count": 0}

    def flaky():
        calls["count"] += 1
        if calls["count"] < 3:
            raise RuntimeError("fallo raro del proveedor")
        return "ok"

    assert _call_with_retries(flaky) == "ok"
    assert calls["count"] == 3


def test_connection_error_is_retried(monkeypatch):
    monkeypatch.setenv("LLM_MAX_ATTEMPTS", "2")
    monkeypatch.setattr(groq.time, "sleep", lambda seconds: None)
    calls = {"count": 0}

    def flaky():
        calls["count"] += 1
        if calls["count"] == 1:
            raise ConnectionError("sin conexión con el proveedor")
        return "ok"

    assert _call_with_retries(flaky) == "ok"
