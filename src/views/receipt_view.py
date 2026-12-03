from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QHeaderView, QMessageBox, QPlainTextEdit,
    QTableWidget, QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui

PERIODS = [("Últimos 7 días", 7), ("Últimos 30 días", 30), ("Último año", 365), ("Todo el historial", 0)]


class ReceiptView(QWidget):
    """Register / edit supplier receipts next to the receipt history."""

    search_changed = pyqtSignal(str)
    supplier_filter_changed = pyqtSignal(int)   # 0 = all
    period_changed = pyqtSignal(int)            # days, 0 = all
    receipt_selected = pyqtSignal(int)
    new_requested = pyqtSignal()
    material_selected = pyqtSignal()            # open material picker
    save_requested = pyqtSignal()
    delete_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._row_ids: list[int] = []
        self.material_id: int | None = None
        self._build()

    # ── Layout ────────────────────────────────────────────────
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(ui.PageHeader("Operación", "Recepciones de proveedor"))

        body = QHBoxLayout()
        body.setContentsMargins(32, 24, 32, 24)
        body.setSpacing(20)
        body.addWidget(self._build_form(), 0)
        body.addWidget(self._build_list(), 1)
        root.addLayout(body, 1)

    def _build_form(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        card.setFixedWidth(380)

        self.btn_new = ui.button("Nueva", size="sm", icon_name="plus")
        self.btn_new.clicked.connect(self.new_requested.emit)
        head = ui.section_header("Registrar recepción", self.btn_new)
        self.form_title = head.title
        card.body.addWidget(head)

        form = QVBoxLayout()
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(16)

        # Material picker
        self.material_box = ui.InputBox("Ningún material seleccionado", leading_icon="box")
        self.material_box.edit.setReadOnly(True)
        self.material_box.edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_select_material = ui.button("Elegir…")
        self.btn_select_material.clicked.connect(self.material_selected.emit)
        picker = QHBoxLayout()
        picker.setSpacing(8)
        picker.addWidget(self.material_box, 1)
        picker.addWidget(self.btn_select_material)
        mat_col = QVBoxLayout()
        mat_col.setSpacing(6)
        mat_col.addWidget(ui.label("Material", "label"))
        mat_col.addLayout(picker)
        self.unit_hint = ui.label("Unidad del catálogo: —", "muted")
        mat_col.addWidget(self.unit_hint)
        form.addLayout(mat_col)

        self.supplier_combo = QComboBox()
        self.supplier_combo.setAccessibleName("Proveedor")
        form.addLayout(ui.field("Proveedor", self.supplier_combo))

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        self.input_quantity = QDoubleSpinBox()
        self.input_quantity.setDecimals(2)
        self.input_quantity.setRange(0, 99_999_999.99)
        self.input_quantity.setProperty("mono", True)
        self.input_quantity.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.input_quantity.setAccessibleName("Cantidad recibida")
        self.date_label = ui.label("Al guardar")
        self.date_label.setMinimumHeight(38)
        grid.addLayout(ui.field("Cantidad recibida", self.input_quantity), 0, 0)
        grid.addLayout(ui.field("Fecha y hora", self.date_label), 0, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        form.addLayout(grid)

        self.input_notes = QPlainTextEdit()
        self.input_notes.setPlaceholderText("Remisión, lote, condición del material…")
        self.input_notes.setFixedHeight(84)
        self.input_notes.setTabChangesFocus(True)
        form.addLayout(ui.field("Notas (opcional)", self.input_notes))

        self.info = ui.Banner("info")
        form.addWidget(self.info)
        form.addStretch(1)
        card.body.addLayout(form, 1)

        footer, fl = ui.card_footer()
        self.btn_delete = ui.button("Eliminar", "danger")
        self.btn_delete.clicked.connect(self.delete_requested.emit)
        fl.addWidget(self.btn_delete)
        fl.addStretch(1)
        self.btn_cancel = ui.button("Limpiar")
        self.btn_cancel.clicked.connect(self.new_requested.emit)
        self.btn_save = ui.button("Registrar recepción", "primary")
        self.btn_save.clicked.connect(self.save_requested.emit)
        fl.addWidget(self.btn_cancel)
        fl.addWidget(self.btn_save)
        card.body.addWidget(footer)
        return card

    def _build_list(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        bar_w = QWidget()
        bar_w.setObjectName("ListBar")
        bar_w.setStyleSheet(f"QWidget#ListBar {{ border-bottom: 1px solid {theme.BORDER}; }}")
        bar = QHBoxLayout(bar_w)
        bar.setContentsMargins(16, 14, 16, 14)
        bar.setSpacing(10)
        self.search = ui.search_input("Material, proveedor o folio")
        self.search.textChanged.connect(self.search_changed.emit)
        bar.addWidget(self.search, 1)
        self.supplier_filter = QComboBox()
        self.supplier_filter.setAccessibleName("Filtrar por proveedor")
        self.supplier_filter.setMinimumWidth(180)
        self.supplier_filter.currentIndexChanged.connect(
            lambda _: self.supplier_filter_changed.emit(self.supplier_filter.currentData() or 0))
        bar.addWidget(self.supplier_filter)
        self.period = QComboBox()
        self.period.setAccessibleName("Periodo")
        for text, days in PERIODS:
            self.period.addItem(text, days)
        self.period.setCurrentIndex(1)
        self.period.currentIndexChanged.connect(lambda _: self.period_changed.emit(self.period.currentData()))
        bar.addWidget(self.period)
        card.body.addWidget(bar_w)

        self.tableWidget = QTableWidget()
        ui.setup_table(self.tableWidget, ["Folio", "Material", "Proveedor", "Cantidad", "Fecha"],
                       stretch_col=1, numeric_cols=(3,))
        hdr = self.tableWidget.horizontalHeader()
        for col, width in ((0, 76), (3, 128), (4, 164)):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.tableWidget.setColumnWidth(col, width)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.tableWidget.setColumnWidth(2, 170)
        self.tableWidget.itemSelectionChanged.connect(self._on_row_selected)
        card.body.addWidget(self.tableWidget, 1)

        footer, fl = ui.card_footer()
        self.list_info = ui.label("", "muted")
        fl.addWidget(self.list_info)
        fl.addStretch(1)
        card.body.addWidget(footer)
        return card

    def _on_row_selected(self):
        rows = self.tableWidget.selectionModel().selectedRows()
        if rows and rows[0].row() < len(self._row_ids):
            self.receipt_selected.emit(self._row_ids[rows[0].row()])

    def _set_supplier(self, supplier_id: int | None, supplier_name: str = "") -> None:
        idx = self.supplier_combo.findData(supplier_id or 0)
        if idx < 0 and supplier_id:
            # supplier is inactive now: keep it selectable for this record
            self.supplier_combo.addItem(f"{supplier_name} (inactivo)", supplier_id)
            idx = self.supplier_combo.count() - 1
        self.supplier_combo.setCurrentIndex(max(idx, 0))

    # ── Public API used by SupplierReceiptPresenter ───────────
    def set_supplier_options(self, suppliers: list[dict]) -> None:
        self.supplier_combo.clear()
        self.supplier_combo.addItem("Selecciona un proveedor", 0)
        for s in suppliers:
            self.supplier_combo.addItem(s["supplier_name"], s["supplier_id"])

    def set_supplier_filter_options(self, suppliers: list[dict]) -> None:
        self.supplier_filter.blockSignals(True)
        self.supplier_filter.clear()
        self.supplier_filter.addItem("Todos los proveedores", 0)
        for s in suppliers:
            self.supplier_filter.addItem(s["supplier_name"], s["supplier_id"])
        self.supplier_filter.blockSignals(False)

    def current_period(self) -> int:
        return self.period.currentData()

    def set_receipts(self, rows: list[dict], selected_id: int | None) -> None:
        t = self.tableWidget
        t.blockSignals(True)
        t.clearSelection()
        self._row_ids = [r["receipt_id"] for r in rows]
        t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            t.setItem(i, 0, ui.cell(f"RC-{r['receipt_id']}", mono_font=True, bold=True))
            t.setItem(i, 1, ui.cell(r["material_name"]))
            t.setItem(i, 2, ui.cell(r["supplier_name"] or "—", color=theme.INK_3))
            t.setItem(i, 3, ui.cell(f"{float(r['quantity_received']):,.2f} {r['unit_of_measure']}",
                                    mono_font=True, align_right=True))
            t.setItem(i, 4, ui.cell(r["received_text"], mono_font=True, color=theme.MUTED))
            t.item(i, 0).setToolTip(f"Registró: {r['created_by_name']}")
        if selected_id in self._row_ids:
            t.selectRow(self._row_ids.index(selected_id))
        t.blockSignals(False)

    def set_list_info(self, text: str) -> None:
        self.list_info.setText(text)

    def show_new(self, username: str, can_create: bool) -> None:
        self.tableWidget.blockSignals(True)
        self.tableWidget.clearSelection()
        self.tableWidget.blockSignals(False)
        self.form_title.setText("Registrar recepción")
        self.btn_new.setVisible(False)
        self.material_id = None
        self.material_box.setText("")
        self.unit_hint.setText("Unidad del catálogo: —")
        self.input_quantity.setSuffix("")
        self.input_quantity.setValue(0)
        self.supplier_combo.setCurrentIndex(0)
        self.input_notes.clear()
        self.date_label.setText("Al guardar")
        self.info.show_message(f"Se registrará a nombre de <b>{username}</b> con la fecha y hora actuales, "
                               "y la cantidad se sumará al stock del material.", "info")
        self.btn_save.setText("Registrar recepción")
        self.btn_delete.setVisible(False)
        self._set_editable(can_create)
        self.btn_save.setVisible(can_create)
        self.btn_cancel.setVisible(can_create)
        if not can_create:
            self.info.show_message("Tu rol puede consultar recepciones pero no registrarlas.", "info")

    def show_receipt(self, r: dict, can_edit: bool, can_delete: bool) -> None:
        self.form_title.setText(f"{'Editar' if can_edit else 'Recepción'} RC-{r['receipt_id']}")
        self.btn_new.setVisible(True)
        self.material_id = r["material_id"]
        self.material_box.setText(r["material_name"])
        self.unit_hint.setText(f"Unidad del catálogo: <b>{r['unit_of_measure']}</b>")
        self.input_quantity.setSuffix(f" {r['unit_of_measure']}")
        self.input_quantity.setValue(float(r["quantity_received"]))
        self._set_supplier(r["supplier_id"], r["supplier_name"] or "")
        self.input_notes.setPlainText(r["notes"] or "")
        self.date_label.setText(r["received_text"])
        self.info.show_message(f"Registrada por <b>{r['created_by_name']}</b>. Al guardar cambios, "
                               "el stock del material se ajusta automáticamente.", "info")
        self.btn_save.setText("Guardar cambios")
        self.btn_save.setVisible(can_edit)
        self.btn_cancel.setVisible(False)
        self.btn_delete.setVisible(can_delete)
        self._set_editable(can_edit)

    def _set_editable(self, on: bool) -> None:
        for w in (self.btn_select_material, self.supplier_combo, self.input_quantity):
            w.setEnabled(on)
        self.input_notes.setReadOnly(not on)

    def set_material(self, material: dict) -> None:
        self.material_id = int(material["id"])
        self.material_box.setText(material.get("material_name", ""))
        unit = material.get("unit", "")
        self.unit_hint.setText(f"Unidad del catálogo: <b>{unit}</b>")
        self.input_quantity.setSuffix(f" {unit}" if unit else "")
        self.input_quantity.setFocus()
        self.input_quantity.selectAll()

    def get_form(self) -> dict:
        return {
            "material_id": self.material_id,
            "supplier_id": self.supplier_combo.currentData() or None,
            "quantity": self.input_quantity.value(),
            "notes": self.input_notes.toPlainText().strip(),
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
