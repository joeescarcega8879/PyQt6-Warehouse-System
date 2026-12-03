import logging
from pathlib import Path

from src.common import theme


class StyleManager:
    _global_styles: str = ""

    @staticmethod
    def load_global_styles() -> None:
        """Load global styles from the QSS file, resolving the {ICONS} placeholder."""
        try:
            assets = Path(__file__).resolve().parents[1] / "assets"
            css = (assets / "styles.css").read_text(encoding="utf-8")
            StyleManager._global_styles = css.replace("{ICONS}", (assets / "icons").as_posix())
        except Exception as e:
            logging.error(f"Failed to load global styles: {e}")
            StyleManager._global_styles = ""

    @staticmethod
    def apply_to_app(app) -> None:
        """Register fonts, set the base palette and apply the global stylesheet."""
        theme.load_fonts()
        theme.apply_palette(app)
        if StyleManager._global_styles:
            app.setStyleSheet(StyleManager._global_styles)

    @staticmethod
    def apply_global_styles(widget) -> None:
        """Kept for compatibility: the stylesheet is applied once at app level,
        so widgets inherit it and nothing needs to be re-applied per widget."""
        return None
