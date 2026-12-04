from datetime import datetime

from src.common import theme
from src.common.error_messages import ErrorMessages
from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService
from src.api import ApiError
from src.models.dashboard_model import DashboardModel
from src.presenters.base_presenter import BasePresenter


def _fmt_qty(value) -> str:
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_ts(value) -> str:
    """QDateTime / datetime / str -> 'DD/MM/YYYY HH:MM'."""
    if value is None:
        return ""
    if hasattr(value, "toString"):
        return value.toLocalTime().toString("dd/MM/yyyy HH:mm")
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M")
    return str(value)


class DashboardPresenter(BasePresenter):
    """Loads dashboard aggregates and wires its shortcuts to the main app."""

    def __init__(self, view, main_app, current_user, status_handler):
        super().__init__(view=view, status_handler=status_handler, current_user=current_user, main_app=main_app)
        self.view.open_requests.connect(lambda: self.main_app.open_request_form())
        self.view.new_request.connect(lambda: self.main_app.open_request_form(new=True))
        self.view.open_receipts.connect(lambda: self.main_app.open_receipt_form())
        self.view.set_new_request_visible(
            PermissionService.has_permission(current_user, Permission.PRODUCTION_REQUESTS_CREATE))
        self.load()

    def load(self) -> None:
        now = datetime.now()
        greeting = "Buenos días" if now.hour < 12 else ("Buenas tardes" if now.hour < 19 else "Buenas noches")
        name = (self.current_user.full_name or self.current_user.username).split()[0]
        self.view.set_header(theme.long_date(now), f"{greeting}, {name}")

        try:
            self.view.set_summary(DashboardModel.get_summary())
            self.view.set_pending(DashboardModel.get_pending_requests())
            self.view.set_status_counts(DashboardModel.get_status_counts())
            self.view.set_lines(DashboardModel.get_requests_per_line())
            receipts = DashboardModel.get_recent_receipts()
            for r in receipts:
                r["quantity"] = _fmt_qty(r["quantity_received"])
                r["received_at"] = _fmt_ts(r["received_at"])
            self.view.set_receipts(receipts)
        except ApiError as e:
            self._emit_error(e.mensaje)
        except Exception as e:
            self._emit_error(ErrorMessages.log_and_mask_error(e, "Loading dashboard", ErrorMessages.GENERIC_ERROR))
