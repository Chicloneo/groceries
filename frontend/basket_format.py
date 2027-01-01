"""Formato en texto de la cesta: lista para copiar/descargar y resumen.

Lógica pura, sin Streamlit, para poder testearla sin levantar la app.
"""

from decimal import Decimal


def format_euros(amount: Decimal | float | int | str) -> str:
    """Importe en euros con coma decimal: ``13,20 €``."""
    return f"{Decimal(str(amount)):.2f} €".replace(".", ",")


def _basket_lines(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
) -> list[tuple[int, dict, Decimal]]:
    """Líneas válidas de la cesta: (cantidad, producto, subtotal).

    Los ids huérfanos (sin opción asociada) se ignoran, igual que al
    pintar la cesta y calcular el total.
    """
    lines = []
    for option_id, quantity in basket.items():
        option = options_by_id.get(option_id)
        if option is None:
            continue
        product = option["product"]
        subtotal = Decimal(str(product["precio"])) * quantity
        lines.append((quantity, product, subtotal))
    return lines


def basket_totals(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
) -> tuple[int, Decimal]:
    """Unidades totales y total estimado de la cesta."""
    lines = _basket_lines(basket, options_by_id)
    units = sum(quantity for quantity, _, _ in lines)
    total = sum((subtotal for _, _, subtotal in lines), Decimal("0"))
    return units, total


def format_basket_list(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
) -> str:
    """Lista de la compra en texto claro, lista para copiar o descargar."""
    lines = _basket_lines(basket, options_by_id)
    if not lines:
        return ""

    text_lines = ["Lista de la compra"]
    for quantity, product, subtotal in lines:
        text_lines.append(
            f"{quantity} × {product['nombre']} ({product['formato']})"
            f" — {format_euros(subtotal)}"
        )
    _, total = basket_totals(basket, options_by_id)
    text_lines.append(f"Total: {format_euros(total)}")
    return "\n".join(text_lines)


def basket_summary_text(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
) -> str:
    """Resumen de una línea: ``🛒 3 productos · 13,20 €``."""
    units, total = basket_totals(basket, options_by_id)
    product_label = "producto" if units == 1 else "productos"
    return f"🛒 {units} {product_label} · {format_euros(total)}"
