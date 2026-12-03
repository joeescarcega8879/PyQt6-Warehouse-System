"""
Design tokens, fonts and Spanish labels for the UI.
Colors mirror the "Warehouse System — Nuevo prototipo de UI" design.
"""
from pathlib import Path

from PyQt6.QtCore import QLocale
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QPalette

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"

# ── Colors ────────────────────────────────────────────────────
INK = "#1C1C1A"
INK_2 = "#33332F"
INK_3 = "#45453F"
MUTED = "#5F5F5A"
BG = "#F4F4F2"
SURFACE = "#FFFFFF"
SURFACE_2 = "#FAFAF8"
BORDER = "#E4E4E0"
BORDER_SOFT = "#EEEEEB"
BORDER_STRONG = "#D6D6D1"

ACCENT = "#B33C0A"
ACCENT_HOVER = "#8A2E07"
ACCENT_SOFT = "#FFF4EC"

SIDEBAR = "#16181D"
SIDEBAR_RAISED = "#20232A"
SIDEBAR_ACTIVE = "#2A2E37"
SIDEBAR_TEXT = "#C9CBD1"
SIDEBAR_MUTED = "#8B8F98"
BRAND = "#F2793B"

SUCCESS = "#1A6636"
DANGER = "#A1281A"

FONT_SANS = "IBM Plex Sans"
FONT_MONO = "IBM Plex Mono"

# ── Labels (UI in Spanish; values stored in DB stay as-is) ───
ROLE_LABELS = {
    "admin": "Administrador",
    "supervisor": "Supervisor",
    "leader": "Líder",
    "operator": "Operador",
    "viewer": "Consulta",
}

STATUS_LABELS = {
    "DRAFT": "Borrador",
    "SUBMITTED": "Enviada",
    "APPROVED": "Aprobada",
    "REJECTED": "Rechazada",
    "CANCELLED": "Cancelada",
}

# Solid colors used for charts (bars, legends)
STATUS_COLORS = {
    "DRAFT": "#9C9C95",
    "SUBMITTED": "#2F63CF",
    "APPROVED": "#1F7A43",
    "REJECTED": "#C8402C",
    "CANCELLED": "#D6D6D1",
}

_DAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
_MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def long_date(d) -> str:
    """'Miércoles 2 de diciembre, 2026'"""
    return f"{_DAYS[d.weekday()]} {d.day} de {_MONTHS[d.month - 1]}, {d.year}"


def initials(text: str) -> str:
    parts = [p for p in (text or "").replace("_", " ").split() if p]
    return "".join(p[0] for p in parts[:2]).upper() or "?"


def load_fonts() -> None:
    """Register bundled IBM Plex fonts with Qt (silently skips missing files)."""
    if not FONTS_DIR.exists():
        return
    for font_file in sorted(FONTS_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(font_file))


def apply_palette(app) -> None:
    """Base palette so native-painted areas match the theme."""
    app.setStyle("Fusion")
    # Spanish (Mexico): '.' decimal separator, ',' thousands
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico))
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(BG))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(INK))
    pal.setColor(QPalette.ColorRole.Base, QColor(SURFACE))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(SURFACE_2))
    pal.setColor(QPalette.ColorRole.Text, QColor(INK))
    pal.setColor(QPalette.ColorRole.Button, QColor(SURFACE))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(INK))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT_SOFT))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(INK))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor("#8A8A84"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(SIDEBAR))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#FFFFFF"))
    app.setPalette(pal)

    font = QFont(FONT_SANS)
    font.setPixelSize(14)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(font)
