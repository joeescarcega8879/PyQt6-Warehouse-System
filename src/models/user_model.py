"""Usuarios del almacén a través de la API (/v1/almacen).

Las contraseñas se verifican y se guardan en el servidor (Argon2id, bloqueo tras 5 fallos); la
app nunca ve un hash. Los nombres de usuario se guardan en minúsculas y el login no distingue
mayúsculas.
"""

import logging
from dataclasses import dataclass, field

from src.api import ApiError, get_api
from src.api.convert import filas
from src.common.error_messages import ErrorMessages

logger = logging.getLogger(__name__)


@dataclass
class AuthenticatedUser:
    """Usuario con sesión abierta."""

    user_id: int
    username: str
    user_role: str
    full_name: str | None = None
    must_change_password: bool = False
    permisos: list[str] = field(default_factory=list)


def _usuario(sesion: dict) -> AuthenticatedUser:
    u = sesion["usuario"]
    return AuthenticatedUser(
        user_id=u["user_id"],
        username=u["username"],
        user_role=u["user_role"],
        full_name=u.get("full_name") or None,
        must_change_password=u["must_change_password"],
        permisos=sesion.get("permisos", []),
    )


def _abrir_sesion(sesion: dict) -> AuthenticatedUser:
    get_api().token = sesion["token"]
    return _usuario(sesion)


class UserModel:
    # --- sesión -----------------------------------------------------------------------

    @staticmethod
    def needs_initial_admin() -> tuple[bool, str | None]:
        """¿La empresa aún no tiene usuarios? (primer arranque)."""
        try:
            return get_api().get("/estado")["necesita_admin_inicial"], None
        except ApiError as e:
            return False, e.mensaje

    @staticmethod
    def create_initial_admin(
        username: str, password: str, full_name: str | None
    ) -> tuple[AuthenticatedUser | None, str | None]:
        try:
            sesion = get_api().post(
                "/admin-inicial",
                {"username": username.strip().lower(), "password": password, "full_name": full_name or None},
            )
        except ApiError as e:
            return None, e.mensaje
        return _abrir_sesion(sesion), None

    @staticmethod
    def authenticate_user(username: str, password: str) -> tuple[AuthenticatedUser | None, str | None]:
        try:
            sesion = get_api().post("/sesion", {"username": username.strip(), "password": password})
        except ApiError as e:
            return None, e.mensaje
        return _abrir_sesion(sesion), None

    @staticmethod
    def logout() -> None:
        get_api().cerrar_sesion()

    @staticmethod
    def change_own_password(current: str, new: str) -> tuple[AuthenticatedUser | None, str | None]:
        """Cambia la contraseña propia; el servidor cierra las demás sesiones y da una nueva."""
        try:
            sesion = get_api().post("/yo/password", {"actual": current, "nueva": new})
        except ApiError as e:
            return None, e.mensaje
        return _abrir_sesion(sesion), None

    # --- gestión (pantalla de usuarios) -----------------------------------------------

    @staticmethod
    def change_user_password(user_id: int, new_password: str) -> tuple[bool, str | None]:
        """Contraseña temporal para otro usuario (deberá cambiarla al entrar). Lo desbloquea."""
        try:
            get_api().post(f"/usuarios/{int(user_id)}/password", {"nueva": new_password})
        except ApiError as e:
            return False, e.mensaje
        return True, None

    @staticmethod
    def create_user(
        username: str, password: str, full_name: str, user_role: str, is_active: bool = True
    ) -> tuple[bool, str | None]:
        if not username or not password or not full_name or not user_role:
            return False, ErrorMessages.VALIDATION_ERROR
        api = get_api()
        try:
            u = api.post(
                "/usuarios",
                {
                    "username": username.strip().lower(),
                    "password": password,
                    "full_name": full_name,
                    "user_role": user_role,
                },
            )
            if not is_active:
                api.patch(f"/usuarios/{u['user_id']}", {"is_active": False})
        except ApiError as e:
            return False, e.mensaje
        return True, None

    @staticmethod
    def update_user_info(
        user_id: int, username: str, full_name: str, user_role: str, is_active: bool
    ) -> tuple[bool, str | None]:
        try:
            get_api().patch(
                f"/usuarios/{int(user_id)}",
                {
                    "username": username.strip().lower(),
                    "full_name": full_name,
                    "user_role": user_role,
                    "is_active": is_active,
                },
            )
        except ApiError as e:
            return False, e.mensaje
        return True, None

    @staticmethod
    def list_users(search: str | None = None, role: str | None = None) -> list[dict]:
        try:
            rows = get_api().get("/usuarios")
        except ApiError as e:
            logger.warning("listando usuarios: %s", e.mensaje)
            return []
        texto = (search or "").strip().lower()
        out = []
        for u in rows:
            if role and u["user_role"] != role:
                continue
            if texto and texto not in u["username"] and texto not in (u.get("full_name") or "").lower():
                continue
            u["full_name"] = u.get("full_name") or ""
            out.append(u)
        out.sort(key=lambda u: (u["full_name"].lower(), u["username"]))
        return filas(out)

    @staticmethod
    def get_role_counts() -> dict[str, int]:
        counts: dict[str, int] = {}
        for u in UserModel.list_users():
            counts[u["user_role"]] = counts.get(u["user_role"], 0) + 1
        return counts

    @staticmethod
    def get_user_by_id(user_id: int) -> list[tuple]:
        """(user_id, username, full_name, user_role, is_active), como antes."""
        for u in UserModel.list_users():
            if u["user_id"] == user_id:
                return [(u["user_id"], u["username"], u["full_name"], u["user_role"], u["is_active"])]
        return []
