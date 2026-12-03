from PyQt6 import QtCore
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import QHBoxLayout, QMainWindow, QMdiArea, QWidget

from src.common import theme
from src.views.sidebar import Sidebar


class MainView(QMainWindow):
    """Application shell: dark sidebar + content area (one module at a time)."""

    # Navigation signals (consumed by MainPresenter)
    form_dashboard_signal = pyqtSignal()
    form_material_signal = pyqtSignal()
    form_line_signal = pyqtSignal()
    form_user_signal = pyqtSignal()
    form_receipt_signal = pyqtSignal()
    form_supplier_signal = pyqtSignal()
    form_request_signal = pyqtSignal()
    form_audit_signal = pyqtSignal()
    form_settings_signal = pyqtSignal()
    change_password_signal = pyqtSignal()
    logout_signal = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.initializeComponents()

    def initializeComponents(self) -> None:
        self.setWindowTitle("Almacén · Sistema de inventario")
        self.resize(1440, 900)
        # widest module (requests) needs ~1050px next to the 248px sidebar
        self.setMinimumSize(1320, 700)

        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.sidebar = Sidebar()
        self.mdi_container = QMdiArea()
        self.mdi_container.setBackground(QBrush(QColor(theme.BG)))
        self.mdi_container.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.mdi_container.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        lay.addWidget(self.sidebar)
        lay.addWidget(self.mdi_container, 1)
        self.setCentralWidget(central)

        self._signals = {
            "dashboard": self.form_dashboard_signal,
            "requests": self.form_request_signal,
            "receipts": self.form_receipt_signal,
            "materials": self.form_material_signal,
            "suppliers": self.form_supplier_signal,
            "lines": self.form_line_signal,
            "users": self.form_user_signal,
            "audit": self.form_audit_signal,
        }
        self.sidebar.navigate.connect(self._on_navigate)
        self.sidebar.change_password_requested.connect(self.change_password_signal.emit)
        self.sidebar.logout_requested.connect(self.logout_signal.emit)

    def _on_navigate(self, key: str) -> None:
        signal = self._signals.get(key)
        if signal:
            signal.emit()

    def set_active_nav(self, key: str) -> None:
        self.sidebar.set_active(key)

    def open_child_form(self, objectInstance, mdiSubWindow) -> None:
        """
        Opens a child form inside the content area, maximized and frameless.
        Closes any previously opened child forms.
        """
        self.mdi_container.closeAllSubWindows()

        mdiSubWindow.setWidget(objectInstance)
        mdiSubWindow.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        mdiSubWindow.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint)

        self.mdi_container.addSubWindow(mdiSubWindow)
        mdiSubWindow.showMaximized()
