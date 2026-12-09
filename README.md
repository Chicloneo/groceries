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
  requirements.txt       Dependencias de Streamlit
  assets/                Imágenes que usa la interfaz
backend/
  pyproject.toml          Dependencias y configuración de FastAPI
  src/groceries_backend/ API y lógica de compra
  data/catalog.csv       Catálogo activo de Madrid Centro
  models/                Clasificador entrenado y sus metadatos
.streamlit/config.toml   Tema de Streamlit
render.yaml              Blueprint con los dos servicios de Render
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

## Despliegue en Render

El archivo `render.yaml` define dos servicios en la región de Frankfurt:

- `groceries-frontend`: aplicación Streamlit pública. Usa el plan gratuito por
  defecto y puede suspenderse tras un periodo sin tráfico.
- `groceries-api`: servicio FastAPI privado, accesible solo desde la red de
  Render. Usa el plan `0.5c-512mb`, que es de pago. Si el modelo o las
  dependencias superan la memoria disponible, habrá que elegir un plan mayor.

Para desplegarlos:

1. En Render, crea un **Blueprint** conectado a este repositorio y selecciona
   la rama `deploy`.
2. Render leerá `render.yaml` y propondrá crear los dos servicios. Confirma la
   región `frankfurt` para ambos, para que puedan comunicarse por la red
   privada.
3. Introduce `GROQ_API_KEY` cuando Render la solicite. Se guarda como secreto
   únicamente en el servicio privado `groceries-api`. No configures la clave
   en Streamlit ni la guardes en el repositorio.
4. Completa la creación del Blueprint. Render conecta automáticamente el
   frontend con la dirección interna de la API mediante `GROCERIES_API_URL`.

El frontend llama a FastAPI desde el servidor de Streamlit, no desde el
navegador. La API no queda expuesta a Internet. Para mantener Streamlit siempre
activo, cambia el plan de `groceries-frontend` a uno de pago en `render.yaml`.
No se necesita Docker: ambos servicios usan el runtime nativo de Python de
Render.
