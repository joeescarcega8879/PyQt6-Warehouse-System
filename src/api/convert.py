"""Conversión de los JSON de la API a los tipos que esperan los presenters.

Con QSqlQuery las fechas llegaban como QDateTime y los NUMERIC como número; los presenters
las formatean con `.toLocalTime().toString(...)` y `float(...)`. Así no cambian.
"""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import QDateTime, Qt

FECHAS = (
    "created_at",
    "receipt_timestamp",
    "last_receipt_at",
    "requested_at",
    "approved_at",
    "received_at",
    "attempt_time",
)
NUMEROS = ("stock_quantity", "quantity_received", "quantity", "requested")


def qdt(iso: str | None) -> QDateTime | None:
    if not iso:
        return None
    d = QDateTime.fromString(iso, Qt.DateFormat.ISODateWithMs)
    if not d.isValid():
        d = QDateTime.fromString(iso, Qt.DateFormat.ISODate)
    return d if d.isValid() else None


def num(v: Any) -> float | None:
    return None if v is None else float(v)


def fila(d: dict) -> dict:
    """Copia de la fila con fechas a QDateTime y cantidades a float."""
    out = dict(d)
    for k in FECHAS:
        if k in out:
            out[k] = qdt(out[k])
    for k in NUMEROS:
        if k in out:
            out[k] = num(out[k])
    return out


def filas(lista: list[dict]) -> list[dict]:
    return [fila(d) for d in lista]
