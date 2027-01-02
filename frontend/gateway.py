"""HTTP client that connects the Streamlit interface to the FastAPI service."""

from __future__ import annotations

import os
from typing import Any

import requests
import streamlit as st
from pydantic import ValidationError

from api_models import (
    AnalyzeRequest,
    AnalyzeResponse,
    SelectionBody,
    SelectionResponse,
)

API_URL_ENVIRONMENT_VARIABLE = "GROCERIES_API_URL"
DEFAULT_API_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT_SECONDS = 120


class ApiGatewayError(Exception):
    """Network error or invalid response returned by the API."""


def search_products(
    text: str,
    category: str | None,
    subcategory: str | None,
) -> AnalyzeResponse:
    """Send a product search to ``/analyze`` and validate the response."""
    try:
        request_data = AnalyzeRequest(
            text=text,
            category=category,
            subcategory=subcategory,
        )
    except ValidationError as error:
        raise ApiGatewayError("esa búsqueda no me ha cuadrado") from error
    response_data = _send_request(
        "POST",
        "/analyze",
        request_data.model_dump(mode="json"),
    )

    try:
        return AnalyzeResponse.model_validate(response_data)
    except ValidationError as error:
        raise ApiGatewayError(
            "la API ha respondido algo que no entiendo"
        ) from error


def resolve_selection(
    text: str,
    options: list[dict[str, Any]],
) -> SelectionResponse:
    """Send a selection and its options to ``/selection``."""
    try:
        request_data = SelectionBody(text=text, options=options)
    except ValidationError as error:
        raise ApiGatewayError("esa selección no me ha cuadrado") from error
    response_data = _send_request(
        "POST",
        "/selection",
        request_data.model_dump(mode="json", by_alias=True),
    )

    try:
        return SelectionResponse.model_validate(response_data)
    except ValidationError as error:
        raise ApiGatewayError(
            "la API ha respondido algo que no entiendo"
        ) from error


def get_taxonomy() -> dict[str, list[str]]:
    """Fetch the available categories and subcategories from the API."""
    response_data = _send_request("GET", "/taxonomy")
    taxonomy: dict[str, list[str]] = {}

    for category, subcategories in response_data.items():
        if not isinstance(category, str) or not isinstance(subcategories, list):
            raise ApiGatewayError(
                "la API ha devuelto unas categorías imposibles de leer"
            )
        if not all(isinstance(subcategory, str) for subcategory in subcategories):
            raise ApiGatewayError(
                "la API ha devuelto unas categorías imposibles de leer"
            )
        taxonomy[category] = subcategories

    return taxonomy


def _get_api_url() -> str:
    """Read the API URL from the environment or Streamlit secrets."""
    environment_url = os.getenv(API_URL_ENVIRONMENT_VARIABLE, "").strip()
    if environment_url:
        return _add_http_scheme(environment_url)

    try:
        secret_url = st.secrets.get(API_URL_ENVIRONMENT_VARIABLE)
    except FileNotFoundError:
        secret_url = None

    if isinstance(secret_url, str) and secret_url.strip():
        return _add_http_scheme(secret_url.strip())
    return DEFAULT_API_URL


def _add_http_scheme(api_address: str) -> str:
    """Allow Render's internal ``host:port`` address as well as a full URL."""
    if "://" in api_address:
        return api_address
    return f"http://{api_address}"


def _send_request(
    method: str,
    endpoint: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send JSON to the API and turn HTTP failures into readable errors."""
    base_url = _get_api_url()
    base_url = base_url.strip().rstrip("/")
    if not base_url:
        base_url = DEFAULT_API_URL

    url = f"{base_url}{endpoint}"

    try:
        response = requests.request(
            method,
            url,
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as error:
        raise ApiGatewayError(
            "la API se ha tomado su tiempo y no ha respondido"
        ) from error
    except requests.ConnectionError as error:
        raise ApiGatewayError(
            "no he podido conectar con la API (¿está el backend despierto?)"
        ) from error
    except requests.RequestException as error:
        raise ApiGatewayError("la petición a la API se ha quedado a medias") from error

    try:
        response.raise_for_status()
    except requests.HTTPError as error:
        message = _get_http_error_message(response)
        raise ApiGatewayError(message) from error

    try:
        response_data = response.json()
    except requests.exceptions.JSONDecodeError as error:
        raise ApiGatewayError(
            "la API ha respondido en un idioma que no es JSON"
        ) from error

    if not isinstance(response_data, dict):
        raise ApiGatewayError("la API ha respondido con un formato raro")

    return response_data


def _get_http_error_message(response: requests.Response) -> str:
    """Return the API error message when the response includes one."""
    fallback_message = (
        f"la API ha respondido con un error HTTP {response.status_code}"
    )

    try:
        response_data = response.json()
    except requests.exceptions.JSONDecodeError:
        return fallback_message

    if isinstance(response_data, dict):
        error_message = response_data.get("error")
        if isinstance(error_message, str) and error_message:
            return error_message

    return fallback_message
