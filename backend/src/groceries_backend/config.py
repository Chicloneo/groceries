"""Valores predeterminados de configuración del servicio.

Al importar este módulo, se configura Groq como proveedor predeterminado y el
formato básico de los logs.
"""

import logging
import os

DEFAULT_AI_PROVIDER = "groq"
DEFAULT_LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
CATALOG_POSTAL_CODE = "28012"

# Groq es el proveedor normal de Proyecto 3. Para trabajar sin credenciales,
# se puede elegir explícitamente ``AI_PROVIDER=mock`` en el entorno.
os.environ.setdefault("AI_PROVIDER", DEFAULT_AI_PROVIDER)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", DEFAULT_LOG_LEVEL),
    format=LOG_FORMAT,
)


def get_provider_name() -> str:
    """Devuelve el proveedor de IA configurado, sin exponer credenciales."""
    provider_name = os.getenv("AI_PROVIDER", DEFAULT_AI_PROVIDER)
    return provider_name.strip().casefold()
