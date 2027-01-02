"""Tests del formato en texto de la cesta (copiar/descargar y resumen)."""

from datetime import datetime
from decimal import Decimal

from basket_format import (
    basket_distinct_count,
    basket_totals,
    format_basket_list,
    format_basket_pdf,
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


def test_format_basket_list_looks_like_a_supermarket_ticket():
    basket = {"busqueda-1-1": 1, "busqueda-2-1": 2}

    ticket = format_basket_list(
        basket, OPTIONS, now=datetime(2027, 1, 1, 15, 5)
    )

    assert ticket == (
        "              groceries.ai\n"
        "            01/01/2027 15:05\n"
        "----------------------------------------\n"
        "1 × Aceite de oliva virgen extra\n"
        "    Hacendado\n"
        "    (Garrafa 3 L)                11,25 €\n"
        "2 × Croissant relleno de crema al cacao\n"
        "    Hacendado\n"
        "    (Paquete 9 ud. (375 g))       3,90 €\n"
        "----------------------------------------\n"
        "TOTAL                            15,15 €\n"
        "----------------------------------------\n"
        "        ¡Gracias! Que aproveche."
    )
    # Ninguna línea supera el ancho del ticket.
    assert all(len(line) <= 40 for line in ticket.splitlines())


def test_empty_basket_formats_to_empty_text():
    assert format_basket_list({}, OPTIONS) == ""
    assert basket_totals({}, OPTIONS) == (0, Decimal("0"))
    assert basket_distinct_count({}, OPTIONS) == 0


def test_orphan_ids_are_ignored():
    basket = {"busqueda-1-1": 1, "id-huerfano": 5}

    assert basket_totals(basket, OPTIONS) == (1, Decimal("11.25"))
    assert "id-huerfano" not in format_basket_list(basket, OPTIONS)
    assert basket_distinct_count(basket, OPTIONS) == 1


def test_badge_counts_distinct_products_not_units():
    # 2 unidades del mismo producto cuentan como 1 en el badge.
    assert basket_distinct_count({"busqueda-1-1": 2}, OPTIONS) == 1
    basket = {"busqueda-1-1": 1, "busqueda-2-1": 2}
    assert basket_distinct_count(basket, OPTIONS) == 2


def test_format_basket_pdf_is_a_supermarket_ticket():
    basket = {"busqueda-1-1": 1, "busqueda-2-1": 2}

    pdf = format_basket_pdf(basket, OPTIONS, now=datetime(2027, 1, 1, 15, 5))

    assert pdf.startswith(b"%PDF")
    assert pdf.rstrip().endswith(b"%%EOF")
    # Papel estrecho de ticket: 80 mm = 226,77 pt de ancho.
    assert b"/MediaBox [0 0 226.77 " in pdf
    # El contenido va sin comprimir y en WinAnsi (cp1252).
    text = pdf.decode("cp1252")
    assert "groceries.ai" in text
    assert "01/01/2027 15:05" in text
    assert "Aceite de oliva virgen extra" in text
    assert "Croissant relleno de crema al" in text
    assert "TOTAL" in text
    assert "15,15 €" in text
    assert "¡Gracias! Que aproveche." in text


def test_empty_basket_formats_to_empty_pdf():
    assert format_basket_pdf({}, OPTIONS) == b""
    assert format_basket_pdf({"id-huerfano": 3}, OPTIONS) == b""
