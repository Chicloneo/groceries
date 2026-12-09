"""Valores predeterminados de configuración del servicio."""

import logging
import os

# El API debe funcionar sin claves en local y en CI. Una variable de entorno
# explícita sigue permitiendo activar Groq.
os.environ.setdefault("AI_PROVIDER", "mock")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


def get_provider_name() -> str:
    """Devuelve el proveedor de IA configurado, sin exponer credenciales."""
    return os.getenv("AI_PROVIDER", "mock").strip().casefold()
