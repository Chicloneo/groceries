"""Entrenamiento reproducible de los clasificadores de producto."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

from ..shopping.catalog_search import DEFAULT_CATALOG_PATH
from .classifier import BACKEND_DIR, DEFAULT_MODEL_PATH, ProductClassifier

RANDOM_STATE = 42
TEST_SIZE = 0.2
REGULARIZATION_C = 10.0
NAME_COLUMN = "nombre"
CATEGORY_COLUMN = "categoria"
SUBCATEGORY_COLUMN = "subcategoria"
REQUIRED_COLUMNS = {NAME_COLUMN, CATEGORY_COLUMN, SUBCATEGORY_COLUMN}


def load_training_data(path: str | Path) -> pd.DataFrame:
    """Carga el CSV y comprueba las columnas necesarias para el entrenamiento."""
    data_path = Path(path)
    if not data_path.is_file():
        raise FileNotFoundError(f"No existe el CSV de entrenamiento: {data_path}")

    frame = pd.read_csv(data_path, sep=";", encoding="utf-8-sig", dtype=str)
    missing_columns = REQUIRED_COLUMNS - set(frame.columns)
    if missing_columns:
        raise ValueError(
            "Al CSV le faltan columnas obligatorias: "
            f"{sorted(missing_columns)}"
        )
    return frame[sorted(REQUIRED_COLUMNS)].copy()


def prepare_training_data(frame: pd.DataFrame) -> pd.DataFrame:
    """Limpia el texto y conserva una etiqueta mayoritaria por nombre."""
    missing_columns = REQUIRED_COLUMNS - set(frame.columns)
    if missing_columns:
        raise ValueError(
            "Al conjunto de entrenamiento le faltan columnas obligatorias: "
            f"{sorted(missing_columns)}"
        )

    data = frame[[NAME_COLUMN, CATEGORY_COLUMN, SUBCATEGORY_COLUMN]].copy()
    data = data.dropna(subset=[NAME_COLUMN, CATEGORY_COLUMN, SUBCATEGORY_COLUMN])
    for column in REQUIRED_COLUMNS:
        data[column] = data[column].astype("string").str.strip()

    has_all_values = pd.Series(True, index=data.index)
    for column in REQUIRED_COLUMNS:
        has_all_values &= data[column].ne("")
    data = data.loc[has_all_values]

    label_counts = (
        data.groupby(
            [NAME_COLUMN, CATEGORY_COLUMN, SUBCATEGORY_COLUMN],
            as_index=False,
        )
        .size()
        .sort_values(
            [NAME_COLUMN, "size", CATEGORY_COLUMN, SUBCATEGORY_COLUMN],
            ascending=[True, False, True, True],
            kind="stable",
        )
    )
    prepared = label_counts.drop_duplicates(NAME_COLUMN)
    prepared = prepared.drop(columns="size")
    return prepared.reset_index(drop=True)


def split_training_data(
    frame: pd.DataFrame,
    test_size: float = TEST_SIZE,
    random_state: int = RANDOM_STATE,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separa datos reproduciblemente y conserva en entrenamiento etiquetas únicas."""
    if not 0 < test_size < 1:
        raise ValueError("test_size debe estar entre 0 y 1.")

    data = prepare_training_data(frame)
    if data.empty:
        raise ValueError("El conjunto de entrenamiento está vacío.")

    counts = data[SUBCATEGORY_COLUMN].value_counts()
    training_only_subcategories = sorted(counts[counts == 1].index.tolist())
    single_product_mask = data[SUBCATEGORY_COLUMN].isin(
        training_only_subcategories
    )
    training_only_rows = data.loc[single_product_mask]
    stratifiable_rows = data.loc[~single_product_mask]
    stratifiable_counts = stratifiable_rows[SUBCATEGORY_COLUMN].value_counts()

    if stratifiable_rows.empty:
        raise ValueError(
            "No hay subcategorías con dos o más productos para crear una "
            "partición de evaluación estratificada."
        )

    test_rows = math.ceil(len(stratifiable_rows) * test_size)
    train_rows = len(stratifiable_rows) - test_rows
    if (
        test_rows < len(stratifiable_counts)
        or train_rows < len(stratifiable_counts)
    ):
        raise ValueError(
            "El tamaño de la partición no permite incluir todas las "
            "subcategorías con al menos dos productos en entrenamiento y "
            "prueba. Las subcategorías con un único producto se mantienen "
            "solo en entrenamiento."
        )

    train_frame, test_frame = train_test_split(
        stratifiable_rows,
        test_size=test_size,
        random_state=random_state,
        stratify=stratifiable_rows[SUBCATEGORY_COLUMN],
    )
    train_frame = pd.concat([train_frame, training_only_rows]).sort_index(
        kind="stable"
    )
    return (
        train_frame.reset_index(drop=True),
        test_frame.reset_index(drop=True),
    )


