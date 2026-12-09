"""Pruebas de los comandos accesibles desde terminal."""

import pandas as pd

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

    exit_code = cli.main(["buy", "leche entera", "--category", "Lácteos"])

    assert exit_code == 0
    assert received_state == {
        "peticion_usuario": "leche entera",
        "categoria_seleccionada": "Lácteos",
        "subcategoria_seleccionada": None,
    }
    assert capsys.readouterr().out.strip() == "He encontrado productos en el catálogo."


def test_classify_command_loads_model_and_prints_predictions(
    monkeypatch,
    capsys,
):
    calls = {}
    predictions = pd.DataFrame(
        [
            {
                "nombre": "leche",
                "categoria": "Lácteos",
                "confianza_categoria": 0.9,
                "subcategoria": "Leche",
                "confianza_subcategoria": 0.8,
            }
        ]
    )

    class FakeClassifier:
        @staticmethod
        def load(model_path):
            calls["model_path"] = model_path
            return FakeClassifier()

        def predict(self, names, top_k):
            calls["names"] = names
            calls["top_k"] = top_k
            return predictions

    monkeypatch.setattr(cli, "ProductClassifier", FakeClassifier)

    exit_code = cli.main(["classify", "leche", "--top-k", "2"])

    assert exit_code == 0
    assert calls["model_path"] == cli.DEFAULT_MODEL_PATH
    assert calls["names"] == ["leche"]
    assert calls["top_k"] == 2
    assert "Lácteos" in capsys.readouterr().out


def test_classify_command_rejects_non_positive_top_k(capsys):
    exit_code = cli.main(["classify", "leche", "--top-k", "0"])

    assert exit_code == 2
    assert "--top-k debe ser al menos 1." in capsys.readouterr().err


def test_train_classifier_command_forwards_arguments(monkeypatch):
    received_arguments = []
    monkeypatch.setattr(
        cli,
        "train_classifier_main",
        lambda arguments: received_arguments.extend(arguments) or 0,
    )

    exit_code = cli.main(
        ["train-classifier", "--random-state", "9", "--test-size", "0.3"]
    )

    assert exit_code == 0
    assert received_arguments == ["--random-state", "9", "--test-size", "0.3"]
