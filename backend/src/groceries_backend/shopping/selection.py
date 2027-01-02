import json
import re

from ..ai_client import structured_chat as _structured_chat
from ..groq import _call_with_retries
from .contracts import (
    SELECTION_CLARIFICATION_MESSAGE,
    ProductSelection,
    SelectionRequest,
)

SELECTION_PROMPT = """\
Interpreta qué opciones eligió el usuario y cuántas unidades comerciales quiere.
Devuelve exclusivamente JSON con este formato:
{
  "selections": [
    {"option_id": "producto-1-opcion-1", "sale_quantity": 2}
  ],
  "needs_clarification": false,
  "clarification_question": null
}

Usa solo option_id que aparezcan en las opciones proporcionadas.
sale_quantity cuenta unidades comerciales: botellas, cajas, paquetes o unidades.
Si solo menciona una opción sin cantidad, sale_quantity es 1.
No inventes precios ni totales.
Si necesitas aclaración, marca needs_clarification como true y deja
clarification_question en null: la interfaz muestra un mensaje fijo.
"""


_SELECTION_PATTERNS = (
    # «2 unidades de la 3» / «quiero 2 de la opción 3»
    re.compile(
        r"^(?:quiero\s+)?(?P<quantity>\d+)\s*(?:unidades?|uds?\.?)?\s+"
        r"de\s+(?:la\s+)?(?:opci[oó]n\s+)?(?P<position>\d+)$",
        re.IGNORECASE,
    ),
    # «la 3, cantidad 2» / «opción 3 x2»
    re.compile(
        r"^(?:la\s+|el\s+)?(?:opci[oó]n\s+)?(?P<position>\d+)"
        r"(?:\s*[,x]\s*(?:cantidad\s+)?|\s+cantidad\s+)(?P<quantity>\d+)$",
        re.IGNORECASE,
    ),
    # «3» / «la 3» / «opción 3»
    re.compile(
        r"^(?:la\s+|el\s+)?(?:opci[oó]n\s+)?(?P<position>\d+)$",
        re.IGNORECASE,
    ),
)


def _parse_deterministic_selection(
    texto: str,
    opciones: list[dict],
) -> SelectionRequest | None:
    """Resuelve sin IA las elecciones inequívocas por número.

    Es conservador a propósito: si el texto no encaja limpiamente en un
    patrón conocido («la de Hacendado», «la más barata»), devuelve None y
    la interpretación pasa al proveedor de IA.
    """
    normalized = " ".join(texto.strip().strip(".!¡").split())
    for pattern in _SELECTION_PATTERNS:
        match = pattern.match(normalized)
        if match is None:
            continue
        position = int(match.group("position"))
        quantity = int(match.groupdict().get("quantity") or 1)
        if not 1 <= position <= len(opciones) or quantity < 1:
            return None
        return SelectionRequest(
            selections=[
                ProductSelection(
                    option_id=opciones[position - 1]["option_id"],
                    sale_quantity=quantity,
                )
            ],
            needs_clarification=False,
            clarification_question=None,
        )
    return None


def interpretar_seleccion(
    texto: str,
    opciones: list[dict],
) -> SelectionRequest:
    """Interpreta la elección del usuario entre las opciones mostradas."""
    if not opciones:
        return SelectionRequest(
            selections=[],
            needs_clarification=True,
            clarification_question=(
                "Ahora mismo no hay nada esperando elección. "
                "Pídeme un producto y nos ponemos."
            ),
        )

    # Lo inequívoco se resuelve en Python siempre: enviar «3» al modelo solo
    # añade latencia y la posibilidad de que pida una aclaración innecesaria.
    deterministic = _parse_deterministic_selection(texto, opciones)
    if deterministic is not None:
        return deterministic

    opciones_json = json.dumps(
        [
            {
                "position": position,
                **opcion,
            }
            for position, opcion in enumerate(opciones, start=1)
        ],
        ensure_ascii=False,
    )
    prompt = (
        f"Opciones disponibles:\n{opciones_json}\n\nRespuesta del usuario:\n{texto}"
    )
    result = _call_with_retries(
        lambda: _structured_chat(
            prompt,
            SELECTION_PROMPT,
            SelectionRequest,
        )
    )

    valid_ids = {opcion["option_id"] for opcion in opciones}
    if any(seleccion.option_id not in valid_ids for seleccion in result.selections):
        return SelectionRequest(
            selections=[],
            needs_clarification=True,
            clarification_question=SELECTION_CLARIFICATION_MESSAGE,
        )

    if not result.selections and not result.needs_clarification:
        return SelectionRequest(
            selections=[],
            needs_clarification=True,
            clarification_question=SELECTION_CLARIFICATION_MESSAGE,
        )

    cantidades: dict[str, int] = {}
    for seleccion in result.selections:
        cantidades[seleccion.option_id] = (
            cantidades.get(seleccion.option_id, 0) + seleccion.sale_quantity
        )

    return SelectionRequest(
        selections=[
            ProductSelection(option_id=option_id, sale_quantity=cantidad)
            for option_id, cantidad in cantidades.items()
        ],
        needs_clarification=result.needs_clarification,
        # El mensaje de aclaración es fijo: nunca se muestra texto
        # generado por el modelo.
        clarification_question=(
            SELECTION_CLARIFICATION_MESSAGE
            if result.needs_clarification
            else None
        ),
    )
