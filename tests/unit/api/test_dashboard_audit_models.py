"""Modelos del dashboard y del visor de auditoría sobre la API."""

import json

import pytest

from src.api import set_api
from src.models.audit_model import AuditModel
from src.models.dashboard_model import DashboardModel
from tests.unit.api.fakes import FakeApi

DASH = {
    "resumen": {"pending": 1, "receipts_7d": 2, "receipts_total": 3, "materials": 4,
                "suppliers_active": 1, "suppliers_total": 2, "lines_active": 1, "lines_total": 1},
    "por_estado": {"SUBMITTED": 1},
    "por_linea": [{"line_name": "L1", "n": 1}],
    "pendientes": [{"request_id": 8, "line_name": "L1", "requested_by": "Ana",
                    "requested_at": "2026-12-03T15:00:00+00:00", "items": 2}],
    "recepciones_recientes": [{"receipt_id": 1, "material_name": "Acero", "unit_of_measure": "kg",
                               "supplier_name": "Aceros", "quantity_received": "5.000",
                               "received_at": "2026-12-03T15:00:00+00:00", "created_by": "jefa"}],
}


@pytest.fixture
def api():
    fake = FakeApi()
    set_api(fake)
    DashboardModel.invalidar()
    yield fake
    set_api(None)


def test_dashboard_is_one_request_per_load(api):
    api.respuestas[("GET", "/dashboard")] = DASH
    assert DashboardModel.get_summary()["materials"] == 4
    assert DashboardModel.get_status_counts() == {"SUBMITTED": 1}
    assert DashboardModel.get_requests_per_line() == [{"line_name": "L1", "n": 1}]
    p = DashboardModel.get_pending_requests()[0]
    assert p["items"] == 2 and len(p["requested_at"]) == 10  # dd/MM/yyyy
    r = DashboardModel.get_recent_receipts()[0]
    assert r["quantity_received"] == 5.0 and r["received_at"].isValid()
    assert [c[1] for c in api.llamadas] == ["/dashboard"]  # una sola petición
    DashboardModel.get_summary()  # la siguiente carga vuelve a pedir
    assert len(api.llamadas) == 2


def test_pending_badge(api):
    api.respuestas[("GET", "/dashboard/pendientes")] = {"pendientes": 3}
    assert DashboardModel.get_pending_count() == 3


def test_audit(api):
    api.respuestas[("GET", "/auditoria")] = lambda: [
        {"audit_id": 1, "user_id": 1, "username": "jefa", "action": "materials.created", "entity": "material",
         "entity_id": 3, "success": True, "meta": {"name": "Acero"}, "created_at": "2026-12-03T15:00:00+00:00"},
        {"audit_id": 2, "user_id": None, "username": "x", "action": "auth.login", "entity": None,
         "entity_id": None, "success": False, "meta": None, "created_at": "2026-12-03T15:00:00+00:00"},
    ]
    api.respuestas[("GET", "/auditoria/filtros")] = {"entidades": ["material"], "usuarios": [{"user_id": 1, "username": "jefa"}]}
    api.respuestas[("GET", "/auditoria/resumen")] = {
        "total": 5, "failed": 1,
        "intentos_login": [{"username": "x", "success": False, "attempt_time": "2026-12-03T15:00:00+00:00",
                            "known_user": False, "user_active": False}]}
    rows = AuditModel.list_logs(user_id=1, entity="material", success=False, days=None)
    assert api.llamadas[-1][3] == {"usuario": 1, "entidad": "material", "exito": "false", "dias": 3660, "limit": 500}
    assert json.loads(rows[0]["meta"]) == {"name": "Acero"} and rows[1]["meta"] == "" and rows[1]["entity"] == ""
    assert rows[0]["created_at"].isValid()
    AuditModel.list_logs()
    assert api.llamadas[-1][3]["dias"] == 7 and api.llamadas[-1][3]["exito"] is None
    assert AuditModel.get_entities() == ["material"]
    assert AuditModel.get_users() == [{"user_id": 1, "username": "jefa"}]
    assert AuditModel.get_today_summary() == {"total": 5, "failed": 1}
    assert AuditModel.get_recent_login_attempts()[0]["attempt_time"].isValid()
