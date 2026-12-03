from src.common import theme
from src.common.error_messages import ErrorMessages
from src.domain.audit_definitions import AuditDefinition
from src.domain.audit_service import AuditService
from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService
from src.models.production_request_model import ProductionRequestModel
from src.presenters.base_presenter import BasePresenter


def _fmt_date(qdt, with_time: bool = False) -> str:
    """QDateTime (possibly invalid/NULL) -> 'dd/MM/yyyy[ HH:mm]'."""
    if qdt is None or not hasattr(qdt, "isValid") or not qdt.isValid():
        return ""
    return qdt.toLocalTime().toString("dd/MM/yyyy HH:mm" if with_time else "dd/MM/yyyy")


class ProductionRequestPresenter(BasePresenter):
    """
    Drives the production requests screen:
    DRAFT -> SUBMITTED -> APPROVED / REJECTED, DRAFT -> CANCELLED, and deactivation.
    """

    def __init__(self, view, main_app, status_handler, current_user):
        super().__init__(view, status_handler, current_user, main_app=main_app)
        self._status = ""
        self._line_id = 0
        self._search = ""
        self._selected_id: int | None = None
        self._creating = False

        self._connect_signals()
        self.view.set_new_visible(self._can(Permission.PRODUCTION_REQUESTS_CREATE))
        self.view.set_line_filter_options(ProductionRequestModel.get_lines(active_only=False))
        self.view.set_line_options(ProductionRequestModel.get_lines(active_only=True))
        self._reload(select_first=True)

    # ── wiring ────────────────────────────────────────────────
    def _connect_signals(self):
        v = self.view
        v.status_filter_changed.connect(self._on_status_filter)
        v.line_filter_changed.connect(self._on_line_filter)
        v.search_changed.connect(self._on_search)
        v.request_selected.connect(self._on_request_selected)
        v.new_requested.connect(self.start_new)
        v.discard_requested.connect(self._on_discard)
        v.add_item_requested.connect(self._on_add_item)
        v.save_requested.connect(self._on_save)
        v.submit_requested.connect(self._on_submit)
        v.approve_requested.connect(lambda: self._resolve("APPROVED"))
        v.reject_requested.connect(lambda: self._resolve("REJECTED"))
        v.cancel_requested.connect(self._on_cancel)
        v.deactivate_requested.connect(self._on_deactivate)

    def _can(self, permission: str) -> bool:
        return PermissionService.has_permission(self.current_user, permission)

    def _deny(self, what: str, permission: str) -> None:
        self._emit_error(ErrorMessages.get_permission_error(what))
        AuditService.log_action(
            user_id=self.current_user.user_id,
            action=AuditDefinition.PRODUCTION_REQUESTS_DENIED,
            success=False,
            entity="production_requests",
            entity_id=self._selected_id,
            meta={"required": permission, "role": self.current_user.user_role},
        )

    def _audit(self, action: AuditDefinition, request_id: int, **meta) -> None:
        AuditService.log_action(
            user_id=self.current_user.user_id, action=action, success=True,
            entity="production_requests", entity_id=request_id, meta=meta or None,
        )

    # ── list / filters ────────────────────────────────────────
    def _reload(self, select_first: bool = False) -> None:
        self.view.set_counts(ProductionRequestModel.get_status_counts())
        rows = ProductionRequestModel.list_requests(self._status or None, self._line_id or None, self._search or None)
        for r in rows:
            dt = r["requested_at"]
            r["requested_at_text"] = dt.toLocalTime().toString("dd/MM/yy") if dt and dt.isValid() else ""
        self._rows = {r["request_id"]: r for r in rows}

        if self._creating:
            self.view.set_requests(rows, None)
            return
        if select_first or self._selected_id not in self._rows:
            self._selected_id = rows[0]["request_id"] if rows else None
        self.view.set_requests(rows, self._selected_id)
        self._show_selected()
        if hasattr(self.main_app, "_refresh_sidebar_status"):
            self.main_app._refresh_sidebar_status()

    def _on_status_filter(self, status: str):
        self._status = status
        self._creating = False
        self._reload(select_first=True)

    def _on_line_filter(self, line_id: int):
        self._line_id = line_id
        self._creating = False
        self._reload(select_first=True)

    def _on_search(self, text: str):
        self._search = text.strip()
        self._creating = False
        self._reload(select_first=True)

    def _on_request_selected(self, request_id: int):
        self._creating = False
        self._selected_id = request_id
        self._show_selected()

    # ── detail ────────────────────────────────────────────────
    def _show_selected(self) -> None:
        req = self._rows.get(self._selected_id) if self._selected_id else None
        if not req:
            self.view.show_empty()
            return
        items = ProductionRequestModel.get_items(req["request_id"])
        status = req["status"]
        created = _fmt_date(req["requested_at"])
        resolved_on = _fmt_date(req["approved_at"])
        resolver = req.get("approved_by_name") or ""

        view_req = {
            "request_id": req["request_id"],
            "status": status,
            "line_id": req["line_id"],
            "line_name": req["line_name"] + ("" if req.get("line_active", True) else "  (línea inactiva)"),
            "requested_text": f"{req['requested_by_name']} · {created}",
            "resolved_label": "Rechazó" if status == "REJECTED" else "Aprobó",
            "resolved_text": f"{resolver} · {resolved_on}" if resolver else "—",
        }

        if status == "DRAFT":
            steps = [("current", "Borrador", f"Creada {created}"), ("todo", "Enviada", "Pendiente"),
                     ("todo", "Resolución", "Pendiente")]
        elif status == "SUBMITTED":
            steps = [("done", "Borrador", f"Creada {created}"), ("current", "Enviada", "Esperando aprobación"),
                     ("todo", "Resolución", "Supervisor o admin")]
        elif status == "APPROVED":
            steps = [("done", "Borrador", f"Creada {created}"), ("done", "Enviada", "Revisada"),
                     ("done", "Aprobada", view_req["resolved_text"])]
        elif status == "REJECTED":
            steps = [("done", "Borrador", f"Creada {created}"), ("done", "Enviada", "Revisada"),
                     ("bad", "Rechazada", view_req["resolved_text"])]
        else:
            steps = [("done", "Borrador", f"Creada {created}"), ("bad", "Cancelada", "Por el solicitante"),
                     ("todo", "Resolución", "No aplica")]

        actions: set[str] = set()
        note = ""
        editable = False
        approve_blocked = ""
        shortages = [i for i in items if float(i["stock_quantity"]) < float(i["quantity"])]
        if status == "DRAFT":
            if self._can(Permission.PRODUCTION_REQUESTS_EDIT):
                editable = True
                actions |= {"save", "add", "cancel"}
            if self._can(Permission.PRODUCTION_REQUESTS_SUBMIT):
                actions.add("submit")
        elif status == "SUBMITTED":
            if self._can(Permission.PRODUCTION_REQUESTS_APPROVE):
                actions |= {"approve", "reject"}
                if shortages:
                    approve_blocked = "Falta stock de " + ", ".join(
                        f"{i['material_name']} (pide {float(i['quantity']):,.2f}, hay "
                        f"{float(i['stock_quantity']):,.2f} {i['unit']})" for i in shortages)
            else:
                note = "Esperando aprobación de un supervisor."
        else:
            note = "Solicitud cerrada: solo lectura."
        if status != "SUBMITTED" and status != "DRAFT" and self._can(Permission.PRODUCTION_REQUESTS_DEACTIVATE):
            actions.add("deactivate")
        if not actions and not note:
            note = "Solo lectura."

        self.view.show_request(view_req, items, steps, actions, editable, note,
                               show_stock=status in ("DRAFT", "SUBMITTED"), approve_blocked=approve_blocked)

    # ── create / edit ─────────────────────────────────────────
    def start_new(self):
        if not self._can(Permission.PRODUCTION_REQUESTS_CREATE):
            self._deny("crear solicitudes de producción", Permission.PRODUCTION_REQUESTS_CREATE)
            return
        self._creating = True
        self._selected_id = None
        self.view.clear_table_selection()
        name = self.current_user.full_name or self.current_user.username
        actions = {"save", "add", "discard"}
        if self._can(Permission.PRODUCTION_REQUESTS_SUBMIT):
            actions.add("submit")
        self.view.show_request(
            {"request_id": None, "status": "DRAFT", "line_id": None, "requested_text": f"{name} · hoy",
             "resolved_label": "Aprobó", "resolved_text": "—"},
            [],
            [("current", "Borrador", "Sin guardar"), ("todo", "Enviada", "Pendiente"), ("todo", "Resolución", "Pendiente")],
            actions, editable=True,
        )

    def _on_discard(self):
        self._creating = False
        self._reload(select_first=True)

    def _on_add_item(self):
        if not self._can(Permission.PRODUCTION_REQUESTS_EDIT):
            self._deny("editar solicitudes de producción", Permission.PRODUCTION_REQUESTS_EDIT)
            return
        self.main_app.open_generic_form(entity_type="material", on_item_selected=self._on_material_chosen)

    def _on_material_chosen(self, material: dict) -> None:
        try:
            material_id = int(material.get("id"))
            item = {
                "material_id": material_id,
                "material_name": material.get("material_name", ""),
                "unit": (material.get("unit") or "")[:10],
                "quantity": 1.0,
                "stock_quantity": ProductionRequestModel.get_material_stock(material_id),
            }
        except (TypeError, ValueError):
            self._emit_error(ErrorMessages.VALIDATION_ERROR)
            return
        if not self.view.add_item(item):
            self._emit_warning_text(f"«{item['material_name']}» ya está en la solicitud.")

    def _emit_warning_text(self, text: str) -> None:
        from src.common.enums import StatusType
        self.status_handler(text, 3000, StatusType.WARNING)

    def _validate_draft(self) -> dict | None:
        draft = self.view.get_draft()
        if not draft["line_id"]:
            self._emit_error("Selecciona la línea de producción.")
            return None
        if not draft["items"]:
            self._emit_error("Agrega al menos un material a la solicitud.")
            return None
        if any(float(i["quantity"]) <= 0 for i in draft["items"]):
            self._emit_error("Todas las cantidades deben ser mayores a cero.")
            return None
        return draft

    def _persist_draft(self) -> int | None:
        """Create or update the draft shown in the panel. Returns its id."""
        draft = self._validate_draft()
        if draft is None:
            return None
        if self._creating:
            ok, error, request_id = ProductionRequestModel.create_request(
                line_id=draft["line_id"], requested_by=self.current_user.user_id,
                status="DRAFT", items=draft["items"])
            if not ok:
                self._emit_error(error or ErrorMessages.SAVE_FAILED)
                return None
            request_id = int(request_id)
            self._audit(AuditDefinition.PRODUCTION_REQUESTS_CREATED, request_id,
                        line_id=draft["line_id"], items=len(draft["items"]))
            self._creating = False
        else:
            request_id = self._selected_id
            ok, error = ProductionRequestModel.update_draft(request_id, draft["line_id"], draft["items"])
            if not ok:
                self._emit_error(error or ErrorMessages.SAVE_FAILED)
                self._reload()
                return None
            self._audit(AuditDefinition.PRODUCTION_REQUESTS_EDITED, request_id,
                        line_id=draft["line_id"], items=len(draft["items"]))
        return request_id

    def _on_save(self):
        if not self._can(Permission.PRODUCTION_REQUESTS_EDIT):
            self._deny("editar solicitudes de producción", Permission.PRODUCTION_REQUESTS_EDIT)
            return
        request_id = self._persist_draft()
        if request_id:
            self._selected_id = request_id
            self._emit_success(f"Borrador SP-{request_id} guardado.")
            self._reload()

    def _on_submit(self):
        if not self._can(Permission.PRODUCTION_REQUESTS_SUBMIT):
            self._deny("enviar solicitudes a aprobación", Permission.PRODUCTION_REQUESTS_SUBMIT)
            return
        if self._validate_draft() is None:
            return
        if not self.view.confirm("Enviar a aprobación",
                                 "La solicitud ya no podrá editarse después de enviarla. ¿Continuar?",
                                 "Enviar"):
            return
        request_id = self._persist_draft()
        if not request_id:
            return
        ok, error = ProductionRequestModel.change_status(request_id, "SUBMITTED")
        self._selected_id = request_id
        if ok:
            self._audit(AuditDefinition.PRODUCTION_REQUESTS_SUBMITTED, request_id)
            self._emit_success(f"SP-{request_id} enviada a aprobación.")
        else:
            self._emit_error(error or ErrorMessages.UPDATE_FAILED)
        self._reload()

    # ── workflow ──────────────────────────────────────────────
    def _resolve(self, status: str):
        if not self._can(Permission.PRODUCTION_REQUESTS_APPROVE):
            self._deny("aprobar o rechazar solicitudes", Permission.PRODUCTION_REQUESTS_APPROVE)
            return
        request_id = self._selected_id
        if not request_id:
            return
        verb = "aprobar" if status == "APPROVED" else "rechazar"
        extra = " Las cantidades se descontarán del stock de cada material." if status == "APPROVED" else ""
        if not self.view.confirm(f"{verb.capitalize()} solicitud",
                                 f"¿Seguro que quieres {verb} la solicitud SP-{request_id}?{extra}",
                                 verb.capitalize()):
            return
        if status == "APPROVED":
            ok, error, shortages = ProductionRequestModel.approve_request(request_id, self.current_user.user_id)
            if shortages:
                detail = "; ".join(
                    f"{s['material_name']}: pide {float(s['requested']):,.2f}, hay {float(s['stock_quantity']):,.2f} "
                    f"{s['unit_of_measure']}" for s in shortages)
                self._emit_error(f"No se puede aprobar SP-{request_id}, falta stock — {detail}.")
                self._reload()
                return
        else:
            ok, error = ProductionRequestModel.change_status(request_id, status, resolved_by=self.current_user.user_id)
        if ok:
            action = (AuditDefinition.PRODUCTION_REQUESTS_APPROVED if status == "APPROVED"
                      else AuditDefinition.PRODUCTION_REQUESTS_REJECTED)
            self._audit(action, request_id, **{"from": "SUBMITTED", "to": status})
            self._emit_success(f"SP-{request_id} {theme.STATUS_LABELS[status].lower()}.")
        else:
            self._emit_error("La solicitud cambió de estado mientras la revisabas. Se actualizó la vista.")
        self._reload()

    def _on_cancel(self):
        if not self._can(Permission.PRODUCTION_REQUESTS_EDIT):
            self._deny("cancelar solicitudes", Permission.PRODUCTION_REQUESTS_EDIT)
            return
        request_id = self._selected_id
        if not request_id or not self.view.confirm(
                "Cancelar solicitud", f"¿Cancelar la solicitud SP-{request_id}? No podrá reactivarse.",
                "Cancelar solicitud"):
            return
        ok, error = ProductionRequestModel.change_status(request_id, "CANCELLED")
        if ok:
            self._audit(AuditDefinition.PRODUCTION_REQUESTS_CANCELED, request_id)
            self._emit_success(f"SP-{request_id} cancelada.")
        else:
            self._emit_error(error or ErrorMessages.UPDATE_FAILED)
        self._reload()

    def _on_deactivate(self):
        if not self._can(Permission.PRODUCTION_REQUESTS_DEACTIVATE):
            self._deny("desactivar solicitudes", Permission.PRODUCTION_REQUESTS_DEACTIVATE)
            return
        request_id = self._selected_id
        if not request_id or not self.view.confirm(
                "Desactivar solicitud",
                f"SP-{request_id} dejará de mostrarse en las listas. ¿Continuar?", "Desactivar"):
            return
        ok, error = ProductionRequestModel.deactivate_request(request_id)
        if ok:
            self._audit(AuditDefinition.PRODUCTION_REQUESTS_DEACTIVATED, request_id)
            self._emit_success(f"SP-{request_id} desactivada.")
            self._selected_id = None
        else:
            self._emit_error(error or ErrorMessages.UPDATE_FAILED)
        self._reload(select_first=ok)
