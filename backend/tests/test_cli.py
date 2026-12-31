"""Pruebas de los comandos accesibles desde terminal."""

from groceries_backend import cli


def test_buy_command_runs_the_shopping_flow_without_streamlit(
    monkeypatch,
    capsys,
):
    received_state = {}

    def fake_invoke(state):
        received_state.update(state)
        return {"respuesta_final": "He encontrado productos en el catálogo."}

    monkeypatch.setattr(cli.shopping_graph, "invoke", fake_invoke)

    exit_code = cli.main(["buy", "leche entera", "--category", "Huevos, leche y mantequilla"])

    assert exit_code == 0
    assert received_state == {
        "peticion_usuario": "leche entera",
        "categoria_seleccionada": "Huevos, leche y mantequilla",
        "subcategoria_seleccionada": None,
    }
    assert capsys.readouterr().out.strip() == "He encontrado productos en el catálogo."
