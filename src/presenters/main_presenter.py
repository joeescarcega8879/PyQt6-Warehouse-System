from src.domain.permissions import Permission
from src.domain.permissions_service import PermissionService


class MainPresenter:
    def __init__(self, view, main_app, current_user):
        self.view = view
        self.main_app = main_app
        self.current_user = current_user
        self._connect_signals()
        self._configure_sidebar()

    def _connect_signals(self):
        self.view.form_dashboard_signal.connect(self.main_app.open_dashboard)
        self.view.form_material_signal.connect(self.main_app.open_material_form)
        self.view.form_user_signal.connect(self.main_app.open_user_form)
        self.view.form_line_signal.connect(self.main_app.open_line_form)
        self.view.form_receipt_signal.connect(self.main_app.open_receipt_form)
        self.view.form_supplier_signal.connect(self.main_app.open_supplier_form)
        self.view.form_request_signal.connect(lambda: self.main_app.open_request_form())
        self.view.form_audit_signal.connect(self.main_app.open_audit_form)
        self.view.change_password_signal.connect(self.main_app.open_own_password_form)
        self.view.logout_signal.connect(self.main_app.logout)

    def _configure_sidebar(self):
        user = self.current_user
        sidebar = self.view.sidebar
        sidebar.set_user(getattr(user, "full_name", None), user.username, user.user_role)
        can_manage_users = PermissionService.has_permission(user, Permission.USERS_EDIT)
        sidebar.set_item_visible("users", can_manage_users)
        sidebar.set_item_visible(
            "requests", PermissionService.has_permission(user, Permission.PRODUCTION_REQUESTS_VIEW))
        # Audit trail: same audience as user administration (admin, supervisor)
        sidebar.set_item_visible("audit", can_manage_users)
