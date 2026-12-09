"""Valores predeterminados de configuración del servicio.

Al importar este módulo, se configura un proveedor local por defecto y el
formato básico de los logs. Así la API también puede arrancar sin claves de IA.
"""

import logging
import os

DEFAULT_AI_PROVIDER = "mock"
DEFAULT_LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"

# El API debe funcionar sin claves en local y en CI. Una variable de entorno
# explícita sigue permitiendo activar Groq.
os.environ.setdefault("AI_PROVIDER", DEFAULT_AI_PROVIDER)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", DEFAULT_LOG_LEVEL),
    format=LOG_FORMAT,
)


def get_provider_name() -> str:
    """Devuelve el proveedor de IA configurado, sin exponer credenciales."""
    provider_name = os.getenv("AI_PROVIDER", DEFAULT_AI_PROVIDER)
    return provider_name.strip().casefold()
