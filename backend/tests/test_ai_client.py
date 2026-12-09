"""Pruebas del proveedor mock usado por el flujo de compra."""

from groceries_backend.shopping.selection import interpretar_seleccion


def test_mock_selection_ignores_the_instruction_appended_to_the_prompt(
    monkeypatch,
):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    options = [
        {"option_id": "producto-1-opcion-1", "product": {}},
        {"option_id": "producto-1-opcion-2", "product": {}},
    ]

    result = interpretar_seleccion(
        "2",
        options,
        usar_ia_siempre=True,
    )

    assert result.needs_clarification is False
    assert result.selections[0].option_id == "producto-1-opcion-2"
    assert result.selections[0].sale_quantity == 1
