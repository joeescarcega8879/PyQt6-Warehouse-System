"""Modelos de materiales, proveedores y líneas sobre la API."""

import pytest

from src.api import ApiError, set_api
from src.models.material_model import MaterialModel
from src.models.production_line_model import ProductionLineModel
from src.models.supplier_model import SupplierModel
from tests.unit.api.fakes import FakeApi

MATERIAL = {
    "material_id": 3, "material_name": "Tornillo", "description": None, "stock_quantity": "12.500",
    "unit_of_measure": "pz", "last_supplier": "Acme", "last_receipt_at": "2026-12-01T10:00:00+00:00",
    "receipt_count": 2, "request_item_count": 0,
}
PROVEEDOR = {
    "supplier_id": 5, "supplier_name": "Acme", "contact_department": "Ventas", "phone": None,
    "email": "a@acme.mx", "address": None, "notes": None, "is_active": True,
    "created_at": "2026-12-01T10:00:00+00:00", "created_by_name": None, "receipt_count": 1,
}
LINEA = {"line_id": 2, "line_name": "Ensamble", "description": None, "is_active": True,
         "request_count": 3, "open_count": 1}


@pytest.fixture
def api():
    fake = FakeApi()
    set_api(fake)
    yield fake
    set_api(None)


def test_materials_screen(api):
    api.respuestas[("GET", "/materiales")] = lambda: [dict(MATERIAL)]
    api.respuestas[("GET", "/materiales/unidades")] = ["kg", "pz"]
    rows = MaterialModel.list_materials("torn", "pz")
    assert api.llamadas[-1][3] == {"buscar": "torn", "unidad": "pz"}
    m = rows[0]
    assert m["description"] == "" and m["stock_quantity"] == 12.5 and m["last_receipt_at"].isValid()
    assert MaterialModel.get_units() == ["kg", "pz"]
    assert MaterialModel.count_all() == 1


def test_material_writes(api):
    api.respuestas[("POST", "/materiales")] = {}
    api.respuestas[("PATCH", "/materiales/3")] = ApiError(409, "Ya existe un material con ese nombre.")
    api.respuestas[("DELETE", "/materiales/3")] = None
    assert MaterialModel.add_material("Tuerca", "  ", "pz") == (True, None)
    assert api.llamadas[-1][2] == {"material_name": "Tuerca", "description": None, "unit_of_measure": "pz"}
    assert MaterialModel.update_material(3, "x", "d", "pz") == (False, "Ya existe un material con ese nombre.")
    assert MaterialModel.delete_material(3) == (True, None)


def test_material_picker(api):
    api.respuestas[("GET", "/materiales")] = lambda: [dict(MATERIAL), {**MATERIAL, "material_id": 1, "material_name": "Acero"}]
    api.respuestas[("GET", "/materiales/3")] = dict(MATERIAL)
    api.respuestas[("GET", "/materiales/9")] = ApiError(404, "material no encontrado")
    assert MaterialModel.get_all_materials() == [(1, "Acero", None, "pz"), (3, "Tornillo", None, "pz")]
    assert MaterialModel.search_by_id(3) == [(3, "Tornillo", None, "pz")]
    assert MaterialModel.search_by_id(9) == []
    assert MaterialModel.search_by_name("TORN") == [(3, "Tornillo", None, "pz")]


def test_errors_on_lists_return_empty(api):
    api.respuestas[("GET", "/materiales")] = ApiError(0, "Sin conexión")
    assert MaterialModel.list_materials() == [] and MaterialModel.get_all_materials() == []


def test_suppliers(api):
    api.respuestas[("GET", "/proveedores")] = lambda: [dict(PROVEEDOR)]
    api.respuestas[("POST", "/proveedores")] = {"supplier_id": 11}
    api.respuestas[("PATCH", "/proveedores/5")] = {}
    api.respuestas[("GET", "/proveedores/conteo")] = {"active": 1, "inactive": 0}
    api.respuestas[("GET", "/proveedores/5/recepciones")] = [
        {"receipt_id": 1, "material_name": "Tornillo", "unit_of_measure": "pz",
         "quantity_received": "3.000", "receipt_timestamp": "2026-12-01T10:00:00+00:00"}]
    s = SupplierModel.list_suppliers("acme", None)[0]
    assert api.llamadas[-1][3] == {"buscar": "acme", "estado": "todos"}
    assert s["phone"] == "" and s["created_by_name"] == "—" and s["created_at"].isValid()
    SupplierModel.list_suppliers(active=False)
    assert api.llamadas[-1][3]["estado"] == "inactivos"
    assert SupplierModel.add_supplier("Beta", 1, "Compras", email=" b@b.mx ") == (True, None, 11)
    assert api.llamadas[-1][2]["email"] == "b@b.mx" and "created_by" not in api.llamadas[-1][2]
    assert SupplierModel.update_supplier(5, "Acme", "Ventas", is_active=False) == (True, None)
    assert SupplierModel.get_counts() == {"active": 1, "inactive": 0}
    assert SupplierModel.get_recent_receipts(5)[0]["quantity_received"] == 3.0
    assert SupplierModel.get_all_suppliers() == [(5, "Acme", "Ventas", None, "a@acme.mx", None, None, True)]


def test_lines(api):
    api.respuestas[("GET", "/lineas")] = lambda: [dict(LINEA)]
    api.respuestas[("POST", "/lineas")] = {}
    api.respuestas[("PATCH", "/lineas/2")] = ApiError(403, "no tienes permiso para esta acción")
    assert ProductionLineModel.list_lines()[0]["description"] == ""
    assert ProductionLineModel.add_production_line("L2", "", True) == (True, None)
    assert api.llamadas[-1][2] == {"line_name": "L2", "description": None, "is_active": True}
    assert ProductionLineModel.update_production_line(2, "L", "", False) == (False, "no tienes permiso para esta acción")
    assert ProductionLineModel.search_by_name("ensam") == [(2, "Ensamble", None, True)]
