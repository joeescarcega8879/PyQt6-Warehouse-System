"""Configuración de la licencia. La llave pública va embebida en la app (no es secreta)."""

import os
import sys
from pathlib import Path

LFS_URL = os.getenv("LFS_URL", "https://api.licencesfservices.borderbyte.com.mx")
# Forma parte del ID del equipo y del nombre en el llavero: no cambiarlo entre versiones.
APP_NAME = "almacen"
APP_VERSION = "1.1.0"

# Con PyInstaller los datos van en sys._MEIPASS; en desarrollo, junto a este archivo.
_BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent))
PUBLIC_KEY_FILE = _BASE / "src" / "licensing" / "lfs_jwt_public.pem"

CHECK_INTERVAL_MS = 60_000  # comprueba la licencia cada minuto


def public_keys() -> list[str]:
    """Llaves públicas Ed25519 (PEM). Durante una rotación, el archivo trae la vieja y la nueva."""
    text = PUBLIC_KEY_FILE.read_text(encoding="ascii")
    fin = "-----END PUBLIC KEY-----"
    return [p.strip() + "\n" + fin + "\n" for p in text.split(fin) if p.strip()]
