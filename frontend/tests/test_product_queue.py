"""Tests de la cola multiproducto («leche y huevos» uno a uno)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

import product_queue

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def _option(option_id, nombre, precio=1.0):
    return {
        "option_id": option_id,
        "product": {
            "categoria": "Huevos, leche y mantequilla",
            "subcategoria": "Leche y bebidas vegetales",
            "nombre": nombre,
            "precio": precio,
            "precio_por_": precio,
            "unidades": None,
            "formato": "1 L",
            "es_pack": False,
            "numero_unidades_pack": None,
            "numero_subunidades_pack_por_unidad": None,
            "cantidad producto": 1.0,
            "medida_producto": "L",
        },
    }


def _result(label, options, status="options"):
    return {
        "request_product": {
            "original_text": label,
            "pseudo_name": label,
            "search_terms": [label],
            "requested_quantity": None,
            "requested_unit": None,
            "features": [],
            "categoria": None,
            "subcategoria": None,
        },
        "status": status,
        "match_count": len(options),
        "clarification_question": None,
        "notice": None,
        "options": options,
    }


def test_build_queue_keeps_up_to_five_options_per_product():
    leche = _result(
        "leche",
        [_option(f"producto-0-opcion-{i}", f"Leche {i}") for i in range(1, 8)],
    )
    huevos = _result(
        "huevos",
        [_option(f"producto-1-opcion-{i}", f"Huevos {i}") for i in range(1, 4)],
    )

    queue = product_queue.build_queue([leche, huevos], prefix="busqueda-1-")

    # Antes se aplanaba todo y se cortaba a 5 en total: los huevos
    # se quedaban sin opciones. Ahora cada producto tiene las suyas.
    assert [entry["label"] for entry in queue] == ["leche", "huevos"]
    assert len(queue[0]["options"]) == 5
    assert len(queue[1]["options"]) == 3
    assert queue[1]["options"][0]["option_id"] == "busqueda-1-producto-1-opcion-1"


def test_build_queue_keeps_product_without_options():
    queue = product_queue.build_queue(
        [_result("unicornio", [], status="no_matches")],
        prefix="busqueda-1-",
    )

    assert queue[0]["options"] == []
    announcement = product_queue.entry_announcement(queue[0], position=1, total=2)
    # La cabecera «Producto 1 de 2» vive encima de los botones; el
    # anuncio no la repite (salía duplicada en el móvil).
    assert "Producto 1 de 2" not in announcement
    assert "no aparece en ninguna estantería del supermercado" in announcement
    assert "Saltar este producto" in announcement


def test_advance_and_replace_current_preserve_the_rest_of_the_queue():
    queue = product_queue.build_queue(
        [
            _result("leche", [_option("producto-0-opcion-1", "Leche")]),
            _result("huevos", [_option("producto-1-opcion-1", "Huevos")]),
            _result("pan", [_option("producto-2-opcion-1", "Pan")]),
        ],
        prefix="busqueda-1-",
    )

    refined = product_queue.build_queue(
        [_result("leche semidesnatada", [_option("producto-0-opcion-1", "Semi")])],
        prefix="busqueda-2-",
    )
    queue = product_queue.replace_current(queue, refined)
    assert [entry["label"] for entry in queue] == [
        "leche semidesnatada",
        "huevos",
        "pan",
    ]

    queue = product_queue.advance_queue(queue)
    assert [entry["label"] for entry in queue] == ["huevos", "pan"]
    assert product_queue.progress_text(2, 3, "huevos") == "Producto 2 de 3: huevos"


def _app_with_queue(entries):
    """AppTest con una cola ya montada, como tras buscar «leche y huevos»."""
    app = AppTest.from_file(APP_PATH)
    app.session_state["started"] = True
    app.session_state["messages"] = [
        {"role": "user", "content": "leche y huevos"},
        {"role": "assistant", "content": "Vamos uno a uno."},
    ]
    app.session_state["pending_queue"] = entries
    app.session_state["queue_total"] = len(entries)
    app.session_state["queue_position"] = 1
    app.session_state["pending_options"] = entries[0]["options"]
    app.session_state["pending_search_text"] = entries[0]["search_text"]
    return app.run()


def _two_product_queue():
    return product_queue.build_queue(
        [
            _result(
                "leche",
                [
                    _option("producto-0-opcion-1", "Leche entera", 0.95),
                    _option("producto-0-opcion-2", "Leche semi", 0.90),
                ],
            ),
            _result(
                "huevos",
                [_option("producto-1-opcion-1", "Huevos camperos", 2.50)],
            ),
        ],
        prefix="busqueda-1-",
    )


def test_adding_current_product_advances_to_the_next_one():
    app = _app_with_queue(_two_product_queue())
    assert not app.exception

    # Solo se ven las opciones de la leche, con su progreso.
    option_keys = [button.key for button in app.button if button.key.startswith("option-")]
    assert option_keys == [
        "option-busqueda-1-producto-0-opcion-1",
        "option-busqueda-1-producto-0-opcion-2",
    ]
    # La cabecera de progreso sale una sola vez, encima de las opciones.
    headers = [md.value for md in app.markdown if "Producto 1 de 2: leche" in md.value]
    assert len(headers) == 1

    app.button(key="option-busqueda-1-producto-0-opcion-1").click().run()
    app.button(key="confirm-option").click().run()
    assert not app.exception

    assert app.session_state["basket"] == {"busqueda-1-producto-0-opcion-1": 1}
    assert app.session_state["queue_position"] == 2
    pending = app.session_state["pending_options"]
    assert [option["product"]["nombre"] for option in pending] == ["Huevos camperos"]
    messages = [message["content"] for message in app.session_state["messages"]]
    # El avance se anuncia nombrando el producto, sin repetir la
    # cabecera «Producto 2 de 2» (esa va encima de los botones).
    assert any("Para «huevos», ¿cuál te llevas?" in message for message in messages)
    assert not any("Producto 2 de 2" in message for message in messages)
    headers = [md.value for md in app.markdown if "Producto 2 de 2: huevos" in md.value]
    assert len(headers) == 1


def test_skip_button_advances_without_adding():
    app = _app_with_queue(_two_product_queue())

    app.button(key="skip-current-product").click().run()
    assert not app.exception

    assert app.session_state["basket"] == {}
    assert app.session_state["queue_position"] == 2
    pending = app.session_state["pending_options"]
    assert [option["product"]["nombre"] for option in pending] == ["Huevos camperos"]
    messages = [message["content"] for message in app.session_state["messages"]]
    assert any("«leche» se queda en la estantería" in message for message in messages)


def test_product_without_options_can_be_skipped():
    queue = product_queue.build_queue(
        [
            _result("unicornio", [], status="no_matches"),
            _result("huevos", [_option("producto-1-opcion-1", "Huevos camperos")]),
        ],
        prefix="busqueda-1-",
    )
    app = _app_with_queue(queue)
    assert not app.exception
    assert app.session_state["pending_options"] == []

    app.button(key="skip-current-product").click().run()
    assert not app.exception

    pending = app.session_state["pending_options"]
    assert [option["product"]["nombre"] for option in pending] == ["Huevos camperos"]


def test_single_product_flow_has_no_progress_or_skip():
    queue = product_queue.build_queue(
        [_result("leche", [_option("producto-0-opcion-1", "Leche entera", 0.95)])],
        prefix="busqueda-1-",
    )
    app = _app_with_queue(queue)
    assert not app.exception

    assert not any("Producto 1 de 1" in md.value for md in app.markdown)
    assert not any(button.key == "skip-current-product" for button in app.button)

    app.button(key="option-busqueda-1-producto-0-opcion-1").click().run()
    app.button(key="confirm-option").click().run()
    assert not app.exception

    assert app.session_state["basket"] == {"busqueda-1-producto-0-opcion-1": 1}
    assert app.session_state["pending_options"] == []
    assert app.session_state["queue_total"] == 0
    messages = [message["content"] for message in app.session_state["messages"]]
    assert not any("Lista repasada de principio a fin" in message for message in messages)


def test_basket_pill_badge_counts_distinct_products():
    app = _app_with_queue(_two_product_queue())
    leche = _option("busqueda-1-producto-0-opcion-1", "Leche entera", 0.95)
    huevos = _option("busqueda-1-producto-1-opcion-1", "Huevos camperos", 2.50)
    app.session_state["basket"] = {
        "busqueda-1-producto-0-opcion-1": 2,
        "busqueda-1-producto-1-opcion-1": 1,
    }
    app.session_state["options_by_id"] = {
        "busqueda-1-producto-0-opcion-1": leche,
        "busqueda-1-producto-1-opcion-1": huevos,
    }
    app.run()
    assert not app.exception

    pill = [md.value for md in app.markdown if 'class="basket-pill"' in md.value]
    assert pill and ">2</span>" in pill[0]
    assert "4,40 €" in pill[0]


def test_finishing_the_queue_clears_the_state():
    app = _app_with_queue(_two_product_queue())

    app.button(key="skip-current-product").click().run()
    app.button(key="skip-current-product").click().run()
    assert not app.exception

    assert app.session_state["pending_queue"] == []
    assert app.session_state["pending_options"] == []
    assert app.session_state["queue_total"] == 0
    messages = [message["content"] for message in app.session_state["messages"]]
    assert any("Lista repasada de principio a fin" in message for message in messages)


def test_announcement_does_not_repeat_the_progress_header():
    queue = _two_product_queue()
    announcement = product_queue.entry_announcement(queue[0], position=1, total=2)
    assert "Producto 1 de 2" not in announcement
    assert "Para «leche», ¿cuál te llevas?" in announcement
