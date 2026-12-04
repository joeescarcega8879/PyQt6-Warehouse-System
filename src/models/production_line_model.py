"""Líneas de producción a través de la API (/v1/almacen/lineas)."""

from src.api import get_api
from src.models._api_base import escribir, leer, leer_uno, texto


def _tupla(linea: dict) -> tuple:
    """(line_id, line_name, description, is_active), para el selector genérico."""
    return (linea["line_id"], linea["line_name"], linea.get("description"), linea["is_active"])


class ProductionLineModel:
    TABLE_NAME = "production_lines"
    ENTITY_NAME = "production line"

    @staticmethod
    def add_production_line(name: str, description: str, is_active: bool) -> tuple[bool, str | None]:
        body = {"line_name": name, "description": texto(description), "is_active": is_active}
        _, error = escribir(lambda: get_api().post("/lineas", body))
        return error is None, error

    @staticmethod
    def update_production_line(
        line_id: int, line_name: str, description: str, is_active: bool
    ) -> tuple[bool, str | None]:
        body = {"line_name": line_name, "description": texto(description), "is_active": is_active}
        _, error = escribir(lambda: get_api().patch(f"/lineas/{int(line_id)}", body))
        return error is None, error

    @staticmethod
    def get_all_production_lines() -> list[tuple]:
        rows = leer("/lineas", contexto="listando líneas")
        return [_tupla(linea) for linea in sorted(rows, key=lambda linea: linea["line_id"])]

    @staticmethod
    def search_by_id(line_id: int) -> list[tuple]:
        linea = leer_uno(f"/lineas/{int(line_id)}", contexto="buscando línea")
        return [_tupla(linea)] if linea else []

    @staticmethod
    def search_by_name(line_name: str) -> list[tuple]:
        buscado = (line_name or "").strip().lower()
        rows = leer("/lineas", contexto="buscando líneas")
        return [_tupla(linea) for linea in rows if buscado in linea["line_name"].lower()]

    # ── Pantalla de líneas ────────────────────────────────────────────────

    @staticmethod
    def list_lines() -> list[dict]:
        """Líneas con su número de solicitudes activas y abiertas."""
        rows = leer("/lineas", contexto="listando líneas")
        for linea in rows:
            linea["description"] = linea.get("description") or ""
        return rows
