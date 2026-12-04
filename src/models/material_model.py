"""Materiales a través de la API (/v1/almacen/materiales)."""

import logging

from src.api import ApiError, get_api
from src.models._api_base import escribir, leer, leer_uno, texto

logger = logging.getLogger(__name__)


def _tupla(m: dict) -> tuple:
    """(material_id, material_name, description, unit_of_measure), para el selector genérico."""
    return (m["material_id"], m["material_name"], m.get("description"), m["unit_of_measure"])


class MaterialModel:
    TABLE_NAME = "materials"
    ENTITY_NAME = "material"

    @staticmethod
    def add_material(name: str, description: str, unit: str) -> tuple[bool, str | None]:
        body = {"material_name": name, "description": texto(description), "unit_of_measure": unit}
        _, error = escribir(lambda: get_api().post("/materiales", body))
        return error is None, error

    @staticmethod
    def update_material(material_id: int, name: str, description: str, unit: str) -> tuple[bool, str | None]:
        body = {"material_name": name, "description": texto(description), "unit_of_measure": unit}
        _, error = escribir(lambda: get_api().patch(f"/materiales/{int(material_id)}", body))
        return error is None, error

    @staticmethod
    def delete_material(material_id: int) -> tuple[bool, str | None]:
        _, error = escribir(lambda: get_api().delete(f"/materiales/{int(material_id)}"))
        return error is None, error

    @staticmethod
    def get_all_materials() -> list[tuple]:
        rows = leer("/materiales", contexto="listando materiales")
        return [_tupla(m) for m in sorted(rows, key=lambda m: m["material_id"])]

    @staticmethod
    def search_by_id(material_id: int) -> list[tuple]:
        m = leer_uno(f"/materiales/{int(material_id)}", contexto="buscando material")
        return [_tupla(m)] if m else []

    @staticmethod
    def search_by_name(material_name: str) -> list[tuple]:
        texto_buscado = (material_name or "").strip().lower()
        rows = leer("/materiales", {"buscar": material_name}, contexto="buscando materiales")
        return [_tupla(m) for m in rows if texto_buscado in m["material_name"].lower()]

    # ── Pantalla de materiales ────────────────────────────────────────────

    @staticmethod
    def list_materials(search: str | None = None, unit: str | None = None) -> list[dict]:
        """Materiales con su último proveedor, fecha de última recepción y recuentos."""
        rows = leer("/materiales", {"buscar": search, "unidad": unit}, contexto="listando materiales")
        for m in rows:
            m["description"] = m.get("description") or ""
        return rows

    @staticmethod
    def get_units() -> list[str]:
        try:
            return get_api().get("/materiales/unidades")
        except ApiError as e:
            logger.warning("listando unidades: %s", e.mensaje)
            return []

    @staticmethod
    def count_all() -> int:
        return len(leer("/materiales", contexto="contando materiales"))
