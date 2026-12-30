"""Pruebas de regresión del flujo de compra: búsqueda y selección."""

import pytest

from groceries_backend.shopping.catalog_search import search
from groceries_backend.shopping.contracts import Producto, ShoppingRequest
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
