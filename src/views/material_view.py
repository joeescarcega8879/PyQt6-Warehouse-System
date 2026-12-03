from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox,
    QPlainTextEdit, QPushButton, QTableWidget, QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui

# Common units offered for new materials (existing DB values are added too)
DEFAULT_UNITS = ["kg", "ml", "pza", "lt", "rollo", "par", "m", "m2", "caja"]
UNIT_NAMES = {"kg": "kilogramo", "ml": "metro lineal", "pza": "pieza", "lt": "litro", "m": "metro",
              "m2": "metro cuadrado", "par": "par", "rollo": "rollo", "caja": "caja"}


class MaterialView(QWidget):
    """Material catalog: filterable table and a detail/edit panel."""

    search_text_changed = pyqtSignal(str)
    unit_filter_changed = pyqtSignal(str)     # "" = all
    material_selected = pyqtSignal(int)
    new_requested = pyqtSignal()
    save_requested = pyqtSignal()
    delete_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._row_ids: list[int] = []
        self._unit_buttons: dict[str, QPushButton] = {}
        self._build()

    # ── Layout ────────────────────────────────────────────────
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.header = ui.PageHeader("Catálogos", "Materiales")
        self.count_label = ui.mono("", 18, 500, theme.MUTED)
        self.header._lay.insertWidget(1, self.count_label, 0, Qt.AlignmentFlag.AlignBottom)
        self.btn_new = self.header.add_action(ui.button("Nuevo material", "primary", "plus"))
        self.btn_new.clicked.connect(self.new_requested.emit)
        root.addWidget(self.header)

        body = QVBoxLayout()
        body.setContentsMargins(32, 20, 32, 24)
        body.setSpacing(16)
        root.addLayout(body, 1)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        self.search = ui.search_input("Nombre, descripción o ID")
        self.search.setMaximumWidth(340)
        self.search.textChanged.connect(self.search_text_changed.emit)
        bar.addWidget(self.search, 1)
        self.units_bar = QHBoxLayout()
        self.units_bar.setSpacing(6)
        self._unit_group = QButtonGroup(self)
        bar.addLayout(self.units_bar)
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
        ui.setup_table(self.tableWidget, ["ID", "Material", "Unidad", "Stock"], stretch_col=1,
                       row_height=60, numeric_cols=(3,))
        hdr = self.tableWidget.horizontalHeader()
        for col, width in ((0, 64), (2, 96), (3, 130)):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.tableWidget.setColumnWidth(col, width)
        self.tableWidget.itemSelectionChanged.connect(self._on_row_selected)
        card.body.addWidget(self.tableWidget, 1)
        footer, fl = ui.card_footer()
        self.list_info = ui.label("", "muted")
        fl.addWidget(self.list_info)
        fl.addStretch(1)
        card.body.addWidget(footer)
        return card

    def _build_panel(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        card.setMinimumWidth(380)
        self.panel_id = ui.mono("", 13, color=theme.MUTED)
        head = ui.section_header("Nuevo material", self.panel_id)
        self.panel_title = head.title
        self.panel_title.setWordWrap(True)
        card.body.addWidget(head)

        # Stock tiles (edit mode only)
        self.tiles = QWidget()
        tiles = QGridLayout(self.tiles)
        tiles.setContentsMargins(20, 18, 20, 0)
        tiles.setSpacing(12)
        self.stock_value = ui.mono("", 24, 600)
        self.last_value = ui.label("", wrap=True)
        self.last_value.setStyleSheet("font-weight: 500;")
        for col, (caption, value) in enumerate((("Stock actual", self.stock_value),
                                                ("Última recepción", self.last_value))):
            tile = QFrame()
            tile.setProperty("tile", True)
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(14, 12, 14, 12)
            tl.setSpacing(6)
            tl.addWidget(ui.label(caption, "eyebrow"))
            tl.addWidget(value)
            tl.addStretch(1)
            tiles.addWidget(tile, 0, col)
        card.body.addWidget(self.tiles)

        form = QVBoxLayout()
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(16)
        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText("Ej. Tornillo hexagonal M12")
        self.input_name.setMaxLength(255)
        form.addLayout(ui.field("Nombre del material", self.input_name))
        self.input_description = QPlainTextEdit()
        self.input_description.setPlaceholderText("Especificación, norma, uso")
        self.input_description.setFixedHeight(84)
        self.input_description.setTabChangesFocus(True)
        form.addLayout(ui.field("Descripción", self.input_description))
        self.cbo_unit = QComboBox()
        self.cbo_unit.setEditable(True)
        self.cbo_unit.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.cbo_unit.lineEdit().setMaxLength(50)
        self.cbo_unit.setAccessibleName("Unidad de medida")
        form.addLayout(ui.field("Unidad de medida", self.cbo_unit,
                                "Elige una unidad o escribe una nueva."))
        self.usage_note = ui.label("", "muted", wrap=True)
        form.addWidget(self.usage_note)
        form.addWidget(ui.label("El stock no se edita aquí: se calcula con las recepciones de proveedor.",
                                "muted", wrap=True))
        form.addStretch(1)
        card.body.addLayout(form, 1)

        footer, fl = ui.card_footer()
        self.btn_delete = ui.button("Eliminar", "danger")
        self.btn_delete.clicked.connect(self.delete_requested.emit)
        fl.addWidget(self.btn_delete)
        fl.addStretch(1)
        self.btn_cancel = ui.button("Cancelar")
        self.btn_cancel.clicked.connect(self.new_requested.emit)
        self.btn_save = ui.button("Crear material", "primary")
        self.btn_save.clicked.connect(self.save_requested.emit)
        fl.addWidget(self.btn_cancel)
        fl.addWidget(self.btn_save)
        card.body.addWidget(footer)
        return card

    def _on_row_selected(self):
        rows = self.tableWidget.selectionModel().selectedRows()
        if rows and rows[0].row() < len(self._row_ids):
            self.material_selected.emit(self._row_ids[rows[0].row()])

    @staticmethod
    def _name_cell(name: str, description: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(1)
        n = ui.label(name)
        n.setStyleSheet("font-weight: 500;")
        lay.addWidget(n)
        if description:
            d = ui.label(description, "muted")
            d.setToolTip(description)
            lay.addWidget(d)
        return w

    # ── Public API used by MaterialPresenter ──────────────────
    def set_permissions(self, can_create: bool) -> None:
        self.btn_new.setVisible(can_create)

    def set_units(self, units: list[str]) -> None:
        """Unit filter pills + unit combo options."""
        for b in self._unit_buttons.values():
            self._unit_group.removeButton(b)
            b.deleteLater()
        self._unit_buttons.clear()
        for key in [""] + units:
            b = QPushButton("Todas" if key == "" else key)
            b.setProperty("pill", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.unit_filter_changed.emit(k))
            self._unit_group.addButton(b)
            self._unit_buttons[key] = b
            self.units_bar.addWidget(b)
        self._unit_buttons[""].setChecked(True)

        self.cbo_unit.clear()
        for u in list(dict.fromkeys(units + DEFAULT_UNITS)):
            label = f"{u} · {UNIT_NAMES[u]}" if u in UNIT_NAMES and UNIT_NAMES[u] != u else u
            self.cbo_unit.addItem(label, u)

    def set_total(self, total: int) -> None:
        self.count_label.setText(str(total))

    def load_materials(self, rows: list[dict], selected_id: int | None = None) -> None:
        t = self.tableWidget
        t.blockSignals(True)
        t.clearSelection()
        self._row_ids = [r["material_id"] for r in rows]
        t.setRowCount(0)          # drop old cell widgets before rebuilding
        t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            t.setItem(i, 0, ui.cell(r["material_id"], mono_font=True, color=theme.MUTED))
            t.setItem(i, 1, ui.cell(""))
            t.setCellWidget(i, 1, self._name_cell(r["material_name"], r["description"]))
            t.setCellWidget(i, 2, ui.chip_cell("unit", r["unit_of_measure"], dot=False))
            t.setItem(i, 3, ui.cell(f"{float(r['stock_quantity'] or 0):,.2f}", mono_font=True,
                                    align_right=True, bold=True))
        if selected_id in self._row_ids:
            t.selectRow(self._row_ids.index(selected_id))
        t.blockSignals(False)

    def set_list_info(self, text: str) -> None:
        self.list_info.setText(text)

    def show_new(self, can_create: bool) -> None:
        self.tableWidget.blockSignals(True)
        self.tableWidget.clearSelection()
        self.tableWidget.blockSignals(False)
        self.panel_title.setText("Nuevo material")
        self.panel_id.setText("")
        self.tiles.setVisible(False)
        self.input_name.clear()
        self.input_description.clear()
        self.cbo_unit.setCurrentIndex(-1)
        self.cbo_unit.setEditText("")
        self.usage_note.setVisible(False)
        self.btn_save.setText("Crear material")
        self.btn_delete.setVisible(False)
        self._set_editable(can_create)
        self.btn_save.setVisible(can_create)
        self.btn_cancel.setVisible(False)
        if can_create:
            self.input_name.setFocus()

    def show_material(self, m: dict, can_edit: bool, can_delete: bool) -> None:
        self.panel_title.setText(m["material_name"])
        self.panel_id.setText(f"ID {m['material_id']}")
        self.tiles.setVisible(True)
        self.stock_value.setText(
            f"{float(m['stock_quantity'] or 0):,.2f} <span style='font-size:14px; color:{theme.MUTED}'>"
            f"{m['unit_of_measure']}</span>")
        self.last_value.setText(m["last_text"])
        self.input_name.setText(m["material_name"])
        self.input_description.setPlainText(m["description"])
        idx = self.cbo_unit.findData(m["unit_of_measure"])
        if idx >= 0:
            self.cbo_unit.setCurrentIndex(idx)
        else:
            self.cbo_unit.setEditText(m["unit_of_measure"])
        uses = int(m["receipt_count"]) + int(m["request_item_count"])
        self.usage_note.setText(
            f"Usado en {m['receipt_count']} recepción(es) y {m['request_item_count']} partida(s) de solicitud."
            if uses else "Aún no se usa en recepciones ni solicitudes.")
        self.usage_note.setVisible(True)
        self.btn_save.setText("Guardar cambios")
        self.btn_save.setVisible(can_edit)
        self.btn_cancel.setVisible(can_edit)
        self.btn_delete.setVisible(can_delete)
        self._set_editable(can_edit)

    def _set_editable(self, on: bool) -> None:
        self.input_name.setReadOnly(not on)
        self.input_description.setReadOnly(not on)
        self.cbo_unit.setEnabled(on)

    def select_unit_filter(self, unit: str) -> None:
        if unit in self._unit_buttons:
            self._unit_buttons[unit].setChecked(True)

    def get_material_form_data(self) -> dict:
        unit = self.cbo_unit.currentData() if self.cbo_unit.currentIndex() >= 0 else None
        text = self.cbo_unit.currentText().strip()
        # if the user typed a new unit, use the typed text
        if unit is None or (text and text != self.cbo_unit.itemText(self.cbo_unit.currentIndex())):
            unit = text.split(" · ")[0].strip()
        return {
            "name": self.input_name.text().strip(),
            "description": self.input_description.toPlainText().strip(),
            "unit": unit or "",
        }

    def confirm(self, title: str, text: str, accept_label: str) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(title)
        box.setText(text)
        ok = box.addButton(accept_label, QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        return box.clickedButton() is ok
