import importlib
import re
import sys
from decimal import Decimal
from pathlib import Path

import streamlit as st

# Streamlit Cloud recarga app.py en el mismo proceso tras un push,
# pero los módulos locales ya importados quedan cacheados en
# sys.modules en su versión anterior: así un símbolo recién añadido
# tumbó la app con ImportError (basket_format) y un anuncio ya
# corregido siguió saliendo duplicado en vivo (product_queue).
# Para no depender de que el proceso se reinicie, en cada rerun se
# recargan desde disco los módulos locales ya presentes, en orden
# de dependencia (api_models antes que gateway, que lo importa).
# Son módulos pequeños y sin estado propio (el estado vive en
# st.session_state), así que recargarlos es barato y seguro.
# invalidate_caches permite además descubrir módulos nuevos.
importlib.invalidate_caches()
for _local_module_name in (
    "api_models",
    "basket_format",
    "product_queue",
    "gateway",
):
    _local_module = sys.modules.get(_local_module_name)
    if _local_module is not None:
        try:
            importlib.reload(_local_module)
        except Exception:
            # Despliegue a medias: seguir con la versión cacheada
            # antes que tumbar la app; el siguiente rerun reintenta.
            pass
del _local_module_name, _local_module

from basket_format import (
    basket_totals,
    format_basket_list,
    format_basket_pdf,
    format_euros,
)

try:
    from basket_format import basket_distinct_count
except ImportError:
    # basket_format cacheado de antes de que existiera el símbolo:
    # recargarlo desde disco y, si ni así aparece (despliegue a
    # medias), usar la misma cuenta aquí para no tumbar la app.
    import basket_format as _basket_format

    importlib.reload(_basket_format)
    basket_distinct_count = getattr(
        _basket_format, "basket_distinct_count", None
    )
    if basket_distinct_count is None:

        def basket_distinct_count(
            basket: dict[str, int],
            options_by_id: dict[str, dict],
        ) -> int:
            """Productos distintos en la cesta (líneas, no unidades)."""
            return sum(
                1
                for option_id, quantity in basket.items()
                if quantity > 0 and option_id in options_by_id
            )

from gateway import (
    ApiGatewayError,
    get_taxonomy,
    resolve_selection,
    search_products,
)
from product_queue import (
    advance_queue,
    build_queue,
    entry_announcement,
    progress_text,
    replace_current,
)

FRONTEND_DIR = Path(__file__).resolve().parent
ASSETS_DIR = FRONTEND_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "groceries-ai-logo.svg"
USER_AVATAR_PATH = ASSETS_DIR / "bobbyboy.png"
# Avatar del asistente: robot a color como imagen local. Con el emoji
# 🤖 a secas, algunos dispositivos sin fuente de emojis a color lo
# pintan como un icono de contorno monocromo.
ASSISTANT_AVATAR_PATH = ASSETS_DIR / "robot.svg"
PAGE_ICON_PATH = ASSETS_DIR / "bag.png"
EXAMPLES = [
    "Aceite de oliva virgen extra Hacendado 1 litro",
    "Pizza carbonara",
    "Croissant relleno",
]

st.set_page_config(
    page_title="groceries.ai",
    page_icon=str(PAGE_ICON_PATH),
    layout="centered",
)


def initialize_session_state() -> None:
    """Prepare welcome, conversation, and basket values for this session."""
    default_values = {
        "started": False,
        "messages": [],
        "pending_text": None,
        "pending_options": [],
        "pending_search_text": None,
        # Cola multiproducto: entradas que quedan por elegir (la
        # primera es el producto actual), total de la petición y
        # posición del actual para el «Producto X de Y».
        "pending_queue": [],
        "queue_total": 0,
        "queue_position": 0,
        "selected_option": None,
        "selected_quantity": 1,
        "selected_category": None,
        "selected_subcategory": None,
        "basket": {},
        "options_by_id": {},
        "selection_cache": {},
        "processing_selection": False,
        "search_counter": 0,
        "celebrate": None,
    }

    for key, default_value in default_values.items():
        st.session_state.setdefault(key, default_value)


def start_shopping() -> None:
    """Mark that the user wants to open the shopping assistant."""
    st.session_state.started = True


def show_welcome_page() -> None:
    """Show the brand and let the user open the shopping assistant."""
    with st.container(horizontal_alignment="center"):
        st.space("large")
        st.image(
            str(LOGO_PATH),
            width=640,
            alt="Marca de groceries.ai con una cesta naranja y letras verdes y naranjas.",
        )
        st.title("¿Qué ponemos en la cesta?", text_alignment="center")
        st.markdown(
            "Tu asistente inteligente para la compra de cada día",
            text_alignment="center",
        )
        st.button(
            "Comenzar",
            key="start_shopping_button",
            type="primary",
            icon=":material/arrow_forward:",
            width="content",
            on_click=start_shopping,
        )
        st.markdown(
            "*Puede que la API esté echándose la siesta 💤*",
            text_alignment="center",
        )


