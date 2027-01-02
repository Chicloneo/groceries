from __future__ import annotations

import json
import logging
import os
import time
from typing import Callable, TypeVar

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from .shopping.contracts import LLMError

log = logging.getLogger(__name__)
ResponseT = TypeVar("ResponseT", bound=BaseModel)


def _structured_chat(
    text: str,
    system_prompt: str,
    response_model: type[ResponseT],
) -> ResponseT:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise LLMError(
            "Falta GROQ_API_KEY. Configúrala como variable de entorno o secreto."
        )

    client = OpenAI(
        api_key=api_key,
        base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
    )
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        temperature=0,
        response_format={"type": "json_object"},
        timeout=20,
    )
    if not response.choices:
        # ValueError (no LLMError) para que _call_with_retries lo trate
        # como fallo transitorio y reintente: una respuesta vacía del
        # proveedor no debe tumbar la petición a la primera.
        raise ValueError("Groq devolvió una respuesta sin opciones.")
    content = response.choices[0].message.content
    if not content:
        raise ValueError("Groq devolvió una respuesta vacía.")

    data = json.loads(content)
    if response_model.__name__ == "_ShoppingRequestPayload":
        data = _normalize_shopping_payload(data)
    return response_model.model_validate(data)


def _normalize_shopping_payload(data: object) -> dict:
    """Acepta la forma singular que algunos modelos devuelven."""
    if not isinstance(data, dict):
        return {"products": []}

    products = data.get("products")
    if not isinstance(products, list):
        singular = data.get("product")
        if isinstance(singular, dict):
            products = [singular]
        elif isinstance(singular, str) and singular.strip():
            products = [
                {
                    "original_text": singular,
                    "pseudo_name": singular,
                }
            ]
        else:
            products = []

    normalized_products = []
    for product in products:
        if not isinstance(product, dict):
            continue

        name = (
            product.get("original_text")
            or product.get("pseudo_name")
            or product.get("product")
            or product.get("name")
        )
        if not name:
            continue

        pseudo_name = product.get("pseudo_name") or name
        search_terms = product.get("search_terms")
        if not isinstance(search_terms, list) or not search_terms:
            search_terms = [pseudo_name]

        features = product.get("features")
        if not isinstance(features, list):
            features = []

        normalized_products.append(
            {
                "original_text": str(name),
                "pseudo_name": str(pseudo_name),
                "search_terms": [str(term) for term in search_terms],
                "requested_quantity": product.get(
                    "requested_quantity", product.get("quantity")
                ),
                "requested_unit": product.get("requested_unit", product.get("unit")),
                "features": [str(feature) for feature in features],
                "categoria": product.get("categoria"),
                "subcategoria": product.get("subcategoria"),
            }
        )

    return {"products": normalized_products}


def _status(exc: Exception) -> int | None:
    status = getattr(exc, "status_code", None)
    if status is None:
        response = getattr(exc, "response", None)
        status = getattr(response, "status_code", None)
    return status


def _is_timeout(exc: Exception) -> bool:
    return isinstance(exc, TimeoutError) or exc.__class__.__name__ in {
        "APITimeoutError",
        "Timeout",
    }


def _is_connection_error(exc: Exception) -> bool:
    return isinstance(exc, ConnectionError) or exc.__class__.__name__ in {
        "APIConnectionError",
        "ConnectError",
        "ConnectionError",
    }


def _max_attempts() -> int:
    try:
        attempts = int(os.getenv("LLM_MAX_ATTEMPTS", "3"))
    except ValueError:
        return 3
    return min(5, max(1, attempts))


def _call_with_retries(fn: Callable[[], ResponseT]) -> ResponseT:
    attempts = _max_attempts()
    last: Exception | None = None

    for attempt in range(attempts):
        try:
            return fn()
        except LLMError:
            raise
        except (ValidationError, ValueError) as exc:
            last = exc
            log.warning(
                "Salida LLM inválida (intento %d/%d): %s",
                attempt + 1,
                attempts,
                exc,
            )
        except Exception as exc:
            status = _status(exc)
            if status in {401, 403}:
                raise LLMError("Groq rechazó la clave o los permisos.") from exc
            if status == 400:
                raise LLMError("Groq rechazó la petición enviada.") from exc
            if (
                status in {408, 425, 429, 500, 502, 503, 504}
                or _is_timeout(exc)
                or _is_connection_error(exc)
            ):
                last = exc
                log.warning(
                    "Error temporal de Groq (intento %d/%d): %s",
                    attempt + 1,
                    attempts,
                    exc,
                )
                if attempt < attempts - 1:
                    time.sleep(2**attempt)
            else:
                # Un fallo desconocido del proveedor también puede ser
                # transitorio: se reintenta igual antes de rendirse, en
                # vez de tumbar la petición al primer error raro. Si
                # persiste, acaba como error de IA (503) abajo.
                last = exc
                log.warning(
                    "Error inesperado de Groq (intento %d/%d): %s",
                    attempt + 1,
                    attempts,
                    exc,
                )
                if attempt < attempts - 1:
                    time.sleep(2**attempt)

    if isinstance(last, (ValidationError, ValueError)):
        raise LLMError(
            f"Sin respuesta válida después de {attempts} intentos: {last}"
        ) from last
    raise LLMError(
        "La IA se ha quedado pensando y no ha respondido."
    ) from last
