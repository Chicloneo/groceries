"""HTTP request and response models used by the Streamlit client."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DEFAULT_POSTAL_CODE = "28012"
POSTAL_CODE_PATTERN = r"^\d{5}$"


class ProductIntent(BaseModel):
    """Product details returned by the API for a shopping request."""

    original_text: str
    pseudo_name: str
    search_terms: list[str]
    requested_quantity: float | None
    requested_unit: str | None
    features: list[str]
    categoria: str | None
    subcategoria: str | None


class CatalogProduct(BaseModel):
    """A catalog item returned as a selectable shopping option."""

    model_config = ConfigDict(populate_by_name=True)

    cp: str
    categoria: str
    subcategoria: str
    nombre: str
    precio: float
    precio_por_: float | None
    unidades: str | None
    formato: str
    es_pack: bool
    numero_unidades_pack: int | None
    numero_subunidades_pack_por_unidad: int | None
    cantidad_producto: float | None = Field(alias="cantidad producto")
    medida_producto: str | None


class ProductOption(BaseModel):
    """Selectable option returned by the catalog API."""

    option_id: str
    product: CatalogProduct


class ProductSelection(BaseModel):
    """Product option and quantity interpreted by the API."""

    option_id: str
    sale_quantity: int


class AnalyzeRequest(BaseModel):
    """Product search request sent to ``/analyze``."""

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
    """Search results and any follow-up prompt for one requested product."""

    request_product: ProductIntent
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
    """Response returned by ``/analyze``."""

    request_id: str
    provider: str
    answer: str
    results: list[CatalogSearchResult]


class SelectionBody(BaseModel):
    """User's choice and the options returned by a previous search."""

    text: str = Field(min_length=1)
    options: list[ProductOption] = Field(default_factory=list)

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class SelectionResponse(BaseModel):
    """Choices and quantities interpreted by ``/selection``."""

    request_id: str
    selections: list[ProductSelection]
    needs_clarification: bool
    clarification_question: str | None = None
