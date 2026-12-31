"""Filtro de relevancia con IA sobre los candidatos de la búsqueda.

La búsqueda determinista recupera y ordena; este paso solo revisa que las
opciones mostradas tengan sentido con lo pedido y descarta las que no
encajan (por ejemplo, un producto que comparte una palabra pero es otra
cosa). Si el proveedor no está disponible o devuelve algo inválido, se
conserva el orden determinista: el filtro nunca puede dejar al usuario
sin opciones que la búsqueda sí encontró.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import BaseModel, Field

from ..ai_client import structured_chat
from ..config import get_provider_name
from ..groq import _call_with_retries

log = logging.getLogger(__name__)

RERANK_PROMPT = """\
Eres un filtro de relevancia para un catálogo de supermercado.
Recibes lo que pidió el usuario y una lista de opciones encontradas.
Devuelve exclusivamente JSON con este formato:
{"relevant_option_ids": ["producto-1-opcion-1"]}

Incluye solo las opciones que realmente encajan con lo pedido, en orden
de mayor a menor relevancia. Descarta productos de otro tipo aunque
compartan alguna palabra. Si el usuario pidió la opción más barata,
ordena las relevantes de menor a mayor precio por unidad.
Usa solo option_id que aparezcan en las opciones proporcionadas.
"""


class _RerankResult(BaseModel):
    relevant_option_ids: list[str] = Field(default_factory=list)


def rerank_options(result: dict[str, Any]) -> dict[str, Any]:
    """Filtra/reordena las opciones de un resultado usando el proveedor IA."""
    options = result.get("options") or []
    if len(options) <= 1 or get_provider_name() != "groq":
        return result

    pedido = result.get("request_product") or {}
    if not pedido.get("original_text"):
        return result
    prompt = (
        f"Pedido del usuario: {pedido['original_text']}\n"
        f"Descripción de búsqueda: {pedido['pseudo_name']}\n"
        f"Detalles: {', '.join(pedido.get('features') or []) or 'ninguno'}\n\n"
        "Opciones encontradas:\n"
        + json.dumps(
            [
                {
                    "option_id": option["option_id"],
                    "nombre": option["product"].get("nombre"),
                    "formato": option["product"].get("formato"),
                    "precio": option["product"].get("precio"),
                    "precio_por_unidad": option["product"].get("precio_por_"),
                }
                for option in options
            ],
            ensure_ascii=False,
        )
    )

    try:
        reranked = _call_with_retries(
            lambda: structured_chat(prompt, RERANK_PROMPT, _RerankResult)
        )
    except Exception:
        log.exception("rerank_fallo; se conserva el orden determinista")
        return result

    by_id = {option["option_id"]: option for option in options}
    kept = [
        by_id[option_id]
        for option_id in dict.fromkeys(reranked.relevant_option_ids)
        if option_id in by_id
    ]
    # Nunca dejar al usuario sin opciones por un juicio demasiado estricto.
    if len(kept) < min(3, len(options)):
        return result
    updated = {**result, "options": kept}
    # El aviso de la búsqueda anuncia cuántas se muestran; tras filtrar
    # puede que ya no sean tantas.
    if updated.get("notice") and len(kept) < len(options):
        updated["notice"] = (
            "Estas son las opciones que mejor encajan; "
            "dime marca o formato si quieres afinar."
        )
    return updated
