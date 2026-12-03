from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QScrollArea,
    QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui


class _LineCard(QFrame):
    """Card for one production line: code badge, name, state switch, request count."""

    def __init__(self, line: dict, selected: bool, can_edit: bool, on_toggle, on_edit):
        super().__init__()
        active = bool(line["is_active"])
        self.setProperty("card", "true")
        if selected:
            self.setStyleSheet(f"QFrame[card=\"true\"] {{ border: 2px solid {theme.ACCENT}; }}")
        elif not active:
            self.setStyleSheet(f"QFrame[card=\"true\"] {{ background: {theme.SURFACE_2}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(12)

        code, _, title = line["line_name"].partition(" - ")
        code = code.replace("Linea", "").replace("Línea", "").strip() or theme.initials(line["line_name"])
        title = title or line["line_name"]

        top = QHBoxLayout()
        top.setSpacing(14)
        badge = ui.mono(code[:3], 22, 600, "#FFFFFF" if active else theme.MUTED)
        badge.setFixedSize(48, 48)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(badge.styleSheet() + f" background: {theme.SIDEBAR if active else theme.BORDER};"
                            " border-radius: 10px;")
        col = QVBoxLayout()
        col.setSpacing(2)
        name = QLabel(title)
        name.setStyleSheet("font-size: 16px; font-weight: 600;")
        name.setWordWrap(True)
        state = QLabel("Activa" if active else "Inactiva")
        state.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme.SUCCESS if active else theme.MUTED};")
        col.addWidget(name)
        col.addWidget(state)
        self.toggle = ui.Switch()
        self.toggle.setChecked(active)
        self.toggle.setEnabled(can_edit)
        self.toggle.setAccessibleName(f"{line['line_name']} activa")
        self.toggle.setToolTip("Activar / desactivar línea")
        self.toggle.clicked.connect(lambda checked: on_toggle(line["line_id"], checked))
        top.addWidget(badge)
        top.addLayout(col, 1)
        top.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(top)

        desc = QLabel(line["description"] or "Sin descripción")
        desc.setWordWrap(True)
        desc.setMinimumHeight(40)
        desc.setAlignment(Qt.AlignmentFlag.AlignTop)
        desc.setStyleSheet(f"color: {theme.INK_3}; font-size: 14px;")
        lay.addWidget(desc)

        foot = QFrame()
        foot.setObjectName("LineFoot")
        foot.setStyleSheet(f"QFrame#LineFoot {{ border: none; border-top: 1px solid {theme.BORDER_SOFT}; background: transparent; }}")
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(0, 10, 0, 0)
        n, o = int(line["request_count"]), int(line["open_count"])
        count = QLabel(f"<b>{n}</b> solicitud{'es' if n != 1 else ''}"
                       + (f" · {o} abierta{'s' if o != 1 else ''}" if o else ""))
        count.setStyleSheet(f"color: {theme.MUTED}; font-size: 13px;")
        fl.addWidget(count, 1)
        btn = ui.button("Editar" if can_edit else "Ver", size="sm")
        btn.clicked.connect(lambda: on_edit(line["line_id"]))
        fl.addWidget(btn)
        lay.addWidget(foot)


