from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
    QRadioButton, QScrollArea, QTableWidget, QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui

ROLES = ["admin", "supervisor", "leader", "operator", "viewer"]
ROLE_DESCRIPTIONS = {
    "admin": "Acceso total, incluida la administración de usuarios.",
    "supervisor": "Aprueba solicitudes; administra materiales, proveedores, líneas, recepciones y usuarios.",
    "leader": "Crea y envía solicitudes; registra recepciones.",
    "operator": "Uso operativo básico del almacén.",
    "viewer": "Solo consulta solicitudes y líneas de producción.",
}


class UserView(QWidget):
    """Users table with role filter and an edit panel (role picker with descriptions)."""

    search_text_changed = pyqtSignal(str)
    role_filter_changed = pyqtSignal(str)      # "" = all
    user_selected = pyqtSignal(int)
    new_requested = pyqtSignal()
    save_requested = pyqtSignal()
    change_password_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._row_ids: list[int] = []
        self._build()

    # ── Layout ────────────────────────────────────────────────
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        header = ui.PageHeader("Administración", "Usuarios y roles")
        self.btn_new = header.add_action(ui.button("Nuevo usuario", "primary", "plus"))
        self.btn_new.clicked.connect(self.new_requested.emit)
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(32, 20, 32, 24)
        body.setSpacing(16)
        root.addLayout(body, 1)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        self.search = ui.search_input("Usuario o nombre")
        self.search.setMaximumWidth(300)
        self.search.textChanged.connect(self.search_text_changed.emit)
        bar.addWidget(self.search, 1)
        self._pill_group = QButtonGroup(self)
        self._pills: dict[str, QPushButton] = {}
        for key in [""] + ROLES:
            b = QPushButton()
            b.setProperty("pill", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.role_filter_changed.emit(k))
            self._pill_group.addButton(b)
            self._pills[key] = b
            bar.addWidget(b)
        self._pills[""].setChecked(True)
        bar.addStretch(1)
        body.addLayout(bar)

        split = QHBoxLayout()
        split.setSpacing(20)
        split.addWidget(self._build_table(), 3)
        split.addWidget(self._build_panel(), 2)
        body.addLayout(split, 1)

    def _build_table(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        self.tableWidget = QTableWidget()
        ui.setup_table(self.tableWidget, ["Usuario", "Rol", "Estado", "Alta"], stretch_col=0, row_height=56)
        hdr = self.tableWidget.horizontalHeader()
        for col, width in ((1, 140), (2, 100), (3, 110)):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.tableWidget.setColumnWidth(col, width)
        self.tableWidget.itemSelectionChanged.connect(self._on_row_selected)
        card.body.addWidget(self.tableWidget, 1)
        return card

    def _build_panel(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        card.setMinimumWidth(420)

        top = QFrame()
        top.setObjectName("UserTop")
        top.setStyleSheet(f"QFrame#UserTop {{ border: none; border-bottom: 1px solid {theme.BORDER}; }}")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(20, 18, 20, 18)
        tl.setSpacing(14)
        self.p_avatar = QLabel("+")
        self.p_avatar.setFixedSize(48, 48)
        self.p_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.p_avatar.setStyleSheet(f"background: {theme.SIDEBAR}; color: #FFFFFF; border-radius: 24px;"
                                    " font-size: 16px; font-weight: 700;")
        col = QVBoxLayout()
        col.setSpacing(2)
        self.p_title = QLabel("Nuevo usuario")
        self.p_title.setStyleSheet("font-size: 19px; font-weight: 700;")
        self.p_meta = ui.mono("", 13, color=theme.MUTED)
        col.addWidget(self.p_title)
        col.addWidget(self.p_meta)
        tl.addWidget(self.p_avatar)
        tl.addLayout(col, 1)
        card.body.addWidget(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        form = QVBoxLayout(inner)
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(14)

        row = QHBoxLayout()
        row.setSpacing(14)
        self.input_username = QLineEdit()
        self.input_username.setMaxLength(50)
        self.input_username.setProperty("mono", True)
        self.input_full_name = QLineEdit()
        self.input_full_name.setMaxLength(100)
        row.addLayout(ui.field("Usuario", self.input_username), 1)
        row.addLayout(ui.field("Nombre completo", self.input_full_name), 1)
        form.addLayout(row)

        self.password_box = QWidget()
        pl = QHBoxLayout(self.password_box)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(14)
        self.input_password = QLineEdit()
        self.input_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_confirm = QLineEdit()
        self.input_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        pl.addLayout(ui.field("Contraseña inicial", self.input_password), 1)
        pl.addLayout(ui.field("Confirmar contraseña", self.input_confirm), 1)
        form.addWidget(self.password_box)

        form.addWidget(ui.label("Rol", "label"))
        self._role_group = QButtonGroup(self)
        self._role_frames: dict[str, QFrame] = {}
        self._role_radios: dict[str, QRadioButton] = {}
        for role in ROLES:
            frame = QFrame()
            frame.setProperty("roleOption", True)
            fl = QHBoxLayout(frame)
            fl.setContentsMargins(12, 10, 12, 10)
            fl.setSpacing(12)
            radio = QRadioButton()
            radio.setAccessibleName(theme.ROLE_LABELS[role])
            radio.toggled.connect(self._refresh_role_frames)
            texts = QVBoxLayout()
            texts.setSpacing(2)
            name = QLabel(theme.ROLE_LABELS[role])
            name.setStyleSheet("font-weight: 600;")
            desc = ui.label(ROLE_DESCRIPTIONS[role], "muted", wrap=True)
            texts.addWidget(name)
            texts.addWidget(desc)
            fl.addWidget(radio, 0, Qt.AlignmentFlag.AlignTop)
            fl.addLayout(texts, 1)
            frame.mousePressEvent = lambda e, r=radio: r.setChecked(True) if r.isEnabled() else None
            self._role_group.addButton(radio)
            self._role_frames[role] = frame
            self._role_radios[role] = radio
            form.addWidget(frame)

        self.chk_active = QCheckBox("Usuario activo (puede iniciar sesión)")
        form.addWidget(self.chk_active)
        self.self_note = ui.label("Es tu propia cuenta: no puedes cambiar tu rol ni desactivarla.", "muted", wrap=True)
        form.addWidget(self.self_note)
        form.addStretch(1)
        scroll.setWidget(inner)
        card.body.addWidget(scroll, 1)

        footer, fl = ui.card_footer()
        self.btn_password = ui.button("Restablecer contraseña", icon_name="key")
        self.btn_password.clicked.connect(self.change_password_requested.emit)
        fl.addWidget(self.btn_password)
        fl.addStretch(1)
        self.btn_cancel = ui.button("Cancelar")
        self.btn_cancel.clicked.connect(self.new_requested.emit)
        self.btn_save = ui.button("Crear usuario", "primary")
        self.btn_save.clicked.connect(self.save_requested.emit)
        fl.addWidget(self.btn_cancel)
        fl.addWidget(self.btn_save)
        card.body.addWidget(footer)
        return card

    def _refresh_role_frames(self, *_):
        for role, frame in self._role_frames.items():
            ui.set_prop(frame, "checked", self._role_radios[role].isChecked())

    def _on_row_selected(self):
        rows = self.tableWidget.selectionModel().selectedRows()
        if rows and rows[0].row() < len(self._row_ids):
            self.user_selected.emit(self._row_ids[rows[0].row()])

    @staticmethod
    def _user_cell(u: dict) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(12)
        av = QLabel(theme.initials(u["full_name"] or u["username"]))
        av.setFixedSize(34, 34)
        av.setAlignment(Qt.AlignmentFlag.AlignCenter)
        av.setStyleSheet(f"background: {theme.BORDER_SOFT}; color: {theme.INK_2}; border-radius: 17px;"
                         " font-size: 12px; font-weight: 700;")
        col = QVBoxLayout()
        col.setSpacing(0)
        name = QLabel(u["full_name"] or u["username"])
        name.setStyleSheet("font-weight: 600;")
        col.addWidget(name)
        col.addWidget(ui.mono(u["username"], 12, color=theme.MUTED))
        lay.addWidget(av)
        lay.addLayout(col, 1)
        return w

    # ── Public API used by UserPresenter ──────────────────────
    def set_permissions(self, can_create: bool) -> None:
        self.btn_new.setVisible(can_create)

    def set_role_counts(self, counts: dict[str, int]) -> None:
        total = sum(counts.values())
        for key, b in self._pills.items():
            label = "Todos" if key == "" else theme.ROLE_LABELS[key]
            b.setText(f"{label}  {total if key == '' else counts.get(key, 0)}")

    def load_users(self, rows: list[dict], selected_id: int | None) -> None:
        t = self.tableWidget
        t.blockSignals(True)
        t.clearSelection()
        self._row_ids = [u["user_id"] for u in rows]
        t.setRowCount(0)
        t.setRowCount(len(rows))
        for i, u in enumerate(rows):
            t.setItem(i, 0, ui.cell(""))
            t.setCellWidget(i, 0, self._user_cell(u))
            t.setCellWidget(i, 1, ui.chip_cell(f"role-{u['user_role']}", theme.ROLE_LABELS.get(u["user_role"], u["user_role"]), dot=False))
            active = bool(u["is_active"])
            t.setItem(i, 2, ui.cell("Activo" if active else "Inactivo", color=theme.SUCCESS if active else theme.MUTED, bold=True))
            t.setItem(i, 3, ui.cell(u["created_text"], mono_font=True, color=theme.MUTED))
        if selected_id in self._row_ids:
            t.selectRow(self._row_ids.index(selected_id))
        t.blockSignals(False)

    def show_new(self, can_create: bool, assignable_roles: set[str]) -> None:
        self.tableWidget.blockSignals(True)
        self.tableWidget.clearSelection()
        self.tableWidget.blockSignals(False)
        self.p_avatar.setText("+")
        self.p_title.setText("Nuevo usuario")
        self.p_meta.setText("")
        for w in (self.input_username, self.input_full_name, self.input_password, self.input_confirm):
            w.clear()
        self.password_box.setVisible(True)
        self._set_role("operator", assignable_roles)
        self.chk_active.setChecked(True)
        self.self_note.setVisible(False)
        self.btn_password.setVisible(False)
        self.btn_cancel.setVisible(False)
        self.btn_save.setText("Crear usuario")
        self.btn_save.setVisible(can_create)
        self._set_editable(can_create)
        self.chk_active.setEnabled(can_create)

    def show_user(self, u: dict, can_edit: bool, can_reset_password: bool, is_self: bool,
                  assignable_roles: set[str]) -> None:
        self.p_avatar.setText(theme.initials(u["full_name"] or u["username"]))
        self.p_title.setText(u["full_name"] or u["username"])
        self.p_meta.setText(f"{u['username']} · ID {u['user_id']}")
        self.input_username.setText(u["username"])
        self.input_full_name.setText(u["full_name"])
        self.password_box.setVisible(False)
        roles = assignable_roles if (can_edit and not is_self) else set()
        self._set_role(u["user_role"], roles)
        self.chk_active.setChecked(bool(u["is_active"]))
        self.chk_active.setEnabled(can_edit and not is_self)
        self.self_note.setVisible(is_self and can_edit)
        self.btn_password.setVisible(can_reset_password)
        self.btn_cancel.setVisible(can_edit)
        self.btn_save.setText("Guardar")
        self.btn_save.setVisible(can_edit)
        self._set_editable(can_edit)

    def _set_role(self, role: str, enabled_roles: set[str]) -> None:
        for r, radio in self._role_radios.items():
            radio.setEnabled(r in enabled_roles or r == role and not enabled_roles)
            radio.setChecked(r == role)
            self._role_frames[r].setEnabled(radio.isEnabled() or r == role)
        self._refresh_role_frames()

    def _set_editable(self, on: bool) -> None:
        self.input_username.setReadOnly(not on)
        self.input_full_name.setReadOnly(not on)

    def get_user_form_data(self) -> dict:
        role = next((r for r, radio in self._role_radios.items() if radio.isChecked()), "")
        return {
            "username": self.input_username.text().strip(),
            "full_name": self.input_full_name.text().strip(),
            "password": self.input_password.text(),
            "confirm_password": self.input_confirm.text(),
            "user_role": role,
            "is_active": self.chk_active.isChecked(),
        }
