from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout,
)

from src.common import icons, theme
from src.views import components as ui


class ChangePasswordView(QDialog):
    """Change-password dialog with live policy checklist and strength meter."""

    password_edited = pyqtSignal(str)

    def __init__(self, ask_current: bool = False, forced: bool = False):
        super().__init__()
        self._ask_current = ask_current
        self._forced = forced
        self.initialize_components()
        if forced:
            self.btn_cancel.setText("Cerrar sesión")

    def initialize_components(self):
        self.setWindowTitle("Cambiar contraseña")
        self.setModal(True)
        self.setFixedWidth(500)
        self.setStyleSheet("QDialog { background: #FFFFFF; }")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        head = QFrame()
        head.setObjectName("CpHead")
        head.setStyleSheet(f"QFrame#CpHead {{ background: #FFFFFF; border-bottom: 1px solid {theme.BORDER}; }}")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(24, 20, 24, 18)
        hl.setSpacing(14)
        ic = QLabel()
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setPixmap(icons.pixmap("key", theme.ACCENT, 20))
        ic.setStyleSheet("background: #FFF1E8; border-radius: 10px;")
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(ui.label("Cambiar contraseña", "h2"))
        self.user_label = ui.label("", "muted")
        col.addWidget(self.user_label)
        hl.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        hl.addLayout(col, 1)
        root.addWidget(head)

        body = QVBoxLayout()
        body.setContentsMargins(24, 20, 24, 20)
        body.setSpacing(14)

        if self._forced:
            aviso = ui.Banner("warning")
            aviso.show_message("Tu contraseña es temporal: elige una nueva para continuar.")
            body.addWidget(aviso)
        self.error_banner = ui.Banner("error")
        self.error_banner.setVisible(False)
        body.addWidget(self.error_banner)

        self.current_box = ui.InputBox("Contraseña actual")
        self.input_current = self.current_box.edit
        self.input_current.setEchoMode(QLineEdit.EchoMode.Password)
        self.current_field = ui.field("Contraseña actual", self.current_box)
        if self._ask_current:
            body.addLayout(self.current_field)
        else:
            self.current_box.setVisible(False)

        self.pw_box = ui.InputBox("Nueva contraseña")
        self.input_password = self.pw_box.edit
        self.input_password.setEchoMode(QLineEdit.EchoMode.Password)
        self._toggle = self.pw_box.add_trailing_button("eye", "Mostrar contraseña")
        self._toggle.clicked.connect(self._toggle_visibility)
        self.input_password.textChanged.connect(self.password_edited.emit)
        self.input_password.textChanged.connect(self._update_match)
        body.addLayout(ui.field("Nueva contraseña", self.pw_box))

        meter = QHBoxLayout()
        meter.setSpacing(10)
        self._bars = []
        bars = QHBoxLayout()
        bars.setSpacing(4)
        for _ in range(5):
            b = QFrame()
            b.setFixedHeight(6)
            self._bars.append(b)
            bars.addWidget(b, 1)
        meter.addLayout(bars, 1)
        self.strength_label = QLabel("—")
        self.strength_label.setFixedWidth(72)
        self.strength_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        meter.addWidget(self.strength_label)
        body.addLayout(meter)

        self.rules_frame = QFrame()
        self.rules_frame.setProperty("tile", True)
        self.rules_grid = QGridLayout(self.rules_frame)
        self.rules_grid.setContentsMargins(16, 14, 16, 14)
        self.rules_grid.setHorizontalSpacing(16)
        self.rules_grid.setVerticalSpacing(10)
        body.addWidget(self.rules_frame)

        self.confirm_box = ui.InputBox("Confirmar contraseña")
        self.input_confirm_password = self.confirm_box.edit
        self.input_confirm_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_confirm_password.textChanged.connect(self._update_match)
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
        self.buttonBox = QDialogButtonBox()
        self.btn_cancel = self.buttonBox.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        self.btn_save = self.buttonBox.addButton("Guardar contraseña", QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_save.setProperty("variant", "primary")
        self.btn_save.setEnabled(False)
        fl.addWidget(self.buttonBox)
        root.addWidget(footer)

        self._rules_ok = False
        (self.input_current if self._ask_current else self.input_password).setFocus()

    # ── behaviour ─────────────────────────────────────────────
    def _toggle_visibility(self):
        hidden = self.input_password.echoMode() == QLineEdit.EchoMode.Password
        mode = QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password
        self.input_password.setEchoMode(mode)
        self.input_confirm_password.setEchoMode(mode)
        self._toggle.setIcon(icons.icon("eye-off" if hidden else "eye", theme.MUTED, 18))
        self._toggle.setToolTip("Ocultar contraseña" if hidden else "Mostrar contraseña")

    def _update_match(self, *_):
        confirm = self.input_confirm_password.text()
        mismatch = bool(confirm) and confirm != self.input_password.text()
        self.mismatch.setVisible(mismatch)
        self.confirm_box.set_error(mismatch)
        self.btn_save.setEnabled(self._rules_ok and bool(confirm) and not mismatch)
        self.error_banner.setVisible(False)

    # ── Public API used by ChangePasswordPresenter ────────────
    def set_username(self, text: str) -> None:
        self.user_label.setText(f"Usuario <b style='color:{theme.INK}'>{text}</b>")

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
            row.setAccessibleName(f"{text}: {'cumple' if ok else 'pendiente'}")
            row.setStyleSheet("font-size: 13px;")
            self.rules_grid.addWidget(row, i // 2, i % 2)
        score = sum(ok for _, ok in items)
        total = max(len(items), 1)
        self._rules_ok = score == len(items) and bool(items)
        level = round(score * 5 / total)
        palette = ["#C8402C", "#C8402C", "#D9822B", "#D9822B", "#1F7A43"]
        labels = ["Muy débil", "Débil", "Regular", "Buena", "Fuerte"]
        text_colors = ["#A1281A", "#A1281A", "#8A4A0B", "#8A4A0B", theme.SUCCESS]
        idx = max(level - 1, 0)
        for i, b in enumerate(self._bars):
            b.setStyleSheet(f"background: {palette[idx] if i < level else theme.BORDER}; border-radius: 3px;")
        has_text = bool(self.input_password.text())
        self.strength_label.setText(labels[idx] if has_text else "—")
        self.strength_label.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {text_colors[idx] if has_text else theme.MUTED};")
        self._update_match()

    def show_error(self, message: str) -> None:
        self.error_banner.show_message(message, "error")

    def get_button_box(self):
        return self.buttonBox

    def get_current_password(self) -> str:
        return self.input_current.text()

    def get_password(self) -> str:
        return self.input_password.text()

    def get_confirm_password(self) -> str:
        return self.input_confirm_password.text()
