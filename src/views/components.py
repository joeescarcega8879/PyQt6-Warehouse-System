"""
Reusable UI building blocks for the light industrial theme.
Styling lives in src/assets/styles.css; these helpers only set the
dynamic properties the stylesheet selects on (variant, role, card, chip…).
"""
from PyQt6.QtCore import QEvent, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from src.common import icons, theme


def repolish(widget: QWidget) -> None:
    """Re-apply the stylesheet after changing a dynamic property."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def set_prop(widget: QWidget, name: str, value) -> None:
    widget.setProperty(name, value)
    repolish(widget)


def label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    if role:
        lbl.setProperty("role", role)
    if role == "eyebrow":
        f = lbl.font()
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.7)
        f.setCapitalization(QFont.Capitalization.AllUppercase)
        lbl.setFont(f)
    lbl.setWordWrap(wrap)
    return lbl


def mono(text: str = "", size: int | None = None, weight: int | None = None, color: str | None = None) -> QLabel:
    """Monospace label. Uses a stylesheet because the global QSS font rules
    take precedence over QWidget.setFont()."""
    lbl = QLabel(text)
    css = [f'font-family: "{theme.FONT_MONO}";']
    if size:
        css.append(f"font-size: {size}px;")
    if weight:
        css.append(f"font-weight: {weight};")
    if color:
        css.append(f"color: {color};")
    lbl.setStyleSheet(" ".join(css))
    return lbl


def button(text: str = "", variant: str | None = None, icon_name: str | None = None,
           size: str | None = None, icon_color: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if variant:
        btn.setProperty("variant", variant)
    if size:
        btn.setProperty("size", size)
    if icon_name:
        if icon_color is None:
            icon_color = "#FFFFFF" if variant in ("primary", "success") else (
                theme.DANGER if variant == "danger" else theme.INK)
        btn.setIcon(icons.icon(icon_name, icon_color, 16, 2))
    return btn


def icon_button(icon_name: str, tooltip: str, color: str = theme.MUTED) -> QPushButton:
    btn = QPushButton()
    btn.setProperty("variant", "ghost")
    btn.setIcon(icons.icon(icon_name, color, 18))
    btn.setFixedSize(36, 36)
    btn.setToolTip(tooltip)
    btn.setAccessibleName(tooltip)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet("padding: 0;")
    return btn


class Card(QFrame):
    """White rounded surface. Use .body (QVBoxLayout) to add content."""

    def __init__(self, padding: int = 20, spacing: int = 16, accent: bool = False, parent=None):
        super().__init__(parent)
        self.setProperty("card", "accent" if accent else "true")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(padding, padding, padding, padding)
        self.body.setSpacing(spacing)


class Divider(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("divider", "true")


def section_header(title: str, trailing: QWidget | None = None) -> QFrame:
    """Card header row: title + optional trailing widget, with bottom border."""
    bar = QFrame()
    bar.setObjectName("SectionHeader")
    bar.setStyleSheet(f"QFrame#SectionHeader {{ border: none; border-bottom: 1px solid {theme.BORDER}; background: transparent; }}")
    lay = QHBoxLayout(bar)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(12)
    bar.title = label(title, "h2")
    lay.addWidget(bar.title)
    lay.addStretch(1)
    if trailing is not None:
        lay.addWidget(trailing)
    return bar


def card_footer() -> tuple[QFrame, QHBoxLayout]:
    footer = QFrame()
    footer.setProperty("footer", "true")
    lay = QHBoxLayout(footer)
    lay.setContentsMargins(20, 14, 20, 14)
    lay.setSpacing(8)
    return footer, lay


class PageHeader(QFrame):
    """White top bar with eyebrow + title on the left and actions on the right."""

    def __init__(self, eyebrow: str, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("PageHeader")
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(32, 18, 32, 18)
        self._lay.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.eyebrow = label(eyebrow, "eyebrow")
        self.title = label(title, "h1")
        col.addWidget(self.eyebrow)
        col.addWidget(self.title)
        self._lay.addLayout(col)
        self._lay.addStretch(1)

    def add_action(self, widget: QWidget) -> QWidget:
        self._lay.addWidget(widget)
        return widget


class StatusChip(QLabel):
    """Pill showing a production request status (or active/inactive/unit)."""

    def __init__(self, status: str = "DRAFT", text: str | None = None, dot: bool = True, parent=None):
        super().__init__(parent)
        self._dot = dot
        self.set_status(status, text)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(22)

    def set_status(self, status: str, text: str | None = None) -> None:
        text = text if text is not None else theme.STATUS_LABELS.get(status, status)
        text = ("● " if self._dot else "") + text
        self.setText(text)
        set_prop(self, "chip", status)
        # QLabel's size hint ignores the QSS font weight; measure explicitly.
        f = QFont(theme.FONT_MONO if status == "unit" else theme.FONT_SANS)
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.DemiBold)
        self.setFixedWidth(QFontMetrics(f).horizontalAdvance(text) + 24)


def chip_cell(status: str, text: str | None = None, dot: bool = True) -> QWidget:
    """Chip wrapped so it can sit left-aligned inside a table cell."""
    holder = QWidget()
    lay = QHBoxLayout(holder)
    lay.setContentsMargins(10, 0, 4, 0)
    lay.addWidget(StatusChip(status, text, dot))
    lay.addStretch(1)
    return holder


class InputBox(QFrame):
    """
    Bordered input with an optional leading icon and trailing button.
    (Qt mispositions QLineEdit actions when the field height comes from QSS,
    so icons live in this frame instead.) The real field is `.edit`.
    """

    textChanged = pyqtSignal(str)

    def __init__(self, placeholder: str = "", leading_icon: str | None = None, large: bool = False, parent=None):
        super().__init__(parent)
        self.setProperty("inputBox", True)
        if large:
            self.setProperty("size", "lg")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 6, 0)
        lay.setSpacing(8)
        if leading_icon:
            ic = QLabel()
            ic.setPixmap(icons.pixmap(leading_icon, theme.MUTED, 16, 2))
            ic.setFixedSize(16, 16)
            lay.addWidget(ic)
        self.edit = QLineEdit()
        self.edit.setProperty("bare", True)
        self.edit.setPlaceholderText(placeholder)
        self.edit.setAccessibleName(placeholder)
        self.edit.textChanged.connect(self.textChanged.emit)
        self.edit.installEventFilter(self)
        lay.addWidget(self.edit, 1)
        self._trailing = lay
        self.setFocusProxy(self.edit)

    def add_trailing_button(self, icon_name: str, tooltip: str) -> QPushButton:
        btn = icon_button(icon_name, tooltip)
        btn.setFixedSize(32, 32)
        btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._trailing.addWidget(btn)
        return btn

    def eventFilter(self, obj, event):
        if obj is self.edit and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            set_prop(self, "focus", event.type() == QEvent.Type.FocusIn)
        return False

    def set_error(self, on: bool) -> None:
        set_prop(self, "error", on)

    # QLineEdit-like convenience
    def text(self) -> str:
        return self.edit.text()

    def setText(self, text: str) -> None:
        self.edit.setText(text)

    def clear(self) -> None:
        self.edit.clear()


def search_input(placeholder: str) -> InputBox:
    return InputBox(placeholder, leading_icon="search")


def setup_table(table: QTableWidget, headers: list[str], stretch_col: int | None = None,
                row_height: int = 46, numeric_cols: tuple[int, ...] = ()) -> None:
    """Apply the standard table look and behaviour."""
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels([h.upper() for h in headers])
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.setShowGrid(False)
    table.setFrameShape(QFrame.Shape.NoFrame)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    table.setWordWrap(False)
    table.setMouseTracking(True)
    hdr = table.horizontalHeader()
    hdr.setHighlightSections(False)
    hdr.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    hdr.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    hdr.setMinimumSectionSize(60)
    if stretch_col is not None:
        hdr.setSectionResizeMode(stretch_col, QHeaderView.ResizeMode.Stretch)
    else:
        hdr.setStretchLastSection(True)
    for c in numeric_cols:
        item = table.horizontalHeaderItem(c)
        if item:
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)


def cell(text, mono_font: bool = False, align_right: bool = False, color: str | None = None,
         bold: bool = False, data=None) -> QTableWidgetItem:
    item = QTableWidgetItem("" if text is None else str(text))
    if len(item.text()) > 18:
        item.setToolTip(item.text())
    if mono_font or bold:
        f = QFont(theme.FONT_MONO if mono_font else theme.FONT_SANS)
        f.setPixelSize(14 if not mono_font else 13)
        if bold:
            f.setWeight(QFont.Weight.Medium)
        item.setFont(f)
    if align_right:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    else:
        item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    if color:
        item.setForeground(QColor(color))
    if data is not None:
        item.setData(Qt.ItemDataRole.UserRole, data)
    return item


class Banner(QFrame):
    """Inline message box (error / warning / info) with an icon."""

    _ICONS = {"error": ("alert", "#7E1F14"), "warning": ("lock", "#6E2A05"), "info": ("info", theme.INK_3)}

    def __init__(self, kind: str = "error", parent=None):
        super().__init__(parent)
        self.setProperty("banner", kind)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)
        self._icon = QLabel()
        self._icon.setFixedSize(20, 20)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignTop)
        lay.addWidget(self.text, 1)
        self.set_kind(kind)

    def set_kind(self, kind: str) -> None:
        name, color = self._ICONS.get(kind, self._ICONS["info"])
        self._icon.setPixmap(icons.pixmap(name, color, 20, 2))
        set_prop(self, "banner", kind)

    def show_message(self, html: str, kind: str | None = None) -> None:
        if kind:
            self.set_kind(kind)
        self.text.setText(html)
        self.setVisible(True)


class StackedBar(QWidget):
    """Horizontal proportional bar: segments = [(value, color), ...]."""

    def __init__(self, height: int = 14, parent=None):
        super().__init__(parent)
        self._segments: list[tuple[float, str]] = []
        self.setFixedHeight(height)

    def set_segments(self, segments: list[tuple[float, str]]) -> None:
        self._segments = [(v, c) for v, c in segments if v > 0]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        total = sum(v for v, _ in self._segments)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        if total <= 0:
            p.setBrush(QColor(theme.BORDER_SOFT))
            p.drawRoundedRect(0, 0, w, h, h / 2, h / 2)
            return
        gap = 2
        avail = w - gap * (len(self._segments) - 1)
        x = 0.0
        # clip to a rounded rect so the ends are rounded
        from PyQt6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(0, 0, w, h, h / 2, h / 2)
        p.setClipPath(path)
        for v, color in self._segments:
            seg = avail * v / total
            p.setBrush(QColor(color))
            p.drawRect(int(round(x)), 0, max(1, int(round(seg))), h)
            x += seg + gap


class ProgressLine(QWidget):
    """Thin rounded bar with a filled fraction (0..1)."""

    def __init__(self, fraction: float = 0.0, color: str = theme.ACCENT, height: int = 8, parent=None):
        super().__init__(parent)
        self._f = max(0.0, min(1.0, fraction))
        self._color = color
        self.setFixedHeight(height)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        w, h = self.width(), self.height()
        p.setBrush(QColor(theme.BORDER_SOFT))
        p.drawRoundedRect(0, 0, w, h, h / 2, h / 2)
        if self._f > 0:
            p.setBrush(QColor(self._color))
            p.drawRoundedRect(0, 0, max(h, int(w * self._f)), h, h / 2, h / 2)


def hbox(*widgets, spacing: int = 8, margins=(0, 0, 0, 0), stretch_at: int | None = None) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for i, w in enumerate(widgets):
        if stretch_at is not None and i == stretch_at:
            lay.addStretch(1)
        if isinstance(w, QWidget):
            lay.addWidget(w)
        elif w is None:
            lay.addStretch(1)
        else:
            lay.addLayout(w)
    return lay


def field(label_text: str, widget: QWidget, hint: str | None = None) -> QVBoxLayout:
    """Label above input (+ optional hint)."""
    col = QVBoxLayout()
    col.setSpacing(6)
    lbl = label(label_text, "label")
    lbl.setBuddy(widget)
    col.addWidget(lbl)
    col.addWidget(widget)
    if hint:
        col.addWidget(label(hint, "muted", wrap=True))
    return col


class Switch(QAbstractButton):
    """On/off toggle (checkable). Green when on; keyboard: Space toggles."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(44, 26)

    def sizeHint(self):
        return QSize(44, 26)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        enabled = self.isEnabled()
        track = QColor(theme.SUCCESS if on else "#A8A8A1")
        if not enabled:
            track = QColor("#A9C9B3" if on else "#D6D6D1")
        if self.hasFocus():
            p.setPen(QPen(QColor(theme.ACCENT), 2))
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(1, 1, self.width() - 2, self.height() - 2, 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        d = self.height() - 8
        x = self.width() - d - 4 if on else 4
        p.drawEllipse(x, 4, d, d)
