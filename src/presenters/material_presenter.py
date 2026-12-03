from src.common.error_messages import ErrorMessages
from src.config.logger_config import logger
from src.domain.audit_definitions import AuditDefinition
from src.domain.audit_service import AuditService
from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService
from src.models.material_model import MaterialModel
from src.presenters.base_presenter import BasePresenter


def _fmt_date(qdt) -> str:
    if qdt is None or not hasattr(qdt, "isValid") or not qdt.isValid():
        return ""
    return qdt.toLocalTime().toString("dd/MM/yyyy")


class MaterialPresenter(BasePresenter):
    """Material catalog: list, filter, create, edit and delete."""

    def __init__(self, view, status_handler, current_user):
        super().__init__(view, status_handler, current_user)
        self._search = ""
        self._unit = ""
        self._rows: dict[int, dict] = {}
        self._can_create = self._can(Permission.MATERIALS_CREATE)
        self._can_edit = self._can(Permission.MATERIALS_EDIT)
        self._can_delete = self._can(Permission.MATERIALS_DELETE)

        self._connect_signals()
        self.view.set_permissions(self._can_create)
        self.view.set_units(MaterialModel.get_units())
        first = next(iter(m["material_id"] for m in MaterialModel.list_materials()), None)
        if first is not None:
            self._enter_edit_mode(first)
        self._reload()
        if first in self._rows:
            self.view.show_material(self._rows[first], self._can_edit, self._can_delete)
        else:
            self._show_new()

    def _connect_signals(self) -> None:
        v = self.view
        v.search_text_changed.connect(self._on_search)
        v.unit_filter_changed.connect(self._on_unit_filter)
        v.material_selected.connect(self._on_material_selected)
        v.new_requested.connect(self._show_new)
        v.save_requested.connect(self._handle_save)
        v.delete_requested.connect(self._handle_delete)

    def _can(self, permission: str) -> bool:
        return PermissionService.has_permission(self.current_user, permission)

    def _audit(self, action: AuditDefinition, success: bool, entity_id: int | None = None, **meta) -> None:
        AuditService.log_action(user_id=self.current_user.user_id, action=action, success=success,
                                entity="Material", entity_id=entity_id, meta=meta or None)

    # ── list ──────────────────────────────────────────────────
    def _reload(self) -> None:
        rows = MaterialModel.list_materials(self._search or None, self._unit or None)
        for r in rows:
            date = _fmt_date(r["last_receipt_at"])
            r["last_text"] = f"{r['last_supplier'] or '—'} · {date}" if date else "Sin recepciones"
        self._rows = {r["material_id"]: r for r in rows}
        selected = self._current_entity_id if self._is_editing else None
        self.view.load_materials(rows, selected)
        total = MaterialModel.count_all()
        self.view.set_total(total)
        self.view.set_list_info(f"Mostrando {len(rows)} de {total} materiales")

    def _on_search(self, text: str) -> None:
        self._search = text.strip()
        self._reload()

    def _on_unit_filter(self, unit: str) -> None:
        self._unit = unit
        self._reload()

    # ── detail ────────────────────────────────────────────────
    def _show_new(self) -> None:
        self._exit_edit_mode()
        self.view.show_new(self._can_create)

    def _on_material_selected(self, material_id: int) -> None:
        m = self._rows.get(material_id)
        if not m:
            return
        self._enter_edit_mode(material_id)
        self.view.show_material(m, self._can_edit, self._can_delete)

    def _validate(self, data: dict) -> str | None:
        if not data["name"]:
            return "Escribe el nombre del material."
        if not data["unit"]:
            return "Elige la unidad de medida."
        if len(data["unit"]) > 50:
            return "La unidad de medida admite máximo 50 caracteres."
        # Unique name (case-insensitive) — friendlier than the DB constraint error
        same = [r for r in MaterialModel.list_materials(data["name"])
                if r["material_name"].strip().lower() == data["name"].lower()
                and r["material_id"] != (self._current_entity_id if self._is_editing else None)]
        if same:
            return f"Ya existe un material llamado «{same[0]['material_name']}» (ID {same[0]['material_id']})."
        return None

    def _handle_save(self) -> None:
        data = self.view.get_material_form_data()
        error = self._validate(data)
        if error:
            self._emit_error(error)
            return
        name, unit, description = data["name"], data["unit"], data["description"]
        try:
            if self._is_editing and self._current_entity_id is not None:
                material_id = self._current_entity_id
                if not self._can_edit:
                    self._emit_error(ErrorMessages.get_permission_error("editar materiales"))
                    self._audit(AuditDefinition.MATERIALS_EDITED, False, material_id, reason="Insufficient permissions")
                    return
                ok, error_msg = MaterialModel.update_material(
                    material_id=material_id, name=name, description=description, unit=unit)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.UPDATE_FAILED)
                    return
                self._audit(AuditDefinition.MATERIALS_EDITED, True, material_id,
                            name=name, unit=unit, description=description)
                self._emit_success(f"Material «{name}» actualizado.")
            else:
                if not self._can_create:
                    self._emit_error(ErrorMessages.get_permission_error("crear materiales"))
                    self._audit(AuditDefinition.MATERIALS_CREATED, False, reason="Insufficient permissions")
                    return
                ok, error_msg = MaterialModel.add_material(name=name, description=description, unit=unit)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.SAVE_FAILED)
                    return
                self._audit(AuditDefinition.MATERIALS_CREATED, True, name=name, unit=unit, description=description)
                self._emit_success(f"Material «{name}» creado.")
                created = [r for r in MaterialModel.list_materials(name) if r["material_name"] == name]
                if created:
                    self._enter_edit_mode(created[0]["material_id"])
        except Exception as e:
            logger.exception("Error saving material")
            self._emit_error(ErrorMessages.log_and_mask_error(e, "Saving material", ErrorMessages.SAVE_FAILED))
            return

        self.view.set_units(MaterialModel.get_units())
        self.view.select_unit_filter(self._unit)
        self._reload()
        if self._is_editing and self._current_entity_id in self._rows:
            self.view.show_material(self._rows[self._current_entity_id], self._can_edit, self._can_delete)

    def _handle_delete(self) -> None:
        material_id = self._current_entity_id if self._is_editing else None
        m = self._rows.get(material_id) if material_id else None
        if not m:
            return
        if not self._can_delete:
            self._emit_error(ErrorMessages.get_permission_error("eliminar materiales"))
            self._audit(AuditDefinition.MATERIALS_DELETED, False, material_id, reason="Insufficient permissions")
            return
        if int(m["receipt_count"]) or int(m["request_item_count"]):
            self._emit_error(
                f"No se puede eliminar «{m['material_name']}»: tiene {m['receipt_count']} recepción(es) y "
                f"{m['request_item_count']} partida(s) de solicitud registradas.")
            return
        if not self.view.confirm("Eliminar material",
                                 f"¿Eliminar «{m['material_name']}» del catálogo? Esta acción no se puede deshacer.",
                                 "Eliminar"):
            return
        ok, error_msg = MaterialModel.delete_material(material_id)
        if ok:
            self._audit(AuditDefinition.MATERIALS_DELETED, True, material_id, deleted_by=self.current_user.username)
            self._emit_success(f"Material «{m['material_name']}» eliminado.")
            self._show_new()
            self._reload()
        else:
            self._emit_error(error_msg or ErrorMessages.DELETE_FAILED)
