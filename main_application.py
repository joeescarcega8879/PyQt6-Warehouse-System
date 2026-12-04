import sys
from PyQt6.QtWidgets import QApplication, QMdiSubWindow, QMessageBox
from PyQt6.QtCore import QObject, QEvent, QTimer
from PyQt6.QtGui import QIcon

from src.database.connection import connect_db, close_db
from src.config.settings import AppConfig
from src.views.login_view import LoginView
from src.views.main_view import MainView
from src.views.user_view import UserView
from src.views.material_view import MaterialView
from src.views.line_view import LineView
from src.views.change_password_view import ChangePasswordView
from src.views.receipt_view import ReceiptView
from src.views.supplier_view import SupplierView
from src.views.production_request_view import ProductionRequestView
from src.views.generic_view import GenericView
from src.views.dashboard_view import DashboardView
from src.views.audit_view import AuditView

from src.common import theme
from src.common.style_manager import StyleManager
from src.common.status_bar_controller import StatusBarController
from src.common.session_manager import SessionManager
from src.common.error_messages import ErrorMessages

from src.presenters.login_presenter import LoginPresenter
from src.presenters.main_presenter import MainPresenter
from src.presenters.material_presenter import MaterialPresenter
from src.presenters.user_presenter import UserPresenter
from src.presenters.change_password_presenter import ChangePasswordPresenter
from src.presenters.production_line_presenter import LinePresenter
from src.presenters.supplier_receipt_presenter import SupplierReceiptPresenter
from src.presenters.supplier_presenter import SupplierPresenter
from src.presenters.production_request_presenter import ProductionRequestPresenter
from src.presenters.generic_presenter import GenericPresenter
from src.presenters.dashboard_presenter import DashboardPresenter
from src.presenters.audit_presenter import AuditPresenter
from src.models.dashboard_model import DashboardModel
from src.models.user_model import UserModel
from src.licensing import config as license_config
from src.licensing.lfs_client import LfsClient
from src.licensing.license_gate import LicenseMonitor, ensure_license


