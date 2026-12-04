"""Visor de auditoría a través de la API (/v1/almacen/auditoria).

La auditoría la escribe el servidor en cada operación; la app solo la consulta.
"""

import json

from src.api import ApiError, get_api
from src.models._api_base import leer, leer_uno

_TODO_EL_PERIODO = 3660  # el servidor muestra 7 días si no se indica nada


class AuditModel:
    @staticmethod
    def list_logs(user_id: int | None = None, entity: str | None = None, success: bool | None = None,
                  days: int | None = 7, limit: int = 500) -> list[dict]:
        params = {
            "usuario": user_id or None,
            "entidad": entity or None,
            "exito": None if success is None else str(bool(success)).lower(),
            "dias": int(days) if days else _TODO_EL_PERIODO,
            "limit": limit,
        }
        rows = leer("/auditoria", params, contexto="listando auditoría")
        for r in rows:
            r["entity"] = r.get("entity") or ""
            r["meta"] = json.dumps(r["meta"], ensure_ascii=False) if r.get("meta") else ""
        return rows

    @staticmethod
    def get_entities() -> list[str]:
        f = leer_uno("/auditoria/filtros", contexto="filtros de auditoría") or {}
        return f.get("entidades", [])

    @staticmethod
    def get_users() -> list[dict]:
        f = leer_uno("/auditoria/filtros", contexto="filtros de auditoría") or {}
        return f.get("usuarios", [])

    @staticmethod
    def get_today_summary() -> dict:
        r = leer_uno("/auditoria/resumen", contexto="resumen de auditoría") or {}
        return {"total": int(r.get("total") or 0), "failed": int(r.get("failed") or 0)}

    @staticmethod
    def get_recent_login_attempts(limit: int = 6) -> list[dict]:
        try:
            r = get_api().get("/auditoria/resumen")
        except ApiError:
            return []
        from src.api.convert import filas

        return filas(r.get("intentos_login", [])[:limit])
