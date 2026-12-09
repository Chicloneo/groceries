"""Modelos Pydantic para las peticiones y respuestas del API."""

from __future__ import annotations

from typing import Any, Literal

from proyecto_2.compras.contracts import Producto, ProductOption, ProductSelection
from pydantic import BaseModel, Field, field_validator

DEFAULT_POSTAL_CODE = "28012"
POSTAL_CODE_PATTERN = r"^\d{5}$"


class AnalyzeRequest(BaseModel):
    """Petición de búsqueda que recibe el API desde Streamlit."""

    text: str = Field(min_length=1)
    postal_code: str | None = Field(
        default=DEFAULT_POSTAL_CODE,
        pattern=POSTAL_CODE_PATTERN,
    )
    category: str | None = None
    subcategory: str | None = None

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class CatalogSearchResult(BaseModel):
    """Resultado de la búsqueda para un producto solicitado."""

    request_product: Producto
    status: Literal[
        "needs_postal_code",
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

    text: str = Field(min_length=1)
    options: list[ProductOption] = Field(default_factory=list)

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