def build_pipeline(C: float, random_state: int) -> Pipeline:
    """Construye el pipeline TF-IDF y regresión logística usado por el modelo."""
    text_features = FeatureUnion(
        [
            (
                "palabras",
                TfidfVectorizer(
                    analyzer="word",
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    strip_accents="unicode",
                ),
            ),
            (
                "caracteres",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=2,
                    sublinear_tf=True,
                    strip_accents="unicode",
                ),
            ),
        ]
    )
    category_model = LogisticRegression(
        C=C,
        class_weight="balanced",
        max_iter=1000,
        random_state=random_state,
    )
    return Pipeline(
        [
            ("features", text_features),
            ("modelo", category_model),
        ]
    )


def train_classifier(
    frame: pd.DataFrame,
    *,
    test_size: float = TEST_SIZE,
    random_state: int = RANDOM_STATE,
    C: float = REGULARIZATION_C,
) -> ProductClassifier:
    """Entrena categoría y subcategoría y guarda métricas de evaluación."""
    if C <= 0:
        raise ValueError("C debe ser mayor que cero.")

    data = prepare_training_data(frame)
    counts = data[SUBCATEGORY_COLUMN].value_counts()
    training_only_subcategories = sorted(counts[counts == 1].index.tolist())
    train_frame, test_frame = split_training_data(
        data,
        test_size=test_size,
        random_state=random_state,
    )
    category_model = build_pipeline(C, random_state)
    subcategory_model = build_pipeline(C, random_state)

    category_model.fit(train_frame[NAME_COLUMN], train_frame[CATEGORY_COLUMN])
    subcategory_model.fit(train_frame[NAME_COLUMN], train_frame[SUBCATEGORY_COLUMN])

    category_train_predictions = category_model.predict(train_frame[NAME_COLUMN])
    subcategory_train_predictions = subcategory_model.predict(
        train_frame[NAME_COLUMN]
    )
    category_test_predictions = category_model.predict(test_frame[NAME_COLUMN])
    subcategory_test_predictions = subcategory_model.predict(
        test_frame[NAME_COLUMN]
    )

    metrics: dict[str, float | int] = {
        "productos": len(train_frame),
        "prueba": len(test_frame),
        "num_categorias": int(train_frame[CATEGORY_COLUMN].nunique()),
        "num_subcategorias": int(train_frame[SUBCATEGORY_COLUMN].nunique()),
        "accuracy_categoria_train": round(
            accuracy_score(train_frame[CATEGORY_COLUMN], category_train_predictions),
            4,
        ),
        "accuracy_subcategoria_train": round(
            accuracy_score(
                train_frame[SUBCATEGORY_COLUMN],
                subcategory_train_predictions,
            ),
            4,
        ),
        "accuracy_categoria_test": round(
            accuracy_score(test_frame[CATEGORY_COLUMN], category_test_predictions),
            4,
        ),
        "macro_f1_categoria_test": round(
            f1_score(
                test_frame[CATEGORY_COLUMN],
                category_test_predictions,
                average="macro",
            ),
            4,
        ),
        "accuracy_subcategoria_test": round(
            accuracy_score(
                test_frame[SUBCATEGORY_COLUMN],
                subcategory_test_predictions,
            ),
            4,
        ),
        "macro_f1_subcategoria_test": round(
            f1_score(
                test_frame[SUBCATEGORY_COLUMN],
                subcategory_test_predictions,
                average="macro",
            ),
            4,
        ),
    }

    return ProductClassifier(
        category_model=category_model,
        subcategory_model=subcategory_model,
        metrics=metrics,
        trained_at=datetime.now().isoformat(timespec="seconds"),
        C=C,
        random_state=random_state,
        test_size=test_size,
        training_only_subcategories=training_only_subcategories,
    )


