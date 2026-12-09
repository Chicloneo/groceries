# groceries.ai — Proyecto 3

Interfaz Streamlit y API FastAPI para explorar el flujo de compra de Proyecto 2
con una identidad visual propia inspirada en los colores del supermercado del
catálogo.

## Ejecutar la aplicación

Desde esta carpeta, instala las dependencias con `uv sync` y arranca la interfaz:

```bash
uv run streamlit run frontend/app.py
```

El proyecto reutiliza como dependencia local el backend de `../Proyecto-2` y
consulta el catálogo limpio que utiliza ese proyecto. Para usar el proveedor
mock durante desarrollo:

```bash
AI_PROVIDER=mock uv run streamlit run frontend/app.py
```

## Ejecutar la API

Desde esta carpeta, arranca el servicio FastAPI:

```bash
uv run uvicorn proyecto_3.api:app --reload --host 127.0.0.1 --port 8000
```

La API usa `AI_PROVIDER=mock` por defecto. Puedes consultar su estado en
`http://127.0.0.1:8000/health`, probar los endpoints en
`http://127.0.0.1:8000/docs` y enviar una búsqueda a `/analyze`:

```bash
curl -X POST http://127.0.0.1:8000/analyze \
  -H 'Content-Type: application/json' \
  -d '{"text":"Leche semidesnatada Hacendado 1 litro","postal_code":"28012"}'
```

Para usar Groq, configura `AI_PROVIDER=groq` y `GROQ_API_KEY` en el entorno
antes de arrancar la API.

`/selection` recibe el texto de elección y las opciones devueltas por `/analyze`.
Interpreta qué opción y cantidad quiere añadir la persona a la cesta simulada;
no crea pedidos ni registra compras.

La interfaz Streamlit actual sigue llamando al grafo de Proyecto 2 directamente.
La conexión HTTP entre Streamlit y esta API queda pendiente de la siguiente fase.
