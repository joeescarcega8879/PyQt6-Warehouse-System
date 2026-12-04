# Copia de clients/python/lfs_client.py del repo Licences-for-Services-App (commit 95d2dd8).
# No editar aquí: actualizar en el repo de licencias y volver a copiar.
"""Cliente de referencia del servicio de licencias LFS para apps de escritorio en Python.

Dependencias: httpx, PyJWT[crypto], keyring.

Uso básico:

    client = LfsClient(
        base_url="https://lic.example.com",
        public_keys=[PEM_LLAVE_PUBLICA],          # embebida en la app
        app_name="mi-app",
        app_version="1.2.0",
    )
    if not client.is_activated():
        client.activate(clave_que_escribe_el_usuario, nombre_equipo="PC de Ana")
    r = client.request("GET", "/v1/datos/articulos", params={"limit": 50})

IMPORTANTE: la protección real está en el servidor. Todo lo que hace este módulo en el equipo
(verificar el JWT, cerrar la app al terminar la licencia, la gracia sin conexión) puede
saltárselo quien modifique el binario. Sirve para guiar al usuario honesto, no como barrera.
"""

from __future__ import annotations

import contextlib
import hashlib
import platform

# subprocess solo se usa para leer el ID de máquina en macOS (ioreg, sin shell).
import subprocess  # nosec B404
import threading
import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ISSUER = "lfs"
AUDIENCE = "lfs-api"
RENEW_MARGIN_S = 120  # renueva cuando al JWT le quedan menos de 2 minutos
DEFAULT_OFFLINE_GRACE_S = {"pago": 24 * 3600, "trial": 0}


# --- errores -----------------------------------------------------------------------------


class LfsError(Exception):
    pass


class LicenciaTerminada(LfsError):
    """El servidor rechazó la licencia (revocada, vencida, equipo liberado...)."""

    MENSAJE = "Tu licencia o periodo de prueba terminó."


class SinConexion(LfsError):
    """No se pudo contactar con el servidor y no queda gracia sin conexión."""


class DemasiadosIntentos(LfsError):
    pass


class AlmacenInseguro(LfsError):
    """No hay un almacén seguro para el refresh token."""


# --- ID del equipo -----------------------------------------------------------------------


