"""La aclaración de selección es un mensaje fijo, no texto del modelo."""

from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_ambiguous_selection_shows_fixed_message_not_generated_question():
    option = {
        "option_id": "busqueda-1-producto-0-opcion-1",
        "product": {
            "categoria": "Huevos, leche y mantequilla",
            "subcategoria": "Leche y bebidas vegetales",
            "nombre": "Leche entera",
            "precio": 0.95,
            "precio_por_": 0.95,
            "unidades": None,
            "formato": "1 L",
            "es_pack": False,
            "numero_unidades_pack": None,
            "numero_subunidades_pack_por_unidad": None,
            "cantidad producto": 1.0,
            "medida_producto": "L",
        },
    }
    app = AppTest.from_file(APP_PATH)
    app.session_state["started"] = True
    app.session_state["messages"] = []
    app.session_state["pending_options"] = [option]
    app.session_state["pending_search_text"] = None
    app.session_state["selection_cache"] = {
        ("la de hacendado", (option["option_id"],)): SimpleNamespace(
            needs_clarification=True,
            selections=[],
            clarification_question="¿La del pack o el brik suelto?",
        )
    }
    app.run()
    assert not app.exception

    app.chat_input[0].set_value("la de Hacendado").run()

    assert not app.exception
    messages = [message["content"] for message in app.session_state["messages"]]
    assert "Selecciona la opción e indica unidades" in messages
    assert not any("pack o el brik" in message for message in messages)
    # Tras la aclaración las mismas opciones siguen visibles y pulsables:
    # si desaparecen, el usuario ya no puede tocar ninguna.
    assert app.session_state["pending_options"] == [option]
    option_keys = [
        button.key for button in app.button if button.key.startswith("option-")
    ]
    assert option_keys == [f"option-{option['option_id']}"]