def sha256_file(path: str | Path) -> str:
    """Calcula el SHA-256 de un archivo sin cargarlo entero en memoria."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_dataset_name(data_path: str | Path) -> str:
    """Returns a repository-relative dataset path when possible."""
    data_path = Path(data_path)
    try:
        return data_path.resolve().relative_to(BACKEND_DIR.parent).as_posix()
    except ValueError:
        return data_path.name


def write_manifest(
    model_path: str | Path,
    manifest_path: str | Path,
    data_path: str | Path,
    classifier: ProductClassifier,
) -> None:
    """Escribe la procedencia y las métricas junto al modelo entrenado."""
    model_path = Path(model_path)
    data_path = Path(data_path)
    source_name = source_dataset_name(data_path)

    manifest = {
        "artifact": model_path.name,
        "sha256": sha256_file(model_path),
        "format_version": 1,
        "trained_at": classifier.trained_at,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "scikit_learn": __import__("sklearn").__version__,
            "joblib": joblib.__version__,
            "pandas": pd.__version__,
        },
        "training": {
            "category_model": True,
            "subcategory_model": True,
            "C": classifier.C,
            "test_size": classifier.test_size,
            "random_state": classifier.random_state,
            "source_dataset": source_name,
            "source_dataset_sha256": sha256_file(data_path),
            "split_strategy": (
                "stratified_by_subcategory_after_name_deduplication; "
                "single_product_subcategories_assigned_to_training_only"
            ),
            "training_only_subcategories": (
                classifier.training_only_subcategories
            ),
        },
        "metrics": classifier.metrics,
    }

    manifest_path = Path(manifest_path)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def build_parser() -> argparse.ArgumentParser:
    """Crea los argumentos del comando de entrenamiento."""
    parser = argparse.ArgumentParser(
        description="Entrena el clasificador de categorías de groceries.ai."
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_CATALOG_PATH,
        help="CSV con nombre, categoría y subcategoría.",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Ruta del artefacto joblib que se va a generar.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Ruta del manifiesto. Por defecto, se guarda junto al modelo.",
    )
    parser.add_argument(
        "--test-size",
        type=float,
        default=TEST_SIZE,
        help="Fracción de productos reservada para evaluación (por defecto 0.2).",
    )
    parser.add_argument(
        "--random-state",
        type=int,
        default=RANDOM_STATE,
        help="Semilla de la partición y de los modelos (por defecto 42).",
    )
    parser.add_argument(
        "--C",
        type=float,
        default=REGULARIZATION_C,
        help="Inverso de la regularización logística (por defecto 10).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entrena el modelo, lo guarda y presenta el resumen de evaluación."""
    args = build_parser().parse_args(argv)
    manifest_path = args.manifest
    if manifest_path is None:
        manifest_path = args.model.with_suffix(".manifest.json")

    try:
        frame = load_training_data(args.data)
        classifier = train_classifier(
            frame,
            test_size=args.test_size,
            random_state=args.random_state,
            C=args.C,
        )
        classifier.source_dataset = source_dataset_name(args.data)
        classifier.source_dataset_sha256 = sha256_file(args.data)
        classifier.save(args.model)
        write_manifest(args.model, manifest_path, args.data, classifier)
    except (FileNotFoundError, OSError, ValueError) as error:
        print(f"Error de entrenamiento: {error}", file=sys.stderr)
        return 2

    summary = {
        "model": str(args.model),
        "manifest": str(manifest_path),
        "training": {
            "test_size": args.test_size,
            "random_state": args.random_state,
            "C": args.C,
        },
        "split": {
            "training_only_subcategories": (
                classifier.training_only_subcategories
            ),
            "training_only_subcategory_count": len(
                classifier.training_only_subcategories
            ),
        },
        "metrics": classifier.metrics,
    }
    if classifier.training_only_subcategories:
        labels = ", ".join(classifier.training_only_subcategories)
        print(
            "Aviso: estas subcategorías tienen un único producto y no se "
            f"evalúan: {labels}. Se conservan en entrenamiento.",
            file=sys.stderr,
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0
