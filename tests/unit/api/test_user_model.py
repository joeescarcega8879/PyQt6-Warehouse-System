"""Modelo de usuarios sobre la API, y presenters de login y primer administrador."""

from types import SimpleNamespace

import pytest

from src.api import ApiError, set_api
from src.models.user_model import AuthenticatedUser, UserModel
from tests.unit.api.fakes import FakeApi

SESION = {
    "token": "ses-1",
    "usuario": {"user_id": 7, "username": "ana", "full_name": "Ana", "user_role": "supervisor",
                "is_active": True, "must_change_password": False, "bloqueado": False,
                "created_at": "2026-12-03T10:00:00+00:00"},
    "permisos": ["materials.create"],
}


@pytest.fixture
def api():
    fake = FakeApi()
    set_api(fake)
    yield fake
    set_api(None)


def test_login_opens_session(api):
    api.respuestas[("POST", "/sesion")] = SESION
    user, error = UserModel.authenticate_user("  Ana ", "Clave#123")
    assert error is None and api.token == "ses-1"
    assert user == AuthenticatedUser(7, "ana", "supervisor", "Ana", False, ["materials.create"])
    assert api.llamadas[0][2] == {"username": "Ana", "password": "Clave#123"}
    UserModel.logout()
    assert api.token is None


def test_login_error_message_comes_from_server(api):
    api.respuestas[("POST", "/sesion")] = ApiError(401, "Usuario o contraseña incorrectos, o cuenta bloqueada temporalmente.")
    user, error = UserModel.authenticate_user("ana", "x")
    assert user is None and "bloqueada" in error and api.token is None


def test_initial_admin(api):
    api.respuestas[("GET", "/estado")] = {"necesita_admin_inicial": True}
    api.respuestas[("POST", "/admin-inicial")] = SESION
    assert UserModel.needs_initial_admin() == (True, None)
    user, error = UserModel.create_initial_admin("Jefa", "Clave#123", "")
    assert error is None and user.username == "ana" and api.token == "ses-1"
    assert api.llamadas[-1][2] == {"username": "jefa", "password": "Clave#123", "full_name": None}


def test_change_own_password_replaces_the_session(api):
    api.token = "vieja"
    api.respuestas[("POST", "/yo/password")] = {**SESION, "token": "nueva"}
    user, error = UserModel.change_own_password("Actual#1", "Nueva#123")
    assert error is None and api.token == "nueva" and user.user_id == 7


def test_users_screen(api):
    filas = [
        {**SESION["usuario"], "user_id": 1, "username": "zoe", "full_name": None, "user_role": "viewer"},
        {**SESION["usuario"], "user_id": 2, "username": "beto", "full_name": "Alberto", "user_role": "admin"},
    ]
    api.respuestas[("GET", "/usuarios")] = lambda: [dict(f) for f in filas]
    lista = UserModel.list_users()
    assert [u["username"] for u in lista] == ["zoe", "beto"]  # orden por nombre ('' primero)
    assert lista[0]["full_name"] == "" and lista[0]["created_at"].isValid()
    assert [u["username"] for u in UserModel.list_users(search="ALBER")] == ["beto"]
    assert [u["username"] for u in UserModel.list_users(role="viewer")] == ["zoe"]
    assert UserModel.get_role_counts() == {"viewer": 1, "admin": 1}
    assert UserModel.get_user_by_id(2) == [(2, "beto", "Alberto", "admin", True)]


def test_create_and_update_user(api):
    api.respuestas[("POST", "/usuarios")] = {"user_id": 9}
    api.respuestas[("PATCH", "/usuarios/9")] = {}
    assert UserModel.create_user("Luis", "Clave#123", "Luis P", "operator", is_active=False) == (True, None)
    assert api.llamadas[0][2]["username"] == "luis"
    assert api.llamadas[1] == ("PATCH", "/usuarios/9", {"is_active": False}, None)
    assert UserModel.update_user_info(9, "Luis2", "L", "leader", True) == (True, None)
    assert api.llamadas[2][2] == {"username": "luis2", "full_name": "L", "user_role": "leader", "is_active": True}
    api.respuestas[("POST", "/usuarios/9/password")] = ApiError(403, "Solo un administrador…")
    assert UserModel.change_user_password(9, "Temporal#1") == (False, "Solo un administrador…")


# --- presenters --------------------------------------------------------------------------


class FakeLoginView:
    def __init__(self, user, password):
        self.login_request = SimpleNamespace(connect=lambda f: None)
        self._cred = (user, password)
        self.errores, self.cerrada = [], False

    def get_credentials(self):
        return self._cred

    def show_error(self, m):
        self.errores.append(m)

    def clear_form(self):
        pass

    def close_view(self):
        self.cerrada = True


def test_login_presenter(api):
    from src.presenters.login_presenter import LoginPresenter

    entrados = []
    api.respuestas[("POST", "/sesion")] = SESION
    v = FakeLoginView("ana", "Clave#123")
    LoginPresenter(v, entrados.append)._handle_login()
    assert v.cerrada and entrados[0].username == "ana"
    v2 = FakeLoginView("", "")
    LoginPresenter(v2, entrados.append)._handle_login()
    assert v2.errores and len(entrados) == 1


def test_first_admin_presenter(qapp, api):
    from src.presenters.first_admin_presenter import FirstAdminPresenter
    from src.views.first_admin_view import FirstAdminView

    creados = []
    api.respuestas[("POST", "/admin-inicial")] = SESION
    view = FirstAdminView()
    p = FirstAdminPresenter(view, creados.append)
    for datos, error in (
        ({"username": "a", "full_name": "A", "password": "Clave#123", "confirm": "Clave#123"}, "3 a 50"),
        ({"username": "jefa", "full_name": "", "password": "Clave#123", "confirm": "Clave#123"}, "nombre"),
        ({"username": "jefa", "full_name": "J", "password": "Clave#123", "confirm": "otra"}, "no coinciden"),
        ({"username": "jefa", "full_name": "J", "password": "debil", "confirm": "debil"}, "caracteres"),
    ):
        assert error in p._validate(datos)
    view.input_username.setText("Jefa")
    view.input_full_name.setText("Jefa")
    view.input_password.setText("Clave#123")
    view.input_confirm.setText("Clave#123")
    assert view.btn_create.isEnabled()  # la lista de requisitos se cumple
    p._create()
    assert creados and creados[0].username == "ana"
    assert view.result() == FirstAdminView.DialogCode.Accepted
