"""Routers HTTP del API."""

from .analyze import router as analyze_router
from .health import router as health_router
from .selection import router as selection_router
from .taxonomy import router as taxonomy_router

__all__ = [
    "analyze_router",
    "health_router",
    "selection_router",
    "taxonomy_router",
]
