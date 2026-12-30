# groceries.ai

Asistente para preparar una compra mediante lenguaje natural. La aplicación combina una interfaz web, una API, una búsqueda determinista con ranking de relevancia y un proveedor de IA para interpretar peticiones y selecciones.

## Aplicación

La interfaz web está disponible en [groceries.ai](https://groceries-ai.streamlit.app). El frontend Streamlit consume el backend FastAPI mediante HTTP.

El usuario describe lo que necesita, consulta las opciones encontradas en el catálogo, selecciona productos y cantidades, y obtiene el total estimado de la cesta. El backend también publica una API documentada con OpenAPI en `/docs`.

## Cómo funciona

1. El frontend obtiene la taxonomía de productos desde la API y envía la petición a `POST /analyze`.
2. El proveedor de IA estructura la petición en productos, cantidades y detalles.
3. La búsqueda Python compara la petición con el catálogo y devuelve opciones con sus datos y precios.
4. El usuario elige productos y cantidades. `POST /selection` interpreta la selección y el frontend actualiza la cesta y el total.

La IA interpreta texto; el catálogo y el código de la aplicación aportan los nombres, formatos, precios, resultados de búsqueda y cálculos. Los precios corresponden a los datos almacenados en el catálogo y no se consultan en tiempo real.

## Arquitectura

```text
.
├── backend/
│   ├── data/catalog.csv                 Catálogo de productos
│   ├── src/groceries_backend/
│   │   ├── api.py                       Aplicación FastAPI
│   │   ├── routers/                     Rutas de salud, taxonomía y compra
│   │   ├── taxonomy.py                  Mapa de categorías del catálogo
│   │   ├── shopping/                    Interpretación, búsqueda y selección
│   │   ├── ai_client.py                 Proveedor Groq o mock
│   │   └── cli.py                       Comandos de terminal
│   ├── tests/                           Pruebas del backend
│   ├── pyproject.toml                   Dependencias y comandos del proyecto
│   ├── requirements.txt                 Compatibilidad con instalaciones pip
│   └── uv.lock                          Versiones bloqueadas
├── frontend/
│   ├── app.py                           Interfaz Streamlit
│   ├── gateway.py                       Cliente HTTP de la API
│   ├── api_models.py                    Validación del contrato HTTP
│   ├── pyproject.toml                   Dependencias del frontend
│   ├── uv.lock                          Versiones bloqueadas
│   ├── requirements.txt                 Compatibilidad con Streamlit Cloud
│   └── tests/                           Pruebas del gateway
├── .github/workflows/ci.yml             Pruebas automatizadas en GitHub Actions
└── render.yaml                          Configuración declarativa de Render
```

El frontend consume el contrato HTTP y no importa módulos internos del backend. La API ofrece `GET /health`, `GET /taxonomy`, `POST /analyze` y `POST /selection`.

## Proveedor de IA

`AI_PROVIDER` selecciona el proveedor:

- `groq` usa la API de Groq mediante el cliente compatible con OpenAI. El modelo predeterminado es `openai/gpt-oss-20b`, configurable con `GROQ_MODEL`.
- `mock` simula las respuestas estructuradas y permite ejecutar pruebas y desarrollo sin credenciales externas.

El proveedor interpreta la petición de compra y la selección del usuario, y filtra la relevancia de las opciones encontradas. La búsqueda local y los cálculos siguen siendo responsabilidad de Python. La variable `GROQ_API_KEY` se configura solo en el entorno del backend o como secreto del servicio; no se incluye en el repositorio ni se necesita en el frontend. El registro de asistencia de IA y sus aportaciones está en [AI_USAGE.md](AI_USAGE.md).

## Desarrollo local

Se requiere Python 3.14 y [uv](https://docs.astral.sh/uv/).

El archivo `.env` no se carga automáticamente: hay que indicárselo al CLI con `--env-file`. Primero créalo desde la plantilla y edítalo con tus valores (para Groq: `AI_PROVIDER=groq` y tu `GROQ_API_KEY`; para probar sin credenciales: `AI_PROVIDER=mock`):

```bash
cp .env.example .env
```

Desde la raíz del repositorio, prepara y arranca el backend en una terminal:

```bash
cd backend
uv sync --frozen --group dev
uv run --env-file ../.env uvicorn groceries_backend.api:app --reload --host 127.0.0.1 --port 8000
```

Comprueba que el backend responde y qué proveedor de IA está activo:

```bash
curl http://127.0.0.1:8000/health
```

En otra terminal, arranca el frontend. Tiene su propio `pyproject.toml` y `uv.lock`, igual que el backend:

```bash
cd frontend
uv sync --frozen
GROCERIES_API_URL=http://127.0.0.1:8000 uv run streamlit run app.py
```

La variable `GROCERIES_API_URL` solo la usa el frontend y solo durante ese proceso; no modifica el `.env` ni afecta al backend. El archivo [.env.example](.env.example) muestra los nombres de las variables de configuración sin incluir credenciales.

### Comandos CLI

Desde `backend/`, después de instalar las dependencias:

```bash
# Buscar productos en el catálogo sin credenciales externas
AI_PROVIDER=mock uv run groceries buy "leche semidesnatada"
```

## Pruebas e integración continua

GitHub Actions ejecuta las pruebas del backend en modo `mock` y las pruebas del gateway HTTP del frontend en cada `push` y `pull_request`. Las pruebas no requieren claves de Groq.

```bash
cd backend
uv run pytest -q

cd ../frontend
uv run --group dev pytest -q
```

Las pruebas del backend cubren CLI, API, búsqueda y selección; las pruebas marcadas `integration` recorren flujos con el catálogo real.

## Despliegue y demostración

La interfaz está publicada en [https://groceries-frontend-jj0d.onrender.com](https://groceries-frontend-jj0d.onrender.com) y se comunica con el servicio FastAPI mediante `GROCERIES_API_URL`. La ruta `/health` muestra el estado del servicio y sus recursos; la interfaz permite explorar la taxonomía, solicitar análisis de productos y revisar la cesta resultante.

Para una demostración, se puede seguir el flujo completo: abrir la aplicación, describir una compra, revisar las coincidencias, seleccionar cantidades y comprobar el total. La configuración de servicios se describe en `render.yaml`.
