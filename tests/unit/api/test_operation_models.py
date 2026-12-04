"""Modelos de recepciones y solicitudes de producción sobre la API."""

import pytest

from src.api import ApiError, set_api
from src.models._api_base import cantidad
from src.models.production_request_model import ProductionRequestModel
from src.models.supplier_receipt_model import SupplierReceiptModel
from tests.unit.api.fakes import FakeApi


@pytest.fixture
def api():
    fake = FakeApi()
    set_api(fake)
    yield fake
    set_api(None)


def test_quantities_travel_as_exact_text():
    assert cantidad(0.1 + 0.2) == "0.300"
    assert cantidad(12) == "12.000" and cantidad("1.2345") == "1.235"


def test_receipts(api):
    api.respuestas[("POST", "/recepciones")] = {"receipt_id": 4}
    api.respuestas[("PATCH", "/recepciones/4")] = ApiError(409, "No se puede: el stock de «Acero» quedaría en negativo")
    api.respuestas[("DELETE", "/recepciones/4")] = None
    api.respuestas[("GET", "/recepciones")] = [
        {"receipt_id": 4, "material_id": 1, "material_name": "Acero", "unit_of_measure": "kg", "supplier_id": 2,
         "supplier_name": "Aceros", "quantity_received": "5.000", "receipt_timestamp": "2026-12-01T10:00:00+00:00",
         "notes": None, "created_by_name": "jefa"}]
    api.respuestas[("GET", "/recepciones/conteo")] = {"total": 1, "last_7d": 1}
    api.respuestas[("GET", "/materiales/1")] = {"stock_quantity": "5.000"}
    api.respuestas[("GET", "/proveedores")] = [{"supplier_id": 2, "supplier_name": "Aceros", "is_active": True, "created_at": None}]
    assert SupplierReceiptModel.add_receipt(1, 2, 0.1 + 0.2, 99, "  ") == (True, None, 4)
    assert api.llamadas[-1][2] == {"material_id": 1, "supplier_id": 2, "quantity_received": "0.300", "notes": None}
    ok, error = SupplierReceiptModel.update_receipt(4, 1, 2, 1, "x")
    assert not ok and "«Acero»" in error
    assert SupplierReceiptModel.delete_receipt(4) == (True, None)
    r = SupplierReceiptModel.list_receipts("rc-4", 2, 7)[0]
    assert api.llamadas[-1][3] == {"buscar": "rc-4", "proveedor": 2, "dias": 7}
    assert r["quantity_received"] == 5.0 and r["receipt_timestamp"].isValid()
    SupplierReceiptModel.list_receipts()
    assert api.llamadas[-1][3] == {"buscar": None, "proveedor": None, "dias": None}
    assert SupplierReceiptModel.get_counts() == {"total": 1, "last_7d": 1}
    assert SupplierReceiptModel.get_material_stock(1) == 5.0
    assert SupplierReceiptModel.get_suppliers() == [{"supplier_id": 2, "supplier_name": "Aceros", "is_active": True}]
    assert api.llamadas[-1][3] == {"estado": "activos"}


DETALLE = {
    "request_id": 8, "status": "SUBMITTED",
    "items": [
        {"item_id": 1, "material_id": 1, "material_name": "Acero", "quantity": "4.000", "unit": "kg", "stock_quantity": "6.000"},
        {"item_id": 2, "material_id": 1, "material_name": "Acero", "quantity": "3.000", "unit": "kg", "stock_quantity": "6.000"},
        {"item_id": 3, "material_id": 2, "material_name": "Pintura", "quantity": "1.000", "unit": "L", "stock_quantity": "9.000"},
    ],
}


def test_request_flow(api):
    api.respuestas[("POST", "/solicitudes")] = {"request_id": 8}
    api.respuestas[("POST", "/solicitudes/8/enviar")] = {}
    api.respuestas[("PUT", "/solicitudes/8")] = {}
    api.respuestas[("POST", "/solicitudes/8/cancelar")] = ApiError(409, "No se puede cancelar SP-8: está enviada")
    items = [{"material_id": 1, "quantity": 2.5, "unit": " kg "}]
    assert ProductionRequestModel.create_request(3, 99, "SUBMITTED", items) == (True, None, 8)
    assert api.llamadas[0][2] == {"line_id": 3, "items": [{"material_id": 1, "quantity": "2.500", "unit": "kg"}]}
    assert api.llamadas[1][1] == "/solicitudes/8/enviar"
    assert ProductionRequestModel.update_draft(8, 3, items) == (True, None)
    assert ProductionRequestModel.change_status(8, "CANCELLED") == (False, "No se puede cancelar SP-8: está enviada")
    assert ProductionRequestModel.change_status(8, "RARO")[0] is False


def test_approval_and_shortages(api):
    api.respuestas[("GET", "/solicitudes/8")] = DETALLE
    api.respuestas[("POST", "/solicitudes/8/aprobar")] = ApiError(409, "No se puede aprobar SP-8, falta stock — …")
    ok, error, faltantes = ProductionRequestModel.approve_request(8, 1)
    assert not ok and "falta stock" in error
    assert faltantes == [{"material_name": "Acero", "unit_of_measure": "kg", "stock_quantity": 6.0, "requested": 7.0}]
    api.respuestas[("POST", "/solicitudes/8/aprobar")] = {}
    assert ProductionRequestModel.approve_request(8, 1) == (True, None, [])
    api.respuestas[("POST", "/solicitudes/8/aprobar")] = ApiError(403, "sin permiso")
    assert ProductionRequestModel.approve_request(8, 1) == (False, "sin permiso", [])


def test_request_screen(api):
    api.respuestas[("GET", "/solicitudes")] = [{"request_id": 8, "requested_at": "2026-12-01T10:00:00+00:00", "approved_at": None}]
    api.respuestas[("GET", "/solicitudes/conteo")] = {"SUBMITTED": 1}
    api.respuestas[("GET", "/solicitudes/8")] = DETALLE
    api.respuestas[("GET", "/lineas")] = [{"line_id": 1, "line_name": "A", "is_active": True},
                                          {"line_id": 2, "line_name": "B", "is_active": False}]
    r = ProductionRequestModel.list_requests("SUBMITTED", 1, "sp-8")[0]
    assert api.llamadas[-1][3] == {"estado": "SUBMITTED", "linea": 1, "buscar": "sp-8"}
    assert r["requested_at"].isValid() and r["approved_at"] is None
    assert ProductionRequestModel.get_status_counts() == {"SUBMITTED": 1}
    assert [i["quantity"] for i in ProductionRequestModel.get_items(8)] == [4.0, 3.0, 1.0]
    assert [linea["line_id"] for linea in ProductionRequestModel.get_lines()] == [1]
    assert [linea["line_id"] for linea in ProductionRequestModel.get_lines(active_only=False)] == [1, 2]
