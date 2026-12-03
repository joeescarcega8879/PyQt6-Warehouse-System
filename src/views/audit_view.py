from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit, QScrollArea,
    QTableWidget, QVBoxLayout, QWidget,
)

from src.common import theme
from src.views import components as ui

PERIODS = [("Hoy", 1), ("7 días", 7), ("30 días", 30), ("Todo", 0)]
RESULTS = [("Resultados", None), ("Exitosos", True), ("Denegados o fallidos", False)]


class AuditView(QWidget):
    """Audit trail with filters, event detail (meta JSON) and recent login attempts."""

    filters_changed = pyqtSignal()
    event_selected = pyqtSignal(int)
    export_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._row_ids: list[int] = []
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        header = ui.PageHeader("Administración", "Bitácora de auditoría")
        self.btn_export = header.add_action(ui.button("Exportar CSV", icon_name="download"))
        self.btn_export.clicked.connect(self.export_requested.emit)
        root.addWidget(header)

        body = QHBoxLayout()
        body.setContentsMargins(32, 20, 32, 24)
        body.setSpacing(20)
        root.addLayout(body, 1)

        # Events card
        card = ui.Card(padding=0, spacing=0)
        bar_w = QWidget()
        bar_w.setObjectName("AuditBar")
        bar_w.setStyleSheet(f"QWidget#AuditBar {{ border-bottom: 1px solid {theme.BORDER}; }}")
        bar = QHBoxLayout(bar_w)
        bar.setContentsMargins(16, 14, 16, 14)
        bar.setSpacing(10)
        self.user_filter = QComboBox()
        self.entity_filter = QComboBox()
        self.result_filter = QComboBox()
        self.period_filter = QComboBox()
        for text, val in RESULTS:
            self.result_filter.addItem(text, val)
        for text, days in PERIODS:
            self.period_filter.addItem(text, days)
        self.period_filter.setCurrentIndex(1)
        for combo, name in ((self.user_filter, "Usuario"), (self.entity_filter, "Entidad"),
                            (self.result_filter, "Resultado"), (self.period_filter, "Periodo")):
            combo.setAccessibleName(name)
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(9)
            combo.setMinimumWidth(110)
            combo.currentIndexChanged.connect(lambda _: self.filters_changed.emit())
            bar.addWidget(combo, 1)
        card.body.addWidget(bar_w)

        self.table = QTableWidget()
        ui.setup_table(self.table, ["Fecha", "Usuario", "Evento", "Resultado"], stretch_col=2)
        hdr = self.table.horizontalHeader()
        for col, width in ((0, 144), (1, 150), (3, 104)):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(col, width)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        card.body.addWidget(self.table, 1)
        self.empty = ui.label("No hay eventos para los filtros seleccionados. Las acciones (crear, editar, "
                              "aprobar, eliminar…) aparecen aquí en cuanto se realizan.", "muted", wrap=True)
        self.empty.setContentsMargins(20, 24, 20, 24)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card.body.addWidget(self.empty)
        footer, fl = ui.card_footer()
        self.list_info = ui.label("", "muted")
        fl.addWidget(self.list_info)
        fl.addStretch(1)
        card.body.addWidget(footer)
        body.addWidget(card, 1)

        # Side column
        side = QVBoxLayout()
        side.setSpacing(20)
        side_w = QWidget()
        side_w.setLayout(side)
        side.setContentsMargins(0, 0, 6, 0)
        side_scroll = QScrollArea()
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        side_scroll.setFixedWidth(346)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side_scroll.setWidget(side_w)

        detail = ui.Card(padding=20, spacing=10)
        detail.body.addWidget(ui.label("Detalle del evento", "h3"))
        self.detail_text = ui.label("Selecciona un evento para ver sus datos.", "muted", wrap=True)
        self.detail_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        detail.body.addWidget(self.detail_text)
        self.meta_box = QPlainTextEdit()
        self.meta_box.setReadOnly(True)
        self.meta_box.setFixedHeight(130)
        self.meta_box.setStyleSheet(
            f"QPlainTextEdit {{ background: {theme.SIDEBAR}; color: #E4E4E0; border: none; border-radius: 8px;"
            f" font-family: '{theme.FONT_MONO}'; font-size: 12px; padding: 8px; }}")
        self.meta_box.setVisible(False)
        detail.body.addWidget(self.meta_box)
        side.addWidget(detail)

        summary = ui.Card(padding=20, spacing=12)
        summary.body.addWidget(ui.label("Resumen de hoy", "h3"))
        grid = QGridLayout()
        grid.setSpacing(12)
        self.sum_total = ui.mono("0", 26, 600)
        self.sum_failed = ui.mono("0", 26, 600, "#7E1F14")
        for col, (caption, value, bg, fg) in enumerate((("Eventos", self.sum_total, theme.BG, theme.MUTED),
                                                         ("Denegados", self.sum_failed, "#FBE9E7", "#7E1F14"))):
            tile = QFrame()
            tile.setStyleSheet(f"background: {bg}; border-radius: 10px;")
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(12, 10, 12, 10)
            cap = ui.label(caption, "eyebrow")
            cap.setStyleSheet(f"color: {fg};")
            tl.addWidget(cap)
            tl.addWidget(value)
            grid.addWidget(tile, 0, col)
        summary.body.addLayout(grid)
        side.addWidget(summary)

        logins = ui.Card(padding=20, spacing=0)
        logins.body.addWidget(ui.label("Intentos de acceso", "h3"))
        logins.body.addSpacing(8)
        self.logins_list = QVBoxLayout()
        self.logins_list.setSpacing(0)
        logins.body.addLayout(self.logins_list)
        logins.body.addSpacing(10)
        self.lockout_note = ui.label("", "muted", wrap=True)
        logins.body.addWidget(self.lockout_note)
        side.addWidget(logins)
        side.addStretch(1)
        body.addWidget(side_scroll)

    def _on_row_selected(self):
        rows = self.table.selectionModel().selectedRows()
        if rows and rows[0].row() < len(self._row_ids):
            self.event_selected.emit(self._row_ids[rows[0].row()])

    # ── Public API used by AuditPresenter ─────────────────────
    def set_filter_options(self, users: list[dict], entities: list[str]) -> None:
        for combo in (self.user_filter, self.entity_filter):
            combo.blockSignals(True)
            combo.clear()
        self.user_filter.addItem("Usuarios", 0)
        for u in users:
            self.user_filter.addItem(u["username"], u["user_id"])
        self.entity_filter.addItem("Entidades", "")
        for e in entities:
            self.entity_filter.addItem(e, e)
        for combo in (self.user_filter, self.entity_filter):
            combo.blockSignals(False)

    def get_filters(self) -> dict:
        return {
            "user_id": self.user_filter.currentData() or None,
            "entity": self.entity_filter.currentData() or None,
            "success": self.result_filter.currentData(),
            "days": self.period_filter.currentData() or None,
        }

    def set_events(self, rows: list[dict]) -> None:
        t = self.table
        t.blockSignals(True)
        self._row_ids = [r["audit_id"] for r in rows]
        t.setRowCount(0)
        t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            t.setItem(i, 0, ui.cell(r["when_text"], mono_font=True, color=theme.MUTED))
            t.setItem(i, 1, ui.cell(r["username"], bold=True))
            t.setItem(i, 2, ui.cell(r["description"]))
            t.item(i, 2).setToolTip(f"{r['description']}\n{r['action']}")
            ok = bool(r["success"])
            t.setItem(i, 3, ui.cell("Exitoso" if ok else "Denegado", bold=True,
                                    color=theme.SUCCESS if ok else theme.DANGER))
        t.blockSignals(False)
        t.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        self.list_info.setText(f"{len(rows)} evento{'s' if len(rows) != 1 else ''}")
        self.btn_export.setEnabled(bool(rows))

    def show_event(self, text: str, meta: str) -> None:
        self.detail_text.setText(text)
        self.detail_text.setProperty("role", "")
        ui.repolish(self.detail_text)
        self.meta_box.setPlainText(meta or "Sin datos adicionales.")
        self.meta_box.setVisible(True)

    def set_summary(self, total: int, failed: int) -> None:
        self.sum_total.setText(str(total))
        self.sum_failed.setText(str(failed))

    def set_logins(self, rows: list[dict], lockout_text: str) -> None:
        while self.logins_list.count():
            w = self.logins_list.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not rows:
            self.logins_list.addWidget(ui.label("Sin intentos registrados.", "muted"))
        for r in rows:
            row = QFrame()
            row.setObjectName("LoginRow")
            row.setStyleSheet(f"QFrame#LoginRow {{ border: none; border-top: 1px solid {theme.BORDER_SOFT}; }}")
            hl = QHBoxLayout(row)
            hl.setContentsMargins(0, 9, 0, 9)
            row.setMinimumHeight(38)
            hl.setSpacing(10)
            dot = QLabel()
            dot.setFixedSize(8, 8)
            dot.setStyleSheet(f"background: {r['color']}; border-radius: 4px;")
            hl.addWidget(dot)
            name = ui.mono(r["username"], 13)
            hl.addWidget(name, 1)
            res = QLabel(r["result"])
            res.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {r['text_color']};")
            hl.addWidget(res)
            hl.addWidget(ui.mono(r["when_text"], 12, color=theme.MUTED))
            self.logins_list.addWidget(row)
        self.lockout_note.setText(lockout_text)

    def ask_csv_path(self) -> str:
        path, _ = QFileDialog.getSaveFileName(self, "Exportar bitácora", "bitacora_auditoria.csv", "CSV (*.csv)")
        return path
