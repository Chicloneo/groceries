"""Formato en texto de la cesta: ticket para copiar/descargar y resumen.

Lógica pura, sin Streamlit, para poder testearla sin levantar la app.
"""

import textwrap
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

# Ancho del ticket en caracteres (texto monoespaciado).
TICKET_WIDTH = 40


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


def _price_line(left: str, price: str) -> str:
    """Texto a la izquierda y precio alineado a la derecha del ticket."""
    if len(left) + 1 + len(price) <= TICKET_WIDTH:
        return left + price.rjust(TICKET_WIDTH - len(left))
    return f"{left}\n{price.rjust(TICKET_WIDTH)}"


def format_basket_list(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
    now: datetime | None = None,
) -> str:
    """Ticket de supermercado en texto monoespaciado, para copiar/descargar."""
    lines = _basket_lines(basket, options_by_id)
    if not lines:
        return ""

    if now is None:
        now = datetime.now(ZoneInfo("Europe/Madrid"))

    separator = "-" * TICKET_WIDTH
    text_lines = [
        "groceries.ai".center(TICKET_WIDTH).rstrip(),
        now.strftime("%d/%m/%Y %H:%M").center(TICKET_WIDTH).rstrip(),
        separator,
    ]
    for quantity, product, subtotal in lines:
        text_lines.extend(
            textwrap.wrap(
                f"{quantity} × {product['nombre']}",
                width=TICKET_WIDTH,
                subsequent_indent="    ",
            )
        )
        text_lines.append(
            _price_line(
                f"    ({product['formato']})",
                format_euros(subtotal),
            )
        )
    _, total = basket_totals(basket, options_by_id)
    text_lines.extend(
        [
            separator,
            _price_line("TOTAL", format_euros(total)),
            separator,
            "¡Gracias por tu compra!".center(TICKET_WIDTH).rstrip(),
        ]
    )
    return "\n".join(text_lines)


def basket_summary_text(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
) -> str:
    """Resumen de una línea: ``🛒 3 productos · 13,20 €``."""
    units, total = basket_totals(basket, options_by_id)
    product_label = "producto" if units == 1 else "productos"
    return f"🛒 {units} {product_label} · {format_euros(total)}"