def reset_example_state() -> None:
    """Prepara una búsqueda de ejemplo sin tocar la cesta."""
    st.session_state.selected_category = None
    st.session_state.selected_subcategory = None
    st.session_state.pending_search_text = None
    st.session_state.pending_queue = []
    st.session_state.queue_total = 0
    st.session_state.queue_position = 0
    st.session_state.selected_option = None
    st.session_state.selected_quantity = 1
    st.session_state.processing_selection = False


def reset_conversation() -> None:
    """Clear the current conversation and its shopping state."""
    st.session_state.messages = []
    st.session_state.pending_text = None
    st.session_state.pending_options = []
    st.session_state.pending_search_text = None
    st.session_state.pending_queue = []
    st.session_state.queue_total = 0
    st.session_state.queue_position = 0
    st.session_state.selected_option = None
    st.session_state.selected_quantity = 1
    st.session_state.selected_category = None
    st.session_state.selected_subcategory = None
    st.session_state.celebrate = None
    st.session_state.basket = {}
    st.session_state.options_by_id = {}
    st.session_state.selection_cache = {}
    st.session_state.processing_selection = False


def add_basket_unit(option_id: str) -> None:
    """Add one unit to an existing product in the basket."""
    current_quantity = st.session_state.basket.get(option_id, 0)
    st.session_state.basket[option_id] = current_quantity + 1
    st.session_state.celebrate = "balloons"


def remove_basket_unit(option_id: str) -> None:
    """Remove one unit, deleting the product when its quantity reaches zero."""
    current_quantity = st.session_state.basket.get(option_id, 0)
    if current_quantity <= 1:
        st.session_state.basket.pop(option_id, None)
        st.session_state.options_by_id.pop(option_id, None)
        return

    st.session_state.basket[option_id] = current_quantity - 1


def calculate_basket_total(
    basket: dict[str, int],
    options_by_id: dict[str, dict],
) -> Decimal:
    """Calculate the estimated total using the selected products and quantities."""
    total = Decimal("0")

    for option_id, quantity in basket.items():
        option = options_by_id.get(option_id)
        if option is None:
            continue
        product = option["product"]
        unit_price = Decimal(str(product["precio"]))
        total += unit_price * quantity

    return total


def show_basket() -> None:
    """Render product quantities and the estimated total in the sidebar."""
    basket = st.session_state.basket
    st.subheader("Tu cesta", icon=":material/shopping_basket:")

    if not basket:
        with st.container(border=True):
            st.markdown(
                ":material/add_shopping_cart: **Tu cesta espera su primer producto**"
            )
            st.caption("En cuanto elijas algo, aparecerá aquí haciendo sitio.")

        st.metric("Total estimado", "0.00 €", border=True)
        return

    total_quantity = sum(basket.values())
    product_label = "producto" if total_quantity == 1 else "productos"
    st.badge(
        f"{total_quantity} {product_label}",
        icon=":material/shopping_bag:",
        color="green",
    )

    for option_id, quantity in basket.items():
        option = st.session_state.options_by_id.get(option_id)
        if option is None:
            continue
        product = option["product"]
        unit_price = product["precio"]
        subtotal = unit_price * quantity

        with st.container(border=True):
            st.markdown(f"**{product['nombre']}**")
            st.caption(f"{product['formato']} · {unit_price:.2f} €/unidad")

            decrease_column, quantity_column, increase_column = st.columns(
                3,
                vertical_alignment="center",
            )
            decrease_icon = (
                ":material/delete:" if quantity == 1 else ":material/remove:"
            )
            decrease_help = (
                "Sacar el producto de la cesta"
                if quantity == 1
                else "Quitar una unidad"
            )
            decrease_column.button(
                "",
                key=f"decrease-{option_id}",
                icon=decrease_icon,
                help=decrease_help,
                width="stretch",
                on_click=remove_basket_unit,
                args=(option_id,),
            )
            quantity_label = "unidad" if quantity == 1 else "unidades"
            quantity_column.markdown(
                f"**{quantity} {quantity_label}**",
                text_alignment="center",
            )
            increase_column.button(
                "",
                key=f"increase-{option_id}",
                icon=":material/add:",
                help="Añadir una unidad",
                width="stretch",
                on_click=add_basket_unit,
                args=(option_id,),
            )

            st.caption(f"Subtotal · {subtotal:.2f} €")

    basket_total = calculate_basket_total(
        basket,
        st.session_state.options_by_id,
    )
    st.metric("Total estimado", f"{basket_total:.2f} €", border=True)

    # Salida de la cesta: copiar el ticket en texto o descargarlo como
    # PDF con aspecto de ticket de supermercado.
    # st.code trae su propio botón de copiar; Streamlit no tiene un
    # portapapeles nativo fiable.
    basket_list_text = format_basket_list(basket, st.session_state.options_by_id)
    if basket_list_text:
        with st.expander("Copiar el ticket", icon=":material/content_copy:"):
            st.code(basket_list_text, language=None)
        st.download_button(
            "Descargar ticket (PDF)",
            data=format_basket_pdf(basket, st.session_state.options_by_id),
            file_name="ticket-groceries.pdf",
            mime="application/pdf",
            key="download_basket_pdf",
            icon=":material/download:",
            width="stretch",
        )


