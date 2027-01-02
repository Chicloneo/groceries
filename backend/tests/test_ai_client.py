"""Pruebas del proveedor mock usado por el flujo de compra."""

from groceries_backend.shopping.selection import interpretar_seleccion


def test_numeric_selection_resolves_without_ai(
    monkeypatch,
):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    options = [
        {"option_id": "producto-1-opcion-1", "product": {}},
        {"option_id": "producto-1-opcion-2", "product": {}},
    ]

    result = interpretar_seleccion("2", options)

    assert result.needs_clarification is False
    assert result.selections[0].option_id == "producto-1-opcion-2"
    assert result.selections[0].sale_quantity == 1


def test_ambiguous_selection_uses_fixed_clarification_message(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    options = [
        {"option_id": "producto-1-opcion-1", "product": {}},
        {"option_id": "producto-1-opcion-2", "product": {}},
    ]

    result = interpretar_seleccion("la de Hacendado", options)

    assert result.needs_clarification is True
    assert result.clarification_question == "Selecciona la opción e indica unidades"


def test_generated_clarification_question_is_replaced_by_fixed_message(monkeypatch):
    from groceries_backend.shopping import selection
    from groceries_backend.shopping.contracts import SelectionRequest

    monkeypatch.setattr(
        selection,
        "_structured_chat",
        lambda *args, **kwargs: SelectionRequest(
            selections=[],
            needs_clarification=True,
            clarification_question="¿La del pack o el brik suelto?",
        ),
    )
    options = [{"option_id": "producto-1-opcion-1", "product": {}}]

    result = interpretar_seleccion("la de Hacendado", options)

    assert result.clarification_question == "Selecciona la opción e indica unidades"
