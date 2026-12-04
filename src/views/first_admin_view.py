"""Primer arranque: crear el administrador de la empresa (solo si aún no hay usuarios)."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout,
)

from src.common import icons, theme
from src.views import components as ui


class FirstAdminView(QDialog):
    password_edited = pyqtSignal(str)
    create_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Configuración inicial")
        self.setModal(True)
        self.setFixedWidth(520)
        self.setStyleSheet("QDialog { background: #FFFFFF; }")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        head = QFrame()
        head.setObjectName("FaHead")
        head.setStyleSheet(f"QFrame#FaHead {{ background: #FFFFFF; border-bottom: 1px solid {theme.BORDER}; }}")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(24, 20, 24, 18)
        hl.setSpacing(14)
        ic = QLabel()
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setPixmap(icons.pixmap("users", theme.ACCENT, 20))
        ic.setStyleSheet("background: #FFF1E8; border-radius: 10px;")
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(ui.label("Crea el administrador", "h2"))
        col.addWidget(ui.label(
            "Es el primer arranque de tu empresa. Esta cuenta podrá crear al resto de usuarios.",
            "muted", wrap=True))
        hl.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        hl.addLayout(col, 1)
        root.addWidget(head)

        body = QVBoxLayout()
        body.setContentsMargins(24, 20, 24, 20)
        body.setSpacing(14)
        self.error_banner = ui.Banner("error")
        self.error_banner.setVisible(False)
        body.addWidget(self.error_banner)

        self.user_box = ui.InputBox("p. ej. admin")
        self.input_username = self.user_box.edit
        self.input_username.setMaxLength(50)
        body.addLayout(ui.field("Usuario", self.user_box, "Minúsculas, números, punto, guion o guion bajo."))

        self.name_box = ui.InputBox("Nombre y apellido")
        self.input_full_name = self.name_box.edit
        self.input_full_name.setMaxLength(100)
        body.addLayout(ui.field("Nombre completo", self.name_box))

        self.pw_box = ui.InputBox("Contraseña")
        self.input_password = self.pw_box.edit
        self.input_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_password.textChanged.connect(self.password_edited.emit)
        self.input_password.textChanged.connect(self._update)
        body.addLayout(ui.field("Contraseña", self.pw_box))

        self.rules_frame = QFrame()
        self.rules_frame.setProperty("tile", True)
        self.rules_grid = QGridLayout(self.rules_frame)
        self.rules_grid.setContentsMargins(16, 14, 16, 14)
        self.rules_grid.setHorizontalSpacing(16)
        self.rules_grid.setVerticalSpacing(10)
        body.addWidget(self.rules_frame)

        self.confirm_box = ui.InputBox("Repite la contraseña")
        self.input_confirm = self.confirm_box.edit
        self.input_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_confirm.textChanged.connect(self._update)
        self.input_confirm.returnPressed.connect(self._on_create)
        body.addLayout(ui.field("Confirmar contraseña", self.confirm_box))
        self.mismatch = ui.label("Las contraseñas no coinciden.", "error")
        self.mismatch.setVisible(False)
        body.addWidget(self.mismatch)
        root.addLayout(body)

        footer = QFrame()
        footer.setProperty("footer", True)
        footer.setStyleSheet("QFrame { border-radius: 0; }")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(24, 14, 24, 14)
        buttons = QDialogButtonBox()
        self.btn_cancel = buttons.addButton("Salir", QDialogButtonBox.ButtonRole.RejectRole)
        self.btn_create = buttons.addButton("Crear y entrar", QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_create.setProperty("variant", "primary")
        self.btn_create.setEnabled(False)
        buttons.rejected.connect(self.reject)
        self.btn_create.clicked.connect(self._on_create)
        fl.addWidget(buttons)
        root.addWidget(footer)

        self._rules_ok = False
        self.input_username.setFocus()

    def _on_create(self) -> None:
        if self.btn_create.isEnabled():
            self.create_requested.emit()

    def _update(self, *_):
        confirm = self.input_confirm.text()
        mismatch = bool(confirm) and confirm != self.input_password.text()
        self.mismatch.setVisible(mismatch)
        self.confirm_box.set_error(mismatch)
        self.btn_create.setEnabled(self._rules_ok and bool(confirm) and not mismatch)
        self.error_banner.setVisible(False)

    # ── API para el presenter ────────────────────────────────
    def set_checklist(self, items: list[tuple[str, bool]]) -> None:
        while self.rules_grid.count():
            w = self.rules_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for i, (text, ok) in enumerate(items):
            row = QLabel()
            color = theme.SUCCESS if ok else theme.MUTED
            mark = "✓" if ok else "○"
            row.setText(f"<span style='color:{color}; font-weight:700'>{mark}</span>&nbsp; "
                        f"<span style='color:{color}'>{text}</span>")
            row.setStyleSheet("font-size: 13px;")
            self.rules_grid.addWidget(row, i // 2, i % 2)
        self._rules_ok = bool(items) and all(ok for _, ok in items)
        self._update()

    def get_data(self) -> dict:
        return {
            "username": self.input_username.text().strip(),
            "full_name": self.input_full_name.text().strip(),
            "password": self.input_password.text(),
            "confirm": self.input_confirm.text(),
        }

    def show_error(self, message: str) -> None:
        self.error_banner.show_message(message, "error")

    def set_busy(self, busy: bool) -> None:
        self.btn_create.setEnabled(not busy)
        self.btn_create.setText("Creando…" if busy else "Crear y entrar")