def show_sidebar() -> None:
    """Render suggested searches and the current basket."""
    with st.sidebar:
        st.image(str(LOGO_PATH), width=220, alt="groceries.ai")
        st.caption("Tu compra, charlando")

        with st.expander("¿Sin ideas? Prueba una de estas", expanded=False):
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

        show_basket()


def show_header() -> None:
    """Show the brand and explain the shopping assistant."""
    st.image(str(LOGO_PATH), width=310, alt="groceries.ai")
    st.caption("Tu asistente inteligente para la compra de cada día")
    st.title("¿Qué ponemos en la cesta?")
    st.markdown(
        "Escribe qué quieres buscar, no leo la mente (todavía)."
    )
    st.badge(
        "Catálogo Mercadona · Madrid Centro",
        icon=":material/storefront:",
        color="green",
    )


def show_basket_summary() -> None:
    """Pastilla flotante de la cesta: 🛒 con badge y total.

    En móvil el sidebar se colapsa tras el botón hamburguesa, así que
    sin esto no se ve la cesta sin abrir el panel. Va ``fixed`` bajo
    la cabecera de Streamlit, arriba a la derecha: el botón de abrir
    el sidebar queda a la izquierda y el chat input abajo, así que no
    tapa ninguno de los dos. El badge cuenta productos distintos
    (líneas de cesta), no unidades. ``pointer-events: none`` para que
    nunca bloquee un botón de opciones que pase por debajo al hacer
    scroll. El sticky anterior no se quedaba fijo en la app en vivo;
    con ``fixed`` sobre el propio contenedor con key no depende de
    la estructura de ancestros que genere Streamlit.
    """
    distinct = basket_distinct_count(
        st.session_state.basket,
        st.session_state.options_by_id,
    )
    _, total = basket_totals(
        st.session_state.basket,
        st.session_state.options_by_id,
    )
    st.markdown(
        """
        <style>
        div[class*="st-key-basket-summary"] {
            position: fixed;
            top: 4.5rem;
            right: 1rem;
            z-index: 1000;
            width: fit-content;
            pointer-events: none;
        }
        div[class*="st-key-basket-summary"] p {
            margin: 0;
        }
        .basket-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            background-color: var(--st-secondary-background-color, #ffffff);
            border: 1px solid var(--st-border-color, #d3e2d6);
            border-radius: 999px;
            box-shadow: 0 2px 10px rgba(24, 51, 41, 0.18);
            padding: 0.35rem 0.85rem 0.35rem 0.7rem;
            font-weight: 600;
            white-space: nowrap;
        }
        .basket-pill-cart {
            position: relative;
            font-size: 1.15rem;
            line-height: 1;
        }
        .basket-pill-badge {
            position: absolute;
            top: -0.55rem;
            right: -0.7rem;
            min-width: 1.15rem;
            height: 1.15rem;
            padding: 0 0.25rem;
            border-radius: 999px;
            background-color: var(--st-primary-color, #007a3d);
            color: #ffffff;
            font-size: 0.72rem;
            font-weight: 700;
            line-height: 1.15rem;
            text-align: center;
        }
        @media (max-width: 640px) {
            div[class*="st-key-basket-summary"] {
                top: 4.25rem;
                right: 0.75rem;
            }
            .basket-pill {
                padding: 0.3rem 0.7rem 0.3rem 0.6rem;
                font-size: 0.95rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="basket-summary"):
        st.markdown(
            '<span class="basket-pill" '
            f'title="{distinct} productos distintos en la cesta">'
            '<span class="basket-pill-cart">🛒'
            f'<span class="basket-pill-badge">{distinct}</span></span>'
            f"<span>· {format_euros(total)}</span></span>",
            unsafe_allow_html=True,
        )


# El robot va como imagen Twemoji en el markdown del spinner: el
# emoji 🤖 a secas se veía como icono de contorno en dispositivos
# sin fuente de emojis a color. El texto visible es el de siempre.
@st.cache_data(
    ttl="1h",
    show_spinner=(
        "Wake up, Mr. API! 🗣 "
        "![🤖](https://cdn.jsdelivr.net/gh/twitter/twemoji@14.0.2"
        "/assets/svg/1f916.svg)"
    ),
)
def load_taxonomy() -> dict[str, list[str]]:
    """Cache the catalog filters returned by the backend."""
    return get_taxonomy()


def show_search_form() -> tuple[str, str, str, bool]:
    """Render category filters and the product search form."""
    try:
        taxonomy = load_taxonomy()
    except ApiGatewayError as error:
        taxonomy = {}
        st.error(
            f"Las categorías no han querido cargar ({error}). "
            "Puedes buscar igual escribiendo abajo."
        )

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
            placeholder="Ej.: leche semidesnatada Hacendado de 1 litro",
            label_visibility="visible",
        )
        submitted = st.form_submit_button(
            "Buscar en el catálogo",
            type="primary",
            icon=":material/search:",
            width="stretch",
        )

    return product_text, category, subcategory, submitted


def show_messages() -> None:
    """Render the conversation history."""
    for message in st.session_state.messages:
        if message["role"] == "user":
            avatar = str(USER_AVATAR_PATH)
        else:
            avatar = str(ASSISTANT_AVATAR_PATH)
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])


def add_message(role: str, content: str) -> None:
    """Save a message and display it in the current run."""
    st.session_state.messages.append({"role": role, "content": content})
    if role == "user":
        avatar = str(USER_AVATAR_PATH)
    else:
        avatar = str(ASSISTANT_AVATAR_PATH)
    with st.chat_message(role, avatar=avatar):
        st.markdown(content)


def _strip_option_list(answer: str) -> str:
    """Quita la lista numerada de opciones: se muestran como botones."""
    lines = [
        line for line in answer.splitlines() if not re.match(r"^\d+\. ", line.strip())
    ]
    text = "\n".join(lines).strip()
    # Mensaje genérico, sin cifras de coincidencias.
    text = re.sub(
        r"He encontrado \d+ opciones[^.]*\.( Te muestro las \d+ más relevantes;)?",
        "Te he traído las que mejor encajan;",
        text,
    )
    return text.replace(
        "Elige una de estas opciones. Indica el número:", "¿Cuál te llevas?"
    ).replace("¿Cuál te llevas? Dime el número:", "¿Cuál te llevas?")


def select_option(option_id: str) -> None:
    """Marca la opción elegida; aún no se añade a la cesta."""
    st.session_state.selected_option = option_id
    st.session_state.selected_quantity = 1


def change_selected_quantity(delta: int) -> None:
    """Ajusta la cantidad elegida, con mínimo 1."""
    st.session_state.selected_quantity = max(
        1, st.session_state.selected_quantity + delta
    )


def _sync_current_entry() -> None:
    """Refleja el producto actual de la cola en las opciones pendientes."""
    queue = st.session_state.pending_queue
    entry = queue[0] if queue else None
    st.session_state.pending_options = entry["options"] if entry else []
    if entry and (entry["options"] or st.session_state.queue_total > 1):
        # Texto de este producto, para que refinar por chat no
        # vuelva a pedir los demás productos de la cola.
        st.session_state.pending_search_text = entry["search_text"]
    else:
        st.session_state.pending_search_text = None
    st.session_state.selected_option = None
    st.session_state.selected_quantity = 1


def _advance_to_next_product() -> None:
    """Pasa al siguiente producto de la cola, o la cierra si era el último."""
    was_multi = st.session_state.queue_total > 1
    st.session_state.pending_queue = advance_queue(st.session_state.pending_queue)
    if st.session_state.pending_queue:
        st.session_state.queue_position += 1
        _sync_current_entry()
        entry = st.session_state.pending_queue[0]
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": entry_announcement(
                    entry,
                    st.session_state.queue_position,
                    st.session_state.queue_total,
                ),
            }
        )
        return
    st.session_state.pending_options = []
    st.session_state.pending_search_text = None
    st.session_state.queue_total = 0
    st.session_state.queue_position = 0
    st.session_state.selected_option = None
    st.session_state.selected_quantity = 1
    st.session_state.selected_category = None
    st.session_state.selected_subcategory = None
    if was_multi:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": "¡Lista repasada de principio a fin! "
                "¿Se te ocurre algo más o cerramos la cesta?",
            }
        )


def skip_current_product() -> None:
    """Salta el producto actual sin añadirlo y avanza en la cola."""
    queue = st.session_state.pending_queue
    if not queue:
        return
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": f"Vale, «{queue[0]['label']}» se queda en la estantería.",
        }
    )
    _advance_to_next_product()


def confirm_selected_option() -> None:
    """Añade a la cesta la opción marcada con la cantidad elegida."""
    option_id = st.session_state.selected_option
    quantity = st.session_state.selected_quantity
    options_by_id = {
        option["option_id"]: option for option in st.session_state.pending_options
    }
    option = options_by_id.get(option_id)
    if option is None:
        return
    product = option["product"]
    st.session_state.basket[option_id] = (
        st.session_state.basket.get(option_id, 0) + quantity
    )
    st.session_state.celebrate = "balloons"
    st.session_state.options_by_id[option_id] = option
    basket_total = calculate_basket_total(
        st.session_state.basket,
        st.session_state.options_by_id,
    )
    price = float(product["precio"])
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": (
                "¡Dentro! Ya está en tu cesta:\n\n"
                f"- {quantity} × {product['nombre']} ({product['formato']}) | "
                f"{price:.2f} €/unidad | {price * quantity:.2f} €"
                f"\n\n**Total de la cesta: {basket_total:.2f} €**"
            ),
        }
    )
    # Con un solo producto esto limpia el estado como antes; con
    # varios, avanza automáticamente al siguiente de la cola.
    _advance_to_next_product()


_EMOJI_SUBCATEGORIA = {
    "Aceite, vinagre y sal": "🫒",
    "Especias": "🧂",
    "Mayonesa, ketchup y mostaza": "🥫",
    "Otras salsas": "🥫",
    "Agua": "💧",
    "Isotónico y energético": "⚡",
    "Refresco de cola": "🥤",
    "Refresco de naranja y de limón": "🍊",
    "Refresco de té y sin gas": "🧋",
    "Tónica y bitter": "🍸",
    "Aceitunas y encurtidos": "🫒",
    "Frutos secos y fruta desecada": "🥜",
    "Patatas fritas y snacks": "🍟",
    "Arroz": "🍚",
    "Legumbres": "🫘",
    "Pasta y fideos": "🍝",
    "Azúcar y edulcorante": "🍬",
    "Chicles y caramelos": "🍬",
    "Chocolate": "🍫",
    "Golosinas": "🍭",
    "Mermelada y miel": "🍯",
    "Turrones": "🍫",
    "Alimentación infantil": "🍼",
    "Biberón y chupete": "🍼",
    "Higiene y cuidado": "🧴",
    "Toallitas y pañales": "🧷",
    "Cerveza": "🍺",
    "Cerveza sin alcohol": "🍺",
    "Licores": "🥃",
    "Sidra y cava": "🍾",
    "Tinto de verano y sangría": "🍷",
    "Vino blanco": "🥂",
    "Vino lambrusco y espumoso": "🍾",
    "Vino rosado": "🍷",
    "Vino tinto": "🍷",
    "Cacao soluble y chocolate a la taza": "🍫",
    "Café cápsula y monodosis": "☕",
    "Café molido y en grano": "☕",
    "Café soluble y otras bebidas": "☕",
    "Té e infusiones": "🍵",
    "Arreglos": "🥩",
    "Aves y pollo": "🍗",
    "Carne congelada": "🧊",
    "Cerdo": "🐷",
    "Conejo y cordero": "🐑",
    "Embutido": "🥓",
    "Empanados y elaborados": "🍗",
    "Hamburguesas y picadas": "🍔",
    "Vacuno": "🥩",
    "Cereales": "🥣",
    "Galletas": "🍪",
    "Tortitas": "🥞",
    "Aves y jamón cocido": "🍗",
    "Bacón y salchichas": "🥓",
    "Chopped y mortadela": "🥓",
    "Embutido curado": "🥓",
    "Jamón serrano": "🍖",
    "Paté y sobrasada": "🥓",
    "Queso curado, semicurado y tierno": "🧀",
    "Queso lonchas, rallado y en porciones": "🧀",
    "Queso untable, fresco y especialidades": "🧀",
    "Arroz y pasta": "🍝",
    "Helados": "🍦",
    "Hielo": "🧊",
    "Marisco": "🦐",
    "Pescado": "🐟",
    "Pizzas": "🍕",
    "Rebozados": "🍤",
    "Tartas y churros": "🍰",
    "Atún y otras conservas de pescado": "🐟",
    "Berberechos y mejillones": "🦪",
    "Conservas de verdura y frutas": "🥫",
    "Gazpacho y cremas": "🍅",
    "Sopa y caldo": "🍲",
    "Tomate": "🍅",
    "Acondicionador y mascarilla": "🧴",
    "Champú": "🧴",
    "Coloración cabello": "🎨",
    "Fijación cabello": "💇",
    "Afeitado y cuidado para hombre": "🪒",
    "Cuidado corporal": "🧴",
    "Cuidado e higiene facial": "🧴",
    "Depilación": "🪒",
    "Desodorante": "🧴",
    "Gel y jabón de manos": "🧼",
    "Higiene bucal": "🪥",
    "Higiene íntima": "🧴",
    "Manicura y pedicura": "💅",
    "Perfume y colonia": "🌸",
    "Protector solar y aftersun": "☀️",
    "Fitoterapia": "🌿",
    "Parafarmacia": "💊",
    "Fruta": "🍎",
    "Lechuga y ensalada preparada": "🥗",
    "Verdura": "🥦",
    "Huevos": "🥚",
    "Leche y bebidas vegetales": "🥛",
    "Mantequilla y margarina": "🧈",
    "Detergente y suavizante ropa": "🧺",
    "Estropajo, bayeta y guantes": "🧽",
    "Insecticida y ambientador": "🦟",
    "Lejía y líquidos fuertes": "🧴",
    "Limpiacristales": "🪟",
    "Limpiahogar y friegasuelos": "🧹",
    "Limpieza baño y WC": "🚽",
    "Limpieza cocina": "🧽",
    "Limpieza muebles y multiusos": "🧽",
    "Limpieza vajilla": "🍽️",
    "Menaje y conservación de alimentos": "🍽️",
    "Papel higiénico y celulosa": "🧻",
    "Pilas y bolsas de basura": "🔋",
    "Utensilios de limpieza y calzado": "🧹",
    "Bases de maquillaje y corrector": "💄",
    "Colorete y polvos": "💄",
    "Labios": "💄",
    "Ojos": "👁️",
    "Pinceles y brochas": "🖌️",
    "Pescado congelado": "🐟",
    "Pescado fresco": "🐟",
    "Salazones y ahumados": "🐟",
    "Gato": "🐱",
    "Otros": "🐾",
    "Perro": "🐶",
    "Bollería de horno": "🥐",
    "Bollería envasada": "🥐",
    "Harina y preparado repostería": "🌾",
    "Pan de horno": "🍞",
    "Pan de molde y otras especialidades": "🍞",
    "Pan tostado y rallado": "🍞",
    "Picos, rosquilletas y picatostes": "🥖",
    "Tartas y pasteles": "🍰",
    "Velas y decoración": "🕯️",
    "Listo para Comer": "🍽️",
    "Platos preparados calientes": "🍲",
    "Platos preparados fríos": "🥗",
}

_EMOJI_CATEGORIA = {
    "Aceite, especias y salsas": "🫒",
    "Agua y refrescos": "🥤",
    "Aperitivos": "🥨",
    "Arroz, legumbres y pasta": "🍝",
    "Azúcar, caramelos y chocolate": "🍫",
    "Bebé": "🍼",
    "Bodega": "🍷",
    "Cacao, café e infusiones": "☕",
    "Carne": "🥩",
    "Cereales y galletas": "🍪",
    "Charcutería y quesos": "🧀",
    "Congelados": "🧊",
    "Conservas, caldos y cremas": "🥫",
    "Cuidado del cabello": "🧴",
    "Cuidado facial y corporal": "🧴",
    "Fitoterapia y parafarmacia": "🌿",
    "Fruta y verdura": "🍎",
    "Huevos, leche y mantequilla": "🥛",
    "Limpieza y hogar": "🧽",
    "Maquillaje": "💄",
    "Marisco y pescado": "🐟",
    "Mascotas": "🐾",
    "Panadería y pastelería": "🥐",
    "Pizzas y platos preparados": "🍕",
}


def _emoji_categoria(product: dict) -> str:
    """Emoji exacto de la subcategoría; si no, de la categoría."""
    return (
        _EMOJI_SUBCATEGORIA.get(str(product.get("subcategoria") or ""))
        or _EMOJI_CATEGORIA.get(str(product.get("categoria") or ""))
        or "🛒"
    )


def show_option_buttons() -> None:
    """Botones de opciones; al elegir una, contador y botón Añadir."""
    st.markdown(
        """
        <style>
        div[class*="st-key-option-"] button,
        div[class*="st-key-option-"] button > div,
        div[class*="st-key-option-"] button span,
        div[class*="st-key-option-"] button p {
            justify-content: flex-start !important;
            text-align: left !important;
            width: 100%;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    queue = st.session_state.pending_queue
    is_multi = st.session_state.queue_total > 1 and bool(queue)
    if is_multi:
        st.markdown(
            f"**{progress_text(st.session_state.queue_position, st.session_state.queue_total, queue[0]['label'])}**"
        )
        if not st.session_state.pending_options:
            st.warning(
                f"«{queue[0]['label']}» no aparece en ninguna estantería "
                "del supermercado. "
                "Descríbelo de otra forma en el chat o sáltalo y seguimos."
            )
    for position, option in enumerate(st.session_state.pending_options, start=1):
        product = option["product"]
        is_selected = st.session_state.selected_option == option["option_id"]
        st.button(
            f"{_emoji_categoria(product)} {position}. {product['nombre']} · "
            f"{product['formato']} · "
            f"{float(product['precio']):.2f} €",
            key=f"option-{option['option_id']}",
            type="primary" if is_selected else "secondary",
            width="stretch",
            on_click=select_option,
            args=(option["option_id"],),
        )
        if is_selected:
            minus_col, quantity_col, plus_col, add_col = st.columns(
                [1, 1, 1, 3], vertical_alignment="center"
            )
            minus_col.button(
                "−",
                key="quantity-minus",
                width="stretch",
                on_click=change_selected_quantity,
                args=(-1,),
            )
            quantity_col.markdown(
                f"<div style='text-align:center;font-size:1.2rem'>"
                f"{st.session_state.selected_quantity}</div>",
                unsafe_allow_html=True,
            )
            plus_col.button(
                "+",
                key="quantity-plus",
                width="stretch",
                on_click=change_selected_quantity,
                args=(1,),
            )
            add_col.button(
                "Añadir",
                key="confirm-option",
                type="primary",
                width="stretch",
                on_click=confirm_selected_option,
            )
    if is_multi:
        st.button(
            "Saltar este producto",
            key="skip-current-product",
            icon=":material/skip_next:",
            width="stretch",
            on_click=skip_current_product,
        )


def handle_selection(text: str) -> None:
    """Interpret a reply to the list of products and update the basket."""
    option_ids = tuple(
        option["option_id"] for option in st.session_state.pending_options
    )
    cache_key = (text.strip().casefold(), option_ids)
    selection = st.session_state.selection_cache.get(cache_key)

    if selection is None:
        st.session_state.processing_selection = True
        try:
            with st.spinner("Apuntando tu elección..."):
                selection = resolve_selection(
                    text,
                    st.session_state.pending_options,
                )
        except ApiGatewayError as error:
            st.session_state.processing_selection = False
            # El fallo queda en el historial (un st.error desaparece al
            # siguiente rerun) y las opciones siguen ahí para reintentar
            # o elegir con los botones: ni cesta ni cola se pierden.
            add_message(
                "assistant",
                "Uy, algo ha tropezado al apuntar tu elección "
                f"({error}). Tu cesta y las opciones siguen intactas: "
                "inténtalo otra vez o toca un botón.",
            )
            st.rerun()

        st.session_state.processing_selection = False
        # Solo se cachean selecciones resueltas: cachear una aclaración
        # haría que repetir el mismo texto devolviera siempre lo mismo.
        if not selection.needs_clarification and selection.selections:
            st.session_state.selection_cache[cache_key] = selection

    if selection.needs_clarification or not selection.selections:
        # Si el mensaje aporta un detalle nuevo (marca, formato, «más
        # barata»...), no es una selección fallida: es un refinamiento de
        # la búsqueda pendiente y se fusiona con el pedido original.
        pending_search = st.session_state.pending_search_text
        if pending_search and len(text.split()) >= 2:
            # Refinar aplica solo al producto actual; la cola se conserva.
            handle_product_search(f"{pending_search} {text}", refining=True)
            return
        clarification = (
            selection.clarification_question
            or "¿Cuál te llevas y cuántas unidades?"
        )
        add_message("assistant", clarification)
        st.stop()

    options_by_id = {
        option["option_id"]: option for option in st.session_state.pending_options
    }
    if any(
        selected_item.option_id not in options_by_id
        for selected_item in selection.selections
    ):
        add_message(
            "assistant",
            "Esa elección no me ha cuadrado con las opciones de arriba. "
            "¿Me dices el número otra vez?",
        )
        st.stop()
    for selected_item in selection.selections:
        option = options_by_id[selected_item.option_id]
        current_quantity = st.session_state.basket.get(selected_item.option_id, 0)
        st.session_state.basket[selected_item.option_id] = (
            current_quantity + selected_item.sale_quantity
        )
        st.session_state.options_by_id[selected_item.option_id] = option
    st.session_state.celebrate = "balloons"

    basket_total = calculate_basket_total(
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

    response = "¡Dentro! Ya está en tu cesta:\n\n" + "\n".join(response_lines)
    response += f"\n\n**Total de la cesta: {basket_total:.2f} €**"
    add_message("assistant", response)
    _advance_to_next_product()
    st.rerun()


def handle_product_search(text: str, refining: bool = False) -> None:
    """Search the catalog and store the results for the next turn.

    Con varios productos se monta una cola y solo se muestran las
    opciones del producto actual (hasta 5 por producto); al añadirlo
    o saltarlo se avanza al siguiente. ``refining`` sustituye solo el
    producto actual y conserva el resto de la cola.
    """
    with st.spinner("Buscando en los pasillos del supermercado"):
        try:
            result = search_products(
                text=text,
                category=st.session_state.selected_category,
                subcategory=st.session_state.selected_subcategory,
            )

            # El backend numera las opciones desde 1 en cada búsqueda;
            # sin un prefijo único por búsqueda, la segunda pisaría la
            # primera en la cesta (mismo option_id).
            st.session_state.search_counter += 1
            prefix = f"busqueda-{st.session_state.search_counter}-"
            entries = build_queue(
                [
                    search_result.model_dump(mode="json", by_alias=True)
                    for search_result in result.results
                ],
                prefix,
            )

            if refining and st.session_state.pending_queue:
                if not entries:
                    # El refinamiento no devolvió productos: el actual
                    # queda sin opciones, pero la cola no se pierde.
                    current = st.session_state.pending_queue[0]
                    entries = [
                        {
                            **current,
                            "status": "no_matches",
                            "notice": None,
                            "clarification_question": None,
                            "options": [],
                        }
                    ]
                st.session_state.queue_total += len(entries) - 1
                st.session_state.pending_queue = replace_current(
                    st.session_state.pending_queue,
                    entries,
                )
            else:
                st.session_state.pending_queue = entries
                st.session_state.queue_total = len(entries)
                st.session_state.queue_position = 1 if entries else 0

            _sync_current_entry()
            if st.session_state.queue_total == 1 and st.session_state.pending_options:
                # Un solo producto: como hasta ahora, refinar fusiona
                # con el texto completo de la petición.
                st.session_state.pending_search_text = text
            elif refining and st.session_state.queue_total > 1:
                st.session_state.pending_search_text = text

            if st.session_state.queue_total > 1:
                announcement = entry_announcement(
                    st.session_state.pending_queue[0],
                    st.session_state.queue_position,
                    st.session_state.queue_total,
                )
                if refining:
                    add_message("assistant", announcement)
                else:
                    add_message(
                        "assistant",
                        f"He preparado {st.session_state.queue_total} productos. "
                        "Vamos uno a uno para que elijas cada uno.\n\n"
                        + announcement,
                    )
            else:
                add_message("assistant", _strip_option_list(result.answer))
        except ApiGatewayError as error:
            # No se toca cesta ni cola: si había un producto pendiente,
            # sigue pendiente y se puede reintentar tal cual.
            add_message(
                "assistant",
                "Uy, algo ha tropezado por el camino "
                f"({error}). Tu cesta sigue a salvo"
                + (
                    " y el producto que estábamos eligiendo sigue esperando."
                    if st.session_state.pending_queue
                    else "."
                )
                + " Dale otra oportunidad en unos segundos.",
            )
            st.rerun()


def process_product_search(
    text: str,
    category: str | None = None,
    subcategory: str | None = None,
) -> None:
    """Add the user's search and send it to the catalog API."""
    st.session_state.selected_category = category or None
    st.session_state.selected_subcategory = subcategory or None
    add_message("user", text)
    # La cola anterior no se vacía aquí: si la búsqueda falla por el
    # proveedor, el usuario conserva lo que estaba eligiendo. Al
    # éxito, handle_product_search la sustituye por la nueva.
    handle_product_search(text)


def process_chat_text(text: str) -> None:
    """Use chat messages to select when options are waiting, or search otherwise."""
    add_message("user", text)

    if st.session_state.pending_options:
        # El filtro elegido al principio sigue aplicando si el mensaje
        # refina la búsqueda en vez de seleccionar.
        handle_selection(text)
        return

    if st.session_state.pending_queue and st.session_state.queue_total > 1:
        # Producto actual sin opciones: el mensaje lo describe de
        # otra forma y refina solo ese producto, sin perder la cola.
        pending_search = st.session_state.pending_search_text
        refined_text = f"{pending_search} {text}" if pending_search else text
        handle_product_search(refined_text, refining=True)
        return

    st.session_state.selected_category = None
    st.session_state.selected_subcategory = None
    handle_product_search(text)


initialize_session_state()

if not st.session_state.started:
    show_welcome_page()
    st.stop()

if st.session_state.celebrate == "balloons":
    st.balloons()
st.session_state.celebrate = None

show_sidebar()
show_header()
show_basket_summary()

show_messages()
# El buscador con filtros solo se muestra al principio: una vez empieza la
# conversación, la entrada es el chat y el formulario solo estorba entre
# los mensajes y los botones de opciones.
if st.session_state.messages:
    product_text, selected_category, selected_subcategory = "", None, None
    search_submitted = False
else:
    product_text, selected_category, selected_subcategory, search_submitted = (
        show_search_form()
    )

if st.session_state.pending_options:
    chat_placeholder = "Dime cuál te llevas y cuántas (o toca un botón)"
elif st.session_state.pending_queue and st.session_state.queue_total > 1:
    chat_placeholder = "Descríbelo de otra forma o sáltalo con el botón"
else:
    chat_placeholder = "¿Qué echamos a la cesta?"
chat_text = st.chat_input(
    chat_placeholder,
    key="chat_input",
    disabled=st.session_state.processing_selection,
)

pending_text = st.session_state.pending_text
if pending_text:
    st.session_state.pending_text = None
    process_product_search(pending_text)
elif search_submitted:
    clean_product_text = product_text.strip()
    if not clean_product_text:
        st.warning(
            "Primero escribe el producto, que la cesta no se llena sola."
        )
    else:
        process_product_search(
            clean_product_text,
            selected_category,
            selected_subcategory,
        )
elif chat_text:
    process_chat_text(chat_text)

# Los botones se pintan al final: así aparecen en la misma ejecución en
# la que la búsqueda deja las opciones pendientes, sin esperar a otro
# rerun.
show_option_buttons()
