"""Recepciones de proveedor a través de la API (/v1/almacen/recepciones).

El stock lo mantiene el servidor: sube con cada recepción y nunca queda negativo (un cambio que
lo dejaría así se rechaza con un mensaje que nombra el material).
"""

from src.api import get_api
from src.models._api_base import cantidad, escribir, leer, leer_uno, texto


class SupplierReceiptModel:
    ENTITY_NAME = "supplier receipt"

    @staticmethod
    def add_receipt(
        material_id: int,
        supplier_id: int,
        quantity_received: float,
        created_by: int,  # lo pone el servidor (usuario de la sesión)
        notes: str | None = None,
    ) -> tuple[bool, str | None, int | None]:
        body = {
            "material_id": int(material_id),
            "supplier_id": int(supplier_id),
            "quantity_received": cantidad(quantity_received),
            "notes": texto(notes),
        }
        r, error = escribir(lambda: get_api().post("/recepciones", body))
        return error is None, error, (r or {}).get("receipt_id")

    @staticmethod
    def update_receipt(
        receipt_id: int, material_id: int, supplier_id: int, quantity_received: float, notes: str | None
    ) -> tuple[bool, str | None]:
        body = {
            "material_id": int(material_id),
            "supplier_id": int(supplier_id),
            "quantity_received": cantidad(quantity_received),
            "notes": texto(notes),
        }
        _, error = escribir(lambda: get_api().patch(f"/recepciones/{int(receipt_id)}", body))
        return error is None, error

    @staticmethod
    def delete_receipt(receipt_id: int) -> tuple[bool, str | None]:
        _, error = escribir(lambda: get_api().delete(f"/recepciones/{int(receipt_id)}"))
        return error is None, error

    # ── Pantalla de recepciones ───────────────────────────────────────────

    @staticmethod
    def list_receipts(search: str | None = None, supplier_id: int | None = None, days: int | None = None) -> list[dict]:
        """Recepciones con material, proveedor y usuario, de la más reciente a la más antigua."""
        params = {"buscar": search, "proveedor": supplier_id or None, "dias": days or None}
        return leer("/recepciones", params, contexto="listando recepciones")

    @staticmethod
    def get_suppliers(active_only: bool = True) -> list[dict]:
        rows = leer("/proveedores", {"estado": "activos" if active_only else "todos"}, contexto="listando proveedores")
        return [
            {"supplier_id": s["supplier_id"], "supplier_name": s["supplier_name"], "is_active": s["is_active"]}
            for s in rows
        ]

    @staticmethod
    def get_counts() -> dict:
        r = leer_uno("/recepciones/conteo", contexto="contando recepciones") or {}
        return {"total": int(r.get("total") or 0), "last_7d": int(r.get("last_7d") or 0)}

    @staticmethod
    def get_material_stock(material_id: int) -> float | None:
        m = leer_uno(f"/materiales/{int(material_id)}", contexto="leyendo stock")
        return float(m["stock_quantity"]) if m else None
