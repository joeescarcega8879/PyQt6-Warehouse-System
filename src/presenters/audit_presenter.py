import csv
import json

from src.common.error_messages import ErrorMessages
from src.config.settings import SecurityConfig
from src.models.audit_model import AuditModel
from src.presenters.base_presenter import BasePresenter

# action code -> Spanish verb phrase; "{ref}" is replaced by the entity reference
_ACTIONS = {
    "materials.created": "creó el material {ref}",
    "materials.edited": "editó el material {ref}",
    "materials.deleted": "eliminó el material {ref}",
    "production.requests.created": "creó la solicitud {ref}",
    "production.requests.edited": "editó la solicitud {ref}",
    "production.requests.submitted": "envió a aprobación la solicitud {ref}",
    "production.requests.approved": "aprobó la solicitud {ref}",
    "production.requests.rejected": "rechazó la solicitud {ref}",
    "production.requests.canceled": "canceló la solicitud {ref}",
    "production.requests.viewed": "consultó la solicitud {ref}",
    "production.requests.deactivated": "desactivó la solicitud {ref}",
    "production.requests.denied": "intentó una acción sin permiso en solicitudes",
    "users.created": "creó el usuario {ref}",
    "users.edited": "editó el usuario {ref}",
    "users.password.changed": "cambió la contraseña del usuario {ref}",
    "production.lines.created": "creó la línea {ref}",
    "production.lines.edited": "editó la línea {ref}",
    "receipts.created": "registró la recepción {ref}",
    "receipts.edited": "editó la recepción {ref}",
    "receipts.deleted": "eliminó la recepción {ref}",
    "suppliers.created": "creó el proveedor {ref}",
    "suppliers.edited": "editó el proveedor {ref}",
    "suppliers.deleted": "eliminó el proveedor {ref}",
    "generic.entity.denied": "intentó una acción sin permiso",
}
_PREFIX = {"production_requests": "SP-", "SupplierReceipt": "RC-",
           "production_request": "SP-", "receipt": "RC-"}  # nombres del servidor
_NAME_KEYS = ("name", "supplier_name", "username", "line_name")


def _fmt_ts(qdt, fmt: str = "dd/MM/yy HH:mm") -> str:
    if qdt is None or not hasattr(qdt, "isValid") or not qdt.isValid():
        return ""
    return qdt.toLocalTime().toString(fmt)


class AuditPresenter(BasePresenter):
    """Read-only audit trail with filters, detail and CSV export."""

    def __init__(self, view, status_handler, current_user):
        super().__init__(view, status_handler, current_user)
        self._rows: dict[int, dict] = {}
        self.view.filters_changed.connect(self._reload)
        self.view.event_selected.connect(self._on_event_selected)
        self.view.export_requested.connect(self._export)
        self.view.set_filter_options(AuditModel.get_users(), AuditModel.get_entities())
        self._reload()
        self._load_side()

    @staticmethod
    def _meta_dict(raw: str) -> dict:
        try:
            value = json.loads(raw) if raw else {}
            return value if isinstance(value, dict) else {"valor": value}
        except (TypeError, ValueError):
            return {"raw": raw}

    def _describe(self, r: dict, meta: dict) -> str:
        template = _ACTIONS.get(r["action"], r["action"])
        name = next((meta[k] for k in _NAME_KEYS if meta.get(k)), None)
        if r["entity_id"]:
            ref = f"{_PREFIX.get(r['entity'], '#')}{r['entity_id']}"
            ref = f"{ref} ({name})" if name and r["entity"] not in _PREFIX else ref
        else:
            ref = f"«{name}»" if name else ""
        text = template.replace("{ref}", ref).strip()
        return text if r["success"] else f"{text} — denegado"

    def _reload(self) -> None:
        rows = AuditModel.list_logs(**self.view.get_filters())
        for r in rows:
            meta = self._meta_dict(r["meta"])
            r["meta_pretty"] = json.dumps(meta, indent=2, ensure_ascii=False) if meta else ""
            r["description"] = self._describe(r, meta)
            r["when_text"] = _fmt_ts(r["created_at"])
        self._rows = {r["audit_id"]: r for r in rows}
        self.view.set_events(rows)

    def _load_side(self) -> None:
        s = AuditModel.get_today_summary()
        self.view.set_summary(s["total"], s["failed"])
        logins = []
        for a in AuditModel.get_recent_login_attempts():
            if a["success"]:
                result, color, text = "Correcto", "#1F7A43", "#1A6636"
            elif not a["known_user"]:
                result, color, text = "Usuario desconocido", "#9C9C95", "#5F5F5A"
            elif not a["user_active"]:
                result, color, text = "Cuenta inactiva", "#9C9C95", "#5F5F5A"
            else:
                result, color, text = "Fallido", "#C8402C", "#A1281A"
            logins.append({"username": a["username"], "result": result, "color": color, "text_color": text,
                           "when_text": _fmt_ts(a["attempt_time"], "dd/MM HH:mm")})
        self.view.set_logins(logins, f"Tras {SecurityConfig.MAX_LOGIN_ATTEMPTS} intentos fallidos la cuenta se "
                                     f"bloquea {SecurityConfig.LOGIN_LOCKOUT_MINUTES} minutos.")

    def _on_event_selected(self, audit_id: int) -> None:
        r = self._rows.get(audit_id)
        if r:
            when = _fmt_ts(r["created_at"], "dd/MM/yyyy HH:mm:ss")
            self.view.show_event(f"<b>{r['username']}</b> {r['description']}<br>"
                                 f"<span style='color:#5F5F5A'>{when}<br>{r['action']}</span>", r["meta_pretty"])

    def _export(self) -> None:
        path = self.view.ask_csv_path()
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["fecha", "usuario", "evento", "accion", "entidad", "id_entidad", "exitoso", "meta"])
                for r in self._rows.values():
                    w.writerow([_fmt_ts(r["created_at"], "yyyy-MM-dd HH:mm:ss"), r["username"], r["description"],
                                r["action"], r["entity"], r["entity_id"] or "", "sí" if r["success"] else "no",
                                r["meta"]])
            self._emit_success(f"Bitácora exportada ({len(self._rows)} eventos).")
        except OSError as e:
            self._emit_error(ErrorMessages.log_and_mask_error(e, "Exporting audit CSV", "No se pudo guardar el archivo."))