class LineView(QWidget):
    """Production lines as cards + an edit panel."""

    line_selected = pyqtSignal(int)
    toggle_requested = pyqtSignal(int, bool)
    new_requested = pyqtSignal()
    save_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._cols = 2
        self._cards: list[_LineCard] = []
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        header = ui.PageHeader("Catálogos", "Líneas de producción")
        self.active_label = ui.label("", "muted")
        self.active_label.setStyleSheet("font-size: 14px;")
        header.add_action(self.active_label)
        self.btn_new = header.add_action(ui.button("Nueva línea", "primary", "plus"))
        self.btn_new.clicked.connect(self.new_requested.emit)
        root.addWidget(header)

        body = QHBoxLayout()
        body.setContentsMargins(32, 24, 32, 24)
        body.setSpacing(20)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(0, 0, 4, 0)
        self.grid.setSpacing(14)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(holder)
        body.addWidget(self.scroll, 3)
        body.addWidget(self._build_panel(), 0)
        root.addLayout(body, 1)

    def _build_panel(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        card.setFixedWidth(360)
        head = ui.section_header("Nueva línea")
        self.panel_title = head.title
        self.panel_title.setWordWrap(True)
        card.body.addWidget(head)
        form = QVBoxLayout()
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(16)
        self.input_name = QLineEdit()
        self.input_name.setMaxLength(100)
        self.input_name.setPlaceholderText("Ej. Linea I - Maquinado")
        form.addLayout(ui.field("Nombre de la línea", self.input_name,
                                "Usa el formato «Linea X - Nombre» para mostrar la letra en la tarjeta."))
        self.input_description = QPlainTextEdit()
        self.input_description.setPlaceholderText("Qué se produce o se hace en esta línea")
        self.input_description.setFixedHeight(96)
        self.input_description.setTabChangesFocus(True)
        form.addLayout(ui.field("Descripción", self.input_description))
        self.chk_active = QCheckBox("Línea activa")
        form.addWidget(self.chk_active)
        form.addWidget(ui.label("Una línea inactiva no puede recibir solicitudes nuevas. "
                                "Sus solicitudes anteriores se conservan.", "muted", wrap=True))
        form.addStretch(1)
        card.body.addLayout(form, 1)
        footer, fl = ui.card_footer()
        fl.addStretch(1)
        self.btn_cancel = ui.button("Cancelar")
        self.btn_cancel.clicked.connect(self.new_requested.emit)
        self.btn_save = ui.button("Crear línea", "primary")
        self.btn_save.clicked.connect(self.save_requested.emit)
        fl.addWidget(self.btn_cancel)
        fl.addWidget(self.btn_save)
        card.body.addWidget(footer)
        return card

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cols = max(1, self.scroll.viewport().width() // 280)
        if cols != self._cols:
            self._cols = cols
            self._relayout()

    def _relayout(self):
        for i, card in enumerate(self._cards):
            self.grid.addWidget(card, i // self._cols, i % self._cols)
        for c in range(5):
            self.grid.setColumnStretch(c, 1 if c < self._cols else 0)

    # ── Public API used by LinePresenter ──────────────────────
    def set_permissions(self, can_create: bool) -> None:
        self.btn_new.setVisible(can_create)

    def load_lines(self, lines: list[dict], selected_id: int | None, can_edit: bool) -> None:
        for card in self._cards:
            card.deleteLater()
        self._cards = [
            _LineCard(l, l["line_id"] == selected_id, can_edit,
                      on_toggle=lambda lid, on: self.toggle_requested.emit(lid, on),
                      on_edit=lambda lid: self.line_selected.emit(lid))
            for l in lines
        ]
        self._relayout()
        active = sum(1 for l in lines if l["is_active"])
        self.active_label.setText(f"<b style='color:{theme.INK}'>{active}</b> de {len(lines)} activas")

    def show_new(self, can_create: bool) -> None:
        self.panel_title.setText("Nueva línea")
        self.input_name.clear()
        self.input_description.clear()
        self.chk_active.setChecked(True)
        self.btn_save.setText("Crear línea")
        self.btn_cancel.setVisible(False)
        self.btn_save.setVisible(can_create)
        self._set_editable(can_create)

    def show_line(self, line: dict, can_edit: bool) -> None:
        self.panel_title.setText(f"{'Editar' if can_edit else 'Línea'} {line['line_name']}")
        self.input_name.setText(line["line_name"])
        self.input_description.setPlainText(line["description"])
        self.chk_active.setChecked(bool(line["is_active"]))
        self.btn_save.setText("Guardar cambios")
        self.btn_save.setVisible(can_edit)
        self.btn_cancel.setVisible(can_edit)
        self._set_editable(can_edit)

    def _set_editable(self, on: bool) -> None:
        self.input_name.setReadOnly(not on)
        self.input_description.setReadOnly(not on)
        self.chk_active.setEnabled(on)

    def get_line_form_data(self) -> dict:
        return {
            "name": self.input_name.text().strip(),
            "description": self.input_description.toPlainText().strip(),
            "is_active": self.chk_active.isChecked(),
        }
