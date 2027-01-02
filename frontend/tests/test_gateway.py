"""Tests for the Streamlit-to-API HTTP gateway."""

import gateway


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {
            "request_id": "request-123",
            "provider": "mock",
            "answer": "No he encontrado ningún producto en tu petición.",
            "results": [],
        }


def test_search_products_sends_http_request_to_configured_api(monkeypatch):
    requests_seen = []

    def fake_request(method, url, json, timeout):
        requests_seen.append(
            {
                "method": method,
                "url": url,
                "json": json,
                "timeout": timeout,
            }
        )
        return FakeResponse()

    monkeypatch.setenv("GROCERIES_API_URL", "https://api.example.test/")
    monkeypatch.setattr(gateway.requests, "request", fake_request)

    response = gateway.search_products("  leche  ", None, None)

    assert response.request_id == "request-123"
    assert requests_seen == [
        {
            "method": "POST",
            "url": "https://api.example.test/analyze",
            "json": {"text": "leche", "category": None, "subcategory": None},
            "timeout": gateway.REQUEST_TIMEOUT_SECONDS,
        }
    ]


def test_api_url_adds_http_scheme_for_render_internal_address():
    api_url = gateway._add_http_scheme("groceries-api:10000")

    assert api_url == "http://groceries-api:10000"


def test_search_products_wraps_invalid_request_as_gateway_error():
    import pytest

    with pytest.raises(gateway.ApiGatewayError):
        gateway.search_products("   ", None, None)
