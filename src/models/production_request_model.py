"""Solicitudes de producción a través de la API (/v1/almacen/solicitudes).

El servidor aplica el flujo (borrador → enviada → aprobada/rechazada; borrador → cancelada) y
cada cambio solo se hace desde el estado esperado: si otra persona ya la resolvió, falla.
Aprobar descuenta el stock en la misma operación, todo o nada.
"""

from src.api import ApiError, get_api
from src.api.convert import filas
from src.models._api_base import cantidad, escribir, leer, leer_uno


def _partidas(items: list[dict]) -> list[dict]:
    return [
        {"material_id": int(i["material_id"]), "quantity": cantidad(i["quantity"]), "unit": str(i["unit"]).strip()}
        for i in items
    ]


_ACCIONES = {"SUBMITTED": "enviar", "CANCELLED": "cancelar", "REJECTED": "rechazar", "APPROVED": "aprobar"}


class ProductionRequestModel:
    ENTITY_NAME = "production request"

    @staticmethod
    def create_request(
        line_id: int, requested_by: int, status: str, items: list[dict]
    ) -> tuple[bool, str | None, int | None]:
        """Crea el borrador (el solicitante es el usuario de la sesión). Con status SUBMITTED,
        además lo envía a aprobación."""
        api = get_api()
        r, error = escribir(lambda: api.post("/solicitudes", {"line_id": int(line_id), "items": _partidas(items)}))
        if error:
            return False, error, None
        request_id = r["request_id"]
        if status == "SUBMITTED":
            ok, error = ProductionRequestModel.change_status(request_id, "SUBMITTED")
            if not ok:
                return False, error, request_id
        return True, None, request_id

    @staticmethod
    def update_draft(request_id: int, line_id: int, items: list[dict]) -> tuple[bool, str | None]:
        body = {"line_id": int(line_id), "items": _partidas(items)}
        _, error = escribir(lambda: get_api().put(f"/solicitudes/{int(request_id)}", body))
        return error is None, error

    @staticmethod
    def change_status(request_id: int, new_status: str, resolved_by: int | None = None) -> tuple[bool, str | None]:
        accion = _ACCIONES.get(new_status)
        if accion is None:
            return False, "Estado no válido."
        _, error = escribir(lambda: get_api().post(f"/solicitudes/{int(request_id)}/{accion}"))
        return error is None, error

    @staticmethod
    def deactivate_request(request_id: int) -> tuple[bool, str | None]:
        _, error = escribir(lambda: get_api().post(f"/solicitudes/{int(request_id)}/desactivar"))
        return error is None, error

    @staticmethod
    def approve_request(request_id: int, approved_by: int) -> tuple[bool, str | None, list[dict]]:
        """(ok, error, faltantes). Los faltantes se calculan con el detalle de la solicitud cuando
        el servidor rechaza la aprobación por falta de stock."""
        try:
            get_api().post(f"/solicitudes/{int(request_id)}/aprobar")
        except ApiError as e:
            faltantes = ProductionRequestModel.get_stock_shortages(request_id) if e.status == 409 else []
            return False, e.mensaje, faltantes
        return True, None, []

    @staticmethod
    def get_stock_shortages(request_id: int) -> list[dict]:
        """Materiales cuya cantidad pedida (sumando partidas) supera el stock actual."""
        pedidos: dict[int, dict] = {}
        for i in ProductionRequestModel.get_items(request_id):
            p = pedidos.setdefault(
                i["material_id"],
                {"material_name": i["material_name"], "unit_of_measure": i["unit"],
                 "stock_quantity": i["stock_quantity"], "requested": 0.0},
            )
            p["requested"] += i["quantity"]
        return sorted(
            (p for p in pedidos.values() if p["requested"] > p["stock_quantity"]),
            key=lambda p: p["material_name"],
        )

    # ── Pantalla de solicitudes ───────────────────────────────────────────

    @staticmethod
    def list_requests(status: str | None = None, line_id: int | None = None, search: str | None = None) -> list[dict]:
        params = {"estado": status, "linea": line_id or None, "buscar": search}
        return leer("/solicitudes", params, contexto="listando solicitudes")

    @staticmethod
    def get_status_counts() -> dict[str, int]:
        return leer_uno("/solicitudes/conteo", contexto="contando solicitudes") or {}

    @staticmethod
    def get_items(request_id: int) -> list[dict]:
        detalle = leer_uno(f"/solicitudes/{int(request_id)}", contexto="partidas de la solicitud")
        return filas(detalle["items"]) if detalle else []

    @staticmethod
    def get_lines(active_only: bool = True) -> list[dict]:
        rows = leer("/lineas", contexto="listando líneas")
        return [
            {"line_id": linea["line_id"], "line_name": linea["line_name"], "is_active": linea["is_active"]}
            for linea in rows
            if linea["is_active"] or not active_only
        ]

    @staticmethod
    def get_material_stock(material_id: int) -> float | None:
        m = leer_uno(f"/materiales/{int(material_id)}", contexto="leyendo stock")
        return float(m["stock_quantity"]) if m else None
