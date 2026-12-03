import re

from src.common.error_messages import ErrorMessages
from src.config.logger_config import logger
from src.domain.audit_definitions import AuditDefinition
from src.domain.audit_service import AuditService
from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService
from src.models.supplier_model import SupplierModel
from src.presenters.base_presenter import BasePresenter

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _fmt_date(qdt) -> str:
    # created_at is stored as UTC wall time; Qt hands it over tagged as UTC
    if qdt is None or not hasattr(qdt, "isValid") or not qdt.isValid():
        return ""
    return qdt.toLocalTime().toString("dd/MM/yyyy")


class SupplierPresenter(BasePresenter):
    """Supplier directory: filter, create, edit and (de)activate."""

    def __init__(self, view, main_app, status_handler, current_user):
        super().__init__(view, status_handler, current_user, main_app=main_app)
        self._filter = "active"
        self._search = ""
        self._rows: dict[int, dict] = {}
        self._can_create = self._can(Permission.SUPPLIER_CREATE)
        self._can_edit = self._can(Permission.SUPPLIER_EDIT)

        self._connect_signals()
        self.view.set_permissions(self._can_create)
        self._reload()
        if self._rows:
            self._on_supplier_selected(next(iter(self._rows)))
        else:
            self._show_new()

    def _connect_signals(self) -> None:
        v = self.view
        v.search_text_changed.connect(self._on_search)
        v.filter_changed.connect(self._on_filter)
        v.supplier_selected.connect(self._on_supplier_selected)
        v.new_requested.connect(self._show_new)
        v.save_requested.connect(self._handle_save)
        v.open_receipts_requested.connect(lambda: self.main_app.open_receipt_form())

    def _can(self, permission: str) -> bool:
        return PermissionService.has_permission(self.current_user, permission)

    def _audit(self, action: AuditDefinition, success: bool, entity_id: int | None = None, **meta) -> None:
        AuditService.log_action(user_id=self.current_user.user_id, action=action, success=success,
                                entity="Supplier", entity_id=entity_id, meta=meta or None)

    # ── list ──────────────────────────────────────────────────
    def _reload(self) -> None:
        active = {"active": True, "inactive": False, "all": None}[self._filter]
        rows = SupplierModel.list_suppliers(self._search or None, active)
        for r in rows:
            r["created_text"] = _fmt_date(r["created_at"])
        self._rows = {r["supplier_id"]: r for r in rows}
        selected = self._current_entity_id if self._is_editing else None
        self.view.load_suppliers(rows, selected)
        self.view.set_counts(SupplierModel.get_counts())

    def _on_search(self, text: str) -> None:
        self._search = text.strip()
        self._reload()

    def _on_filter(self, key: str) -> None:
        self._filter = key
        self._reload()

    # ── detail ────────────────────────────────────────────────
    def _show_new(self) -> None:
        self._exit_edit_mode()
        self.view.show_new(self._can_create)

    def _on_supplier_selected(self, supplier_id: int) -> None:
        s = self._rows.get(supplier_id)
        if not s:
            return
        self._enter_edit_mode(supplier_id)
        self.view.show_supplier(s, SupplierModel.get_recent_receipts(supplier_id), self._can_edit)

    def _validate(self, data: dict) -> str | None:
        if not data["supplier_name"]:
            return "Escribe la razón social del proveedor."
        if not data["contact_department"]:
            return "Escribe el departamento de contacto."
        if data["email"] and not _EMAIL_RE.match(data["email"]):
            return "El correo no tiene un formato válido."
        current = self._current_entity_id if self._is_editing else None
        for r in SupplierModel.list_suppliers(data["supplier_name"], None):
            if r["supplier_name"].strip().lower() == data["supplier_name"].lower() and r["supplier_id"] != current:
                return f"Ya existe un proveedor llamado «{r['supplier_name']}»."
        return None

    def _handle_save(self) -> None:
        data = self.view.get_supplier_form_data()
        error = self._validate(data)
        if error:
            self._emit_error(error)
            return
        fields = dict(
            supplier_name=data["supplier_name"],
            contact_department=data["contact_department"],
            phone=data["phone"] or None,
            email=data["email"] or None,
            address=data["address"] or None,
            notes=data["notes"] or None,
            is_active=data["is_active"],
        )
        try:
            if self._is_editing and self._current_entity_id is not None:
                supplier_id = self._current_entity_id
                if not self._can_edit:
                    self._emit_error(ErrorMessages.get_permission_error("editar proveedores"))
                    self._audit(AuditDefinition.SUPPLIERS_EDITED, False, supplier_id, reason="Insufficient permissions")
                    return
                ok, error_msg = SupplierModel.update_supplier(supplier_id=supplier_id, **fields)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.UPDATE_FAILED)
                    return
                self._audit(AuditDefinition.SUPPLIERS_EDITED, True, supplier_id,
                            supplier_name=fields["supplier_name"], is_active=fields["is_active"])
                self._emit_success(f"Proveedor «{fields['supplier_name']}» actualizado.")
            else:
                if not self._can_create:
                    self._emit_error(ErrorMessages.get_permission_error("crear proveedores"))
                    self._audit(AuditDefinition.SUPPLIERS_CREATED, False, reason="Insufficient permissions")
                    return
                ok, error_msg, supplier_id = SupplierModel.add_supplier(created_by=self.current_user.user_id, **fields)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.SAVE_FAILED)
                    return
                self._audit(AuditDefinition.SUPPLIERS_CREATED, True, supplier_id,
                            supplier_name=fields["supplier_name"])
                self._emit_success(f"Proveedor «{fields['supplier_name']}» creado.")
                if supplier_id:
                    self._enter_edit_mode(int(supplier_id))
        except Exception as e:
            logger.exception("Error saving supplier")
            self._emit_error(ErrorMessages.log_and_mask_error(e, "Saving supplier", ErrorMessages.SAVE_FAILED))
            return

        self._reload()
        if self._current_entity_id in self._rows:
            self._on_supplier_selected(self._current_entity_id)
        else:
            self._show_new()   # e.g. it was deactivated while viewing "Activos"
