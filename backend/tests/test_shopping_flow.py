"""Pruebas de regresión del flujo de compra: búsqueda y selección."""

import pytest

from groceries_backend.shopping import interpreter
from groceries_backend.shopping.catalog_search import search
from groceries_backend.shopping.contracts import (
    Producto,
    ShoppingRequest,
    _ShoppingRequestPayload,
)
from groceries_backend.shopping.selection import interpretar_seleccion


def _request(product: Producto) -> ShoppingRequest:
    return ShoppingRequest(request=product.original_text, cp="28012", products=[product])


def _product(**overrides) -> Producto:
    values = {
        "original_text": "leche semidesnatada",
        "pseudo_name": "leche semidesnatada",
        "search_terms": ["leche semidesnatada"],
        "requested_quantity": None,
        "requested_unit": None,
        "features": [],
        "categoria": None,
        "subcategoria": None,
    }
    values.update(overrides)
    return Producto(**values)


@pytest.mark.integration
def test_search_always_returns_options_even_with_many_matches():
    result = search(_request(_product()))[0]

    assert result["status"] == "options"
    assert result["options"]
    assert result["match_count"] >= len(result["options"])


@pytest.mark.integration
def test_search_survives_wrong_predicted_category():
    # La categoría predicha es una pista, no un filtro excluyente.
    result = search(
        _request(_product(categoria="Aceite, especias y salsas"))
    )[0]

    assert result["status"] == "options"
    assert any(
        "leche semidesnatada" in option["product"]["nombre"].casefold()
        for option in result["options"]
    )


@pytest.mark.integration
def test_cheapest_bottle_request_finds_and_sorts_by_unit_price():
    result = search(
        _request(
            _product(
                original_text="botella de leche semidesnatada más barata",
                features=["botella", "más barata"],
            )
        )
    )[0]

    assert result["status"] == "options"
    unit_prices = [
        option["product"]["precio_por_"]
        for option in result["options"]
        if option["product"]["precio_por_"] is not None
    ]
    assert unit_prices == sorted(unit_prices)


def test_deterministic_selection_patterns_do_not_need_ai(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    options = [
        {"option_id": f"producto-1-opcion-{index}", "product": {}}
        for index in range(1, 6)
    ]

    assert interpretar_seleccion("3", options).selections[0].option_id.endswith("-3")
    result = interpretar_seleccion("la opción 2, cantidad 4", options)
    assert result.selections[0].option_id.endswith("-2")
    assert result.selections[0].sale_quantity == 4
    result = interpretar_seleccion("2 unidades de la 5", options)
    assert result.selections[0].option_id.endswith("-5")
    assert result.selections[0].sale_quantity == 2


@pytest.mark.integration
def test_pienso_with_supermarket_synonyms_finds_dog_food():
    result = search(
        _request(
            _product(
                original_text="pienso mascotas perro",
                pseudo_name="pienso perro",
                search_terms=["pienso perro", "comida perro", "alimento perro"],
                categoria="Mascotas",
                subcategoria="Perro",
            )
        )
    )[0]

    assert result["status"] == "options"
    assert "perro" in result["options"][0]["product"]["nombre"].casefold()
    assert all(
        option["product"]["subcategoria"] == "Perro"
        for option in result["options"]
    )


@pytest.mark.integration
def test_single_generic_word_alternative_does_not_pollute_results():
    # «comida» a secas encajaría con bebé/gato; con alternativas con
    # contexto presentes, la de una palabra se ignora.
    result = search(
        _request(
            _product(
                original_text="Quiero pienso para perro",
                pseudo_name="pienso perro",
                search_terms=["pienso perro", "comida perro", "comida"],
            )
        )
    )[0]

    assert result["status"] == "options"
    assert all(
        "perro" in option["product"]["nombre"].casefold()
        for option in result["options"]
    )


@pytest.mark.integration
def test_zero_matches_falls_back_to_predicted_subcategory():
    # «pienso» no aparece en ningún nombre: la red de seguridad ofrece
    # productos de la subcategoría predicha en vez de cero opciones.
    result = search(
        _request(
            _product(
                original_text="pienso",
                pseudo_name="pienso",
                search_terms=["pienso"],
                categoria="Mascotas",
                subcategoria="Perro",
            )
        )
    )[0]

    assert result["status"] == "options"
    assert result["options"]
    assert all(
        option["product"]["subcategoria"] == "Perro"
        for option in result["options"]
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Mejora de ranking aplazada por Santiago: bonificar que el nombre "
        "del producto empiece por lo pedido. Hoy el top 5 de «leche» se "
        "llena de croissants, galletas y cafés con leche. Al aplicar la "
        "mejora, este test pasará y strict avisará de retirar la marca."
    ),
)
@pytest.mark.integration
def test_single_word_pseudo_name_is_not_dropped_by_contextual_synonyms():
    # Regresión: pedir «leche» (pseudo_name de una palabra) con
    # search_terms con contexto dejaba fuera la alternativa «leche» y
    # solo encajaba un sinónimo derivado («nata fresca»): una única
    # opción y equivocada. El pseudo_name nunca se descarta.
    result = search(
        _request(
            _product(
                original_text="leche",
                pseudo_name="leche",
                search_terms=[
                    "leche",
                    "leche de vaca",
                    "nata fresca",
                    "crema de leche",
                ],
            )
        )
    )[0]

    assert result["status"] == "options"
    assert len(result["options"]) >= 3
    assert all(
        option["product"]["nombre"].casefold().startswith("leche")
        for option in result["options"]
    )


def test_empty_interpretation_falls_back_to_raw_text(monkeypatch):
    # Si el modelo devuelve products=[] para una frase comprable, se
    # busca el texto tal cual en vez de «no hay productos concretos».
    monkeypatch.setattr(
        interpreter,
        "structured_chat",
        lambda *args, **kwargs: _ShoppingRequestPayload(products=[]),
    )
    interpreter._cached_parse.cache_clear()
    try:
        request = interpreter.parse_request("pienso mascotas perro")
    finally:
        interpreter._cached_parse.cache_clear()

    assert len(request.products) == 1
    assert request.products[0].pseudo_name == "pienso mascotas perro"