class MainApplication(QObject):
    """
    Main application controller handling view navigation and interactions.
    Manages user session, authentication, and window lifecycle.
    Inherits from QObject to support event filtering for session management.
    """

    def __init__(self, app: QApplication, license_monitor: LicenseMonitor | None = None):
        super().__init__()  # Initialize QObject
        self.app = app
        self.license_text = ""
        self.license_monitor = license_monitor
        if license_monitor is not None:
            license_monitor.status_changed.connect(self._on_license_status)
            license_monitor.terminated.connect(self._on_license_terminated)
        self.session_manager = None
        self.current_user = None
        self._session_label_timer = QTimer(self)
        self._session_label_timer.timeout.connect(self._refresh_sidebar_status)
        self._init_login()

    def _on_license_status(self, text: str) -> None:
        self.license_text = text
        if hasattr(self, "main_view"):
            self.main_view.sidebar.set_license_text(text)

    def _on_license_terminated(self, message: str) -> None:
        """Licencia revocada/vencida o sin gracia: avisar y cerrar (sin perder la BD abierta)."""
        if self.session_manager:
            self.session_manager.stop()
        QMessageBox.critical(None, "Licencia", f"{message}\n\nLa aplicación se cerrará.")
        self.app.quit()

    def _init_login(self):
        self.login_view = LoginView()
        self.login_presenter = LoginPresenter(self.login_view, on_login_success=self._initialize_main_view)
        self.login_view.show()

    def _initialize_main_view(self, user) -> None:
        self.current_user = user

        self.main_view = MainView()
        self.status_bar_controller = StatusBarController(self.main_view.statusBar())
        self.main_presenter = MainPresenter(self.main_view, main_app=self, current_user=self.current_user)

        # Initialize and start session manager
        self.session_manager = SessionManager()
        self.session_manager.session_expired.connect(self._handle_session_expired)
        self.session_manager.session_warning.connect(self._handle_session_warning)
        
        # Install event filter to track user activity
        self.app.installEventFilter(self)
        
        self.session_manager.start()

        self._refresh_sidebar_status()
        self.main_view.sidebar.set_license_text(self.license_text)
        self._session_label_timer.start(30_000)
        self.open_dashboard()

        self.main_view.show()
        self.login_view.close()

    def eventFilter(self, obj, event):
        """
        Event filter to track user activity and reset session timeout.
        Resets the session timer on mouse/keyboard events.
        """
        if self.session_manager and self.session_manager.is_active:
            # Reset timer on user interaction
            if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress):
                self.session_manager.reset()
        
        return False  # Don't consume the event

    def _refresh_sidebar_status(self):
        """Update the session countdown and the pending-approval badge in the sidebar."""
        if not hasattr(self, "main_view") or not self.session_manager:
            return
        sidebar = self.main_view.sidebar
        sidebar.set_session_minutes(max(1, self.session_manager.get_remaining_time()))
        try:
            sidebar.set_pending_badge(DashboardModel.get_pending_count())
        except Exception:
            sidebar.set_pending_badge(0)

    def logout(self):
        """Close the session and return to the login screen."""
        if self.session_manager:
            self.session_manager.stop()
        self._session_label_timer.stop()
        self.app.removeEventFilter(self)
        if hasattr(self, 'main_view'):
            self.main_view.close()
        self.current_user = None
        self._init_login()

    def _handle_session_expired(self):
        """
        Handle session timeout by logging out the user.
        """
        if self.session_manager:
            self.session_manager.stop()
        self._session_label_timer.stop()
        
        # Show expiration message
        QMessageBox.warning(
            self.main_view if hasattr(self, 'main_view') else None,
            "Session Expired",
            ErrorMessages.SESSION_EXPIRED
        )
        
        # Close main view and return to login
        if hasattr(self, 'main_view'):
            self.main_view.close()
        
        self._init_login()

    def _handle_session_warning(self, minutes_remaining: int):
        """
        Handle session warning (optional - shows warning before timeout).
        
        Args:
            minutes_remaining: Minutes until session expires
        """
        from src.common.enums import StatusType
        
        # Optional: Show warning dialog
        if hasattr(self, 'status_bar_controller'):
            self.status_bar_controller.show_message(
                f"Session will expire in {minutes_remaining} minutes",
                5000,
                StatusType.WARNING
            )

    def _show_module(self, key: str, view) -> None:
        """Show a module in the content area and mark it active in the sidebar."""
        self.main_view.set_active_nav(key)
        self.main_view.open_child_form(view, QMdiSubWindow())
        self._refresh_sidebar_status()

    def open_dashboard(self) -> None:
        self.dashboard_view = DashboardView()
        self.dashboard_presenter = DashboardPresenter(
            self.dashboard_view, main_app=self, current_user=self.current_user,
            status_handler=self.status_bar_controller.show_message)
        self._show_module("dashboard", self.dashboard_view)

    def open_audit_form(self) -> None:
        self.audit_view = AuditView()
        self.audit_presenter = AuditPresenter(
            self.audit_view, current_user=self.current_user,
            status_handler=self.status_bar_controller.show_message)
        self._show_module("audit", self.audit_view)

    def open_own_password_form(self) -> None:
        self.open_change_password_form(self.current_user.user_id)

    def open_receipt_form(self) -> None:
        self.receipt_view = ReceiptView()
        self.receipt_presenter = SupplierReceiptPresenter(self.receipt_view, main_app=self ,current_user=self.current_user, status_handler=self.status_bar_controller.show_message)

        self._show_module("receipts", self.receipt_view)

    def open_material_form(self) -> None:
        self.material_view = MaterialView()
        self.material_presenter = MaterialPresenter(self.material_view, current_user=self.current_user, status_handler=self.status_bar_controller.show_message)

        self._show_module("materials", self.material_view)

    def open_user_form(self) -> None:
        self.user_view = UserView()
        self.user_presenter = UserPresenter(self.user_view, main_app=self,  current_user=self.current_user, status_handler=self.status_bar_controller.show_message)

        self._show_module("users", self.user_view)

    def open_change_password_form(self, user_id: int) -> None:
        change_password_view = ChangePasswordView()
        target = UserModel.get_user_by_id(user_id)
        change_password_view.set_username(target[0][1] if target else str(user_id))
        self.change_password_presenter = ChangePasswordPresenter(
            view=change_password_view,
            user_id=user_id,
            current_user=self.current_user,
            status_handler=self.status_bar_controller.show_message
        )

        change_password_view.exec()

    def open_generic_form(self, entity_type: str = "material", on_item_selected=None) -> None:
        """
        Opens the generic form to select an entity.
        
        Args:
            entity_type: Entity type to display. Valid values:
                        - "material": Select materials
                        - "supplier": Select suppliers
                        - "production_line": Select production lines
            on_item_selected: Callback executed when an item is selected.
                             Receives a dict with the selected item data.
        
        Examples:
            # Select a material
            app.open_generic_form("material", on_item_selected=lambda item: print(item))
            
            # Select a supplier
            app.open_generic_form("supplier", on_item_selected=lambda item: print(item))
            
            # Select a production line
            app.open_generic_form("production_line", on_item_selected=lambda item: print(item))
        """
        self.generic_view = GenericView(entity_type=entity_type)
        
        self.generic_presenter = GenericPresenter(
            view=self.generic_view,
            entity_type=entity_type,
            status_handler=self.status_bar_controller.show_message
        )

        if on_item_selected:
            self.generic_view.item_selected.connect(on_item_selected)
            # Also connect legacy signal for compatibility
            self.generic_view.material_selected.connect(on_item_selected)

        self.generic_view.exec()

    def open_line_form(self) -> None:
        self.line_view = LineView()
 
        self.line_presenter = LinePresenter(self.line_view, current_user=self.current_user, status_handler=self.status_bar_controller.show_message)

        self._show_module("lines", self.line_view)
        
    def open_supplier_form(self) -> None:
        self.supplier_view = SupplierView()
 
        self.supplier_presenter = SupplierPresenter(self.supplier_view, main_app=self, current_user=self.current_user, status_handler=self.status_bar_controller.show_message)

        self._show_module("suppliers", self.supplier_view)
        
    
    def open_request_form(self, new: bool = False) -> None:
        self.request_view = ProductionRequestView()
 
        self.request_presenter = ProductionRequestPresenter(self.request_view, main_app=self, current_user=self.current_user, status_handler=self.status_bar_controller.show_message)

        self._show_module("requests", self.request_view)
        if new:
            self.request_presenter.start_new()

