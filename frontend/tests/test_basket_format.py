"""Tests del formato en texto de la cesta (copiar/descargar y resumen)."""

from decimal import Decimal

from basket_format import (
    basket_summary_text,
    basket_totals,
    format_basket_list,
    format_euros,
)

OPTIONS = {
    "busqueda-1-1": {
        "product": {
            "nombre": "Aceite de oliva virgen extra Hacendado",
            "formato": "Garrafa 3 L",
            "precio": 11.25,
        }
    },
    "busqueda-2-1": {
        "product": {
            "nombre": "Croissant relleno de crema al cacao Hacendado",
            "formato": "Paquete 9 ud. (375 g)",
            "precio": 1.95,
        }
    },
}


def test_format_euros_uses_decimal_comma():
    assert format_euros(Decimal("13.20")) == "13,20 €"
    assert format_euros(0) == "0,00 €"
    assert format_euros(3.9) == "3,90 €"


def test_format_basket_list_one_line_per_product_and_total():
    basket = {"busqueda-1-1": 1, "busqueda-2-1": 2}

    assert format_basket_list(basket, OPTIONS) == (
        "Lista de la compra\n"
        "1 × Aceite de oliva virgen extra Hacendado (Garrafa 3 L) — 11,25 €\n"
        "2 × Croissant relleno de crema al cacao Hacendado"
        " (Paquete 9 ud. (375 g)) — 3,90 €\n"
        "Total: 15,15 €"
    )


def test_empty_basket_formats_to_empty_text():
    assert format_basket_list({}, OPTIONS) == ""
    assert basket_totals({}, OPTIONS) == (0, Decimal("0"))
    assert basket_summary_text({}, OPTIONS) == "🛒 0 productos · 0,00 €"


def test_orphan_ids_are_ignored():
    basket = {"busqueda-1-1": 1, "id-huerfano": 5}

    assert basket_totals(basket, OPTIONS) == (1, Decimal("11.25"))
    assert "id-huerfano" not in format_basket_list(basket, OPTIONS)
    assert basket_summary_text(basket, OPTIONS) == "🛒 1 producto · 11,25 €"


def test_summary_counts_units():
    basket = {"busqueda-1-1": 1, "busqueda-2-1": 2}

    assert basket_summary_text(basket, OPTIONS) == "🛒 3 productos · 15,15 €"
