"""Endpoint de búsqueda en el catálogo."""

from __future__ import annotations

from fastapi import APIRouter, Request
from proyecto_2.compras.graph import app as shopping_graph

from ..config import get_provider_name
from ..request_context import get_request_id
from ..schemas import AnalyzeRequest, AnalyzeResponse, CatalogSearchResult

router = APIRouter(tags=["analyze"])


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(payload: AnalyzeRequest, request: Request) -> AnalyzeResponse:
    """Ejecuta el grafo de compra y devuelve los resultados del catálogo."""
    graph_input = {
        "peticion_usuario": payload.text,
        "codigo_postal": payload.postal_code,
        "categoria_seleccionada": payload.category,
        "subcategoria_seleccionada": payload.subcategory,
    }
    graph_result = shopping_graph.invoke(graph_input)
    search_results = [
        CatalogSearchResult.model_validate(result)
        for result in graph_result.get("productos_encontrados", [])
    ]

    return AnalyzeResponse(
        request_id=get_request_id(request),
        provider=get_provider_name(),
        answer=graph_result["respuesta_final"],
        results=search_results,
    )
