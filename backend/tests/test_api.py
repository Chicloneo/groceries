"""Smoke tests for the public FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from groceries_backend.api import app


def test_health_endpoint_returns_request_id_and_resource_status(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["X-Request-ID"]
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
    assert response.json()["status"] == "ok"
    assert response.json()["checks"] == {
        "catalog": "ok",
        "model": "ok",
        "provider": "mock",
    }


def test_taxonomy_endpoint_returns_categories_and_subcategories():
    client = TestClient(app)

    response = client.get("/taxonomy")

    assert response.status_code == 200
    taxonomy = response.json()
    assert taxonomy
    assert all(isinstance(category, str) for category in taxonomy)
    assert all(isinstance(subcategories, list) for subcategories in taxonomy.values())


def test_analyze_endpoint_rejects_empty_text_without_echoing_request():
    client = TestClient(app)

    response = client.post("/analyze", json={"text": "   "})

    assert response.status_code == 422
    assert response.json()["error"] == "La petición contiene datos no válidos."
    assert "   " not in response.text
    assert response.headers["X-Request-ID"] == response.json()["request_id"]


@pytest.mark.integration
def test_mock_purchase_flow_analyzes_catalog_and_resolves_selection(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    client = TestClient(app)

    analyze_response = client.post(
        "/analyze",
        json={"text": "Aceite de oliva 0,4º Hacendado"},
    )

    assert analyze_response.status_code == 200
    analysis = analyze_response.json()
    assert analysis["provider"] == "mock"
    assert len(analysis["results"]) == 1
    product_result = analysis["results"][0]
    assert product_result["status"] == "options"
    assert product_result["options"]

    selection_response = client.post(
        "/selection",
        json={
            "text": "1",
            "options": [product_result["options"][0]],
        },
    )

    assert selection_response.status_code == 200
    selection = selection_response.json()
    assert selection["needs_clarification"] is False, selection
    assert selection["selections"] == [
        {
            "option_id": product_result["options"][0]["option_id"],
            "sale_quantity": 1,
        }
    ]
