import re
import unicodedata
from pathlib import Path

import streamlit as st
from proyecto_2.clasificador.taxonomia import cargar_mapa_categoria_subcategoria
from proyecto_2.compras.graph import app as shopping_graph
from proyecto_2.compras.selection import interpretar_seleccion, sumar_cesta

PROJECT_DIR = Path(__file__).resolve().parents[1]
LOGO_PATH = PROJECT_DIR / "frontend" / "assets" / "groceries-ai-logo.svg"
POSTAL_CODE = "28012"

EXAMPLES = [
    "Leche semidesnatada Hacendado 1 litro",
    "Aceite de oliva virgen extra Hacendado 1 litro",
    "Huevos frescos 12 unidades",
]

NUMBERED_OPTION_PATTERNS = (
    r"(\d+)",
    r"(?:quiero\s+)?(?:la\s+)?opci[oó]n\s+(?:n[uú]mero\s+)?(\d+)",
    r"(?:elijo|escojo|selecciono)\s+(?:la\s+)?opci[oó]n\s+(\d+)",
    r"me\s+quedo\s+con\s+(?:la\s+)?opci[oó]n\s+(\d+)",
)
SELECTION_MARKERS = {
    "barata",
    "barato",
    "elige",
    "elijo",
    "escojo",
    "formato",
    "opcion",
    "precio",
    "selecciono",
}
IGNORED_SELECTION_WORDS = {"con", "de", "el", "la", "me", "por", "quiero"}


st.set_page_config(
    page_title="groceries.ai",
    page_icon=str(LOGO_PATH),
    layout="centered",
)


def initialize_session_state() -> None:
    """Prepare conversation and basket values once per browser session."""
    default_values = {
        "messages": [],
        "pending_text": None,
        "pending_options": [],
        "selected_option": None,
        "selected_category": None,
        "selected_subcategory": None,
        "basket": {},
        "options_by_id": {},
        "selection_cache": {},
        "processing_selection": False,
    }

    for key, default_value in default_values.items():
        st.session_state.setdefault(key, default_value)


def reset_example_state() -> None:
    """Reset the basket and filters before starting a suggested search."""
    st.session_state.selected_category = None
    st.session_state.selected_subcategory = None
    st.session_state.basket = {}
    st.session_state.options_by_id = {}
    st.session_state.selection_cache = {}
    st.session_state.processing_selection = False


def reset_conversation() -> None:
    """Clear the current conversation and its shopping state."""
    st.session_state.messages = []
    st.session_state.pending_text = None
    st.session_state.pending_options = []
    st.session_state.selected_option = None
    st.session_state.selected_category = None
    st.session_state.selected_subcategory = None
    st.session_state.basket = {}
    st.session_state.options_by_id = {}
    st.session_state.selection_cache = {}
    st.session_state.processing_selection = False


def show_sidebar() -> None:
    """Render suggested searches and the current basket."""
    with st.sidebar:
        st.image(str(LOGO_PATH), width=220, alt="groceries.ai")
        st.caption("Tu compra, en una conversación")

        st.subheader("Prueba una búsqueda")
        for index, example in enumerate(EXAMPLES):
            if st.button(
                example,
                key=f"example-{index}",
                width="stretch",
                icon=":material/arrow_outward:",
            ):
                st.session_state.pending_text = example
                reset_example_state()

        if st.button(
            "Nueva conversación",
            key="new_conversation",
            width="stretch",
            icon=":material/add:",
        ):
            reset_conversation()
            st.rerun()

        if st.session_state.basket:
            st.subheader("Tu cesta")
            for option_id, quantity in st.session_state.basket.items():
                option = st.session_state.options_by_id[option_id]
                product = option["product"]
                subtotal = product["precio"] * quantity

                st.markdown(
                    f"**{product['nombre']}**  \n"
                    f"{quantity} × {product['formato']} · {subtotal:.2f} €"
                )

            basket_total = sumar_cesta(
                st.session_state.basket,
                st.session_state.options_by_id,
            )
            st.metric("Total estimado", f"{basket_total:.2f} €")


