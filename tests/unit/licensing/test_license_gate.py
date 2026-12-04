"""Pantalla de activación, comprobación al arrancar y vigilancia de la licencia."""

from types import SimpleNamespace

import pytest
from PyQt6.QtWidgets import QDialog, QMessageBox

from src.licensing import config, license_gate
from src.licensing.lfs_client import (
    DemasiadosIntentos,
    EstadoLicencia,
    LfsError,
    LicenciaTerminada,
    SinConexion,
)

pytestmark = pytest.mark.ui


class FakeClient:
    def __init__(self, activated=True, ensure=None, activate=None, renew=None, licencia=None):
        self.activated = activated
        self._ensure = list(ensure or [])  # excepciones a lanzar en orden (None = OK)
        self._activate = activate
        self._renew = renew
        self._licencia = licencia
        self.renovaciones = 0
        self.consultas = 0
        self.estado = EstadoLicencia("pago", None, 0)
        self.activaciones = []
        self.olvidado = 0

    def is_activated(self):
        return self.activated

    def ensure_token(self):
        exc = self._ensure.pop(0) if self._ensure else None
        if exc:
            raise exc
        return "jwt"

    def renew(self):
        self.renovaciones += 1
        if self._renew:
            raise self._renew

    def licencia(self):
        self.consultas += 1
        if self._licencia:
            raise self._licencia
        return {"activa": True}

    def activate(self, clave, nombre_equipo):
        self.activaciones.append(clave)
        if self._activate:
            raise self._activate
        self.activated = True

    def olvidar(self):
        self.olvidado += 1
        self.activated = False


def _dialog_factory(resultados, avisos):
    def factory(client, aviso):
        avisos.append(aviso)
        code = resultados.pop(0)
        return SimpleNamespace(exec=lambda: code)

    return factory


ACEPTA, CANCELA = QDialog.DialogCode.Accepted, QDialog.DialogCode.Rejected


# --- ensure_license -----------------------------------------------------------------------


def test_activated_and_valid_goes_on(qapp):
    assert license_gate.ensure_license(FakeClient(), _dialog_factory([], []))


def test_not_activated_asks_for_key(qapp):
    avisos = []
    assert license_gate.ensure_license(FakeClient(activated=False), _dialog_factory([ACEPTA], avisos))
    assert avisos == [None]


def test_user_cancels_activation(qapp):
    assert not license_gate.ensure_license(FakeClient(activated=False), _dialog_factory([CANCELA], []))


def test_startup_always_asks_the_server(qapp):
    client = FakeClient()
    assert license_gate.ensure_license(client, _dialog_factory([], []))
    assert client.renovaciones == 1


def test_startup_offline_uses_grace(qapp):
    client = FakeClient(renew=SinConexion("sin red"))
    assert license_gate.ensure_license(client, _dialog_factory([], []))


def test_ended_license_asks_for_a_new_key(qapp):
    client = FakeClient(renew=LicenciaTerminada("x"))
    avisos = []
    assert license_gate.ensure_license(client, _dialog_factory([ACEPTA], avisos))
    assert client.olvidado == 1
    assert LicenciaTerminada.MENSAJE in avisos[0]


@pytest.mark.parametrize(
    "client",
    [
        FakeClient(renew=SinConexion("sin red"), ensure=[SinConexion("gracia agotada")]),
        FakeClient(renew=LfsError("500")),
    ],
)
def test_no_connection_or_server_error_stops(qapp, monkeypatch, client):
    mensajes = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: mensajes.append(a[2]))
    assert not license_gate.ensure_license(client, _dialog_factory([], []))
    assert "No se pudo comprobar la licencia" in mensajes[0]


# --- diálogo ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("exc", "texto"),
    [
        (LicenciaTerminada("x"), "no es válida"),
        (DemasiadosIntentos("x"), "Demasiados intentos"),
        (SinConexion("x"), "No hay conexión"),
        (LfsError("raro"), "raro"),
    ],
)
def test_dialog_shows_errors(qapp, exc, texto):
    d = license_gate.ActivationDialog(FakeClient(activated=False, activate=exc))
    d.clave_input.setText("  lfs_live_abcdefgh_xxx  ")
    d._activar()
    assert texto in d.banner.text.text()
    assert d.result() != ACEPTA


def test_dialog_empty_key_and_success(qapp):
    client = FakeClient(activated=False)
    d = license_gate.ActivationDialog(client, aviso="aviso previo")
    assert "aviso previo" in d.banner.text.text()
    d._activar()
    assert "Escribe la clave" in d.banner.text.text()
    d.clave_input.setText(" lfs_live_abcdefgh_xxx ")
    d._activar()
    assert client.activaciones == ["lfs_live_abcdefgh_xxx"]
    assert d.result() == ACEPTA


# --- monitor ------------------------------------------------------------------------------


def _check(qtbot, monitor, signal):
    with qtbot.waitSignal(signal, timeout=3000) as blocker:
        monitor.check()
    return blocker.args[0]


def test_monitor_reports_status(qtbot):
    client = FakeClient()
    m = license_gate.LicenseMonitor(client, 60_000)
    assert _check(qtbot, m, m.status_changed) == "Licencia perpetua"
    assert client.consultas == 1  # pregunta al servidor aunque el JWT local siga vigente


def test_monitor_detects_revocation_through_the_server(qtbot):
    m = license_gate.LicenseMonitor(FakeClient(licencia=LicenciaTerminada("x")), 60_000)
    assert _check(qtbot, m, m.terminated) == LicenciaTerminada.MENSAJE


def test_monitor_ignores_a_network_blip(qtbot):
    m = license_gate.LicenseMonitor(FakeClient(licencia=SinConexion("x")), 60_000)
    assert _check(qtbot, m, m.status_changed) == "Licencia perpetua"


def test_monitor_offline_does_not_query(qtbot):
    client = FakeClient()
    client.estado.sin_conexion = True
    m = license_gate.LicenseMonitor(client, 60_000)
    assert "(sin conexión)" in _check(qtbot, m, m.status_changed)
    assert client.consultas == 0


def test_monitor_terminates_on_ended_license(qtbot):
    m = license_gate.LicenseMonitor(FakeClient(ensure=[LicenciaTerminada("x")]), 60_000)
    m.start()
    assert _check(qtbot, m, m.terminated) == LicenciaTerminada.MENSAJE
    qtbot.waitUntil(lambda: not m._timer.isActive(), timeout=3000)


def test_monitor_terminates_without_grace(qtbot):
    m = license_gate.LicenseMonitor(FakeClient(ensure=[SinConexion("gracia agotada")]), 60_000)
    assert "gracia agotada" in _check(qtbot, m, m.terminated)


def test_describir():
    assert license_gate.describir(None) == ""
    e = EstadoLicencia("trial", 2**40, 0, sin_conexion=True)
    assert license_gate.describir(e).startswith("Licencia de prueba: quedan ")
    assert license_gate.describir(e).endswith("(sin conexión)")


# --- configuración ------------------------------------------------------------------------


def test_public_keys_split(tmp_path, monkeypatch):
    pem = "-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----\n"
    f = tmp_path / "k.pem"
    f.write_text(pem + "\n" + pem.replace("AAAA", "BBBB"))
    monkeypatch.setattr(config, "PUBLIC_KEY_FILE", f)
    keys = config.public_keys()
    assert len(keys) == 2 and keys[0] == pem and "BBBB" in keys[1]


def test_embedded_public_key_is_ed25519():
    from src.licensing.lfs_client import _load_public_keys

    assert len(_load_public_keys(config.public_keys())) >= 1
