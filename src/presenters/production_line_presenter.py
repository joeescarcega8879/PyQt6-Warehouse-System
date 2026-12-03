from src.common.error_messages import ErrorMessages
from src.config.logger_config import logger
from src.domain.audit_definitions import AuditDefinition
from src.domain.audit_service import AuditService
from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService
from src.models.production_line_model import ProductionLineModel
from src.presenters.base_presenter import BasePresenter


class LinePresenter(BasePresenter):
    """Production lines: list as cards, create, edit, (de)activate."""

    def __init__(self, view, status_handler, current_user):
        super().__init__(view, status_handler, current_user)
        self._rows: dict[int, dict] = {}
        self._can_create = self._can(Permission.PRODUCTION_LINES_CREATE)
        self._can_edit = self._can(Permission.PRODUCTION_LINES_EDIT)

        v = self.view
        v.line_selected.connect(self._on_line_selected)
        v.toggle_requested.connect(self._on_toggle)
        v.new_requested.connect(self._show_new)
        v.save_requested.connect(self._handle_save)
        v.set_permissions(self._can_create)

        self._reload()
        if self._can_create or not self._rows:
            self._show_new()
        else:
            self._on_line_selected(next(iter(self._rows)))

    def _can(self, permission: str) -> bool:
        return PermissionService.has_permission(self.current_user, permission)

    def _audit(self, action: AuditDefinition, success: bool, entity_id: int | None = None, **meta) -> None:
        AuditService.log_action(user_id=self.current_user.user_id, action=action, success=success,
                                entity="ProductionLine", entity_id=entity_id, meta=meta or None)

    def _reload(self) -> None:
        rows = ProductionLineModel.list_lines()
        self._rows = {r["line_id"]: r for r in rows}
        selected = self._current_entity_id if self._is_editing else None
        self.view.load_lines(rows, selected, self._can_edit)

    def _show_new(self) -> None:
        self._exit_edit_mode()
        self.view.show_new(self._can_create)
        self._reload()

    def _on_line_selected(self, line_id: int) -> None:
        line = self._rows.get(line_id)
        if not line:
            return
        self._enter_edit_mode(line_id)
        self.view.show_line(line, self._can_edit)
        self._reload()

    def _on_toggle(self, line_id: int, active: bool) -> None:
        line = self._rows.get(line_id)
        if not line:
            return
        if not self._can_edit:
            self._emit_error(ErrorMessages.get_permission_error("activar o desactivar líneas"))
            self._reload()
            return
        ok, error_msg = ProductionLineModel.update_production_line(
            line_id=line_id, line_name=line["line_name"], description=line["description"], is_active=active)
        if ok:
            self._audit(AuditDefinition.PRODUCTION_LINES_EDITED, True, line_id,
                        name=line["line_name"], is_active=active)
            self._emit_success(f"{line['line_name']} {'activada' if active else 'desactivada'}.")
        else:
            self._emit_error(error_msg or ErrorMessages.UPDATE_FAILED)
        self._reload()
        if self._is_editing and self._current_entity_id == line_id:
            self.view.show_line(self._rows[line_id], self._can_edit)

    def _validate(self, data: dict) -> str | None:
        if not data["name"]:
            return "Escribe el nombre de la línea."
        current = self._current_entity_id if self._is_editing else None
        for r in self._rows.values():
            if r["line_name"].strip().lower() == data["name"].lower() and r["line_id"] != current:
                return f"Ya existe una línea llamada «{r['line_name']}»."
        return None

    def _handle_save(self) -> None:
        data = self.view.get_line_form_data()
        error = self._validate(data)
        if error:
            self._emit_error(error)
            return
        name, description, is_active = data["name"], data["description"], data["is_active"]
        try:
            if self._is_editing and self._current_entity_id is not None:
                line_id = self._current_entity_id
                if not self._can_edit:
                    self._emit_error(ErrorMessages.get_permission_error("editar líneas de producción"))
                    self._audit(AuditDefinition.PRODUCTION_LINES_EDITED, False, line_id, reason="Insufficient permissions")
                    return
                ok, error_msg = ProductionLineModel.update_production_line(
                    line_id=line_id, line_name=name, description=description, is_active=is_active)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.UPDATE_FAILED)
                    return
                self._audit(AuditDefinition.PRODUCTION_LINES_EDITED, True, line_id, name=name, is_active=is_active)
                self._emit_success(f"Línea «{name}» actualizada.")
            else:
                if not self._can_create:
                    self._emit_error(ErrorMessages.get_permission_error("crear líneas de producción"))
                    self._audit(AuditDefinition.PRODUCTION_LINES_CREATED, False, reason="Insufficient permissions")
                    return
                ok, error_msg = ProductionLineModel.add_production_line(
                    name=name, description=description, is_active=is_active)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.SAVE_FAILED)
                    return
                self._audit(AuditDefinition.PRODUCTION_LINES_CREATED, True, name=name, is_active=is_active)
                self._emit_success(f"Línea «{name}» creada.")
        except Exception as e:
            logger.exception("Error saving production line")
            self._emit_error(ErrorMessages.log_and_mask_error(e, "Saving production line", ErrorMessages.SAVE_FAILED))
            return
        self._show_new()
