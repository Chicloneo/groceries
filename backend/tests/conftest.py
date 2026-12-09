"""Fixtures reutilizables para pruebas del backend."""

import pandas as pd
import pytest


@pytest.fixture
def product_training_frame() -> pd.DataFrame:
    """Dataset pequeño con dos categorías y cuatro subcategorías."""
    products = {
        "Lácteos": {
            "Leche y bebidas vegetales": [
                "Leche entera Hacendado 1 litro",
                "Leche semidesnatada Hacendado 1 litro",
                "Leche desnatada Hacendado 1 litro",
                "Leche sin lactosa Hacendado 1 litro",
            ],
            "Bebidas vegetales": [
                "Bebida de avena Hacendado",
                "Bebida de soja Hacendado",
                "Bebida de almendra Hacendado",
                "Bebida de arroz Hacendado",
            ],
        },
        "Aperitivos": {
            "Patatas fritas y snacks": [
                "Patatas fritas onduladas Hacendado",
                "Patatas fritas campesinas Hacendado",
                "Patatas fritas sabor jamón Hacendado",
                "Patatas fritas sabor queso Hacendado",
            ],
            "Frutos secos": [
                "Almendras tostadas Hacendado",
                "Anacardos tostados Hacendado",
                "Nueces peladas Hacendado",
                "Pistachos tostados Hacendado",
            ],
        },
    }

    rows = []
    for category, subcategories in products.items():
        for subcategory, names in subcategories.items():
            for name in names:
                rows.append(
                    {
                        "nombre": name,
                        "categoria": category,
                        "subcategoria": subcategory,
                    }
                )

    return pd.DataFrame(rows)
