"""Búsqueda de productos del catálogo con ranking de relevancia.

La recuperación es amplia a propósito: la categoría/subcategoría predicha por
la categoría suma puntos pero no excluye, y los detalles pedidos
(``features``) también puntúan en vez de actuar como filtro duro. Así, un
una categoría equivocada o un detalle que no aparece literal en el catálogo
(«botella», «la más barata») ya no produce un falso «sin coincidencias».
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from .contracts import CatalogProduct, Producto, ProductOption, ShoppingRequest

BACKEND_DIR = Path(__file__).resolve().parents[3]
DEFAULT_CATALOG_PATH = BACKEND_DIR / "data" / "catalog.csv"
MAX_OPTIONS = 5
_STOPWORDS = {"a", "al", "de", "del", "el", "la", "las", "los", "y", "un", "una"}
_CHEAPEST_WORDS = {
    "barata",
    "barato",
    "baratas",
    "baratos",
    "economica",
    "economico",
    "economicas",
    "economicos",
}


def _normalize_text(text: str) -> str:
    """Lowercase text and remove accents for catalog matching."""
    normalized = unicodedata.normalize("NFKD", str(text).casefold())
    return "".join(
        character for character in normalized if not unicodedata.combining(character)
    )


def _tokens(text: str) -> list[str]:
    """Devuelve palabras relevantes, sin artículos ni preposiciones comunes."""
    normalized = _normalize_text(text)
    return [
        token for token in re.findall(r"\w+", normalized) if token not in _STOPWORDS
    ]


@lru_cache(maxsize=4)
def _load_catalog_cached(path: str, mtime_ns: int, size: int) -> pd.DataFrame:
    """Carga el CSV una vez por versión del archivo (mtime + tamaño)."""
    catalog_path = Path(path)

    frame = pd.read_csv(
        catalog_path,
        sep=";",
        encoding="utf-8-sig",
        dtype={"cp": "string"},
    )
    required_columns = {
        "cp",
        "categoria",
        "subcategoria",
        "nombre",
        "precio",
        "precio_por_",
        "unidades",
        "formato",
        "es_pack",
        "numero_unidades_pack",
        "numero_subunidades_pack_por_unidad",
        "cantidad producto",
        "medida_producto",
    }
    missing = required_columns - set(frame.columns)
    if missing:
        raise ValueError(
            f"El catálogo no contiene las columnas requeridas: {sorted(missing)}"
        )
    return frame


def _load_catalog(path: str | Path) -> pd.DataFrame:
    """Devuelve el catálogo cacheado; relee solo si el CSV cambió."""
    catalog_path = Path(path)
    if not catalog_path.is_file():
        raise FileNotFoundError(f"No existe el catálogo: {catalog_path}")
    stat = catalog_path.stat()
    frame = _load_catalog_cached(str(catalog_path), stat.st_mtime_ns, stat.st_size)
    # Copia superficial: quien busca filtra/asigna columnas sin tocar
    # el DataFrame cacheado compartido entre peticiones.
    return frame.copy(deep=False)


def _wants_cheapest(product: Producto) -> bool:
    """Detecta si el usuario pidió explícitamente la opción más barata."""
    text = " ".join(
        [product.original_text, product.pseudo_name, *product.features]
    )
    return bool(_CHEAPEST_WORDS.intersection(_tokens(text)))


class _ProductQuery:
    """Alternativas y detalles ya tokenizados para puntuar muchas filas."""

    def __init__(self, product: Producto) -> None:
        self.product = product
        # Cada término de búsqueda es una alternativa (el intérprete
        # genera sinónimos tal como los nombraría un supermercado):
        # vale la que mejor encaje, no la suma de todas.
        self.alternatives = [
            tokens
            for tokens in (
                set(_tokens(term)) - _CHEAPEST_WORDS
                for term in [product.pseudo_name, *product.search_terms]
            )
            if tokens
        ]
        self.feature_tokens = [
            tokens
            for tokens in (
                [t for t in _tokens(feature) if t not in _CHEAPEST_WORDS]
                for feature in product.features
            )
            if tokens
        ]
        self.normalized_pseudo_name = _normalize_text(product.pseudo_name)


def _score_row(row: pd.Series, query: _ProductQuery) -> float:
    """Puntúa cuánto encaja una fila del catálogo con lo pedido.

    Devuelve 0 si ningún término principal aparece en el nombre: sin esa
    señal mínima, la fila no es candidata aunque comparta categoría.
    """
    name = _normalize_text(row["nombre"])
    name_and_format = f"{name} {_normalize_text(row['formato'])}"

    product = query.product
    alternatives = query.alternatives
    if not alternatives:
        return 0.0

    # También cuentan categoría y subcategoría: «pienso mascotas perro»
    # encaja con Mascotas/Perro aunque el nombre diga «Comida perro…».
    haystack = (
        f"{name} {_normalize_text(row['categoria'])} "
        f"{_normalize_text(row['subcategoria'])}"
    )
    best_matched: list[str] = []
    best_coverage = 0.0
    for tokens in alternatives:
        matched = [token for token in tokens if token in haystack]
        coverage = len(matched) / len(tokens)
        if coverage > best_coverage or (
            coverage == best_coverage and len(matched) > len(best_matched)
        ):
            best_matched = matched
            best_coverage = coverage
    if not best_matched:
        return 0.0
    # Cobertura mínima sobre la mejor alternativa: compartir una palabra
    # genérica («leche» en «leche semidesnatada») no basta para ser
    # candidato.
    if best_coverage < 0.6 and max(len(t) for t in alternatives) >= 2:
        # Con una sola palabra pedida («leche») la cobertura es 1 o 0;
        # este corte solo aplica a peticiones de varias palabras.
        if best_coverage < 1.0:
            return 0.0

    score = 3.0 * len(best_matched)
    # Frase completa en el nombre: señal fuerte de relevancia.
    if query.normalized_pseudo_name in name:
        score += 8.0
    score += 4.0 * best_coverage

    for feature_tokens in query.feature_tokens:
        if all(token in name_and_format for token in feature_tokens):
            score += 4.0

    # La categoría es una pista, no un filtro: suma si acierta y no
    # excluye si viene equivocada.
    if product.categoria is not None and row["categoria"] == product.categoria:
        score += 2.0
    if (
        product.subcategoria is not None
        and row["subcategoria"] == product.subcategoria
    ):
        score += 3.0
    return score


def _serialize_option(row: pd.Series, option_id: str) -> dict[str, Any]:
    product = CatalogProduct.model_validate(row.to_dict())
    option = ProductOption(option_id=option_id, product=product)
    return option.model_dump(mode="json", by_alias=True)


def search(
    response: ShoppingRequest,
    catalog_path: str | Path = DEFAULT_CATALOG_PATH,
    *,
    taxonomy_only: bool = False,
) -> list[dict[str, Any]]:
    """Busca opciones para cada producto, ordenadas por relevancia.

    Siempre devuelve opciones si las hay (hasta ``MAX_OPTIONS``): ya no se
    pide aclaración ocultando los resultados cuando hay muchas
    coincidencias. Si el usuario pidió la opción más barata, el orden es
    por precio por unidad. ``taxonomy_only`` indica que la categoría la
    eligió el usuario en la interfaz, así que ahí sí actúa como filtro.
    """
    if not response.products:
        return []

    frame = _load_catalog(catalog_path)
    frame = frame.loc[frame["cp"].astype("string").str.strip().eq(response.cp)]
    results: list[dict[str, Any]] = []

    for product_index, product in enumerate(response.products, start=1):
        candidates = frame
        if taxonomy_only:
            if product.categoria is not None:
                candidates = candidates.loc[
                    candidates["categoria"].eq(product.categoria)
                ]
            if product.subcategoria is not None:
                candidates = candidates.loc[
                    candidates["subcategoria"].eq(product.subcategoria)
                ]

        query = _ProductQuery(product)
        scored = candidates.assign(
            _score=[_score_row(row, query) for _, row in candidates.iterrows()]
        )
        matches = scored.loc[scored["_score"] > 0].drop_duplicates(
            subset=[column for column in frame.columns]
        )

        if _wants_cheapest(product):
            matches = matches.sort_values(
                ["precio_por_", "precio", "_score"],
                ascending=[True, True, False],
                kind="stable",
                na_position="last",
            )
        else:
            matches = matches.sort_values(
                ["_score", "precio_por_", "precio", "nombre"],
                ascending=[False, True, True, True],
                kind="stable",
                na_position="last",
            )
        matches = matches.reset_index(drop=True)

        result: dict[str, Any] = {
            "request_product": product.model_dump(mode="json"),
            "match_count": len(matches),
            "clarification_question": None,
            "notice": None,
            "options": [],
        }

        if matches.empty:
            result["status"] = "no_matches"
            results.append(result)
            continue

        if len(matches) > MAX_OPTIONS:
            result["notice"] = (
                "Estas son las opciones que mejor encajan; "
                "dime marca o formato si quieres afinar."
            )

        result["status"] = "options"
        result["options"] = [
            _serialize_option(row, f"producto-{product_index}-opcion-{option_index}")
            for option_index, (_, row) in enumerate(
                matches.head(MAX_OPTIONS).iterrows(), start=1
            )
        ]
        results.append(result)

    return results
