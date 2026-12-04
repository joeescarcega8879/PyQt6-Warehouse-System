"""Datos del panel (dashboard) a través de la API: llegan juntos en GET /v1/almacen/dashboard.

La pantalla pide resumen, pendientes, estados, líneas y recepciones una tras otra al cargar;
la respuesta se guarda unos segundos para hacer una sola petición por carga.
"""

import time

from src.api import get_api
from src.api.convert import filas, qdt

_TTL_S = 2.0


class DashboardModel:
    _cache: dict | None = None
    _cuando: float = 0.0

    @classmethod
    def _datos(cls) -> dict:
        if cls._cache is None or time.monotonic() - cls._cuando > _TTL_S:
            cls._cache = get_api().get("/dashboard")  # ApiError: lo maneja el presenter
            cls._cuando = time.monotonic()
        return cls._cache

    @classmethod
    def invalidar(cls) -> None:
        cls._cache = None

    @classmethod
    def get_summary(cls) -> dict:
        cls.invalidar()  # primera llamada de cada carga: datos frescos
        return {k: int(v or 0) for k, v in cls._datos()["resumen"].items()}

    @classmethod
    def get_pending_count(cls) -> int:
        return int(get_api().get("/dashboard/pendientes")["pendientes"])

    @classmethod
    def get_status_counts(cls) -> dict[str, int]:
        return dict(cls._datos()["por_estado"])

    @classmethod
    def get_requests_per_line(cls) -> list[dict]:
        return [dict(x) for x in cls._datos()["por_linea"]]

    @classmethod
    def get_pending_requests(cls, limit: int = 6) -> list[dict]:
        out = []
        for p in cls._datos()["pendientes"][:limit]:
            fecha = qdt(p["requested_at"])
            out.append({**p, "requested_at": fecha.toLocalTime().toString("dd/MM/yyyy") if fecha else ""})
        return out

    @classmethod
    def get_recent_receipts(cls, limit: int = 5) -> list[dict]:
        return filas(cls._datos()["recepciones_recientes"][:limit])
