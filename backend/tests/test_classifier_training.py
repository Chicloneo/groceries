"""Pruebas del entrenamiento reproducible y del modelo guardado."""

import json

import pandas as pd
import pytest

from groceries_backend.classifier.classifier import ProductClassifier
from groceries_backend.classifier.training import (
    main,
    prepare_training_data,
    split_training_data,
    train_classifier,
)


def test_prepare_training_data_keeps_most_common_product_label():
    rows = [
        {"nombre": "Leche 1 L", "categoria": "Lácteos", "subcategoria": "Leche"},
        {"nombre": "Leche 1 L", "categoria": "Lácteos", "subcategoria": "Leche"},
        {"nombre": "Leche 1 L", "categoria": "Bebidas", "subcategoria": "Otras"},
    ]
    frame = pd.DataFrame(rows)

    prepared = prepare_training_data(frame)

    assert len(prepared) == 1
    assert prepared.iloc[0]["categoria"] == "Lácteos"
    assert prepared.iloc[0]["subcategoria"] == "Leche"


def test_split_training_data_repeats_same_rows_for_same_seed(product_training_frame):
    train_first, test_first = split_training_data(
        product_training_frame,
        test_size=0.25,
        random_state=42,
    )
    train_second, test_second = split_training_data(
        product_training_frame,
        test_size=0.25,
        random_state=42,
    )

    pd.testing.assert_frame_equal(train_first, train_second)
    pd.testing.assert_frame_equal(test_first, test_second)
    assert set(train_first["nombre"]).isdisjoint(test_first["nombre"])


def test_split_training_data_keeps_single_product_subcategory_in_training(
    product_training_frame,
):
    rare_product = {
        "nombre": "Tomate pera",
        "categoria": "Frutas y verduras",
        "subcategoria": "Tomate",
    }
    frame = pd.concat(
        [product_training_frame, pd.DataFrame([rare_product])],
        ignore_index=True,
    )

    train_frame, test_frame = split_training_data(
        frame,
        test_size=0.25,
        random_state=42,
    )

    assert "Tomate" in set(train_frame["subcategoria"])
    assert "Tomate" not in set(test_frame["subcategoria"])


def test_split_training_data_reports_when_all_subcategories_are_singletons():
    frame = pd.DataFrame(
        [
            {"nombre": "Tomate pera", "categoria": "Verduras", "subcategoria": "Tomate"},
            {"nombre": "Pepino", "categoria": "Verduras", "subcategoria": "Pepino"},
        ]
    )

    with pytest.raises(ValueError, match="No hay subcategorías con dos o más"):
        split_training_data(frame)


def test_train_classifier_repeats_metrics_and_singleton_report_for_same_seed(
    product_training_frame,
):
    rare_product = {
        "nombre": "Tomate pera",
        "categoria": "Frutas y verduras",
        "subcategoria": "Tomate",
    }
    frame = pd.concat(
        [product_training_frame, pd.DataFrame([rare_product])],
        ignore_index=True,
    )

    first_classifier = train_classifier(
        frame,
        test_size=0.25,
        random_state=42,
    )
    second_classifier = train_classifier(
        frame,
        test_size=0.25,
        random_state=42,
    )

    assert first_classifier.metrics == second_classifier.metrics
    assert first_classifier.training_only_subcategories == ["Tomate"]
    assert (
        first_classifier.training_only_subcategories
        == second_classifier.training_only_subcategories
    )


@pytest.mark.integration
def test_training_cli_saves_model_manifest_and_loadable_predictions(
    product_training_frame,
    tmp_path,
):
    rare_product = {
        "nombre": "Tomate pera",
        "categoria": "Frutas y verduras",
        "subcategoria": "Tomate",
    }
    training_frame = pd.concat(
        [product_training_frame, pd.DataFrame([rare_product])],
        ignore_index=True,
    )
    data_path = tmp_path / "products.csv"
    model_path = tmp_path / "classifier.joblib"
    manifest_path = tmp_path / "classifier.manifest.json"
    training_frame.to_csv(data_path, sep=";", index=False)

    exit_code = main(
        [
            "--data",
            str(data_path),
            "--model",
            str(model_path),
            "--manifest",
            str(manifest_path),
            "--test-size",
            "0.25",
            "--random-state",
            "42",
        ]
    )

    classifier = ProductClassifier.load(model_path)
    predictions = classifier.predict("Leche entera Hacendado 1 litro")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert exit_code == 0
    assert model_path.is_file()
    assert predictions.iloc[0]["categoria"] == "Lácteos"
    assert manifest["training"]["random_state"] == 42
    assert manifest["training"]["source_dataset"] == "products.csv"
    assert manifest["training"]["source_dataset_sha256"]
    assert manifest["training"]["training_only_subcategories"] == ["Tomate"]
    assert classifier.source_dataset == "products.csv"
    assert classifier.training_only_subcategories == ["Tomate"]
    assert manifest["sha256"]
