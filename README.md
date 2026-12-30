# groceries.ai

Asistente para preparar una compra mediante lenguaje natural. La aplicación combina una interfaz web, una API, un clasificador de productos entrenado con scikit-learn, una búsqueda determinista y un proveedor de IA para interpretar peticiones y selecciones.

## Aplicación

La interfaz web está disponible en [groceries.ai](https://groceries-ai.streamlit.app). El frontend Streamlit consume el backend FastAPI mediante HTTP.

El usuario describe lo que necesita, consulta las opciones encontradas en el catálogo, selecciona productos y cantidades, y obtiene el total estimado de la cesta. El backend también publica una API documentada con OpenAPI en `/docs`.

## Cómo funciona

1. El frontend obtiene la taxonomía de productos desde la API y envía la petición a `POST /analyze`.
2. El proveedor de IA estructura la petición. El clasificador local de scikit-learn aporta categorías y subcategorías.
3. La búsqueda Python compara la petición con el catálogo y devuelve opciones con sus datos y precios.
4. El usuario elige productos y cantidades. `POST /selection` interpreta la selección y el frontend actualiza la cesta y el total.

La IA interpreta texto; el catálogo y el código de la aplicación aportan los nombres, formatos, precios, resultados de búsqueda y cálculos. Los precios corresponden a los datos almacenados en el catálogo y no se consultan en tiempo real.

## Arquitectura

```text
.
├── backend/
│   ├── data/catalog.csv                 Catálogo de productos
│   ├── models/                          Clasificador y manifiesto de entrenamiento
│   ├── src/groceries_backend/
│   │   ├── api.py                       Aplicación FastAPI
│   │   ├── routers/                     Rutas de salud, taxonomía y compra
│   │   ├── classifier/                  Carga, inferencia y entrenamiento
│   │   ├── shopping/                    Interpretación, búsqueda y selección
│   │   ├── ai_client.py                 Proveedor Groq o mock
│   │   └── cli.py                       Comandos de terminal
│   ├── tests/                           Pruebas del backend y el clasificador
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

## Datos y evaluación

El entrenamiento elimina nombres duplicados conservando la etiqueta mayoritaria. La partición con `random_state=42` estratifica por subcategoría. Las etiquetas con un solo producto se mantienen en el conjunto de entrenamiento y se identifican en el resumen y el manifiesto.

El artefacto versionado se encuentra en `backend/models/clasificador_productos.joblib`; su manifiesto asociado registra el hash SHA-256, la configuración, el origen de datos y las métricas. Con la partición actual, el entrenamiento usa 2.845 productos y la evaluación 712:

| Métrica en evaluación | Resultado |
| --- | ---: |
| Accuracy de categoría | 0,9242 |
| Macro F1 de categoría | 0,9108 |
| Accuracy de subcategoría | 0,8652 |
| Macro F1 de subcategoría | 0,8228 |

Las métricas describen esta partición del catálogo y no garantizan el mismo rendimiento con otros datos.

## Proveedor de IA

`AI_PROVIDER` selecciona el proveedor:

- `groq` usa la API de Groq mediante el cliente compatible con OpenAI. El modelo predeterminado es `openai/gpt-oss-20b`, configurable con `GROQ_MODEL`.
- `mock` simula las respuestas estructuradas y permite ejecutar pruebas y desarrollo sin credenciales externas.

El proveedor interpreta la petición de compra y la selección del usuario. La clasificación y búsqueda local siguen siendo responsabilidad de scikit-learn y Python. La variable `GROQ_API_KEY` se configura solo en el entorno del backend o como secreto del servicio; no se incluye en el repositorio ni se necesita en el frontend. El registro de asistencia de IA y sus aportaciones está en [AI_USAGE.md](AI_USAGE.md).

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

# Clasificar nombres de productos
uv run groceries classify "leche entera" "bebida de avena" --top-k 3

# Entrenar, evaluar y generar el modelo y su manifiesto
uv run groceries train-classifier --random-state 42
```

`groceries-train-classifier` ofrece el mismo comando de entrenamiento. Se pueden indicar rutas y parámetros adicionales con `--data`, `--model`, `--manifest`, `--test-size`, `--random-state` y `--C`.

## Pruebas e integración continua

GitHub Actions ejecuta las pruebas del backend en modo `mock` y las pruebas del gateway HTTP del frontend en cada `push` y `pull_request`. Las pruebas no requieren claves de Groq.

```bash
cd backend
uv run pytest -q

cd ../frontend
uv run --group dev pytest -q
```

Las pruebas del backend cubren CLI, API, entrenamiento reproducible, guardado y carga del modelo e inferencia; las pruebas marcadas `integration` recorren flujos con el catálogo y el clasificador.

## Despliegue y demostración

La interfaz está publicada en [https://groceries-frontend-jj0d.onrender.com](https://groceries-frontend-jj0d.onrender.com) y se comunica con el servicio FastAPI mediante `GROCERIES_API_URL`. La ruta `/health` muestra el estado del servicio y sus recursos; la interfaz permite explorar la taxonomía, solicitar análisis de productos y revisar la cesta resultante.

Para una demostración, se puede seguir el flujo completo: abrir la aplicación, describir una compra, revisar las coincidencias, seleccionar cantidades y comprobar el total. La configuración de servicios se describe en `render.yaml`.