def show_header() -> None:
    """Show the brand and explain the shopping assistant."""
    st.space(1000)
    st.image(str(LOGO_PATH), width=310, alt="groceries.ai")
    st.caption("Tu asistente inteligente para la compra de cada día")
    st.title("¿Qué ponemos en la cesta?")
    st.markdown(
        "Busca productos del catálogo con tus propias palabras y elige "
        "las opciones que mejor encajan contigo."
    )
    st.badge(
        "Catálogo Mercadona · Madrid Centro",
        icon=":material/storefront:",
        color="green",
    )


def show_search_form() -> tuple[str, str, str, bool]:
    """Render category filters and the product search form."""
    taxonomy = cargar_mapa_categoria_subcategoria()

    category_column, subcategory_column = st.columns(2)
    with category_column:
        category = st.selectbox(
            "Categoría",
            [""] + sorted(taxonomy),
            key="category_filter",
            placeholder="Todas las categorías",
        )

    available_subcategories = [""]
    if category:
        available_subcategories.extend(taxonomy[category])

    with subcategory_column:
        subcategory = st.selectbox(
            "Subcategoría",
            available_subcategories,
            key="subcategory_filter",
            placeholder="Todas las subcategorías",
        )

    with st.form("product_search", clear_on_submit=False, border=True):
        product_text = st.text_input(
            "¿Qué producto buscas?",
            placeholder="Por ejemplo: leche semidesnatada Hacendado de 1 litro",
            label_visibility="visible",
        )
        submitted = st.form_submit_button(
            "Buscar productos",
            type="primary",
            icon=":material/search:",
            width="stretch",
        )

    return product_text, category, subcategory, submitted


def show_messages() -> None:
    """Render the conversation history."""
    for message in st.session_state.messages:
        avatar = ":material/person:" if message["role"] == "user" else str(LOGO_PATH)
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])


def add_message(role: str, content: str) -> None:
    """Save a message and display it in the current run."""
    st.session_state.messages.append({"role": role, "content": content})
    avatar = ":material/person:" if role == "user" else str(LOGO_PATH)
    with st.chat_message(role, avatar=avatar):
        st.markdown(content)


def get_numbered_option(text: str) -> str | None:
    """Return the number when the reply clearly names one numbered option."""
    clean_text = text.strip().casefold()
    for pattern in NUMBERED_OPTION_PATTERNS:
        match = re.fullmatch(pattern, clean_text)
        if match:
            return match.group(1)
    return None


def text_refers_to_pending_options(text: str, options: list[dict]) -> bool:
    """Tell a product search apart from a reply about the shown options."""
    if get_numbered_option(text) is not None:
        return True

    clean_text = unicodedata.normalize("NFKD", text.casefold())
    clean_text = "".join(
        character for character in clean_text if not unicodedata.combining(character)
    )
    words = set(re.findall(r"\w+", clean_text))

    if words & SELECTION_MARKERS:
        return True

    search_words = words - IGNORED_SELECTION_WORDS
    for option in options:
        product = option["product"]
        option_text = f"{product['nombre']} {product['formato']}"
        normalized_option_text = unicodedata.normalize(
            "NFKD",
            option_text.casefold(),
        )
        normalized_option_text = "".join(
            character
            for character in normalized_option_text
            if not unicodedata.combining(character)
        )
        option_words = set(re.findall(r"\w+", normalized_option_text))
        if search_words & option_words:
            return True

    return False


