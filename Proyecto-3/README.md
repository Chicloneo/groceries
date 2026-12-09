# groceries.ai — Proyecto 3

Interfaz Streamlit y API FastAPI para explorar el flujo de compra de Proyecto 2
con una identidad visual propia inspirada en los colores del supermercado del
catálogo.

## Ejecutar la aplicación

Desde esta carpeta, instala las dependencias con `uv sync`. La interfaz se
comunica con la API, así que arranca ambos procesos en terminales separadas.

Terminal 1, backend:

```bash
uv run uvicorn proyecto_3.api:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2, frontend:

```bash
uv run streamlit run frontend/app.py
```

El proyecto reutiliza como dependencia local el backend de `../Proyecto-2` y
consulta el catálogo limpio que utiliza ese proyecto. La API usa Groq por
defecto, así que `GROQ_API_KEY` debe estar disponible en el entorno del backend.
Para trabajar sin credenciales, arranca la API con `AI_PROVIDER=mock`.

## Ejecutar la API

Desde esta carpeta, arranca el servicio FastAPI:

```bash
uv run uvicorn proyecto_3.api:app --reload --host 127.0.0.1 --port 8000
```

El frontend usa `http://127.0.0.1:8000` por defecto. Para apuntarlo a otro
servidor, define `GROCERIES_API_URL` antes de arrancar Streamlit. Por ejemplo:

```bash
GROCERIES_API_URL=http://127.0.0.1:8000 uv run streamlit run frontend/app.py
```

La API usa `AI_PROVIDER=groq` por defecto. Puedes consultar su estado en
`http://127.0.0.1:8000/health`, probar los endpoints en
`http://127.0.0.1:8000/docs` y enviar una búsqueda a `/analyze`:

```bash
curl -X POST http://127.0.0.1:8000/analyze \
  -H 'Content-Type: application/json' \
  -d '{"text":"Leche semidesnatada Hacendado 1 litro","postal_code":"28012"}'
```

Para usar el modo mock, configura `AI_PROVIDER=mock` en el entorno antes de
arrancar la API.

`/selection` recibe el texto de elección y las opciones devueltas por `/analyze`.
Interpreta qué opción y cantidad quiere añadir la persona a la cesta simulada;
no crea pedidos ni registra compras.

El frontend consulta `/analyze` para buscar productos y `/selection` para
interpretar las elecciones con Groq. Cuando hay opciones pendientes, el chat se
usa para elegir entre ellas; para iniciar otra búsqueda, usa el formulario.
La cesta y sus cantidades se mantienen en la sesión de Streamlit.
