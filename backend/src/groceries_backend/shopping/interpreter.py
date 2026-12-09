"""Extracción y normalización de una petición de compra."""

from __future__ import annotations

from functools import lru_cache
from typing import Sequence

from ..ai_client import structured_chat
from ..classifier.classifier import ProductClassifier
from ..config import CATALOG_POSTAL_CODE
from ..groq import _call_with_retries
from .contracts import LLMError, Producto, ShoppingRequest, _ShoppingRequestPayload

SYSTEM_PROMPT = """\
Devuelve exactamente este JSON para una sola frase de compra:

{
  "products": [
    {
      "original_text": "Leche semidesnatada Hacendado 1 litro",
      "pseudo_name": "leche semidesnatada",
      "search_terms": ["leche semidesnatada"],
      "requested_quantity": 1,
      "requested_unit": "L",
      "features": ["Hacendado", "semidesnatada"],
      "categoria": null,
      "subcategoria": null
    }
  ]
}

Usa solo "products" en la raíz.
Usa solo "product" no está permitido.
Ignora cualquier código postal incluido en el texto. No lo extraigas ni lo
incluyas en los datos del producto.
Usa requested_unit: "g", "kg", "ml", "L", "ud", "docena" o "pack".
Usa null si falta una cantidad o unidad.
No inventes nombres oficiales, formatos, precios, disponibilidad ni totales.
"""


@lru_cache(maxsize=1)
def _load_classifier() -> ProductClassifier:
    """Carga una vez el clasificador guardado en models/."""
    return ProductClassifier.load()


def _normalizar_lista(valores: Sequence[str]) -> list[str]:
    """Limpia espacios y duplicados conservando la escritura del usuario."""
    resultado: list[str] = []
    vistos: set[str] = set()
    for valor in valores:
        limpio = " ".join(valor.split())
        clave = limpio.casefold()
        if limpio and clave not in vistos:
            resultado.append(limpio)
            vistos.add(clave)
    return resultado


def _clean_payload(payload: _ShoppingRequestPayload) -> _ShoppingRequestPayload:
    """Limpia la extracción y clasifica cada fragmento de producto con Python."""
    if not payload.products:
        return _ShoppingRequestPayload(products=[])

    # Se conserva la instrucción exacta correspondiente a cada producto como
    # entrada del clasificador; así, una lista con varios productos se predice
    # fila por fila en el mismo orden.
    predictions = _load_classifier().predict(
        [product.original_text for product in payload.products]
    )
    products: list[Producto] = []
    for product, prediction in zip(
        payload.products, predictions.itertuples(index=False)
    ):
        values = product.model_dump()
        values["pseudo_name"] = " ".join(product.pseudo_name.split())
        # La consulta principal siempre se conserva aunque el modelo solo haya
        # devuelto sinónimos adicionales en search_terms.
        values["search_terms"] = _normalizar_lista(
            [product.pseudo_name, *product.search_terms]
        )
        values["features"] = _normalizar_lista(product.features)
        values["categoria"] = prediction.categoria
        values["subcategoria"] = prediction.subcategoria
        products.append(Producto.model_validate(values))
    return _ShoppingRequestPayload(products=products)


@lru_cache(maxsize=512)
def _cached_parse(text: str) -> _ShoppingRequestPayload:
    """Evita repetir una extracción idéntica durante la misma ejecución."""
    try:
        raw = _call_with_retries(
            lambda: structured_chat(text, SYSTEM_PROMPT, _ShoppingRequestPayload)
        )
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(f"Falló la llamada a Groq: {e}") from e
    return _clean_payload(raw)


def parse_request(text: str) -> ShoppingRequest:
    """Extrae productos y cantidades usando el CP fijo del catálogo."""
    normalized = " ".join(text.split())
    if not normalized:
        return ShoppingRequest(
            request=text,
            cp=CATALOG_POSTAL_CODE,
            products=[],
        )

    # Conserva el texto original para rastrear cómo se interpretó la petición.
    payload = _cached_parse(normalized).model_copy(deep=True)
    return ShoppingRequest(
        request=text,
        cp=CATALOG_POSTAL_CODE,
        products=payload.products,
    )
