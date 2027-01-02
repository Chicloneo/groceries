import logging
import os
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .catalog_search import search
from .contracts import ShoppingRequest
from .interpreter import parse_request
from .rerank import rerank_options

log = logging.getLogger(__name__)


class Estado(TypedDict, total=False):
    # Memoria compartida del grafo: guarda la entrada, las selecciones previas
    # y los resultados parciales mientras ejecuta entender, buscar y responder.
    # Se crea al invocar app desde el frontend o el resto de entradas del proyecto.

    peticion_usuario: str
    categoria_seleccionada: str | None
    subcategoria_seleccionada: str | None
    peticion_estructurada: ShoppingRequest
    productos_encontrados: list[dict[str, Any]]
    respuesta_final: str


def entender_peticion(estado: Estado) -> dict:

    peticion = parse_request(estado["peticion_usuario"])
    categoria = estado.get("categoria_seleccionada")
    subcategoria = estado.get("subcategoria_seleccionada")

    if categoria or subcategoria:
        productos = []
        for producto in peticion.products:
            values = producto.model_dump()
            values["categoria"] = categoria
            values["subcategoria"] = subcategoria
            producto_actualizado = type(producto).model_validate(values)
            productos.append(producto_actualizado)
        peticion = peticion.model_copy(update={"products": productos})

    return {"peticion_estructurada": peticion}


def buscar_productos(estado: Estado) -> dict:
    encontrados = search(
        estado["peticion_estructurada"],
        taxonomy_only=bool(
            estado.get("categoria_seleccionada")
            or estado.get("subcategoria_seleccionada")
        ),
    )
    return {
        "productos_encontrados": [rerank_options(resultado) for resultado in encontrados]
    }


def generar_respuesta(productos: list[dict[str, Any]]) -> str:
    if not productos:
        return (
            "No he encontrado ningún producto en tu petición. "
            "¿Qué echamos a la cesta?"
        )

    lines = []
    for resultado in productos:
        status = resultado["status"]
        if status == "needs_clarification":
            lines.append(resultado["clarification_question"])
        elif status == "no_matches":
            lines.append("Eso no aparece en ninguna estantería del supermercado.")
        else:
            if resultado.get("notice"):
                lines.append(resultado["notice"])
            lines.append("¿Cuál te llevas? Dime el número:")
            for position, opcion in enumerate(resultado["options"], start=1):
                producto = opcion["product"]
                lines.append(
                    f"{position}. {producto['nombre']} | "
                    f"{producto['formato']} | {producto['precio']:.2f} €"
                )
    return "\n".join(lines)


def responder_usuario(estado: Estado) -> dict:
    respuesta = generar_respuesta(estado["productos_encontrados"])
    log.info(
        "busqueda_fin provider=%s productos=%d",
        os.getenv("AI_PROVIDER", "groq"),
        len(estado["productos_encontrados"]),
    )
    return {"respuesta_final": respuesta}


# Construcción del grafo
graph = StateGraph(Estado)

graph.add_node("entender_peticion", entender_peticion)
graph.add_node("buscar_productos", buscar_productos)
graph.add_node("responder_usuario", responder_usuario)

graph.add_edge(START, "entender_peticion")
graph.add_edge("entender_peticion", "buscar_productos")
graph.add_edge("buscar_productos", "responder_usuario")
graph.add_edge("responder_usuario", END)

app = graph.compile()
