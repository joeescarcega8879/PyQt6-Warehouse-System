from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui

FILTERS = [("active", "Activos"), ("inactive", "Inactivos"), ("all", "Todos")]


class _SupplierCard(QPushButton):
    """Clickable directory card."""

    def __init__(self, s: dict):
        super().__init__()
        self.setProperty("supCard", True)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(128)
        self.setAccessibleName(s["supplier_name"])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(12)
        badge = QLabel(theme.initials(" ".join(w for w in s["supplier_name"].split() if len(w) > 2)))
        badge.setFixedSize(40, 40)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(f"background: #F1F1EF; color: {theme.INK_2}; border-radius: 10px; font-weight: 700;")
        col = QVBoxLayout()
        col.setSpacing(0)
        name = QLabel(s["supplier_name"])
        name.setStyleSheet("font-weight: 600; font-size: 15px;")
        dept = ui.label(s["contact_department"] or "—", "muted")
        col.addWidget(name)
        col.addWidget(dept)
        top.addWidget(badge)
        top.addLayout(col, 1)
        if not s["is_active"]:
            top.addWidget(ui.StatusChip("inactive", "Inactivo"), 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(top)
        phone = ui.mono(s["phone"] or "—", 13, color=theme.INK_3)
        email = QLabel(s["email"] or "—")
        email.setStyleSheet(f"font-size: 13px; color: {theme.INK_3};")
        lay.addWidget(phone)
        lay.addWidget(email)
        for w in (badge, name, dept, phone, email):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class SupplierView(QWidget):
    """Supplier directory with a detail/edit panel."""

    search_text_changed = pyqtSignal(str)
    filter_changed = pyqtSignal(str)          # active | inactive | all
    supplier_selected = pyqtSignal(int)
    new_requested = pyqtSignal()
    save_requested = pyqtSignal()
    open_receipts_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._cards: list[_SupplierCard] = []
        self._card_ids: list[int] = []
        self._cols = 2
        self._build()

    # ── Layout ────────────────────────────────────────────────
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        header = ui.PageHeader("Catálogos", "Proveedores")
        self.btn_new = header.add_action(ui.button("Nuevo proveedor", "primary", "plus"))
        self.btn_new.clicked.connect(self.new_requested.emit)
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(32, 20, 32, 24)
        body.setSpacing(16)
        root.addLayout(body, 1)

        bar = QHBoxLayout()
        bar.setSpacing(12)
        seg = QFrame()
        seg.setProperty("segmented", True)
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(4, 4, 4, 4)
        sl.setSpacing(4)
        self._filter_group = QButtonGroup(self)
        self._filter_buttons: dict[str, QPushButton] = {}
        for key, text in FILTERS:
            b = QPushButton(text)
            b.setProperty("tab", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.filter_changed.emit(k))
            self._filter_group.addButton(b)
            self._filter_buttons[key] = b
            sl.addWidget(b)
        self._filter_buttons["active"].setChecked(True)
        bar.addWidget(seg)
        bar.addStretch(1)
        self.search = ui.search_input("Nombre, correo o teléfono")
        self.search.setMinimumWidth(240)
        self.search.setMaximumWidth(320)
        self.search.textChanged.connect(self.search_text_changed.emit)
        bar.addWidget(self.search)
        body.addLayout(bar)

        split = QHBoxLayout()
        split.setSpacing(20)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(0, 0, 4, 0)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(holder)
        self._card_group = QButtonGroup(self)
        self.empty_label = ui.label("No hay proveedores que coincidan.", "muted")
        split.addWidget(self.scroll, 3)
        split.addWidget(self._build_panel(), 2)
        body.addLayout(split, 1)

    def _build_panel(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        card.setMinimumWidth(400)

        top = QFrame()
        top.setObjectName("SupTop")
        top.setStyleSheet(f"QFrame#SupTop {{ border: none; border-bottom: 1px solid {theme.BORDER}; }}")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(20, 18, 20, 18)
        tl.setSpacing(14)
        self.p_badge = QLabel("+")
        self.p_badge.setFixedSize(52, 52)
        self.p_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.p_badge.setStyleSheet(f"background: {theme.SIDEBAR}; color: #FFFFFF; border-radius: 12px;"
                                   " font-size: 17px; font-weight: 700;")
        col = QVBoxLayout()
        col.setSpacing(2)
        self.p_title = ui.label("Nuevo proveedor")
        self.p_title.setStyleSheet("font-size: 19px; font-weight: 700;")
        self.p_title.setWordWrap(True)
        self.p_meta = ui.label("", "muted")
        col.addWidget(self.p_title)
        col.addWidget(self.p_meta)
        self.p_chip = ui.StatusChip("active", "Activo")
        tl.addWidget(self.p_badge)
        tl.addLayout(col, 1)
        tl.addWidget(self.p_chip, 0, Qt.AlignmentFlag.AlignTop)
        card.body.addWidget(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        form = QVBoxLayout(inner)
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(14)

        self.input_name = QLineEdit()
        self.input_name.setMaxLength(255)
        form.addLayout(ui.field("Razón social", self.input_name))
        row = QHBoxLayout()
        row.setSpacing(14)
        self.input_dept = QLineEdit()
        self.input_dept.setPlaceholderText("Ej. Ventas")
        self.input_phone = QLineEdit()
        self.input_phone.setMaxLength(50)
        self.input_phone.setProperty("mono", True)
        row.addLayout(ui.field("Departamento de contacto", self.input_dept), 1)
        row.addLayout(ui.field("Teléfono", self.input_phone), 1)
        form.addLayout(row)
        self.input_email = QLineEdit()
        self.input_email.setPlaceholderText("correo@proveedor.com")
        form.addLayout(ui.field("Correo", self.input_email))
        self.input_address = QPlainTextEdit()
        self.input_address.setFixedHeight(64)
        self.input_address.setTabChangesFocus(True)
        form.addLayout(ui.field("Dirección", self.input_address))
        self.input_notes = QPlainTextEdit()
        self.input_notes.setPlaceholderText("Condiciones de pago, tiempos de entrega…")
        self.input_notes.setFixedHeight(64)
        self.input_notes.setTabChangesFocus(True)
        form.addLayout(ui.field("Notas", self.input_notes))

        active_tile = QFrame()
        active_tile.setProperty("tile", True)
        al = QHBoxLayout(active_tile)
        al.setContentsMargins(14, 12, 14, 12)
        acol = QVBoxLayout()
        acol.setSpacing(2)
        lbl = ui.label("Proveedor activo")
        lbl.setStyleSheet("font-weight: 600;")
        acol.addWidget(lbl)
        acol.addWidget(ui.label("Si lo desactivas ya no aparecerá al registrar recepciones.", "muted", wrap=True))
        self.chk_active = ui.Switch()
        self.chk_active.setAccessibleName("Proveedor activo")
        al.addLayout(acol, 1)
        al.addWidget(self.chk_active)
        form.addWidget(active_tile)

        self.recent_box = QWidget()
        rl = QVBoxLayout(self.recent_box)
        rl.setContentsMargins(0, 6, 0, 0)
        rl.setSpacing(0)
        rh = QHBoxLayout()
        rh.addWidget(ui.label("Últimas recepciones", "h3"))
        rh.addStretch(1)
        see = ui.button("Ver todas", "link")
        see.clicked.connect(self.open_receipts_requested.emit)
        rh.addWidget(see)
        rl.addLayout(rh)
        self.recent_list = QVBoxLayout()
        self.recent_list.setSpacing(0)
        rl.addLayout(self.recent_list)
        form.addWidget(self.recent_box)
        form.addStretch(1)
        scroll.setWidget(inner)
        card.body.addWidget(scroll, 1)

        footer, fl = ui.card_footer()
        fl.addStretch(1)
        self.btn_cancel = ui.button("Cancelar")
        self.btn_cancel.clicked.connect(self.new_requested.emit)
        self.btn_save = ui.button("Crear proveedor", "primary")
        self.btn_save.clicked.connect(self.save_requested.emit)
        fl.addWidget(self.btn_cancel)
        fl.addWidget(self.btn_save)
        card.body.addWidget(footer)
        return card

    # ── Grid helpers ──────────────────────────────────────────
    def resizeEvent(self, event):
        super().resizeEvent(event)
        cols = max(1, self.scroll.viewport().width() // 250)
        if cols != self._cols:
            self._cols = cols
            self._relayout()

    def _relayout(self):
        for i, card in enumerate(self._cards):
            self.grid.addWidget(card, i // self._cols, i % self._cols)
        for c in range(4):
            self.grid.setColumnStretch(c, 1 if c < self._cols else 0)

    # ── Public API used by SupplierPresenter ──────────────────
    def set_permissions(self, can_create: bool) -> None:
        self.btn_new.setVisible(can_create)

    def set_counts(self, counts: dict) -> None:
        self._filter_buttons["active"].setText(f"Activos  {counts['active']}")
        self._filter_buttons["inactive"].setText(f"Inactivos  {counts['inactive']}")
        self._filter_buttons["all"].setText(f"Todos  {counts['active'] + counts['inactive']}")

    def load_suppliers(self, rows: list[dict], selected_id: int | None) -> None:
        for card in self._cards:
            self._card_group.removeButton(card)
            card.deleteLater()
        self.empty_label.setParent(None)
        self._cards, self._card_ids = [], []
        for s in rows:
            card = _SupplierCard(s)
            card.clicked.connect(lambda _=False, sid=s["supplier_id"]: self.supplier_selected.emit(sid))
            self._card_group.addButton(card)
            self._cards.append(card)
            self._card_ids.append(s["supplier_id"])
        self._relayout()
        if not rows:
            self.grid.addWidget(self.empty_label, 0, 0)
        self.highlight(selected_id)

    def highlight(self, supplier_id: int | None) -> None:
        self._card_group.setExclusive(False)
        for sid, card in zip(self._card_ids, self._cards):
            card.setChecked(sid == supplier_id)
            if sid == supplier_id:
                self.scroll.ensureWidgetVisible(card, 0, 12)
        self._card_group.setExclusive(True)

    def show_new(self, can_create: bool) -> None:
        self.highlight(None)
        self.p_badge.setText("+")
        self.p_title.setText("Nuevo proveedor")
        self.p_meta.setText("Completa los datos de contacto")
        self.p_chip.setVisible(False)
        for w in (self.input_name, self.input_dept, self.input_phone, self.input_email):
            w.clear()
        self.input_address.clear()
        self.input_notes.clear()
        self.chk_active.setChecked(True)
        self.recent_box.setVisible(False)
        self.btn_save.setText("Crear proveedor")
        self.btn_cancel.setVisible(False)
        self.btn_save.setVisible(can_create)
        self._set_editable(can_create)

    def show_supplier(self, s: dict, recent: list[dict], can_edit: bool) -> None:
        self.highlight(s["supplier_id"])
        self.p_badge.setText(theme.initials(" ".join(w for w in s["supplier_name"].split() if len(w) > 2)))
        self.p_title.setText(s["supplier_name"])
        self.p_meta.setText(f"Alta por {s['created_by_name']} · {s['created_text']}")
        self.p_chip.setVisible(True)
        self.p_chip.set_status("active" if s["is_active"] else "inactive", "Activo" if s["is_active"] else "Inactivo")
        self.input_name.setText(s["supplier_name"])
        self.input_dept.setText(s["contact_department"])
        self.input_phone.setText(s["phone"])
        self.input_email.setText(s["email"])
        self.input_address.setPlainText(s["address"])
        self.input_notes.setPlainText(s["notes"])
        self.chk_active.setChecked(bool(s["is_active"]))
        self._fill_recent(recent)
        self.btn_save.setText("Guardar cambios")
        self.btn_save.setVisible(can_edit)
        self.btn_cancel.setVisible(can_edit)
        self._set_editable(can_edit)

    def _fill_recent(self, recent: list[dict]) -> None:
        while self.recent_list.count():
            item = self.recent_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.recent_box.setVisible(True)
        if not recent:
            self.recent_list.addWidget(ui.label("Sin recepciones registradas.", "muted"))
            return
        for r in recent:
            row = QFrame()
            row.setObjectName("RecentRow")
            row.setStyleSheet(f"QFrame#RecentRow {{ border: none; border-top: 1px solid {theme.BORDER_SOFT}; }}")
            hl = QHBoxLayout(row)
            hl.setContentsMargins(0, 10, 0, 10)
            hl.setSpacing(12)
            folio = ui.mono(f"RC-{r['receipt_id']}", 13, color=theme.MUTED)
            folio.setFixedWidth(56)
            hl.addWidget(folio)
            hl.addWidget(QLabel(r["material_name"]), 1)
            hl.addWidget(ui.mono(f"{float(r['quantity_received']):,.2f} {r['unit_of_measure']}", 13))
            self.recent_list.addWidget(row)

    def _set_editable(self, on: bool) -> None:
        for w in (self.input_name, self.input_dept, self.input_phone, self.input_email):
            w.setReadOnly(not on)
        self.input_address.setReadOnly(not on)
        self.input_notes.setReadOnly(not on)
        self.chk_active.setEnabled(on)

    def get_supplier_form_data(self) -> dict:
        return {
            "supplier_name": self.input_name.text().strip(),
            "contact_department": self.input_dept.text().strip(),
            "phone": self.input_phone.text().strip(),
            "email": self.input_email.text().strip(),
            "address": self.input_address.toPlainText().strip(),
            "notes": self.input_notes.toPlainText().strip(),
            "is_active": self.chk_active.isChecked(),
        }