def _machine_id() -> str:
    system = platform.system()
    if system == "Windows":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ) as key:
            return str(winreg.QueryValueEx(key, "MachineGuid")[0])
    if system == "Darwin":
        # Comando fijo con ruta absoluta y sin shell.
        out = subprocess.run(  # nosec B603
            ["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        ).stdout
        for line in out.splitlines():
            if "IOPlatformUUID" in line:
                return line.split('"')[-2]
    for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        p = Path(path)
        if p.is_file() and (value := p.read_text().strip()):
            return value
    return f"mac-{uuid.getnode():012x}"  # último recurso (menos estable)


def calcular_equipo_id(app_name: str, machine_id: str | None = None) -> str:
    """SHA-256 hex de un identificador estable del equipo.

    Incluye el nombre de la app, así que el mismo PC no es correlacionable entre apps.
    El servidor guarda además `HMAC(pepper, equipo_id)`, nunca este valor.
    """
    mid = machine_id if machine_id is not None else _machine_id()
    return hashlib.sha256(f"lfs:{app_name}:{mid}".encode()).hexdigest()


# --- almacén de tokens -------------------------------------------------------------------


class TokenStore(Protocol):
    def get(self, name: str) -> str | None: ...
    def set(self, name: str, value: str) -> None: ...
    def delete(self, name: str) -> None: ...


class MemoryStore:
    """Solo en memoria: el usuario tendrá que activar de nuevo en cada arranque."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def get(self, name: str) -> str | None:
        return self._data.get(name)

    def set(self, name: str, value: str) -> None:
        self._data[name] = value

    def delete(self, name: str) -> None:
        self._data.pop(name, None)


_INSECURE_BACKENDS = ("fail", "null", "PlaintextKeyring", "EncryptedKeyring", "chainer")


class KeyringStore:
    """Llavero del sistema: Windows Credential Manager (DPAPI), Keychain en macOS,
    Secret Service (GNOME/KDE) en Linux. Rechaza los backends que guardan en claro."""

    def __init__(self, service: str) -> None:
        import keyring

        backend = keyring.get_keyring()
        name = f"{type(backend).__module__}.{type(backend).__name__}"
        if any(bad in name for bad in _INSECURE_BACKENDS):
            raise AlmacenInseguro(f"backend de keyring no seguro: {name}")
        self._kr, self._service = keyring, service

    def get(self, name: str) -> str | None:
        return self._kr.get_password(self._service, name)

    def set(self, name: str, value: str) -> None:
        self._kr.set_password(self._service, name, value)

    def delete(self, name: str) -> None:
        with contextlib.suppress(self._kr.errors.PasswordDeleteError):
            self._kr.delete_password(self._service, name)


def almacen_por_defecto(app_name: str) -> TokenStore:
    """Llavero del sistema si es seguro; si no, memoria (nunca un archivo en claro)."""
    try:
        return KeyringStore(f"lfs:{app_name}")
    except AlmacenInseguro:
        return MemoryStore()


# --- cliente -----------------------------------------------------------------------------


@dataclass
class EstadoLicencia:
    tipo: str
    lic_exp: int | None  # epoch, None = perpetua
    jwt_exp: int
    sin_conexion: bool = False
    claims: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def dias_restantes(self) -> int | None:
        if self.lic_exp is None:
            return None
        return max(0, int((self.lic_exp - time.time()) // 86400) + 1)


def _load_public_keys(pems: Iterable[str]) -> dict[str, Ed25519PublicKey]:
    keys = {}
    for pem in pems:
        key = serialization.load_pem_public_key(pem.encode())
        if not isinstance(key, Ed25519PublicKey):
            raise ValueError("la llave pública debe ser Ed25519")
        raw = key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        keys[hashlib.sha256(raw).hexdigest()[:16]] = key
    if not keys:
        raise ValueError("hace falta al menos una llave pública")
    return keys


class LfsClient:
    """Activación, renovación y peticiones autenticadas. Seguro entre hilos."""

    def __init__(
        self,
        base_url: str,
        public_keys: Iterable[str],
        app_name: str,
        app_version: str,
        *,
        store: TokenStore | None = None,
        http: httpx.Client | None = None,
        offline_grace_s: dict[str, int] | None = None,
        equipo_id: str | None = None,
        clock: Callable[[], float] = time.time,
        timeout_s: float = 15,
    ) -> None:
        self._keys = _load_public_keys(public_keys)
        self.app_name, self.app_version = app_name, app_version
        self._store = store if store is not None else almacen_por_defecto(app_name)
        self._http = http or httpx.Client(base_url=base_url, timeout=timeout_s, verify=True)
        self._grace = {**DEFAULT_OFFLINE_GRACE_S, **(offline_grace_s or {})}
        self.equipo_id = equipo_id or calcular_equipo_id(app_name)
        self._clock = clock
        self._lock = threading.RLock()
        self._access: str | None = None
        self._estado: EstadoLicencia | None = None

    # --- estado ---------------------------------------------------------------------------

    def is_activated(self) -> bool:
        return self._store.get("refresh_token") is not None

    @property
    def estado(self) -> EstadoLicencia | None:
        return self._estado

    def olvidar(self) -> None:
        """Borra los tokens guardados (p. ej. para activar otra clave)."""
        with self._lock:
            self._store.delete("refresh_token")
            self._store.delete("access_token")
            self._access, self._estado = None, None

    # --- verificación local del JWT -------------------------------------------------------

    def _verificar(self, token: str, *, permitir_expirado: bool = False) -> EstadoLicencia:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "EdDSA":
            raise jwt.InvalidAlgorithmError("algoritmo no permitido")
        key = self._keys.get(header.get("kid", ""))
        if key is None:
            raise jwt.InvalidKeyError("kid desconocido")
        claims = jwt.decode(
            token,
            key,
            algorithms=["EdDSA"],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "typ"], "verify_exp": not permitir_expirado},
        )
        if claims["typ"] not in ("pago", "trial"):
            raise jwt.InvalidTokenError("tipo no permitido")
        return EstadoLicencia(
            claims["typ"], claims.get("lic_exp"), int(claims["exp"]), claims=claims
        )

    def _guardar(self, data: dict[str, Any]) -> EstadoLicencia:
        estado = self._verificar(data["access_token"])  # nunca se acepta un token sin verificar
        self._store.set("refresh_token", data["refresh_token"])
        self._store.set("access_token", data["access_token"])
        self._access, self._estado = data["access_token"], estado
        return estado

    # --- HTTP -----------------------------------------------------------------------------

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            r = self._http.post(path, json=body)
        except httpx.TransportError as exc:
            raise SinConexion("no se pudo contactar con el servidor") from exc
        if r.status_code == 401:
            raise LicenciaTerminada(LicenciaTerminada.MENSAJE)
        if r.status_code == 429:
            raise DemasiadosIntentos("demasiados intentos; espera unos minutos")
        if r.status_code != 200:
            raise LfsError(f"respuesta inesperada del servidor ({r.status_code})")
        return r.json()

    def activate(self, clave: str, nombre_equipo: str) -> EstadoLicencia:
        """Activa la licencia en este equipo. Lanza LicenciaTerminada si la clave no vale."""
        with self._lock:
            data = self._post(
                "/v1/activar",
                {
                    "clave": clave.strip(),
                    "equipo_id": self.equipo_id,
                    "nombre_equipo": nombre_equipo[:100] or "equipo",
                    "app_version": self.app_version,
                },
            )
            return self._guardar(data)

    def renew(self) -> EstadoLicencia:
        """Rota el refresh token y obtiene un JWT nuevo."""
        with self._lock:
            refresh = self._store.get("refresh_token")
            if refresh is None:
                raise LicenciaTerminada("la app no está activada")
            try:
                data = self._post(
                    "/v1/renovar", {"refresh_token": refresh, "equipo_id": self.equipo_id}
                )
            except LicenciaTerminada:
                self.olvidar()
                raise
            return self._guardar(data)

    def _gracia_offline(self) -> EstadoLicencia:
        """Sin conexión: se permite seguir hasta `jwt.exp + gracia[tipo]`, nunca más allá de
        `lic_exp`. El JWT guardado se verifica igualmente con la llave pública."""
        token = self._access or self._store.get("access_token")
        if token is None:
            raise SinConexion("sin conexión y sin una sesión previa")
        try:
            estado = self._verificar(token, permitir_expirado=True)
        except jwt.PyJWTError as exc:
            raise SinConexion("sin conexión y la sesión guardada no es válida") from exc
        now = self._clock()
        limite = estado.jwt_exp + self._grace.get(estado.tipo, 0)
        if estado.lic_exp is not None:
            limite = min(limite, estado.lic_exp)
        if now >= limite:
            raise SinConexion("sin conexión y se agotó el periodo de gracia")
        estado.sin_conexion = True
        self._access, self._estado = token, estado
        return estado

    def ensure_token(self) -> str:
        """Devuelve un JWT válido, renovándolo si caduca pronto.

        Lanza LicenciaTerminada (la app debe avisar y cerrarse) o SinConexion.
        """
        with self._lock:
            if self._access is None:
                self._access = self._store.get("access_token")
            if self._access is not None:
                try:
                    estado = self._verificar(self._access)
                    if estado.jwt_exp - self._clock() > RENEW_MARGIN_S:
                        self._estado = estado
                        return self._access
                except jwt.PyJWTError:
                    pass
            try:
                self.renew()
            except SinConexion:
                self._gracia_offline()
            return self._access  # type: ignore[return-value]

    def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """Petición autenticada. Si el servidor responde 401, renueva una vez y reintenta;
        si sigue en 401, lanza LicenciaTerminada."""
        for intento in range(2):
            token = self.ensure_token()
            if self._estado is not None and self._estado.sin_conexion:
                raise SinConexion("trabajando sin conexión")
            headers = {**kwargs.pop("headers", {}), "Authorization": f"Bearer {token}"}
            try:
                r = self._http.request(method, path, headers=headers, **kwargs)
            except httpx.TransportError as exc:
                raise SinConexion("no se pudo contactar con el servidor") from exc
            if r.status_code != 401:
                return r
            if intento == 0:
                with self._lock:
                    self._access = None
                    self._store.delete("access_token")
        self.olvidar()
        raise LicenciaTerminada(LicenciaTerminada.MENSAJE)

    def licencia(self) -> dict[str, Any]:
        """Estado actual según el servidor (`GET /v1/licencia`)."""
        return self.request("GET", "/v1/licencia").json()
