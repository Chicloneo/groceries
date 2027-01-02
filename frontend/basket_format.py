"""Formato de la cesta: ticket en texto y en PDF, y resumen.

Lógica pura, sin Streamlit, para poder testearla sin levantar la app.
El PDF se genera a mano (sin dependencias): papel estrecho tipo ticket
de supermercado, fuente Courier integrada en cualquier lector de PDF.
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


def basket_distinct_count(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
) -> int:
    """Productos distintos en la cesta (líneas, no unidades).

    Es el número del badge de la pastilla flotante: 2 unidades del
    mismo producto cuentan como 1. Los ids huérfanos no cuentan.
    """
    return sum(
        1
        for option_id, quantity in basket.items()
        if quantity > 0 and option_id in options_by_id
    )


# --- Ticket en PDF -------------------------------------------------------
# Papel de 80 mm de ancho, como los tickets térmicos de supermercado.
_PDF_PAGE_WIDTH = 226.77  # 80 mm en puntos (1 mm = 2,83465 pt)
_PDF_MARGIN = 14.0
# Courier es monoespaciada: cada carácter mide 0,6 × tamaño de fuente.
_PDF_CHAR_RATIO = 0.6
# Caracteres por línea con la fuente base de 8,5 pt.
_PDF_LINE_CHARS = 38


def _pdf_text_width(text: str, size: float) -> float:
    return len(text) * _PDF_CHAR_RATIO * size


def _pdf_escape(text: str) -> bytes:
    """Texto como cadena literal PDF en WinAnsi (cp1252: €, ¡, ×, tildes)."""
    raw = text.encode("cp1252", errors="replace")
    return (
        raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
    )


def _barcode_code(now: datetime, total: Decimal) -> str:
    """Código decorativo de 13 dígitos derivado de fecha y total."""
    cents = int((total * 100).to_integral_value())
    seed = now.strftime("%d%m%y%H%M") + f"{cents:06d}"
    return seed[-13:].rjust(13, "0")


def format_basket_pdf(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
    now: datetime | None = None,
) -> bytes:
    """Ticket de supermercado en PDF (80 mm), listo para descargar.

    Devuelve ``b""`` si la cesta está vacía, igual que el ticket en texto.
    """
    lines = _basket_lines(basket, options_by_id)
    if not lines:
        return b""
    if now is None:
        now = datetime.now(ZoneInfo("Europe/Madrid"))
    _, total = basket_totals(basket, options_by_id)

    # Elementos del ticket de arriba abajo:
    # ("text", texto, negrita, tamaño, alineación, alto)
    # ("price", izquierda, precio, negrita, tamaño, alto)
    # ("separator", alto) / ("gap", alto) / ("barcode", código, alto)
    elements: list[tuple] = [
        ("text", "groceries.ai", True, 15.0, "center", 20.0),
        ("text", "Tu compra, en una conversación", False, 7.5, "center", 11.0),
        ("text", now.strftime("%d/%m/%Y %H:%M"), False, 8.5, "center", 13.0),
        ("separator", 8.0),
    ]
    for quantity, product, subtotal in lines:
        for wrapped in textwrap.wrap(
            f"{quantity} × {product['nombre']}",
            width=_PDF_LINE_CHARS,
            subsequent_indent="    ",
        ):
            elements.append(("text", wrapped, False, 8.5, "left", 11.0))
        formato = f"    ({product['formato']})"
        price = format_euros(subtotal)
        if len(formato) + 1 + len(price) <= _PDF_LINE_CHARS:
            elements.append(("price", formato, price, False, 8.5, 11.0))
        else:
            for wrapped in textwrap.wrap(
                formato,
                width=_PDF_LINE_CHARS,
                subsequent_indent="    ",
            ):
                elements.append(("text", wrapped, False, 8.5, "left", 11.0))
            elements.append(("price", "", price, False, 8.5, 11.0))
        elements.append(("gap", 4.0))
    elements.extend(
        [
            ("separator", 8.0),
            ("price", "TOTAL", format_euros(total), True, 11.0, 15.0),
            ("separator", 8.0),
            ("text", "¡Gracias por tu compra!", False, 8.5, "center", 13.0),
            ("gap", 4.0),
            ("barcode", _barcode_code(now, total), 34.0),
        ]
    )

    padding = 16.0
    page_height = padding * 2 + sum(element[-1] for element in elements)

    ops: list[bytes] = []
    # Fondo blanco de papel.
    ops.append(
        f"1 1 1 rg 0 0 {_PDF_PAGE_WIDTH:.2f} {page_height:.2f} re f".encode()
    )
    ops.append(b"0 0 0 rg 0 0 0 RG")

    def draw_text(text: str, bold: bool, size: float, x: float, y: float):
        font = "F2" if bold else "F1"
        ops.append(
            b"BT /" + font.encode() + f" {size:.1f} Tf ".encode()
            + f"{x:.2f} {y:.2f} Td (".encode()
            + _pdf_escape(text)
            + b") Tj ET"
        )

    cursor = padding  # distancia desde el borde superior
    for element in elements:
        kind, height = element[0], element[-1]
        # Línea base: el texto se apoya cerca del final de su franja.
        baseline = page_height - cursor - height + 3.0
        if kind == "text":
            _, text, bold, size, align, _ = element
            width = _pdf_text_width(text, size)
            if align == "center":
                x = (_PDF_PAGE_WIDTH - width) / 2
            elif align == "right":
                x = _PDF_PAGE_WIDTH - _PDF_MARGIN - width
            else:
                x = _PDF_MARGIN
            draw_text(text, bold, size, x, baseline)
        elif kind == "price":
            _, left, price, bold, size, _ = element
            if left:
                draw_text(left, bold, size, _PDF_MARGIN, baseline)
            x = _PDF_PAGE_WIDTH - _PDF_MARGIN - _pdf_text_width(price, size)
            draw_text(price, bold, size, x, baseline)
        elif kind == "separator":
            y = page_height - cursor - height / 2
            ops.append(
                f"[3 3] 0 d 0.7 w {_PDF_MARGIN:.2f} {y:.2f} m "
                f"{_PDF_PAGE_WIDTH - _PDF_MARGIN:.2f} {y:.2f} l S [] 0 d".encode()
            )
        elif kind == "barcode":
            code = element[1]
            bar_height = 24.0
            bar_top = page_height - cursor
            # Barras decorativas deterministas a partir de los dígitos.
            widths = [1 + (int(digit) % 3) for digit in code * 4]
            total_units = sum(widths) + len(widths) - 1
            unit = 120.0 / total_units
            x = (_PDF_PAGE_WIDTH - 120.0) / 2
            for index, bar_units in enumerate(widths):
                bar_width = bar_units * unit
                if index % 2 == 0:
                    ops.append(
                        f"{x:.2f} {bar_top - bar_height:.2f} "
                        f"{bar_width:.2f} {bar_height:.2f} re f".encode()
                    )
                x += bar_width + unit
            draw_text(
                code,
                False,
                7.0,
                (_PDF_PAGE_WIDTH - _pdf_text_width(code, 7.0)) / 2,
                bar_top - bar_height - 9.0,
            )
        cursor += height

    content = b"\n".join(ops)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            f"<< /Type /Page /Parent 2 0 R "
            f"/MediaBox [0 0 {_PDF_PAGE_WIDTH:.2f} {page_height:.2f}] "
            f"/Contents 4 0 R /Resources << /Font "
            f"<< /F1 5 0 R /F2 6 0 R >> >> >>"
        ).encode(),
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n"
        + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier "
        b"/Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold "
        b"/Encoding /WinAnsiEncoding >>",
    ]

    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_start = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n".encode()
    pdf += b"0000000000 65535 f \n"
    for offset in offsets:
        pdf += f"{offset:010d} 00000 n \n".encode()
    pdf += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n"
    ).encode()
    return bytes(pdf)
