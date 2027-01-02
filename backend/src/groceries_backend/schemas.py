"""Modelos Pydantic para las peticiones y respuestas del API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .shopping.categorias import CATEGORIAS, SUBCATEGORIAS
from .shopping.contracts import Producto, ProductOption, ProductSelection


class AnalyzeRequest(BaseModel):
    """Petición de búsqueda que recibe el API desde Streamlit."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=2000)
    category: str | None = None
    subcategory: str | None = None

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("category", mode="before")
    @classmethod
    def validate_category(cls, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip() or None
        if value is not None and value not in CATEGORIAS:
            raise ValueError("Esa categoría no está en el catálogo.")
        return value

    @field_validator("subcategory", mode="before")
    @classmethod
    def validate_subcategory(cls, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip() or None
        if value is not None and value not in SUBCATEGORIAS:
            raise ValueError("Esa subcategoría no está en el catálogo.")
        return value


class CatalogSearchResult(BaseModel):
    """Resultado de la búsqueda para un producto solicitado."""

    request_product: Producto
    status: Literal[
        "needs_clarification",
        "no_matches",
        "options",
    ]
    match_count: int = 0
    clarification_question: str | None = None
    notice: str | None = None
    options: list[ProductOption] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    """Respuesta de búsqueda que consume la interfaz Streamlit."""

    request_id: str
    provider: str
    answer: str
    results: list[CatalogSearchResult]


class SelectionBody(BaseModel):
    """Texto de elección y opciones devueltas por una búsqueda anterior."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=2000)
    options: list[ProductOption] = Field(default_factory=list, max_length=50)

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class SelectionResponse(BaseModel):
    """Opciones reconocidas y cantidades, sin crear un pedido."""

    request_id: str
    selections: list[ProductSelection]
    needs_clarification: bool
    clarification_question: str | None = None


class HealthResponse(BaseModel):
    """Estado básico del proceso y de los recursos locales necesarios."""

    request_id: str
    status: Literal["ok", "degraded"]
    checks: dict[str, str]
