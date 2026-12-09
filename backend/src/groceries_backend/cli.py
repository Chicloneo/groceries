"""Comandos de terminal para buscar y clasificar productos."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .classifier.classifier import DEFAULT_MODEL_PATH, ProductClassifier
from .classifier.training import main as train_classifier_main
from .shopping.contracts import LLMError
from .shopping.graph import app as shopping_graph


def build_parser() -> argparse.ArgumentParser:
    """Define los comandos de compra, clasificación y entrenamiento."""
    parser = argparse.ArgumentParser(prog="groceries")
    commands = parser.add_subparsers(dest="command", required=True)

    buy_parser = commands.add_parser(
        "buy",
        help="Interpreta una petición y busca productos en el catálogo.",
    )
    buy_parser.add_argument("text", help="Petición de compra en lenguaje natural.")
    buy_parser.add_argument("--category", help="Limita la búsqueda a una categoría.")
    buy_parser.add_argument(
        "--subcategory",
        help="Limita la búsqueda a una subcategoría.",
    )

    classify_parser = commands.add_parser(
        "classify",
        help="Clasifica uno o varios nombres de producto.",
    )
    classify_parser.add_argument("names", nargs="+", help="Nombre de producto.")
    classify_parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Ruta del modelo joblib.",
    )
    classify_parser.add_argument(
        "--top-k",
        type=int,
        default=3,
        help="Número de alternativas de subcategoría.",
    )

    commands.add_parser(
        "train-classifier",
        help="Entrena el clasificador y genera su manifiesto.",
        add_help=False,
    )
    return parser


def _run_purchase(text: str, category: str | None, subcategory: str | None) -> int:
    result = shopping_graph.invoke(
        {
            "peticion_usuario": text,
            "categoria_seleccionada": category,
            "subcategoria_seleccionada": subcategory,
        }
    )
    print(result["respuesta_final"])
    return 0


def _run_classification(
    names: list[str], model_path: Path, top_k: int
) -> int:
    if top_k < 1:
        raise ValueError("--top-k debe ser al menos 1.")

    classifier = ProductClassifier.load(model_path)
    predictions = classifier.predict(names, top_k=top_k)
    columns = [
        "nombre",
        "categoria",
        "confianza_categoria",
        "subcategoria",
        "confianza_subcategoria",
    ]
    print(predictions[columns].to_string(index=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Ejecuta un subcomando y devuelve su código de salida."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == "train-classifier":
        return train_classifier_main(arguments[1:])

    args = build_parser().parse_args(arguments)

    try:
        if args.command == "buy":
            return _run_purchase(args.text, args.category, args.subcategory)
        if args.command == "classify":
            return _run_classification(args.names, args.model, args.top_k)
    except (FileNotFoundError, LLMError, OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    print(f"Comando no reconocido: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
