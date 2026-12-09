"""Endpoint para resolver la selección de opciones del catálogo."""

from __future__ import annotations

from fastapi import APIRouter, Request
from proyecto_2.compras.contracts import SelectionRequest as GraphSelectionRequest
from proyecto_2.compras.selection import interpretar_seleccion

from ..request_context import get_request_id
from ..schemas import SelectionBody, SelectionResponse

router = APIRouter(tags=["selection"])


@router.post("/selection", response_model=SelectionResponse)
def select_options(payload: SelectionBody, request: Request) -> SelectionResponse:
    """Resuelve la elección del usuario entre opciones de ``/analyze``."""
    options = []
    for option in payload.options:
        option_data = option.model_dump(mode="json", by_alias=True)
        options.append(option_data)

    selection: GraphSelectionRequest = interpretar_seleccion(
        payload.text,
        options,
        usar_ia_siempre=True,
    )

    return SelectionResponse(
        request_id=get_request_id(request),
        selections=selection.selections,
        needs_clarification=selection.needs_clarification,
        clarification_question=selection.clarification_question,
    )
