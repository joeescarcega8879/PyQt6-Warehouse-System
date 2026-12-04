import logging
import os
import sys
from datetime import datetime


def _log_dir() -> str:
    # Instalada (PyInstaller), la carpeta de la app puede no admitir escritura: se usa la del usuario.
    if getattr(sys, "frozen", False):
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "WarehouseSystem", "logs")
    return "logs"


def setup_logger():
    # Crear carpeta de logs si no existe
    log_dir = _log_dir()
    os.makedirs(log_dir, exist_ok=True)

    # Nombre del archivo con fecha
    log_filename = os.path.join(log_dir, f'app_{datetime.now().strftime("%Y%m%d")}.log')
    
    logging.basicConfig(
        level=logging.ERROR,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_filename, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    return logging.getLogger(__name__)

# Exportar logger configurado
logger = setup_logger()