"""Capa de API: cabeceras, licencia, sesión del usuario y traducción de errores."""

import json

import httpx
import pytest
from PyQt6.QtCore import QDateTime

from src.api import client as api_client
from src.api.client import AlmacenApi, ApiError
from src.api.convert import fila, qdt
from tests.unit.api.fakes import FakeLfs, LicenciaTerminada, SinConexion


def _api(handler, lfs=None, token=None):
    api = AlmacenApi(lfs or FakeLfs(), "https://lfs.test", http=httpx.Client(
        base_url="https://lfs.test", transport=httpx.MockTransport(handler)))
    api.token = token
    return api


def _resp(status, body=None):
    return httpx.Response(status, json=body) if body is not None else httpx.Response(status)


@pytest.fixture
def senales(qapp):
    recibidas = {"licencia": [], "sesion": []}
    a = api_client.eventos.licencia_terminada.connect(recibidas["licencia"].append)
    b = api_client.eventos.sesion_invalida.connect(recibidas["sesion"].append)
    yield recibidas
    api_client.eventos.licencia_terminada.disconnect(a)
    api_client.eventos.sesion_invalida.disconnect(b)


def test_sends_license_and_session_headers(senales):
    vistas = []

    def handler(req):
        vistas.append(req)
        return _resp(200, [{"ok": 1}])

    api = _api(handler, token="ses-1")
    assert api.get("/materiales", params={"buscar": "x", "unidad": None, "vacio": ""}) == [{"ok": 1}]
    req = vistas[0]
    assert req.url.path == "/v1/almacen/materiales"
    assert dict(req.url.params) == {"buscar": "x"}  # sin None ni cadenas vacías
    assert req.headers["Authorization"] == "Bearer lic-1"
    assert req.headers["X-Almacen-Sesion"] == "ses-1"


def test_post_without_body_sends_empty_object(senales):
    cuerpos = []

    def handler(req):
        cuerpos.append(json.loads(req.content))
        return _resp(200, {"ok": True})

    _api(handler).post("/solicitudes/1/enviar")
    assert cuerpos == [{}]


def test_invalid_license_is_renewed_once_then_retried(senales):
    def handler(req):
        if req.headers["Authorization"] == "Bearer lic-1":
            return _resp(401, {"detail": "licencia inválida"})
        return _resp(200, {"ok": True})

    lfs = FakeLfs()
    assert _api(handler, lfs).get("/estado") == {"ok": True}
    assert lfs.renovaciones == 1
    assert senales["licencia"] == []


def test_license_still_invalid_ends_the_app(senales):
    lfs = FakeLfs()
    with pytest.raises(ApiError) as e:
        _api(lambda r: _resp(401, {"detail": "licencia inválida"}), lfs).get("/estado")
    assert e.value.status == 401 and lfs.renovaciones == 1
    assert senales["licencia"] == [LicenciaTerminada.MENSAJE]


def test_revoked_license_on_renew_ends_the_app(senales):
    lfs = FakeLfs(renew_error=LicenciaTerminada("x"))
    with pytest.raises(ApiError):
        _api(lambda r: _resp(401, {"detail": "licencia inválida"}), lfs).get("/estado")
    assert senales["licencia"] == [LicenciaTerminada.MENSAJE]


def test_wrong_password_does_not_touch_license_or_session(senales):
    api = _api(lambda r: _resp(401, {"detail": "Usuario o contraseña incorrectos."}))
    with pytest.raises(ApiError) as e:
        api.post("/sesion", {"username": "a", "password": "b"})
    assert e.value.mensaje == "Usuario o contraseña incorrectos."
    assert senales == {"licencia": [], "sesion": []}


def test_rejected_session_goes_back_to_login(senales):
    api = _api(lambda r: _resp(401, {"detail": "sesión de usuario inválida o caducada"}), token="ses")
    with pytest.raises(ApiError):
        api.get("/materiales")
    assert api.token is None
    assert senales["sesion"] == ["sesión de usuario inválida o caducada"]
    assert senales["licencia"] == []


@pytest.mark.parametrize(
    ("status", "body", "mensaje"),
    [
        (409, {"detail": "Ya existe un material con ese nombre."}, "Ya existe un material con ese nombre."),
        (422, {"detail": "petición inválida"}, api_client.MSG_VALIDACION),
        (422, {"detail": "La contraseña debe tener al menos 8 caracteres."}, "La contraseña debe tener al menos 8 caracteres."),
        (403, {"detail": "no tienes permiso para esta acción"}, "no tienes permiso para esta acción"),
        (429, {"detail": "demasiados intentos"}, api_client.MSG_LIMITE),
        (500, None, api_client.MSG_SERVIDOR),
        (502, None, api_client.MSG_SERVIDOR),
    ],
)
def test_error_messages(senales, status, body, mensaje):
    with pytest.raises(ApiError) as e:
        _api(lambda r: _resp(status, body), token="ses").get("/x")
    assert (e.value.status, e.value.mensaje) == (status, mensaje)


def test_no_connection(senales):
    def caido(req):
        raise httpx.ConnectError("sin red")

    with pytest.raises(ApiError) as e:
        _api(caido).get("/x")
    assert e.value.status == 0 and e.value.mensaje == api_client.MSG_SIN_CONEXION
    for lfs in (FakeLfs(ensure_error=SinConexion("x")), FakeLfs(sin_conexion=True)):
        with pytest.raises(ApiError) as e:
            _api(lambda r: _resp(200, {}), lfs).get("/x")
        assert e.value.status == 0


def test_no_content(senales):
    assert _api(lambda r: _resp(204)).delete("/materiales/1") is None


def test_convert_dates_and_numbers():
    d = qdt("2026-12-03T20:15:30.123456Z")
    assert isinstance(d, QDateTime) and d.isValid() and d.toUTC().toString("yyyy-MM-dd HH:mm") == "2026-12-03 20:15"
    assert qdt(None) is None and qdt("") is None
    f = fila({"created_at": "2026-12-03T20:15:30+00:00", "stock_quantity": "12.500", "otro": "x"})
    assert f["stock_quantity"] == 12.5 and f["otro"] == "x" and f["created_at"].isValid()
