"""Extracción y normalización de una petición de compra."""

from __future__ import annotations

from functools import lru_cache
from typing import Sequence

from ..ai_client import structured_chat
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
      "search_terms": ["leche semidesnatada", "leche semi"],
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
En search_terms incluye de 2 a 4 alternativas: la descripción tal como la
pediría el usuario y sinónimos tal como los nombraría un supermercado en
su catálogo. Por ejemplo, para "pienso para perro":
["pienso perro", "comida perro", "alimento perro"].
Cada alternativa debe conservar el contexto del producto (para quién o de
qué tipo es): nunca una palabra genérica sola como "comida" o "alimento",
que encajaría con cualquier cosa del catálogo.
Las alternativas deben nombrar el mismo producto pedido, no productos
derivados o relacionados: si piden "leche", no propongas "nata fresca"
ni "crema de leche"; si piden "huevos", no propongas "tortilla".
Si la frase nombra algo comprable, aunque sea coloquial, vago o no exista
con ese nombre en un supermercado ("pienso mascotas perro", "algo para
fregar"), devuelve siempre al menos un producto: nunca "products": [].
Solo devuelve la lista vacía si la frase no pide ningún producto.
Predice categoria y subcategoria cuando sean claras (por ejemplo,
"pienso para perro" -> categoria "Mascotas", subcategoria "Perro"); si
dudas, deja null en vez de inventar una.
"""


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
    """Limpia la extracción del proveedor de IA."""
    if not payload.products:
        return _ShoppingRequestPayload(products=[])

    products: list[Producto] = []
    for product in payload.products:
        values = product.model_dump()
        values["pseudo_name"] = (
            " ".join(product.pseudo_name.split())
            or " ".join(product.original_text.split())
        )
        # La consulta principal siempre se conserva aunque el modelo solo haya
        # devuelto sinónimos adicionales en search_terms.
        values["search_terms"] = _normalizar_lista(
            [values["pseudo_name"], *product.search_terms]
        )
        values["features"] = _normalizar_lista(product.features)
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
    if not payload.products:
        # Red de seguridad: si el modelo no extrae nada de una frase no
        # vacía, se busca el texto tal cual en vez de responder que no
        # hay productos concretos. La búsqueda ya puntúa contra nombre,
        # categoría y subcategoría, así que «pienso mascotas perro»
        # encaja con Mascotas/Perro aunque el nombre diga «Comida perro».
        payload.products = [
            Producto(
                original_text=normalized,
                pseudo_name=normalized,
                search_terms=[normalized],
                requested_quantity=None,
                requested_unit=None,
                features=[],
                categoria=None,
                subcategoria=None,
            )
        ]
    return ShoppingRequest(
        request=text,
        cp=CATALOG_POSTAL_CODE,
        products=payload.products,
    )
