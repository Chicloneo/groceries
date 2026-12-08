import pandas as pd
from pathlib import Path
import preprocess_formato

ROOT = Path(__file__).parents[3]
INPUT_PATH = Path(ROOT / "Data" / "Raw" / "catalogo_madrid_centro.csv")
EXPORT_PATH = Path(ROOT / "Data" / "Clean" / "preprocesado_0_madrid_centro.csv")


def main() -> None:
    df = pd.read_csv(INPUT_PATH)

    # Precio total: lo que pago al comprar ese producto
    total_price = df["precio_unidad"].str.replace(",", ".")
    total_price = total_price.str.strip()
    total_price = total_price.str.removesuffix("€")
    df["precio"] = total_price.str.strip()
    df = df.drop("precio_unidad", axis=1)

    # Precio por kg, L, ud., ...
    format_parts = df["formato_y_precio_por_kilo"].str.split("|")
    df["formato"] = format_parts.str[0].str.strip()
    df["precio_por_"] = format_parts.str[1].str.strip()
    df = df.drop("formato_y_precio_por_kilo", axis=1)

    price_parts = df["precio_por_"].str.split("/")
    df["unidades"] = price_parts.str[-1]

    # Renombramos algunos valores
    df.loc[df["unidades"] == "dz", "unidades"] = "docena"
    df.loc[df["unidades"] == "dc", "unidades"] = "docena"
    df.loc[df["unidades"] == "lv", "unidades"] = "lavado"

    price_values = df["precio_por_"].str.split("€").str[0]
    price_values = price_values.str.strip()
    df["precio_por_"] = price_values.str.replace(",", ".")

    # Dejamos las columnas del formato para el final
    columna_formato = df["formato"]
    df = df.drop("formato", axis=1)
    df = pd.concat([df, columna_formato], axis=1)

    df.to_csv(EXPORT_PATH, index=False, sep=";")

    preprocess_formato.main()


if __name__ == "__main__":
    main()
