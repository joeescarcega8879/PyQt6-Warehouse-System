from src.common.error_messages import ErrorMessages
from src.config.logger_config import logger
from src.domain.audit_definitions import AuditDefinition
from src.domain.audit_service import AuditService
from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService
from src.models.supplier_receipt_model import SupplierReceiptModel
from src.presenters.base_presenter import BasePresenter


def _fmt_ts(qdt) -> str:
    if qdt is None or not hasattr(qdt, "isValid") or not qdt.isValid():
        return ""
    return qdt.toLocalTime().toString("dd/MM/yyyy HH:mm")


class SupplierReceiptPresenter(BasePresenter):
    """Register, edit and delete supplier receipts; filter the history."""

    def __init__(self, view, main_app, status_handler, current_user):
        super().__init__(view, status_handler, current_user, main_app=main_app)
        self._search = ""
        self._supplier_id = 0
        self._days = self.view.current_period()
        self._rows: dict[int, dict] = {}

        self._can_create = self._can(Permission.RECEIPTS_CREATE)
        self._can_edit = self._can(Permission.RECEIPTS_EDIT)
        self._can_delete = self._can(Permission.RECEIPTS_DELETE)

        self._connect_signals()
        self.view.set_supplier_options(SupplierReceiptModel.get_suppliers(active_only=True))
        self.view.set_supplier_filter_options(SupplierReceiptModel.get_suppliers(active_only=False))
        self._show_new()
        self._load_receipts()

    # ── wiring ────────────────────────────────────────────────
    def _connect_signals(self) -> None:
        v = self.view
        v.search_changed.connect(self._on_search)
        v.supplier_filter_changed.connect(self._on_supplier_filter)
        v.period_changed.connect(self._on_period)
        v.receipt_selected.connect(self._on_receipt_selected)
        v.new_requested.connect(self._show_new)
        v.material_selected.connect(self._handle_select_material)
        v.save_requested.connect(self._handle_save)
        v.delete_requested.connect(self._handle_delete)

    def _can(self, permission: str) -> bool:
        return PermissionService.has_permission(self.current_user, permission)

    def _audit(self, action: AuditDefinition, success: bool, entity_id: int | None = None, **meta) -> None:
        AuditService.log_action(
            user_id=self.current_user.user_id, action=action, success=success,
            entity="SupplierReceipt", entity_id=entity_id, meta=meta or None,
        )

    # ── list ──────────────────────────────────────────────────
    def _load_receipts(self) -> None:
        rows = SupplierReceiptModel.list_receipts(self._search or None, self._supplier_id or None, self._days or None)
        for r in rows:
            r["received_text"] = _fmt_ts(r["receipt_timestamp"])
        self._rows = {r["receipt_id"]: r for r in rows}
        selected = self._current_entity_id if self._is_editing else None
        self.view.set_receipts(rows, selected)
        counts = SupplierReceiptModel.get_counts()
        shown = f"{len(rows)} recepción{'es' if len(rows) != 1 else ''} en la vista"
        self.view.set_list_info(f"{shown} · {counts['last_7d']} en los últimos 7 días · {counts['total']} en total")

    def _on_search(self, text: str) -> None:
        self._search = text.strip()
        self._load_receipts()

    def _on_supplier_filter(self, supplier_id: int) -> None:
        self._supplier_id = supplier_id
        self._load_receipts()

    def _on_period(self, days: int) -> None:
        self._days = days
        self._load_receipts()

    # ── form ──────────────────────────────────────────────────
    def _show_new(self) -> None:
        self._exit_edit_mode()
        self.view.show_new(self.current_user.username, self._can_create)

    def _on_receipt_selected(self, receipt_id: int) -> None:
        receipt = self._rows.get(receipt_id)
        if not receipt:
            return
        self._enter_edit_mode(receipt_id)
        self.view.show_receipt(receipt, self._can_edit, self._can_delete)

    def _handle_select_material(self) -> None:
        if not (self._can_create or self._can_edit):
            self._emit_error(ErrorMessages.get_permission_error("seleccionar materiales"))
            return
        self.main_app.open_generic_form(entity_type="material", on_item_selected=self.view.set_material)

    def _validate(self, data: dict) -> str | None:
        if not data.get("material_id"):
            return "Selecciona el material recibido."
        if not data.get("supplier_id"):
            return "Selecciona el proveedor."
        if not data.get("quantity") or float(data["quantity"]) <= 0:
            return "La cantidad recibida debe ser mayor a cero."
        return None

    def _stock_error(self, receipt: dict, new_material_id: int | None, new_qty: float) -> str | None:
        """
        Stock is maintained by a DB trigger and can't go below zero. Explain the
        problem before the database rejects an edit/delete that would do that.
        new_material_id=None means the receipt is being deleted.
        """
        old_mat, old_qty = receipt["material_id"], float(receipt["quantity_received"])
        stock = SupplierReceiptModel.get_material_stock(old_mat)
        if stock is None:
            return None
        remaining = stock - old_qty + (new_qty if new_material_id == old_mat else 0)
        if remaining < 0:
            unit = receipt["unit_of_measure"]
            return (f"No se puede: el stock de «{receipt['material_name']}» quedaría en {remaining:,.2f} {unit}. "
                    f"Stock actual: {stock:,.2f} {unit} (parte ya se consumió en solicitudes aprobadas).")
        return None

    def _handle_save(self) -> None:
        data = self.view.get_form()
        error = self._validate(data)
        if error:
            self._emit_error(error)
            return
        material_id = int(data["material_id"])
        supplier_id = int(data["supplier_id"])
        quantity = float(data["quantity"])
        notes = data["notes"] or None

        try:
            if self._is_editing and self._current_entity_id is not None:
                receipt_id = self._current_entity_id
                if not self._can_edit:
                    self._emit_error(ErrorMessages.get_permission_error("editar recepciones"))
                    self._audit(AuditDefinition.RECEIPTS_EDITED, False, receipt_id, reason="Insufficient permissions")
                    return
                original = self._rows.get(receipt_id)
                stock_error = self._stock_error(original, material_id, quantity) if original else None
                if stock_error:
                    self._emit_error(stock_error)
                    return
                ok, error_msg = SupplierReceiptModel.update_receipt(
                    receipt_id=receipt_id, material_id=material_id, supplier_id=supplier_id,
                    quantity_received=quantity, notes=notes)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.UPDATE_FAILED)
                    return
                self._audit(AuditDefinition.RECEIPTS_EDITED, True, receipt_id,
                            material_id=material_id, supplier_id=supplier_id, quantity=quantity)
                self._emit_success(f"Recepción RC-{receipt_id} actualizada.")
            else:
                if not self._can_create:
                    self._emit_error(ErrorMessages.get_permission_error("registrar recepciones"))
                    self._audit(AuditDefinition.RECEIPTS_CREATED, False, reason="Insufficient permissions")
                    return
                ok, error_msg, receipt_id = SupplierReceiptModel.add_receipt(
                    material_id=material_id, supplier_id=supplier_id, quantity_received=quantity,
                    created_by=self.current_user.user_id, notes=notes)
                if not ok:
                    self._emit_error(error_msg or ErrorMessages.SAVE_FAILED)
                    return
                self._audit(AuditDefinition.RECEIPTS_CREATED, True, receipt_id,
                            material_id=material_id, supplier_id=supplier_id, quantity=quantity)
                self._emit_success(f"Recepción RC-{receipt_id} registrada.")
        except Exception as e:
            logger.exception("Error saving receipt")
            self._emit_error(ErrorMessages.log_and_mask_error(e, "Saving receipt", ErrorMessages.SAVE_FAILED))
            return

        self._show_new()
        self._load_receipts()

    def _handle_delete(self) -> None:
        receipt_id = self._current_entity_id if self._is_editing else None
        if receipt_id is None:
            return
        if not self._can_delete:
            self._emit_error(ErrorMessages.get_permission_error("eliminar recepciones"))
            self._audit(AuditDefinition.RECEIPTS_DELETED, False, receipt_id, reason="Insufficient permissions")
            return
        receipt = self._rows.get(receipt_id)
        stock_error = self._stock_error(receipt, None, 0) if receipt else None
        if stock_error:
            self._emit_error(stock_error)
            return
        if not self.view.confirm("Eliminar recepción",
                                 f"¿Eliminar la recepción RC-{receipt_id}? Su cantidad se restará del stock del material. "
                                 "Esta acción no se puede deshacer.",
                                 "Eliminar"):
            return
        ok, error_msg = SupplierReceiptModel.delete_receipt(receipt_id)
        if ok:
            self._audit(AuditDefinition.RECEIPTS_DELETED, True, receipt_id)
            self._emit_success(f"Recepción RC-{receipt_id} eliminada.")
            self._show_new()
            self._load_receipts()
        else:
            self._audit(AuditDefinition.RECEIPTS_DELETED, False, receipt_id, reason=error_msg)
            self._emit_error(error_msg or ErrorMessages.DELETE_FAILED)
