"""Proveedores a través de la API (/v1/almacen/proveedores)."""

from src.api import get_api
from src.models._api_base import escribir, leer, leer_uno, texto

_TEXTOS = ("contact_department", "phone", "email", "address", "notes")


def _tupla(s: dict) -> tuple:
    """(supplier_id, supplier_name, contact_department, phone, email, address, notes, is_active)."""
    return (s["supplier_id"], s["supplier_name"], *(s.get(k) for k in _TEXTOS), s["is_active"])


def _cuerpo(supplier_name, contact_department, phone, email, address, notes, is_active) -> dict:
    return {
        "supplier_name": supplier_name,
        "contact_department": texto(contact_department),
        "phone": texto(phone),
        "email": texto(email),
        "address": texto(address),
        "notes": texto(notes),
        "is_active": is_active,
    }


class SupplierModel:
    TABLE_NAME = "suppliers"
    ENTITY_NAME = "supplier"

    @staticmethod
    def add_supplier(
        supplier_name: str,
        created_by: int,  # lo pone el servidor (usuario de la sesión); se conserva la firma
        contact_department: str | None,
        phone: str | None = None,
        email: str | None = None,
        address: str | None = None,
        notes: str | None = None,
        is_active: bool = True,
    ) -> tuple[bool, str | None, int | None]:
        body = _cuerpo(supplier_name, contact_department, phone, email, address, notes, is_active)
        s, error = escribir(lambda: get_api().post("/proveedores", body))
        return error is None, error, (s or {}).get("supplier_id")

    @staticmethod
    def update_supplier(
        supplier_id: int,
        supplier_name: str,
        contact_department: str | None,
        phone: str | None = None,
        email: str | None = None,
        address: str | None = None,
        notes: str | None = None,
        is_active: bool = True,
    ) -> tuple[bool, str | None]:
        body = _cuerpo(supplier_name, contact_department, phone, email, address, notes, is_active)
        _, error = escribir(lambda: get_api().patch(f"/proveedores/{int(supplier_id)}", body))
        return error is None, error

    @staticmethod
    def get_all_suppliers() -> list[tuple]:
        rows = leer("/proveedores", {"estado": "todos"}, contexto="listando proveedores")
        return [_tupla(s) for s in sorted(rows, key=lambda s: s["supplier_id"])]

    @staticmethod
    def search_by_supplier_id(supplier_id: int) -> list[tuple]:
        s = leer_uno(f"/proveedores/{int(supplier_id)}", contexto="buscando proveedor")
        return [_tupla(s)] if s else []

    @staticmethod
    def search_by_supplier_name(supplier_name: str) -> list[tuple]:
        buscado = (supplier_name or "").strip().lower()
        rows = leer("/proveedores", {"estado": "todos", "buscar": supplier_name}, contexto="buscando proveedores")
        return [_tupla(s) for s in rows if buscado in s["supplier_name"].lower()]

    # ── Pantalla de proveedores ───────────────────────────────────────────

    @staticmethod
    def list_suppliers(search: str | None = None, active: bool | None = True) -> list[dict]:
        estado = "todos" if active is None else ("activos" if active else "inactivos")
        rows = leer("/proveedores", {"buscar": search, "estado": estado}, contexto="listando proveedores")
        for s in rows:
            for k in _TEXTOS:
                s[k] = s.get(k) or ""
            s["created_by_name"] = s.get("created_by_name") or "—"
        return rows

    @staticmethod
    def get_counts() -> dict:
        try:
            return get_api().get("/proveedores/conteo")
        except Exception:  # noqa: BLE001 (como antes: sin datos, ceros)
            return {"active": 0, "inactive": 0}

    @staticmethod
    def get_recent_receipts(supplier_id: int, limit: int = 4) -> list[dict]:
        return leer(
            f"/proveedores/{int(supplier_id)}/recepciones",
            {"limit": limit},
            contexto="recepciones recientes del proveedor",
        )
