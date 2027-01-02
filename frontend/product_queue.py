"""Cola de productos para peticiones con varios productos.

El backend ya devuelve un resultado por producto pedido («leche y
huevos» → dos resultados), pero la interfaz aplanaba todas las
opciones y cortaba a 5 en total, así que el segundo producto podía
quedarse sin opciones. Aquí cada resultado se convierte en una
entrada de la cola y la interfaz muestra solo el producto actual:
al añadirlo (o saltarlo) se avanza al siguiente.

Lógica pura, sin Streamlit, para poder testearla directamente.
"""

from __future__ import annotations

MAX_OPTIONS_PER_PRODUCT = 5


def build_queue(results: list[dict], prefix: str) -> list[dict]:
    """Convierte los resultados del backend en entradas de la cola.

    Cada entrada conserva su etiqueta, su texto de búsqueda (para
    refinar ese producto por chat) y hasta 5 opciones propias. El
    prefijo hace únicos los ``option_id`` entre búsquedas: el backend
    numera desde 1 en cada petición y sin prefijo la segunda búsqueda
    pisaría la primera en la cesta.
    """
    queue = []
    for result in results:
        request_product = result.get("request_product") or {}
        label = (
            str(request_product.get("pseudo_name") or "").strip()
            or str(request_product.get("original_text") or "").strip()
            or "producto"
        )
        search_text = (
            str(request_product.get("original_text") or "").strip() or label
        )
        options = []
        for option in result.get("options") or []:
            option_data = dict(option)
            option_data["option_id"] = prefix + str(option_data["option_id"])
            options.append(option_data)
        queue.append(
            {
                "label": label,
                "search_text": search_text,
                "status": result.get("status"),
                "notice": result.get("notice"),
                "clarification_question": result.get("clarification_question"),
                "options": options[:MAX_OPTIONS_PER_PRODUCT],
            }
        )
    return queue


def progress_text(position: int, total: int, label: str) -> str:
    """«Producto 1 de 3: leche»."""
    return f"Producto {position} de {total}: {label}"


def entry_announcement(entry: dict, position: int, total: int) -> str:
    """Mensaje del asistente al llegar a un producto de la cola.

    No repite la cabecera «Producto X de Y: …»: esa se pinta una sola
    vez encima de los botones, junto a las opciones. El anuncio nombra
    el producto para que el avance se entienda en el historial.
    """
    lines = []
    if entry["options"]:
        if entry.get("notice"):
            lines.append(entry["notice"])
        if total > 1:
            lines.append(f"Elige una opción para «{entry['label']}»:")
        else:
            lines.append("Elige una opción:")
    else:
        clarification = entry.get("clarification_question")
        if clarification:
            lines.append(clarification)
        else:
            lines.append(
                f"No encontré coincidencias para «{entry['label']}» "
                "en el catálogo."
            )
        if total > 1:
            lines.append(
                "Puedes describirlo de otra forma en el chat o "
                "saltarlo con el botón «Saltar este producto»."
            )
    return "\n\n".join(lines)


def advance_queue(queue: list[dict]) -> list[dict]:
    """Quita el producto actual; el siguiente pasa a ser el actual."""
    return queue[1:]


def replace_current(queue: list[dict], entries: list[dict]) -> list[dict]:
    """Sustituye el producto actual por el resultado de refinarlo.

    El resto de la cola se conserva tal cual: refinar «leche» no debe
    perder los «huevos» que venían después.
    """
    if not queue:
        return entries
    return entries + queue[1:]
