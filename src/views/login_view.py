from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from src.common import icons, theme
from src.views import components as ui


class LoginView(QWidget):
    """Split login screen: brand panel on the left, form on the right."""

    # Signals
    login_request = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.initialize_components()

    def initialize_components(self):
        self.setWindowTitle("Almacén · Iniciar sesión")
        self.resize(1200, 760)
        self.setMinimumSize(900, 600)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_hero(), 1)
        root.addWidget(self._build_form(), 1)

        self.user_input.setFocus()

        # Signals and slots
        self.btn_login.clicked.connect(self.login_request.emit)
        self.user_input.returnPressed.connect(self.pass_input.setFocus)
        self.pass_input.returnPressed.connect(self.login_request.emit)
        self.user_input.textEdited.connect(self._clear_error_state)
        self.pass_input.textEdited.connect(self._clear_error_state)

    # ── Layout ────────────────────────────────────────────────
    def _build_hero(self) -> QFrame:
        hero = QFrame()
        hero.setObjectName("LoginHero")
        lay = QVBoxLayout(hero)
        lay.setContentsMargins(56, 48, 56, 48)
        lay.setSpacing(0)

        brand = QHBoxLayout()
        brand.setSpacing(12)
        mark = QLabel()
        mark.setObjectName("BrandMark")
        mark.setFixedSize(44, 44)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setPixmap(icons.pixmap("warehouse", theme.SIDEBAR, 24, 2.2))
        name = QLabel("Almacén · Sistema de inventario")
        name.setObjectName("BrandName")
        name.setStyleSheet("font-size: 18px;")
        brand.addWidget(mark)
        brand.addWidget(name)
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addStretch(2)

        title = QLabel("Materiales, recepciones y producción en un solo lugar.")
        title.setObjectName("HeroTitle")
        title.setWordWrap(True)
        title.setMaximumWidth(540)
        body = QLabel("Registra lo que entra de cada proveedor, solicita material para cada "
                      "línea y aprueba solicitudes con trazabilidad completa.")
        body.setObjectName("HeroBody")
        body.setWordWrap(True)
        body.setMaximumWidth(520)
        lay.addWidget(title)
        lay.addSpacing(20)
        lay.addWidget(body)
        lay.addStretch(3)

        feats = QHBoxLayout()
        feats.setSpacing(24)
        for icon_name, text in (("lock", "Contraseñas protegidas en el servidor (Argon2id)"),
                                ("shield", "Permisos por rol"),
                                ("list", "Bitácora de auditoría")):
            row = QHBoxLayout()
            row.setSpacing(10)
            ic = QLabel()
            ic.setPixmap(icons.pixmap(icon_name, theme.BRAND, 18, 2))
            ic.setFixedSize(18, 18)
            t = QLabel(text)
            t.setWordWrap(True)
            t.setStyleSheet("font-size: 13px;")
            t.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            row.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(t, 1)
            feats.addLayout(row, 1)
        lay.addLayout(feats)
        return hero

    def _build_form(self) -> QWidget:
        side = QWidget()
        outer = QVBoxLayout(side)
        outer.setContentsMargins(24, 48, 24, 48)
        outer.addStretch(1)

        form = QWidget()
        form.setMaximumWidth(400)
        form.setMinimumWidth(320)
        col = QVBoxLayout(form)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(20)

        head = QVBoxLayout()
        head.setSpacing(6)
        h = ui.label("Iniciar sesión", "h1")
        h.setStyleSheet("font-size: 30px;")
        head.addWidget(h)
        head.addWidget(ui.label("Usa tu usuario asignado por el administrador.", "muted"))
        col.addLayout(head)

        self.error_banner = ui.Banner("error")
        self.error_banner.setVisible(False)
        col.addWidget(self.error_banner)

        self.user_box = ui.InputBox("Usuario", large=True)
        self.user_input = self.user_box.edit
        col.addLayout(ui.field("Usuario", self.user_box))

        self.pass_box = ui.InputBox("Contraseña", large=True)
        self.pass_input = self.pass_box.edit
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._toggle_pw = self.pass_box.add_trailing_button("eye", "Mostrar contraseña")
        self._toggle_pw.clicked.connect(self._toggle_password)
        col.addLayout(ui.field("Contraseña", self.pass_box))

        self.btn_login = ui.button("Entrar", "primary", size="lg")
        self.btn_login.setDefault(True)
        col.addWidget(self.btn_login)

        hint = ui.label("¿Olvidaste tu contraseña? Solo un administrador o supervisor puede "
                        "restablecerla desde <b>Usuarios</b>.", "muted", wrap=True)
        col.addWidget(hint)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(form)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)
        return side

    # ── Behaviour ─────────────────────────────────────────────
    def _toggle_password(self):
        hidden = self.pass_input.echoMode() == QLineEdit.EchoMode.Password
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
        self._toggle_pw.setIcon(icons.icon("eye-off" if hidden else "eye", theme.MUTED, 18))
        self._toggle_pw.setToolTip("Ocultar contraseña" if hidden else "Mostrar contraseña")
        self._toggle_pw.setAccessibleName(self._toggle_pw.toolTip())

    def _clear_error_state(self):
        for box in (self.user_box, self.pass_box):
            if box.property("error"):
                box.set_error(False)

    # ── Public API used by LoginPresenter ─────────────────────
    def get_credentials(self):
        return (
            self.user_input.text().strip(),
            self.pass_input.text().strip()
        )

    def show_error(self, message) -> None:
        locked = "bloquead" in message.lower()
        self.error_banner.show_message(message, "warning" if locked else "error")
        for box in (self.user_box, self.pass_box):
            box.set_error(True)
        self.pass_input.selectAll()
        self.pass_input.setFocus()

    def clear_form(self):
        self.user_input.clear()
        self.pass_input.clear()
        self.error_banner.setVisible(False)
        self._clear_error_state()

    def close_view(self) -> None:
        self.close()