def handle_selection(text: str) -> None:
    """Interpret a reply to the list of products and update the basket."""
    option_ids = tuple(
        option["option_id"] for option in st.session_state.pending_options
    )
    cache_key = (text.strip().casefold(), option_ids)
    option_number = get_numbered_option(text)
    selection = None
    if option_number is None:
        selection = st.session_state.selection_cache.get(cache_key)

    if selection is None:
        st.session_state.processing_selection = True
        try:
            if option_number is not None:
                # El número de una opción es inequívoco y se resuelve en Python.
                selection = interpretar_seleccion(
                    option_number,
                    st.session_state.pending_options,
                )
            else:
                with st.spinner("Entendiendo tu elección..."):
                    selection = interpretar_seleccion(
                        text,
                        st.session_state.pending_options,
                    )
        except Exception as error:
            st.session_state.processing_selection = False
            st.error(f"No pude interpretar la selección: {error}")
            st.stop()

        st.session_state.processing_selection = False
        st.session_state.selection_cache[cache_key] = selection

    if selection.needs_clarification:
        clarification = (
            selection.clarification_question
            or "¿Qué opción quieres y cuántas unidades?"
        )
        add_message("assistant", clarification)
        st.stop()

    options_by_id = {
        option["option_id"]: option for option in st.session_state.pending_options
    }
    for selected_item in selection.selections:
        option = options_by_id[selected_item.option_id]
        current_quantity = st.session_state.basket.get(selected_item.option_id, 0)
        st.session_state.basket[selected_item.option_id] = (
            current_quantity + selected_item.sale_quantity
        )
        st.session_state.options_by_id[selected_item.option_id] = option

    basket_total = sumar_cesta(
        st.session_state.basket,
        st.session_state.options_by_id,
    )
    response_lines = []
    for selected_item in selection.selections:
        option = options_by_id[selected_item.option_id]
        product = option["product"]
        quantity = selected_item.sale_quantity
        subtotal = float(product["precio"]) * quantity
        response_lines.append(
            f"- {quantity} × {product['nombre']} ({product['formato']}) | "
            f"{product['precio']:.2f} €/unidad | {subtotal:.2f} €"
        )

    response = "He añadido a tu cesta:\n\n" + "\n".join(response_lines)
    response += f"\n\n**Total cesta: {basket_total:.2f} €**"
    add_message("assistant", response)
    st.session_state.pending_options = []
    st.session_state.selected_category = None
    st.session_state.selected_subcategory = None
    st.rerun()


def handle_product_search(text: str) -> None:
    """Search the catalog and store the results for the next turn."""
    with st.spinner("Buscando opciones para ti..."):
        try:
            result = shopping_graph.invoke(
                {
                    "peticion_usuario": text,
                    "codigo_postal": POSTAL_CODE,
                    "categoria_seleccionada": st.session_state.selected_category,
                    "subcategoria_seleccionada": st.session_state.selected_subcategory,
                }
            )
            response = result["respuesta_final"]
            add_message("assistant", response)

            options = []
            for search_result in result.get("productos_encontrados", []):
                options.extend(search_result.get("options", []))

            st.session_state.pending_options = options
            st.session_state.selected_option = None
        except Exception as error:
            st.error(f"No pude procesar la petición: {error}")
            st.session_state.messages.pop()


def process_user_text(
    text: str,
    category: str | None = None,
    subcategory: str | None = None,
) -> None:
    """Add the user's message and route it to selection or catalog search."""
    st.session_state.selected_category = category or None
    st.session_state.selected_subcategory = subcategory or None
    add_message("user", text)

    pending_options = st.session_state.pending_options
    if pending_options and text_refers_to_pending_options(text, pending_options):
        handle_selection(text)
        return

    st.session_state.pending_options = []
    handle_product_search(text)


initialize_session_state()
show_sidebar()
show_header()

if not st.session_state.messages:
    st.info(
        "Puedes acotar por categoría o empezar directamente escribiendo lo que necesitas.",
        icon=":material/lightbulb:",
    )

show_messages()
product_text, selected_category, selected_subcategory, search_submitted = (
    show_search_form()
)

chat_placeholder = (
    "Escribe el número de la opción que prefieres"
    if st.session_state.pending_options
    else "¿Qué necesitas para tu compra?"
)
chat_text = st.chat_input(
    chat_placeholder,
    disabled=st.session_state.processing_selection,
)

pending_text = st.session_state.pending_text
if pending_text:
    st.session_state.pending_text = None
    process_user_text(pending_text)
elif search_submitted:
    clean_product_text = product_text.strip()
    if not clean_product_text:
        st.warning("Escribe el producto que quieres buscar.")
    else:
        process_user_text(
            clean_product_text,
            selected_category,
            selected_subcategory,
        )
elif chat_text:
    process_user_text(chat_text)
