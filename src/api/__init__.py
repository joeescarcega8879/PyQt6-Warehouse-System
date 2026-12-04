"""Acceso a los datos del almacén a través de la API de LFS (sustituye a la base local).

Uso desde los modelos:

    from src.api import ApiError, get_api
    filas = get_api().get("/materiales", params={"buscar": "tornillo"})

`main()` crea el cliente con `set_api(...)` después de validar la licencia.
"""

from src.api.client import AlmacenApi, ApiError, eventos

_api: AlmacenApi | None = None


def set_api(api: AlmacenApi | None) -> None:
    global _api
    _api = api


def get_api() -> AlmacenApi:
    if _api is None:
        raise RuntimeError("La API del almacén no está inicializada (falta set_api en main).")
    return _api


__all__ = ["AlmacenApi", "ApiError", "eventos", "get_api", "set_api"]
