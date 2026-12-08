# groceries.ai — Proyecto 3

Interfaz Streamlit para explorar el flujo de compra de Proyecto 2 con una
identidad visual propia inspirada en los colores del supermercado del catálogo.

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
