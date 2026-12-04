from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from src.common import icons, theme
from src.views import components as ui

# key, label, icon, section
NAV_ITEMS = [
    ("dashboard", "Panel", "dashboard", "Operación"),
    ("requests", "Solicitudes", "clipboard", "Operación"),
    ("receipts", "Recepciones", "truck", "Operación"),
    ("materials", "Materiales", "box", "Catálogos"),
    ("suppliers", "Proveedores", "building", "Catálogos"),
    ("lines", "Líneas de producción", "factory", "Catálogos"),
    ("users", "Usuarios", "users", "Administración"),
    ("audit", "Auditoría", "shield", "Administración"),
]


class Sidebar(QFrame):
    """Dark navigation rail with sections, active state, badge and user card."""

    navigate = pyqtSignal(str)
    change_password_requested = pyqtSignal()
    logout_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(248)
        self._buttons: dict[str, QPushButton] = {}
        self._section_labels: dict[str, QLabel] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 20, 16, 20)
        lay.setSpacing(4)

        # Brand
        brand = QHBoxLayout()
        brand.setContentsMargins(8, 4, 8, 4)
        brand.setSpacing(12)
        mark = QLabel()
        mark.setObjectName("BrandMark")
        mark.setFixedSize(36, 36)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setPixmap(icons.pixmap("warehouse", theme.SIDEBAR, 20, 2.2))
        col = QVBoxLayout()
        col.setSpacing(0)
        name = QLabel("Almacén")
        name.setObjectName("BrandName")
        sub = QLabel("Sistema de inventario")
        sub.setObjectName("BrandSub")
        col.addWidget(name)
        col.addWidget(sub)
        brand.addWidget(mark)
        brand.addLayout(col)
        brand.addStretch(1)
        lay.addLayout(brand)

        current_section = None
        for key, text, icon_name, section in NAV_ITEMS:
            if section != current_section:
                current_section = section
                lay.addSpacing(20)
                sec = QLabel(section.upper())
                sec.setObjectName("SidebarSection")
                f = sec.font()
                f.setLetterSpacing(f.SpacingType.AbsoluteSpacing, 0.9)
                sec.setFont(f)
                lay.addWidget(sec)
                lay.addSpacing(6)
                self._section_labels[section] = sec
            btn = QPushButton(text)
            btn.setProperty("nav", True)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIcon(icons.nav_icon(icon_name))
            btn.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            if key == "requests":
                row = QHBoxLayout(btn)
                row.setContentsMargins(0, 0, 10, 0)
                row.addStretch(1)
                self.badge = QLabel("")
                self.badge.setObjectName("NavBadge")
                self.badge.setFixedHeight(20)
                self.badge.setMinimumWidth(22)
                self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.badge.setVisible(False)
                self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                row.addWidget(self.badge)
            lay.addWidget(btn)

        lay.addStretch(1)
        lay.addWidget(self._build_user_card())

    def _build_user_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("UserCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.avatar = QLabel("?")
        self.avatar.setObjectName("Avatar")
        self.avatar.setFixedSize(36, 36)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.user_name = QLabel("")
        self.user_name.setObjectName("UserName")
        self.user_meta = QLabel("")
        self.user_meta.setObjectName("UserMeta")
        col.addWidget(self.user_name)
        col.addWidget(self.user_meta)
        row.addWidget(self.avatar)
        row.addLayout(col, 1)
        lay.addLayout(row)

        sess = QHBoxLayout()
        sess.setSpacing(8)
        clock = QLabel()
        clock.setPixmap(icons.pixmap("clock", "#A5A9B2", 14, 2))
        clock.setFixedSize(14, 14)
        self.session_label = QLabel("")
        self.session_label.setObjectName("SessionLabel")
        sess.addWidget(clock)
        sess.addWidget(self.session_label, 1)
        lay.addLayout(sess)

        self.license_label = QLabel("")
        self.license_label.setObjectName("SessionLabel")
        self.license_label.setVisible(False)
        lay.addWidget(self.license_label)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.btn_password = QPushButton("Contraseña")
        self.btn_logout = QPushButton("Salir")
        for btn, icon_name in ((self.btn_password, "key"), (self.btn_logout, "logout")):
            btn.setProperty("sidebarAction", True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIcon(icons.icon(icon_name, theme.SIDEBAR_TEXT, 16))
            actions.addWidget(btn, 1)
        self.btn_password.setToolTip("Cambiar mi contraseña")
        self.btn_logout.setToolTip("Cerrar sesión")
        self.btn_password.clicked.connect(self.change_password_requested.emit)
        self.btn_logout.clicked.connect(self.logout_requested.emit)
        lay.addLayout(actions)
        return card

    # ── Public API ────────────────────────────────────────────
    def set_active(self, key: str) -> None:
        btn = self._buttons.get(key)
        if btn:
            btn.setChecked(True)

    def set_user(self, full_name: str | None, username: str, role: str) -> None:
        display = full_name or username
        self.avatar.setText(theme.initials(display))
        self.user_name.setText(display)
        self.user_meta.setText(theme.ROLE_LABELS.get(role, role))
        self.user_name.setToolTip(f"{display} ({username})")
        self.user_meta.setToolTip(username)

    def set_session_minutes(self, minutes: int) -> None:
        self.session_label.setText(f"La sesión expira en {minutes} min")

    def set_license_text(self, text: str) -> None:
        self.license_label.setText(text)
        self.license_label.setVisible(bool(text))

    def set_pending_badge(self, count: int) -> None:
        self.badge.setText(str(count))
        self.badge.setVisible(count > 0)

    def set_item_visible(self, key: str, visible: bool) -> None:
        if key in self._buttons:
            self._buttons[key].setVisible(visible)
        # hide a section label when none of its items are visible
        for section, sec_label in self._section_labels.items():
            keys = [k for k, _, _, s in NAV_ITEMS if s == section]
            sec_label.setVisible(any(not self._buttons[k].isHidden() for k in keys))

    def set_password_visible(self, visible: bool) -> None:
        self.btn_password.setVisible(visible)
