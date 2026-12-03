import re

from src.common.error_messages import ErrorMessages
from src.config.logger_config import logger
from src.domain.audit_definitions import AuditDefinition
from src.domain.audit_service import AuditService
from src.domain.password_policy import PasswordPolicy
from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService
from src.models.user_model import UserModel
from src.presenters.base_presenter import BasePresenter

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")
ALL_ROLES = {"admin", "supervisor", "leader", "operator", "viewer"}


def _fmt_date(qdt) -> str:
    if qdt is None or not hasattr(qdt, "isValid") or not qdt.isValid():
        return ""
    return qdt.toLocalTime().toString("dd/MM/yyyy")


class UserPresenter(BasePresenter):
    """
    Users and roles. Safeguards:
    - nobody can change their own role or deactivate their own account;
    - only an admin can grant the admin role or edit an admin account.
    """

    def __init__(self, view, main_app, status_handler, current_user):
        super().__init__(view, status_handler, current_user, main_app=main_app)
        self._search = ""
        self._role = ""
        self._rows: dict[int, dict] = {}
        self._can_create = self._can(Permission.USERS_CREATE)
        self._can_edit = self._can(Permission.USERS_EDIT)
        self._can_reset = self._can(Permission.USERS_CHANGE_PASSWORD)
        self._is_admin = current_user.user_role == "admin"
        self._assignable = ALL_ROLES if self._is_admin else ALL_ROLES - {"admin"}

        v = self.view
        v.search_text_changed.connect(self._on_search)
        v.role_filter_changed.connect(self._on_role_filter)
        v.user_selected.connect(self._on_user_selected)
        v.new_requested.connect(self._show_new)
        v.save_requested.connect(self._handle_save)
        v.change_password_requested.connect(self._handle_change_password)
        v.set_permissions(self._can_create)

        self._reload()
        if self._can_create:
            self._show_new()
        elif self._rows:
            self._on_user_selected(next(iter(self._rows)))

    def _can(self, permission: str) -> bool:
        return PermissionService.has_permission(self.current_user, permission)

    def _audit(self, action: AuditDefinition, success: bool, entity_id: int | None = None, **meta) -> None:
        AuditService.log_action(user_id=self.current_user.user_id, action=action, success=success,
                                entity="User", entity_id=entity_id, meta=meta or None)

    # ── list ──────────────────────────────────────────────────
    def _reload(self) -> None:
        rows = UserModel.list_users(self._search or None, self._role or None)
        for u in rows:
            u["created_text"] = _fmt_date(u["created_at"])
        self._rows = {u["user_id"]: u for u in rows}
        selected = self._current_entity_id if self._is_editing else None
        self.view.load_users(rows, selected)
        self.view.set_role_counts(UserModel.get_role_counts())

    def _on_search(self, text: str) -> None:
        self._search = text.strip()
        self._reload()

    def _on_role_filter(self, role: str) -> None:
        self._role = role
        self._reload()

    # ── detail ────────────────────────────────────────────────
    def _show_new(self) -> None:
        self._exit_edit_mode()
        self.view.show_new(self._can_create, self._assignable)

    def _editable(self, u: dict) -> bool:
        return self._can_edit and (self._is_admin or u["user_role"] != "admin")

    def _on_user_selected(self, user_id: int) -> None:
        u = self._rows.get(user_id)
        if not u:
            return
        self._enter_edit_mode(user_id)
        editable = self._editable(u)
        self.view.show_user(
            u, can_edit=editable,
            can_reset_password=self._can_reset and (self._is_admin or u["user_role"] != "admin"),
            is_self=user_id == self.current_user.user_id,
            assignable_roles=self._assignable,
        )

    def _validate(self, data: dict, editing_id: int | None) -> str | None:
        if not _USERNAME_RE.match(data["username"]):
            return "El usuario debe tener de 3 a 50 caracteres: letras, números, punto, guion o guion bajo."
        if not data["full_name"]:
            return "Escribe el nombre completo."
        if data["user_role"] not in ALL_ROLES:
            return "Elige un rol."
        if data["user_role"] not in self._assignable:
            return "Solo un administrador puede asignar el rol de Administrador."
        for u in UserModel.list_users(data["username"]):
            if u["username"].lower() == data["username"].lower() and u["user_id"] != editing_id:
                return f"El usuario «{u['username']}» ya existe."
        if editing_id is None:
            if not data["password"]:
                return "Escribe la contraseña inicial."
            if data["password"] != data["confirm_password"]:
                return ErrorMessages.PASSWORD_MISMATCH
            ok, policy_error = PasswordPolicy.validate(data["password"])
            if not ok:
                return policy_error
        return None

    def _handle_save(self) -> None:
        data = self.view.get_user_form_data()
        editing_id = self._current_entity_id if self._is_editing else None
        error = self._validate(data, editing_id)
        if error:
            self._emit_error(error)
            return
        try:
            if editing_id is not None:
                target = self._rows.get(editing_id)
                if not target or not self._editable(target):
                    self._emit_error(ErrorMessages.get_permission_error("editar este usuario"))
                    self._audit(AuditDefinition.USERS_EDITED, False, editing_id, reason="Insufficient permissions")
                    return
                if editing_id == self.current_user.user_id:
                    # own account: keep role and active state
                    data["user_role"] = target["user_role"]
                    data["is_active"] = True
                ok, error_msg = UserModel.update_user_info(
                    user_id=editing_id, username=data["username"], full_name=data["full_name"],
                    user_role=data["user_role"], is_active=data["is_active"])
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.UPDATE_FAILED)
                    return
                self._audit(AuditDefinition.USERS_EDITED, True, editing_id,
                            username=data["username"], user_role=data["user_role"], is_active=data["is_active"])
                self._emit_success(f"Usuario «{data['username']}» actualizado.")
            else:
                if not self._can_create:
                    self._emit_error(ErrorMessages.get_permission_error("crear usuarios"))
                    self._audit(AuditDefinition.USERS_CREATED, False, reason="Insufficient permissions")
                    return
                ok, error_msg = UserModel.create_user(
                    username=data["username"], password=data["password"], full_name=data["full_name"],
                    user_role=data["user_role"], is_active=data["is_active"])
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.SAVE_FAILED)
                    return
                self._audit(AuditDefinition.USERS_CREATED, True,
                            username=data["username"], user_role=data["user_role"])
                self._emit_success(f"Usuario «{data['username']}» creado.")
                created = [u for u in UserModel.list_users(data["username"]) if u["username"] == data["username"]]
                if created:
                    self._enter_edit_mode(created[0]["user_id"])
        except Exception as e:
            logger.exception("Error saving user")
            self._emit_error(ErrorMessages.log_and_mask_error(e, "Saving user", ErrorMessages.SAVE_FAILED))
            return
        self._reload()
        if self._is_editing and self._current_entity_id in self._rows:
            self._on_user_selected(self._current_entity_id)

    def _handle_change_password(self) -> None:
        target_id = self._current_entity_id if self._is_editing else None
        target = self._rows.get(target_id) if target_id else None
        if not target:
            return
        if not self._can_reset or (target["user_role"] == "admin" and not self._is_admin):
            self._emit_error(ErrorMessages.get_permission_error("restablecer la contraseña de este usuario"))
            self._audit(AuditDefinition.USERS_PASSWORD_CHANGED, False, target_id, reason="Insufficient permissions")
            return
        self.main_app.open_change_password_form(target_id)
