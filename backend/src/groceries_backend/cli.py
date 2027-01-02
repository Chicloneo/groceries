"""Comandos de terminal para buscar productos."""

from __future__ import annotations

import argparse
import sys

from .shopping.categorias import CATEGORIAS, SUBCATEGORIAS
from .shopping.contracts import LLMError
from .shopping.graph import app as shopping_graph


def build_parser() -> argparse.ArgumentParser:
    """Define el comando de compra."""
    parser = argparse.ArgumentParser(prog="groceries")
    commands = parser.add_subparsers(dest="command", required=True)

    buy_parser = commands.add_parser(
        "buy",
        help="Pídeme productos y te busco opciones en el catálogo.",
    )
    buy_parser.add_argument("text", help="Lo que quieres comprar, con tus palabras.")
    buy_parser.add_argument("--category", help="Limita la búsqueda a una categoría.")
    buy_parser.add_argument(
        "--subcategory",
        help="Limita la búsqueda a una subcategoría.",
    )
    return parser


def _run_purchase(text: str, category: str | None, subcategory: str | None) -> int:
    if category is not None and category not in CATEGORIAS:
        raise ValueError(f"Esa categoría no está en el catálogo: {category}")
    if subcategory is not None and subcategory not in SUBCATEGORIAS:
        raise ValueError(f"Esa subcategoría no está en el catálogo: {subcategory}")
    result = shopping_graph.invoke(
        {
            "peticion_usuario": text,
            "categoria_seleccionada": category,
            "subcategoria_seleccionada": subcategory,
        }
    )
    print(result["respuesta_final"])
    return 0


def main(argv: list[str] | None = None) -> int:
    """Ejecuta un subcomando y devuelve su código de salida."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(arguments)

    try:
        if args.command == "buy":
            return _run_purchase(args.text, args.category, args.subcategory)
    except (FileNotFoundError, LLMError, OSError, ValueError) as error:
        print(f"Uy: {error}", file=sys.stderr)
        return 2

    print(f"Ese comando no lo conozco: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
