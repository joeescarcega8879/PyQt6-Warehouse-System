"""Cliente HTTP de `/v1/almacen` con las dos credenciales del servidor.

- `Authorization: Bearer <JWT de licencia>`: lo da el cliente LFS (lo renueva solo).
- `X-Almacen-Sesion: <sesión del usuario>`: la da el servidor al iniciar sesión.

Por qué no se usa `LfsClient.request`: ese método trata cualquier 401 como "licencia terminada" y
borra la activación del equipo. Aquí un 401 puede ser también una contraseña mal escrita o una
sesión de usuario caducada, así que se distingue por el mensaje del servidor:

- "licencia inválida": se renueva el JWT una vez; si sigue, la licencia terminó (señal
  `licencia_terminada`, la app se cierra).
- cualquier otro 401 con sesión abierta: la sesión del usuario ya no vale (señal
  `sesion_invalida`, la app vuelve al login).
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from PyQt6.QtCore import QObject, pyqtSignal

from src.licensing.lfs_client import LicenciaTerminada, LfsError, SinConexion

logger = logging.getLogger(__name__)

PREFIX = "/v1/almacen"
SESION_HEADER = "X-Almacen-Sesion"
LICENCIA_INVALIDA = "licencia inválida"  # app/api_public/licencias.py (_INVALIDA)

MSG_SIN_CONEXION = "Sin conexión con el servidor. Revisa tu internet e intenta de nuevo."
MSG_VALIDACION = "Los datos capturados no son válidos. Revisa la información."
MSG_SERVIDOR = "El servidor tuvo un problema. Intenta de nuevo en unos minutos."
MSG_LIMITE = "Demasiados intentos. Espera un minuto e intenta de nuevo."
MSG_SIN_PERMISO = "No tienes permiso para realizar esta acción."


class ApiError(Exception):
    """Error para mostrar al usuario. `status` 0 = sin conexión."""

    def __init__(self, status: int, mensaje: str) -> None:
        super().__init__(mensaje)
        self.status = status
        self.mensaje = mensaje


class _Eventos(QObject):
    licencia_terminada = pyqtSignal(str)
    sesion_invalida = pyqtSignal(str)


eventos = _Eventos()


def _detalle(r: httpx.Response) -> str | None:
    try:
        d = r.json().get("detail")
    except (ValueError, AttributeError):
        return None
    return d if isinstance(d, str) else None


def _sin_nulos(params: dict | None) -> dict | None:
    if not params:
        return None
    return {k: v for k, v in params.items() if v is not None and v != ""}


class AlmacenApi:
    def __init__(self, lfs, base_url: str, *, http: httpx.Client | None = None, timeout_s: float = 20):
        self.lfs = lfs
        self._http = http or httpx.Client(base_url=base_url, timeout=timeout_s, verify=True)
        self.token: str | None = None  # sesión del usuario

    # --- licencia ---------------------------------------------------------------------

    def _terminar(self) -> ApiError:
        eventos.licencia_terminada.emit(LicenciaTerminada.MENSAJE)
        return ApiError(401, LicenciaTerminada.MENSAJE)

    def _jwt_licencia(self, renovar: bool) -> str:
        try:
            if renovar:
                self.lfs.renew()
            token = self.lfs.ensure_token()
        except LicenciaTerminada:
            raise self._terminar() from None
        except SinConexion:
            raise ApiError(0, MSG_SIN_CONEXION) from None
        except LfsError as exc:
            logger.warning("error de licencia: %s", exc)
            raise ApiError(0, MSG_SERVIDOR) from None
        if self.lfs.estado is not None and self.lfs.estado.sin_conexion:
            # En gracia sin conexión la app sigue abierta, pero sin datos del servidor.
            raise ApiError(0, MSG_SIN_CONEXION)
        return token

    # --- petición ---------------------------------------------------------------------

    def request(self, method: str, path: str, *, json: Any = None, params: dict | None = None) -> Any:
        r = None
        for intento in range(2):
            headers = {"Authorization": f"Bearer {self._jwt_licencia(renovar=intento == 1)}"}
            if self.token:
                headers[SESION_HEADER] = self.token
            try:
                r = self._http.request(
                    method, PREFIX + path, json=json, params=_sin_nulos(params), headers=headers
                )
            except httpx.TransportError:
                raise ApiError(0, MSG_SIN_CONEXION) from None
            if r.status_code == 401 and _detalle(r) == LICENCIA_INVALIDA:
                if intento == 0:
                    continue  # quizá el JWT acaba de caducar: se renueva y se reintenta
                raise self._terminar()
            break

        if r.status_code == 204:
            return None
        if r.is_success:
            return r.json()

        detalle = _detalle(r)
        if r.status_code == 401 and self.token:
            # La sesión del usuario ya no vale (desactivado, contraseña cambiada, caducada).
            self.token = None
            mensaje = detalle or "Tu sesión terminó. Inicia sesión de nuevo."
            eventos.sesion_invalida.emit(mensaje)
            raise ApiError(401, mensaje)
        if r.status_code == 429:
            raise ApiError(429, MSG_LIMITE)
        if r.status_code >= 500:
            logger.error("error %s en %s %s", r.status_code, method, path)
            raise ApiError(r.status_code, MSG_SERVIDOR)
        if r.status_code == 422 and (detalle is None or detalle == "petición inválida"):
            raise ApiError(422, MSG_VALIDACION)
        if r.status_code == 403 and detalle is None:
            raise ApiError(403, MSG_SIN_PERMISO)
        raise ApiError(r.status_code, detalle or MSG_SERVIDOR)

    def get(self, path: str, params: dict | None = None) -> Any:
        return self.request("GET", path, params=params)

    def post(self, path: str, json: Any = None) -> Any:
        return self.request("POST", path, json={} if json is None else json)

    def put(self, path: str, json: Any) -> Any:
        return self.request("PUT", path, json=json)

    def patch(self, path: str, json: Any) -> Any:
        return self.request("PATCH", path, json=json)

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)

    def cerrar_sesion(self) -> None:
        self.token = None
