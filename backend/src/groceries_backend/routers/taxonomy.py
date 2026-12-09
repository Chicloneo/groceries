"""Endpoint que publica las categorías disponibles en el catálogo."""

from __future__ import annotations

from fastapi import APIRouter

from ..classifier.taxonomia import cargar_mapa_categoria_subcategoria

router = APIRouter(tags=["taxonomy"])


@router.get("/taxonomy", response_model=dict[str, list[str]])
def get_taxonomy() -> dict[str, list[str]]:
    """Devuelve las categorías y subcategorías del catálogo activo."""
    return cargar_mapa_categoria_subcategoria()
