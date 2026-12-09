# Uso de inteligencia artificial

## IA integrada en la aplicación

La aplicación ofrece Groq como proveedor real y un proveedor `mock` para desarrollo y pruebas. La selección se realiza en `backend/src/groceries_backend/ai_client.py`, mediante una función tipada que devuelve los modelos Pydantic esperados por el flujo.

El proveedor real utiliza la API de Groq, compatible con el cliente OpenAI. El modelo predeterminado es `openai/gpt-oss-20b` y puede cambiarse con `GROQ_MODEL`.

La IA interviene en dos tareas: interpretar la petición de compra en campos estructurados y resolver qué opción o cantidad ha indicado el usuario. Las respuestas se validan con Pydantic. La clasificación de categorías y subcategorías, la búsqueda por nombre y características, la lectura de precios y el cálculo de la cesta se realizan con código Python, scikit-learn y el catálogo.

En CI y en pruebas locales se puede seleccionar `AI_PROVIDER=mock`, sin conexión externa ni clave. El modo mock simula las dos respuestas estructuradas.

## Configuración

La clave `GROQ_API_KEY` se configura como variable de entorno local o como secreto del servicio backend en Render. No se configura en el frontend ni se incluye en el repositorio. `.env.example` documenta los nombres de las variables sin contener credenciales.
