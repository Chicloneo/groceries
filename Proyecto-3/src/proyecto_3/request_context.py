"""Acceso a los datos compartidos por las rutas del API."""

from __future__ import annotations

from fastapi import Request


def get_request_id(request: Request) -> str:
    """Devuelve el identificador asignado a la petición HTTP actual."""
    return request.state.request_id
