"""Ayudas comunes de los modelos que leen y escriben a través de la API."""

import logging
from typing import Any, Callable

from src.api import ApiError, get_api
from src.api.convert import filas

logger = logging.getLogger(__name__)


def leer(path: str, params: dict | None = None, *, contexto: str) -> list[dict]:
    """GET de una lista. Ante un error devuelve [] (como `_fetch_all_safe` con la base local)."""
    try:
        return filas(get_api().get(path, params))
    except ApiError as e:
        logger.warning("%s: %s", contexto, e.mensaje)
        return []


def leer_uno(path: str, *, contexto: str) -> dict | None:
    try:
        return get_api().get(path)
    except ApiError as e:
        if e.status != 404:
            logger.warning("%s: %s", contexto, e.mensaje)
        return None


def escribir(fn: Callable[[], Any]) -> tuple[Any, str | None]:
    """Ejecuta una escritura; devuelve (resultado, None) o (None, mensaje para el usuario)."""
    try:
        return fn(), None
    except ApiError as e:
        return None, e.mensaje


def texto(v: str | None) -> str | None:
    """Cadena recortada o None (el servidor guarda NULL para los campos vacíos)."""
    if v is None:
        return None
    v = str(v).strip()
    return v or None


def cantidad(v) -> str:
    """Cantidad con 3 decimales exactos, como texto: 0.1 + 0.2 no llega como 0.30000000000000004."""
    from decimal import ROUND_HALF_UP, Decimal

    return str(Decimal(str(v)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))
