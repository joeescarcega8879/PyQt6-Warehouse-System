"""Pantalla de activación y vigilancia de la licencia.

- Al arrancar: si la app no está activada, pide la clave; si lo está, renueva el JWT. Si el
  servidor dice que la licencia terminó, lo avisa y deja escribir otra clave.
- Mientras corre: cada minuto comprueba la licencia en un hilo aparte (sin congelar la UI). Si
  terminó (revocada, vencida, equipo liberado) o se agotó la gracia sin conexión, la app se cierra.

La protección real está en el servidor; esto guía al usuario honesto.
"""

from __future__ import annotations

import logging
import platform
import threading
from collections.abc import Callable

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from src.licensing.lfs_client import (
    DemasiadosIntentos,
    LfsError,
    LicenciaTerminada,
    SinConexion,
)
from src.views import components as ui

logger = logging.getLogger(__name__)


def describir(estado) -> str:
    if estado is None:
        return ""
    texto = "Licencia de prueba" if estado.tipo == "trial" else "Licencia"
    if estado.dias_restantes is None:
        texto += " perpetua"
    else:
        texto += f": quedan {estado.dias_restantes} días"
    if estado.sin_conexion:
        texto += " (sin conexión)"
    return texto


class ActivationDialog(QDialog):
    """Pide la clave de licencia y la activa en este equipo."""

    def __init__(self, client, aviso: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.client = client
        self.setWindowTitle("Activar licencia — Warehouse System")
        self.setMinimumWidth(480)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 28, 28, 24)
        lay.setSpacing(16)
        lay.addWidget(ui.label("Activar licencia", "h1"))
        lay.addWidget(
            ui.label(
                "Escribe la clave de licencia que recibiste. Solo se pide la primera vez "
                "en este equipo.",
                "muted",
                wrap=True,
            )
        )
        self.banner = ui.Banner("error")
        self.banner.setVisible(False)
        lay.addWidget(self.banner)
        if aviso:
            self.banner.show_message(aviso, "warning")

        self.clave_box = ui.InputBox("lfs_live_xxxxxxxx_…  o  lfs_trial_xxxxxxxx_…", large=True)
        self.clave_input = self.clave_box.edit
        lay.addLayout(ui.field("Clave de licencia", self.clave_box))

        botones = QHBoxLayout()
        botones.addStretch(1)
        self.btn_salir = ui.button("Salir")
        self.btn_activar = ui.button("Activar", "primary")
        self.btn_activar.setDefault(True)
        botones.addWidget(self.btn_salir)
        botones.addWidget(self.btn_activar)
        lay.addLayout(botones)

        self.btn_salir.clicked.connect(self.reject)
        self.btn_activar.clicked.connect(self._activar)
        self.clave_input.returnPressed.connect(self._activar)

    def _error(self, mensaje: str) -> None:
        self.banner.show_message(mensaje, "error")

    def _activar(self) -> None:
        clave = self.clave_input.text().strip()
        if not clave:
            self._error("Escribe la clave de licencia.")
            return
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.client.activate(clave, nombre_equipo=platform.node() or "equipo")
        except LicenciaTerminada:
            self._error("La clave no es válida, ya terminó o no admite más equipos.")
        except DemasiadosIntentos:
            self._error("Demasiados intentos. Espera unos minutos y vuelve a probar.")
        except SinConexion:
            self._error("No hay conexión con el servidor de licencias. Revisa tu internet.")
        except LfsError as exc:
            logger.warning("activación fallida: %s", exc)
            self._error(f"No se pudo activar: {exc}")
        else:
            logger.info("licencia activada en este equipo")
            self.accept()
        finally:
            QGuiApplication.restoreOverrideCursor()


def verificar_en_servidor(client) -> None:
    """Pregunta al servidor (renueva el JWT) para enterarse ya de una revocación.

    Sin conexión, sigue con el JWT guardado mientras dure la gracia (lanza SinConexion si no).
    """
    try:
        client.renew()
    except SinConexion:
        client.ensure_token()


def ensure_license(client, dialog_factory: Callable[..., QDialog] = ActivationDialog) -> bool:
    """Deja seguir solo con una licencia válida. False si el usuario sale o no hay forma."""
    aviso = None
    while True:
        if not client.is_activated():
            if dialog_factory(client, aviso).exec() != QDialog.DialogCode.Accepted:
                return False
            return True
        try:
            verificar_en_servidor(client)
        except LicenciaTerminada:
            # renew() ya borró los tokens: se vuelve a pedir una clave.
            client.olvidar()
            aviso = f"{LicenciaTerminada.MENSAJE} Si tienes una clave nueva, escríbela."
            continue
        except SinConexion as exc:
            QMessageBox.critical(
                None,
                "Licencia",
                f"No se pudo comprobar la licencia: {exc}.\n\n"
                "Conéctate a internet y vuelve a abrir la aplicación.",
            )
            return False
        except LfsError as exc:
            QMessageBox.critical(None, "Licencia", f"No se pudo comprobar la licencia: {exc}.")
            return False
        return True


class LicenseMonitor(QObject):
    """Comprueba la licencia periódicamente sin bloquear la interfaz."""

    terminated = pyqtSignal(str)  # mensaje para el usuario; la app debe cerrarse
    status_changed = pyqtSignal(str)

    def __init__(self, client, interval_ms: int, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.client = client
        self._busy = threading.Lock()
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.check)
        # Se emite desde el hilo de trabajo; la conexión a un slot de Qt va en cola al hilo
        # del QTimer, que es quien puede pararlo.
        self.terminated.connect(self._timer.stop)

    def start(self) -> None:
        self.status_changed.emit(describir(self.client.estado))
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def check(self) -> None:
        if not self._busy.acquire(blocking=False):
            return  # la comprobación anterior sigue en curso (p. ej. red lenta)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            self.client.ensure_token()
            if not self.client.estado.sin_conexion:
                # El JWT local dura 15 min; el servidor revalida la licencia en cada petición,
                # así una revocación se nota en el siguiente minuto.
                try:
                    self.client.licencia()
                except (SinConexion, ValueError):
                    pass  # corte momentáneo o respuesta rara: la gracia la decide ensure_token
        except LicenciaTerminada:
            self.terminated.emit(LicenciaTerminada.MENSAJE)
        except SinConexion as exc:
            self.terminated.emit(
                f"Sin conexión con el servidor de licencias y se agotó el tiempo de gracia "
                f"({exc}). Conéctate a internet y vuelve a abrir la aplicación."
            )
        except LfsError as exc:
            logger.warning("comprobación de licencia fallida: %s", exc)
        else:
            self.status_changed.emit(describir(self.client.estado))
        finally:
            self._busy.release()