def main():
    app = QApplication(sys.argv)

    StyleManager.load_global_styles()
    StyleManager.apply_to_app(app)
    app.setWindowIcon(QIcon(str(theme.ASSETS_DIR / "icons" / "app.png")))
    
    # Show environment info in development mode
    if AppConfig.is_development():
        print(f"\n{'='*50}")
        print(f"  Warehouse System - {AppConfig.ENV.upper()}")
        print(f"{'='*50}\n")
    
    # Licencia: sin una válida no se abre la app.
    license_client = LfsClient(
        license_config.LFS_URL,
        license_config.public_keys(),
        app_name=license_config.APP_NAME,
        app_version=license_config.APP_VERSION,
    )
    if not ensure_license(license_client):
        sys.exit(0)
    license_monitor = LicenseMonitor(license_client, license_config.CHECK_INTERVAL_MS)

    # Attempt database connection
    if not connect_db():
        print("\nFailed to connect to database.")
        print("Please check your .env file and database credentials.\n")
        QMessageBox.critical(
            None,
            "Base de datos",
            "No se pudo conectar a la base de datos.\n\n"
            "La licencia es válida, pero falta configurar la conexión a los datos del almacén.",
        )
        sys.exit(1)
    
    # Initialize main application with app reference
    controller = MainApplication(app, license_monitor)
    license_monitor.start()
    
    # Cleanup on exit
    exit_code = app.exec()
    close_db()
    
    sys.exit(exit_code)

if __name__ == "__main__":
    main()