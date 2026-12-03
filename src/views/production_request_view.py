from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout,
    QHeaderView, QMessageBox, QPushButton, QStackedWidget, QTableWidget, QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui

STATUS_ORDER = ["ALL", "DRAFT", "SUBMITTED", "APPROVED", "REJECTED", "CANCELLED"]


class ProductionRequestView(QWidget):
    """List of production requests with a detail/editor panel and workflow actions."""

    # --- Signals (handled by ProductionRequestPresenter) ---
    status_filter_changed = pyqtSignal(str)     # "" = all
    line_filter_changed = pyqtSignal(int)       # 0 = all
    search_changed = pyqtSignal(str)
    request_selected = pyqtSignal(int)
    new_requested = pyqtSignal()
    add_item_requested = pyqtSignal()
    save_requested = pyqtSignal()               # save DRAFT
    submit_requested = pyqtSignal()             # DRAFT -> SUBMITTED
    approve_requested = pyqtSignal()            # SUBMITTED -> APPROVED
    reject_requested = pyqtSignal()             # SUBMITTED -> REJECTED
    cancel_requested = pyqtSignal()             # DRAFT -> CANCELLED
    deactivate_requested = pyqtSignal()         # mark inactive
    discard_requested = pyqtSignal()            # leave "new" mode without saving

    def __init__(self):
        super().__init__()
        self._items: list[dict] = []
        self._editable = False
        self._show_stock = True
        self._row_ids: list[int] = []
        self._build()

    # ── Layout ────────────────────────────────────────────────
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = ui.PageHeader("Operación", "Solicitudes de producción")
        self.btn_new = header.add_action(ui.button("Nueva solicitud", "primary", "plus"))
        self.btn_new.clicked.connect(self.new_requested.emit)
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(32, 20, 32, 24)
        body.setSpacing(16)
        root.addLayout(body, 1)

        # Toolbar: status tabs, search, line filter
        bar = QHBoxLayout()
        bar.setSpacing(12)
        seg = QFrame()
        seg.setProperty("segmented", True)
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(4, 4, 4, 4)
        seg_lay.setSpacing(4)
        self._tab_group = QButtonGroup(self)
        self._tabs: dict[str, QPushButton] = {}
        for key in STATUS_ORDER:
            b = QPushButton()
            b.setProperty("tab", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.status_filter_changed.emit("" if k == "ALL" else k))
            self._tab_group.addButton(b)
            self._tabs[key] = b
            seg_lay.addWidget(b)
        self._tabs["ALL"].setChecked(True)
        bar.addWidget(seg)
        bar.addStretch(1)
        self.search = ui.search_input("Folio, línea o solicitante")
        self.search.setMinimumWidth(170)
        self.search.setMaximumWidth(280)
        self.search.textChanged.connect(self.search_changed.emit)
        bar.addWidget(self.search)
        self.line_filter = QComboBox()
        self.line_filter.setMinimumWidth(150)
        self.line_filter.setMaximumWidth(230)
        self.line_filter.setAccessibleName("Filtrar por línea de producción")
        self.line_filter.currentIndexChanged.connect(
            lambda _: self.line_filter_changed.emit(self.line_filter.currentData() or 0))
        bar.addWidget(self.line_filter)
        body.addLayout(bar)

        split = QHBoxLayout()
        split.setSpacing(20)
        split.addWidget(self._build_list(), 3)
        split.addWidget(self._build_detail(), 2)
        body.addLayout(split, 1)

    def _build_list(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        self.table = QTableWidget()
        ui.setup_table(self.table, ["Folio", "Línea", "Estado", "Solicitó", "Fecha", "Partidas"],
                       stretch_col=1, numeric_cols=(5,))
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        hdr = self.table.horizontalHeader()
        for col, width in ((0, 76), (2, 120), (4, 100), (5, 84)):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(col, width)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(3, 124)
        card.body.addWidget(self.table, 1)
        footer, lay = ui.card_footer()
        self.list_info = ui.label("", "muted")
        lay.addWidget(self.list_info)
        lay.addStretch(1)
        card.body.addWidget(footer)
        return card

    def _build_detail(self) -> QWidget:
        self.detail_stack = QStackedWidget()
        self.detail_stack.setMinimumWidth(420)

        # Empty state
        empty = ui.Card()
        empty.body.addStretch(1)
        msg = ui.label("Selecciona una solicitud para ver su detalle.", "muted")
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.body.addWidget(msg)
        empty.body.addStretch(1)
        self.detail_stack.addWidget(empty)

        # Detail card
        card = ui.Card(padding=0, spacing=0)
        top = QFrame()
        top.setObjectName("DetailTop")
        top.setStyleSheet(f"QFrame#DetailTop {{ border: none; border-bottom: 1px solid {theme.BORDER}; }}")
        top_lay = QVBoxLayout(top)
        top_lay.setContentsMargins(24, 20, 24, 18)
        top_lay.setSpacing(14)
        title_row = QHBoxLayout()
        title_row.setSpacing(12)
        self.d_title = ui.mono("", 22, 600)
        self.d_chip = ui.StatusChip("DRAFT")
        title_row.addWidget(self.d_title)
        title_row.addWidget(self.d_chip)
        title_row.addStretch(1)
        top_lay.addLayout(title_row)

        meta = QGridLayout()
        meta.setHorizontalSpacing(20)
        meta.setVerticalSpacing(12)
        self.line_combo = QComboBox()
        self.line_combo.setAccessibleName("Línea de producción")
        self.d_line = ui.label("")
        self.d_line.setStyleSheet("font-weight: 500;")
        line_box = QVBoxLayout()
        line_box.setSpacing(2)
        line_box.addWidget(ui.label("Línea de producción", "muted"))
        line_box.addWidget(self.d_line)
        line_box.addWidget(self.line_combo)
        self.d_requested = ui.label("")
        self.d_requested.setStyleSheet("font-weight: 500;")
        self.d_resolved_label = ui.label("Aprobó", "muted")
        self.d_resolved = ui.label("—")
        self.d_resolved.setStyleSheet("font-weight: 500;")
        meta.addLayout(line_box, 0, 0)
        meta.addLayout(self._meta("Solicitó", self.d_requested), 0, 1)
        self.res_box = QWidget()
        res_box = QVBoxLayout(self.res_box)
        res_box.setContentsMargins(0, 0, 0, 0)
        res_box.setSpacing(2)
        res_box.addWidget(self.d_resolved_label)
        res_box.addWidget(self.d_resolved)
        meta.addWidget(self.res_box, 1, 0, 1, 2)
        meta.setColumnStretch(0, 1)
        meta.setColumnStretch(1, 1)
        top_lay.addLayout(meta)
        card.body.addWidget(top)

        # Workflow steps
        steps_frame = QFrame()
        steps_frame.setObjectName("Steps")
        steps_frame.setStyleSheet(f"QFrame#Steps {{ border: none; border-bottom: 1px solid {theme.BORDER}; }}")
        steps = QHBoxLayout(steps_frame)
        steps.setContentsMargins(24, 16, 24, 16)
        steps.setSpacing(8)
        self._steps = []
        for _ in range(3):
            col = QVBoxLayout()
            col.setSpacing(6)
            bar = QFrame()
            bar.setFixedHeight(4)
            name = ui.label("")
            name.setStyleSheet("font-size: 13px; font-weight: 600;")
            sub = ui.label("", "muted")
            sub.setStyleSheet("font-size: 12px;")
            sub.setWordWrap(True)
            col.addWidget(bar)
            col.addWidget(name)
            col.addWidget(sub)
            col.addStretch(1)
            steps.addLayout(col, 1)
            self._steps.append((bar, name, sub))
        card.body.addWidget(steps_frame)

        # Items
        items_head = QHBoxLayout()
        items_head.setContentsMargins(24, 16, 24, 8)
        self.items_title = ui.label("Partidas", "h3")
        items_head.addWidget(self.items_title)
        items_head.addStretch(1)
        self.btn_add_item = ui.button("Agregar material", icon_name="plus", size="sm")
        self.btn_add_item.clicked.connect(self.add_item_requested.emit)
        items_head.addWidget(self.btn_add_item)
        card.body.addLayout(items_head)
        self.stock_banner = ui.Banner("warning")
        self.stock_banner.setVisible(False)
        banner_wrap = QHBoxLayout()
        banner_wrap.setContentsMargins(24, 0, 24, 8)
        banner_wrap.addWidget(self.stock_banner)
        card.body.addLayout(banner_wrap)

        self.items_table = QTableWidget()
        ui.setup_table(self.items_table, ["Material", "Cantidad", "Unidad", "Stock", ""], stretch_col=0,
                       row_height=48, numeric_cols=(1, 3))
        self.items_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        ih = self.items_table.horizontalHeader()
        ih.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.items_table.setColumnWidth(1, 124)
        ih.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.items_table.setColumnWidth(3, 86)
        ih.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.items_table.setColumnWidth(4, 52)
        items_wrap = QHBoxLayout()
        items_wrap.setContentsMargins(12, 0, 12, 0)
        items_wrap.addWidget(self.items_table)
        card.body.addLayout(items_wrap, 1)
        self.items_empty = ui.label("Agrega al menos un material a la solicitud.", "muted")
        self.items_empty.setContentsMargins(24, 4, 24, 12)
        card.body.addWidget(self.items_empty)

        # Footer actions
        footer, fl = ui.card_footer()
        self.footer_note = ui.label("", "muted")
        fl.addWidget(self.footer_note, 1)
        self.btn_cancel_req = ui.button("Cancelar", "danger")
        self.btn_cancel_req.setToolTip("Cancelar esta solicitud")
        self.btn_discard = ui.button("Descartar")
        self.btn_deactivate = ui.button("Desactivar", "danger")
        self.btn_reject = ui.button("Rechazar", "danger")
        self.btn_save = ui.button("Guardar")
        self.btn_save.setToolTip("Guardar como borrador")
        self.btn_submit = ui.button("Enviar a aprobación", "primary")
        self.btn_approve = ui.button("Aprobar", "success", "check")
        for btn, sig in ((self.btn_cancel_req, self.cancel_requested), (self.btn_discard, self.discard_requested),
                         (self.btn_deactivate, self.deactivate_requested), (self.btn_reject, self.reject_requested),
                         (self.btn_save, self.save_requested), (self.btn_submit, self.submit_requested),
                         (self.btn_approve, self.approve_requested)):
            btn.clicked.connect(sig.emit)
            fl.addWidget(btn)
        card.body.addWidget(footer)

        self.detail_stack.addWidget(card)
        return self.detail_stack

    @staticmethod
    def _meta(caption: str, value_label) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(2)
        box.addWidget(ui.label(caption, "muted"))
        box.addWidget(value_label)
        return box

    # ── Internal ──────────────────────────────────────────────
    def _on_row_selected(self):
        rows = self.table.selectionModel().selectedRows()
        if rows and rows[0].row() < len(self._row_ids):
            self.request_selected.emit(self._row_ids[rows[0].row()])

    def _render_items(self):
        t = self.items_table
        t.setRowCount(len(self._items))
        for r, item in enumerate(self._items):
            t.setItem(r, 0, ui.cell(item["material_name"]))
            if self._editable:
                spin = QDoubleSpinBox()
                spin.setDecimals(3)
                spin.setRange(0.001, 999_999_999)
                spin.setValue(float(item["quantity"]))
                spin.setProperty("mono", True)
                spin.setAlignment(Qt.AlignmentFlag.AlignRight)
                spin.setFixedWidth(118)
                spin.setAccessibleName(f"Cantidad de {item['material_name']}")
                spin.valueChanged.connect(lambda v, i=r: self._items[i].__setitem__("quantity", v))
                holder = QWidget()
                hl = QHBoxLayout(holder)
                hl.setContentsMargins(0, 0, 8, 0)
                hl.addStretch(1)
                hl.addWidget(spin)
                t.setCellWidget(r, 1, holder)
                rm = ui.icon_button("trash", f"Quitar {item['material_name']}")
                rm.clicked.connect(lambda _=False, i=r: self._remove_item(i))
                holder2 = QWidget()
                hl2 = QHBoxLayout(holder2)
                hl2.setContentsMargins(0, 0, 8, 0)
                hl2.addWidget(rm)
                t.setCellWidget(r, 4, holder2)
            else:
                t.removeCellWidget(r, 1)
                t.removeCellWidget(r, 4)
                t.setItem(r, 1, ui.cell(f"{float(item['quantity']):,.3f}", mono_font=True, align_right=True))
            t.setItem(r, 2, ui.cell(item["unit"], color=theme.INK_3))
            stock = item.get("stock_quantity")
            if stock is not None:
                short = float(stock) < float(item["quantity"])
                stock_cell = ui.cell(f"{float(stock):,.2f}", mono_font=True, align_right=True,
                                     color=theme.DANGER if short else theme.MUTED, bold=short)
                stock_cell.setToolTip("Stock insuficiente" if short else "Stock disponible")
                t.setItem(r, 3, stock_cell)
            else:
                t.setItem(r, 3, ui.cell("—", align_right=True, color=theme.MUTED))
        t.setColumnHidden(3, not self._show_stock)
        t.setColumnHidden(4, not self._editable)
        self.items_title.setText(f"Partidas · {len(self._items)}")
        self.items_empty.setVisible(self._editable and not self._items)

    def _remove_item(self, index: int):
        if 0 <= index < len(self._items):
            self._items.pop(index)
            self._render_items()

    def _set_steps(self, steps: list[tuple[str, str, str]]):
        colors = {"done": (theme.SUCCESS, theme.INK), "current": (theme.ACCENT, theme.INK),
                  "todo": (theme.BORDER, theme.MUTED), "bad": ("#C8402C", theme.DANGER)}
        for (bar, name, sub), (state, text, subtext) in zip(self._steps, steps):
            bar_color, text_color = colors[state]
            bar.setStyleSheet(f"background: {bar_color}; border: none; border-radius: 2px;")
            name.setText(text)
            name.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {text_color};")
            sub.setText(subtext)

    # ── Public API used by the presenter ──────────────────────
    def set_new_visible(self, visible: bool) -> None:
        self.btn_new.setVisible(visible)

    def set_counts(self, counts: dict[str, int]) -> None:
        total = sum(counts.values())
        for key, btn in self._tabs.items():
            n = total if key == "ALL" else counts.get(key, 0)
            label = "Todas" if key == "ALL" else theme.STATUS_LABELS[key]
            btn.setText(f"{label}  {n}")

    def set_line_filter_options(self, lines: list[dict]) -> None:
        self.line_filter.blockSignals(True)
        self.line_filter.clear()
        self.line_filter.addItem("Todas las líneas", 0)
        for line in lines:
            self.line_filter.addItem(line["line_name"], line["line_id"])
        self.line_filter.blockSignals(False)

    def set_line_options(self, lines: list[dict]) -> None:
        self.line_combo.clear()
        self.line_combo.addItem("Selecciona una línea", 0)
        for line in lines:
            self.line_combo.addItem(line["line_name"], line["line_id"])

    def set_requests(self, rows: list[dict], selected_id: int | None) -> None:
        self.table.blockSignals(True)
        self._row_ids = [r["request_id"] for r in rows]
        t = self.table
        t.clearSelection()
        t.setRowCount(0)
        t.setRowCount(len(rows))
        for i, row in enumerate(rows):
            t.setItem(i, 0, ui.cell(f"SP-{row['request_id']}", mono_font=True, bold=True))
            t.setItem(i, 1, ui.cell(row["line_name"]))
            t.setCellWidget(i, 2, ui.chip_cell(row["status"]))
            t.setItem(i, 3, ui.cell(row["requested_by_name"]))
            t.setItem(i, 4, ui.cell(row["requested_at_text"], mono_font=True, color=theme.MUTED))
            t.setItem(i, 5, ui.cell(row["item_count"], mono_font=True, align_right=True))
        if selected_id in self._row_ids:
            t.selectRow(self._row_ids.index(selected_id))
        self.table.blockSignals(False)
        self.list_info.setText(f"{len(rows)} solicitud{'es' if len(rows) != 1 else ''}")

    def show_empty(self) -> None:
        self.detail_stack.setCurrentIndex(0)

    def show_request(self, req: dict, items: list[dict], steps, actions: set[str], editable: bool,
                     note: str = "", show_stock: bool = True, approve_blocked: str = "") -> None:
        """
        Fill the detail panel.
        actions: subset of {"save", "submit", "approve", "reject", "cancel", "deactivate", "discard", "add"}
        """
        self.detail_stack.setCurrentIndex(1)
        self._editable = editable
        self._show_stock = show_stock
        is_new = req.get("request_id") is None
        self.d_title.setText("Nueva solicitud" if is_new else f"SP-{req['request_id']}")
        self.d_chip.set_status(req.get("status", "DRAFT"))
        self.d_line.setText(req.get("line_name", ""))
        self.d_line.setVisible(not editable)
        self.line_combo.setVisible(editable)
        if editable:
            idx = self.line_combo.findData(req.get("line_id") or 0)
            self.line_combo.setCurrentIndex(max(idx, 0))
        self.d_requested.setText(req.get("requested_text", ""))
        self.d_resolved_label.setText(req.get("resolved_label", "Aprobó"))
        self.d_resolved.setText(req.get("resolved_text", "—"))
        self.res_box.setVisible(req.get("resolved_text", "—") != "—")
        self._set_steps(steps)

        self._items = [dict(i) for i in items]
        self._render_items()

        self.btn_add_item.setVisible("add" in actions)
        self.btn_save.setVisible("save" in actions)
        self.btn_submit.setVisible("submit" in actions)
        self.btn_approve.setVisible("approve" in actions)
        self.btn_reject.setVisible("reject" in actions)
        self.btn_cancel_req.setVisible("cancel" in actions)
        self.btn_deactivate.setVisible("deactivate" in actions)
        self.btn_discard.setVisible("discard" in actions)
        self.btn_approve.setEnabled(not approve_blocked)
        self.btn_approve.setToolTip(approve_blocked or "Aprobar y descontar del stock")
        if approve_blocked:
            self.stock_banner.show_message(f"<b>No se puede aprobar.</b> {approve_blocked}.", "warning")
        else:
            self.stock_banner.setVisible(False)
        self.footer_note.setText(note)
        self.footer_note.setVisible(bool(note))

    def add_item(self, item: dict) -> bool:
        """Add a material line; returns False if the material is already listed."""
        if any(i["material_id"] == item["material_id"] for i in self._items):
            return False
        item.setdefault("stock_quantity", None)
        self._items.append(item)
        self._render_items()
        return True

    def get_draft(self) -> dict:
        return {
            "line_id": self.line_combo.currentData() or None,
            "items": [dict(i) for i in self._items],
        }

    def clear_table_selection(self) -> None:
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.blockSignals(False)

    def confirm(self, title: str, text: str, accept_label: str = "Confirmar") -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(title)
        box.setText(text)
        ok = box.addButton(accept_label, QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        return box.clickedButton() is ok
