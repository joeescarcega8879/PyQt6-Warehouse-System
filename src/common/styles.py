from src.common.enums import StatusType

_BASE = "QStatusBar {{ background: {bg}; color: {fg}; border-top: 1px solid {border}; font-size: 13px; font-weight: 600; padding: 2px 8px; }}"

STATUSBAR_STYLES = {
    StatusType.SUCCESS: _BASE.format(bg="#E3F2E8", fg="#1A6636", border="#BFDDC9"),
    StatusType.ERROR: _BASE.format(bg="#FBE9E7", fg="#A1281A", border="#EBC2BB"),
    StatusType.WARNING: _BASE.format(bg="#FFF1E3", fg="#6E2A05", border="#F2C6A9"),
}
