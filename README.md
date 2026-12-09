# groceries.ai

Asistente de compra con una interfaz Streamlit y una API FastAPI independiente.
El frontend consume la API por HTTP; solo el backend contiene Groq, el catálogo
y el clasificador.

## Estructura

```text
frontend/
  app.py                 Interfaz Streamlit
  gateway.py             Cliente HTTP de la API
  api_models.py          Contratos HTTP del frontend
  requirements.txt       Dependencias de Streamlit Community Cloud
  assets/                Imágenes que usa la interfaz
backend/
  pyproject.toml          Dependencias y punto de entrada de FastAPI Cloud
  src/groceries_backend/ API y lógica de compra
  data/catalog.csv       Catálogo activo de Madrid Centro
  models/                Clasificador entrenado y sus metadatos
.streamlit/config.toml   Tema de Streamlit Community Cloud
```

## Ejecución local

Se requiere Python 3.14. En una terminal, arranca la API:

```bash
cd backend
uv sync
uv run fastapi dev
```

Configura `GROQ_API_KEY` en el entorno del backend. Para el proveedor real, la
API usa Groq; `AI_PROVIDER=mock` permite trabajar sin llamadas a Groq.

En otra terminal, desde la raíz del repositorio, instala el frontend y arranca
Streamlit:

```bash
python -m pip install -r frontend/requirements.txt
streamlit run frontend/app.py
```

El frontend usa `http://127.0.0.1:8000` por defecto. Para otra dirección,
define `GROCERIES_API_URL` en el entorno o en Streamlit Secrets. La API ofrece
`/health`, `/taxonomy`, `/analyze`, `/selection` y `/docs`.

## Despliegue

### FastAPI Cloud

1. En FastAPI Cloud, selecciona este repositorio y establece `backend` como
   **Application Directory**.
2. Configura `GROQ_API_KEY` como secreto del servicio. Puedes dejar
   `AI_PROVIDER` sin definir; su valor predeterminado es `groq`.
3. Desde `backend/`, ejecuta `uv run fastapi deploy` y conserva la URL pública
   que devuelve el CLI.

### Streamlit Community Cloud

1. Despliega la rama `deploy` con el archivo de entrada `frontend/app.py`.
2. En las opciones avanzadas, selecciona Python 3.14.
3. Añade `GROCERIES_API_URL` en Secrets con la URL pública del backend, sin una
   barra final. La clave de Groq debe permanecer en FastAPI Cloud y no debe
   configurarse en Streamlit.

Las dos aplicaciones se despliegan por separado. Streamlit envía las
peticiones desde su servidor a la API; el navegador no llama directamente a
FastAPI.
