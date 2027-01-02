"""Selecciona el proveedor de IA usado por el proyecto."""

from __future__ import annotations

import json
import re
from typing import TypeVar

from pydantic import BaseModel

from .config import get_provider_name
from .groq import _structured_chat as groq_structured_chat

ResponseT = TypeVar("ResponseT", bound=BaseModel)


def _mock_shopping_request(text: str, response_model: type[ResponseT]) -> ResponseT:
    from .shopping.contracts import Producto, _ShoppingRequestPayload

    if text.strip().casefold() in {"", "nada", "ninguno"}:
        return _ShoppingRequestPayload(products=[])

    original_text = text.strip()
    product = Producto(
        original_text=original_text,
        pseudo_name=original_text,
        search_terms=[original_text],
        requested_quantity=None,
        requested_unit=None,
        features=[],
        categoria=None,
        subcategoria=None,
    )
    return _ShoppingRequestPayload(products=[product])


def _mock_selection(text: str, response_model: type[ResponseT]) -> ResponseT:
    from .shopping.contracts import (
        SELECTION_CLARIFICATION_MESSAGE,
        ProductSelection,
        SelectionRequest,
    )

    answer_text = text
    if "Respuesta del usuario:" in text:
        answer_text = text.split("Respuesta del usuario:", 1)[1]
    answer_text = answer_text.split("\n\nIndicación inequívoca:", 1)[0]
    answer = answer_text.strip()

    try:
        options_text = text.split("Opciones disponibles:\n", 1)[1]
        options_text = options_text.split("\n\nRespuesta del usuario:", 1)[0]
        options = json.loads(options_text)
    except IndexError, json.JSONDecodeError:
        options = []

    if answer.isdigit():
        position = int(answer)
        if 1 <= position <= len(options):
            return SelectionRequest(
                selections=[
                    ProductSelection(
                        option_id=options[position - 1]["option_id"],
                        sale_quantity=1,
                    )
                ],
                needs_clarification=False,
                clarification_question=None,
            )
        return SelectionRequest(
            selections=[],
            needs_clarification=True,
            clarification_question=SELECTION_CLARIFICATION_MESSAGE,
        )

    quantity_match = re.search(
        r"\b(\d+)\b.*\b(?:opci[oó]n|opcion)\s*(\d+)\b",
        answer,
        re.IGNORECASE,
    )
    if not quantity_match:
        option_match = re.search(
            r"\b(?:opci[oó]n|opcion)\s*(\d+)\b",
            answer,
            re.IGNORECASE,
        )
        if not option_match:
            return SelectionRequest(
                selections=[],
                needs_clarification=True,
                clarification_question=SELECTION_CLARIFICATION_MESSAGE,
            )
        quantity = 1
        position = int(option_match.group(1))
    else:
        quantity = int(quantity_match.group(1))
        position = int(quantity_match.group(2))

    if not 1 <= position <= len(options):
        return SelectionRequest(
            selections=[],
            needs_clarification=True,
            clarification_question=SELECTION_CLARIFICATION_MESSAGE,
        )

    return SelectionRequest(
        selections=[
            ProductSelection(
                option_id=options[position - 1]["option_id"],
                sale_quantity=quantity,
            )
        ],
        needs_clarification=False,
        clarification_question=None,
    )


def structured_chat(
    text: str,
    system_prompt: str,
    response_model: type[ResponseT],
) -> ResponseT:
    provider = get_provider_name()

    if provider == "mock":
        if response_model.__name__ == "SelectionRequest":
            return _mock_selection(text, response_model)
        if response_model.__name__ == "_ShoppingRequestPayload":
            return _mock_shopping_request(text, response_model)
        raise ValueError(
            f"El proveedor mock no admite el modelo {response_model.__name__}"
        )

    if provider == "groq":
        return groq_structured_chat(text, system_prompt, response_model)

    raise ValueError(f"AI_PROVIDER debe ser 'mock' o 'groq', recibido: {provider}")
