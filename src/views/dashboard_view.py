from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QScrollArea, QSizePolicy, QTableWidget, QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui


class _Kpi(ui.Card):
    def __init__(self, eyebrow: str, accent: bool = False):
        super().__init__(padding=20, spacing=8, accent=accent)
        self.eyebrow = ui.label(eyebrow, "eyebrow")
        if accent:
            self.eyebrow.setStyleSheet(f"color: {theme.ACCENT_HOVER};")
        self.value = ui.label("—", "kpi")
        self.caption = ui.label("", "muted", wrap=True)
        self.body.addWidget(self.eyebrow)
        self.body.addWidget(self.value)
        self.body.addWidget(self.caption)
        self.body.addStretch(1)


class DashboardView(QWidget):
    """Panel principal: KPIs, pending approvals, status breakdown, recent receipts."""

    open_requests = pyqtSignal()
    open_receipts = pyqtSignal()
    new_request = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.header = ui.PageHeader("", "Buenos días")
        self.btn_receipt = self.header.add_action(ui.button("Registrar recepción", icon_name="plus"))
        self.btn_new_request = self.header.add_action(ui.button("Nueva solicitud", "primary", "plus"))
        self.btn_receipt.clicked.connect(self.open_receipts.emit)
        self.btn_new_request.clicked.connect(self.new_request.emit)
        root.addWidget(self.header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(32, 28, 32, 40)
        body.setSpacing(24)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        # KPIs
        kpis = QGridLayout()
        kpis.setSpacing(16)
        self.kpi_pending = _Kpi("Por aprobar", accent=True)
        self.kpi_receipts = _Kpi("Recepciones · 7 días")
        self.kpi_materials = _Kpi("Materiales")
        self.kpi_suppliers = _Kpi("Proveedores activos")
        for i, k in enumerate((self.kpi_pending, self.kpi_receipts, self.kpi_materials, self.kpi_suppliers)):
            kpis.addWidget(k, 0, i)
        self.kpi_pending.setCursor(Qt.CursorShape.PointingHandCursor)
        self.kpi_pending.mouseReleaseEvent = lambda e: self.open_requests.emit()
        body.addLayout(kpis)

        # Pending + status
        mid = QHBoxLayout()
        mid.setSpacing(24)
        mid.addWidget(self._build_pending_card(), 3, Qt.AlignmentFlag.AlignTop)
        mid.addWidget(self._build_status_card(), 2, Qt.AlignmentFlag.AlignTop)
        body.addLayout(mid)

        body.addWidget(self._build_receipts_card())
        body.addStretch(1)

    def _build_pending_card(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        see_all = ui.button("Ver todas", "link")
        see_all.clicked.connect(self.open_requests.emit)
        card.body.addWidget(ui.section_header("Solicitudes pendientes de aprobación", see_all))
        self.pending_table = QTableWidget()
        ui.setup_table(self.pending_table, ["Folio", "Línea", "Solicitó", "Fecha", "Partidas", ""],
                       stretch_col=1, numeric_cols=(4,))
        self.pending_table.cellDoubleClicked.connect(lambda *_: self.open_requests.emit())
        self.pending_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.pending_table.setColumnWidth(5, 120)
        card.body.addWidget(self.pending_table)
        self.pending_empty = ui.label("No hay solicitudes esperando aprobación.", "muted")
        self.pending_empty.setContentsMargins(20, 20, 20, 20)
        self.pending_empty.setVisible(False)
        card.body.addWidget(self.pending_empty)
        return card

    def _build_status_card(self) -> ui.Card:
        card = ui.Card(padding=20, spacing=16)
        head = QHBoxLayout()
        head.addWidget(ui.label("Solicitudes por estado", "h2"))
        head.addStretch(1)
        self.status_total = ui.mono("", 13, color=theme.MUTED)
        head.addWidget(self.status_total)
        card.body.addLayout(head)

        self.status_bar = ui.StackedBar(14)
        card.body.addWidget(self.status_bar)

        self.legend = QVBoxLayout()
        self.legend.setSpacing(10)
        card.body.addLayout(self.legend)

        card.body.addWidget(ui.Divider())
        card.body.addWidget(ui.label("Solicitudes por línea", "eyebrow"))
        self.lines_grid = QGridLayout()
        self.lines_grid.setHorizontalSpacing(10)
        self.lines_grid.setVerticalSpacing(10)
        self.lines_grid.setColumnStretch(1, 1)
        card.body.addLayout(self.lines_grid)
        return card

    def _build_receipts_card(self) -> ui.Card:
        card = ui.Card(padding=0, spacing=0)
        see_all = ui.button("Ver bitácora de recepciones", "link")
        see_all.clicked.connect(self.open_receipts.emit)
        card.body.addWidget(ui.section_header("Últimas recepciones de proveedor", see_all))
        self.receipts_table = QTableWidget()
        ui.setup_table(self.receipts_table, ["Folio", "Material", "Proveedor", "Cantidad", "Fecha", "Registró"],
                       stretch_col=1, numeric_cols=(3,))
        card.body.addWidget(self.receipts_table)
        return card

    # ── Public API used by DashboardPresenter ─────────────────
    def set_header(self, date_text: str, greeting: str) -> None:
        self.header.eyebrow.setText(date_text.upper())
        self.header.title.setText(greeting)

    def set_new_request_visible(self, visible: bool) -> None:
        self.btn_new_request.setVisible(visible)

    def set_summary(self, s: dict) -> None:
        self.kpi_pending.value.setText(str(s.get("pending", 0)))
        self.kpi_pending.caption.setText("solicitudes enviadas esperan revisión")
        self.kpi_receipts.value.setText(str(s.get("receipts_7d", 0)))
        self.kpi_receipts.caption.setText(f"{s.get('receipts_total', 0)} recepciones en total")
        self.kpi_materials.value.setText(str(s.get("materials", 0)))
        self.kpi_materials.caption.setText("en catálogo")
        self.kpi_suppliers.value.setText(
            f"{s.get('suppliers_active', 0)}<span style='font-size:20px; color:{theme.MUTED}; font-weight:500'>"
            f" / {s.get('suppliers_total', 0)}</span>")
        self.kpi_suppliers.caption.setText(
            f"{s.get('lines_active', 0)} de {s.get('lines_total', 0)} líneas de producción activas")

    def set_pending(self, rows: list[dict]) -> None:
        t = self.pending_table
        t.setRowCount(0)
        t.setRowCount(len(rows))
        for r, row in enumerate(rows):
            t.setItem(r, 0, ui.cell(f"SP-{row['request_id']}", mono_font=True, bold=True))
            t.setItem(r, 1, ui.cell(row["line_name"]))
            t.setItem(r, 2, ui.cell(row["requested_by"]))
            t.setItem(r, 3, ui.cell(row["requested_at"], mono_font=True, color=theme.MUTED))
            t.setItem(r, 4, ui.cell(row["items"], mono_font=True, align_right=True))
            holder = QWidget()
            lay = QHBoxLayout(holder)
            lay.setContentsMargins(8, 0, 16, 0)
            lay.addStretch(1)
            btn = ui.button("Revisar", size="sm")
            btn.setMinimumWidth(84)
            btn.clicked.connect(self.open_requests.emit)
            lay.addWidget(btn)
            t.setCellWidget(r, 5, holder)
        self._fit_table(t, len(rows))
        t.setVisible(bool(rows))
        self.pending_empty.setVisible(not rows)

    def set_status_counts(self, counts: dict[str, int]) -> None:
        order = ["DRAFT", "SUBMITTED", "APPROVED", "REJECTED", "CANCELLED"]
        total = sum(counts.values())
        self.status_total.setText(f"{total} en total")
        self.status_bar.set_segments([(counts.get(k, 0), theme.STATUS_COLORS[k]) for k in order])
        self.status_bar.setAccessibleName(", ".join(
            f"{theme.STATUS_LABELS[k]} {counts.get(k, 0)}" for k in order))
        self._clear(self.legend)
        for k in order:
            row = QHBoxLayout()
            row.setSpacing(10)
            sw = QLabel()
            sw.setFixedSize(10, 10)
            sw.setStyleSheet(f"background: {theme.STATUS_COLORS[k]}; border-radius: 3px;")
            row.addWidget(sw)
            row.addWidget(QLabel(theme.STATUS_LABELS[k]), 1)
            row.addWidget(ui.mono(str(counts.get(k, 0)), 14, 500))
            self.legend.addLayout(row)

    def set_lines(self, rows: list[dict]) -> None:
        self._clear(self.lines_grid)
        top = max([int(r["n"]) for r in rows] + [1])
        for i, row in enumerate(rows):
            name = QLabel(row["line_name"])
            name.setStyleSheet("font-size: 13px;")
            name.setFixedWidth(170)
            name.setToolTip(row["line_name"])
            bar = ui.ProgressLine(int(row["n"]) / top)
            bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            n = ui.mono(str(row["n"]), 13)
            n.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            n.setFixedWidth(24)
            self.lines_grid.addWidget(name, i, 0)
            self.lines_grid.addWidget(bar, i, 1)
            self.lines_grid.addWidget(n, i, 2)

    def set_receipts(self, rows: list[dict]) -> None:
        t = self.receipts_table
        t.setRowCount(len(rows))
        for r, row in enumerate(rows):
            t.setItem(r, 0, ui.cell(f"RC-{row['receipt_id']}", mono_font=True, bold=True))
            t.setItem(r, 1, ui.cell(row["material_name"]))
            t.setItem(r, 2, ui.cell(row["supplier_name"], color=theme.INK_3))
            t.setItem(r, 3, ui.cell(f"{row['quantity']} {row['unit_of_measure']}", mono_font=True, align_right=True))
            t.setItem(r, 4, ui.cell(row["received_at"], mono_font=True, color=theme.MUTED))
            t.setItem(r, 5, ui.cell(row["created_by"]))
        self._fit_table(t, len(rows))

    # ── helpers ───────────────────────────────────────────────
    @staticmethod
    def _fit_table(table: QTableWidget, rows: int) -> None:
        """Size the table to its rows so the page scrolls instead of the table."""
        h = table.horizontalHeader().sizeHint().height() + rows * table.verticalHeader().defaultSectionSize() + 2
        table.setFixedHeight(h)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    @staticmethod
    def _clear(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                DashboardView._clear(item.layout())
