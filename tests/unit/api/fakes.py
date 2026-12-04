"""Dobles de prueba para la capa de API."""

from types import SimpleNamespace

from src.licensing.lfs_client import LicenciaTerminada, SinConexion


class FakeLfs:
    """Cliente de licencias falso: entrega JWT 'lic-N' y cuenta las renovaciones."""

    def __init__(self, renew_error=None, ensure_error=None, sin_conexion=False):
        self.n = 1
        self.renovaciones = 0
        self._renew_error = renew_error
        self._ensure_error = ensure_error
        self.estado = SimpleNamespace(sin_conexion=sin_conexion)

    def ensure_token(self):
        if self._ensure_error:
            raise self._ensure_error
        return f"lic-{self.n}"

    def renew(self):
        self.renovaciones += 1
        if self._renew_error:
            raise self._renew_error
        self.n += 1


class FakeApi:
    """API falsa para probar modelos: responde según (método, ruta) y registra las llamadas."""

    def __init__(self, respuestas=None):
        self.respuestas = respuestas or {}
        self.llamadas = []
        self.token = None

    def request(self, method, path, *, json=None, params=None):
        self.llamadas.append((method, path, json, params))
        r = self.respuestas.get((method, path))
        if isinstance(r, Exception):
            raise r
        return r() if callable(r) else r

    def get(self, path, params=None):
        return self.request("GET", path, params=params)

    def post(self, path, json=None):
        return self.request("POST", path, json={} if json is None else json)

    def put(self, path, json):
        return self.request("PUT", path, json=json)

    def patch(self, path, json):
        return self.request("PATCH", path, json=json)

    def delete(self, path):
        return self.request("DELETE", path)

    def cerrar_sesion(self):
        self.token = None


__all__ = ["FakeApi", "FakeLfs", "LicenciaTerminada", "SinConexion"]
