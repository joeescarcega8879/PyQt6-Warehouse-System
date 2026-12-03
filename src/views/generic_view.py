from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QTableWidget, QVBoxLayout

from src.common import theme
from src.common.entity_config import EntityType, ModelConfig
from src.views import components as ui

# Spanish labels for the selector (keys stay as configured, they are the dict keys)
_TITLES = {"material": "material", "supplier": "proveedor", "production_line": "línea de producción"}
_HEADER_LABELS = {
    "id": "ID", "material_name": "Material", "description": "Descripción", "unit": "Unidad",
    "supplier_name": "Proveedor", "contact_department": "Contacto", "phone": "Teléfono",
    "email": "Correo", "address": "Dirección", "notes": "Notas", "is_active": "Activo",
    "line_name": "Línea",
}


class GenericView(QDialog):

    # Generic signals
    item_selected = pyqtSignal(dict)
    search_text_changed = pyqtSignal(str)
    item_double_clicked = pyqtSignal(int, int)

    # Legacy signals (for backward compatibility)
    material_selected = pyqtSignal(dict)
    material_double_clicked = pyqtSignal(int, int)

    def __init__(self, entity_type: str | EntityType = "material"):
        """
        Dialog to pick one record of an entity (material, supplier, production line).
        """
        super(GenericView, self).__init__()

        if isinstance(entity_type, str):
            self.entity_type = EntityType.from_string(entity_type)
        else:
            self.entity_type = entity_type

        self.config: ModelConfig = self.entity_type.value
        self.initialize_components()

    def initialize_components(self):
        noun = _TITLES.get(self.config.name, self.config.display_name.lower())
        self.setWindowTitle(f"Seleccionar {noun}")
        self.setModal(True)
        self.resize(780, 560)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(14)
        lay.addWidget(ui.label(f"Seleccionar {noun}", "h2"))
        lay.addWidget(ui.label("Busca por nombre o ID y haz doble clic para elegir.", "muted"))

        self.search_box = ui.search_input("Buscar por nombre o ID")
        self.input_search = self.search_box.edit
        lay.addWidget(self.search_box)

        card = ui.Card(padding=0, spacing=0)
        self.tableWidget = QTableWidget()
        ui.setup_table(self.tableWidget, [self._header(h) for h in self.config.column_headers],
                       stretch_col=min(1, len(self.config.column_headers) - 1))
        card.body.addWidget(self.tableWidget)
        lay.addWidget(card, 1)

        self.buttonBox = QDialogButtonBox()
        cancel = self.buttonBox.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        ok = self.buttonBox.addButton("Seleccionar", QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setProperty("variant", "primary")
        for b in (cancel, ok):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.buttonBox)

        self.input_search.textChanged.connect(self.on_search_text_changed)
        self.tableWidget.cellDoubleClicked.connect(self._on_item_double_clicked)
        self.input_search.setFocus()

    @staticmethod
    def _header(key: str) -> str:
        return _HEADER_LABELS.get(key, key.replace("_", " ").capitalize())

    def load_data(self, data: list[tuple]) -> None:
        """
        Loads data into the table using the entity configuration.
        
        Args:
            data: List of tuples with the data to display
        """
        t = self.tableWidget
        t.setRowCount(len(data))
        for r, row in enumerate(data):
            for c in range(self.config.column_count):
                value = row[c] if c < len(row) else ""
                if isinstance(value, bool):
                    value = "Sí" if value else "No"
                t.setItem(r, c, ui.cell(value, mono_font=(c == 0), color=theme.MUTED if c == 0 else None))
        if data:
            t.selectRow(0)
    
    # Legacy method for compatibility
    def load_materials(self, materials: list) -> None:
        """Legacy method. Use load_data() instead."""
        self.load_data(materials)

    def get_selected_item(self) -> dict | None:
        """
        Gets the selected item from the table as a dictionary.
        Keys are generated dynamically based on column headers.
        
        Returns:
            Dictionary with selected item data, or None if no selection
        """
        current_row = self.tableWidget.currentRow()

        if current_row == -1:
            return None 
        
        # Extract data dynamically based on column_count
        item_data = {}
        for col in range(self.config.column_count):
            cell = self.tableWidget.item(current_row, col)
            if cell:
                # Use header as key (convert to snake_case)
                header = self.config.column_headers[col].lower().replace(" ", "_").replace("ó", "o").replace("í", "i")
                item_data[header] = cell.text()
        
        return item_data
    
    # Legacy method for compatibility
    def get_selected_material(self) -> dict | None:
        """Legacy method. Use get_selected_item() instead."""
        return self.get_selected_item()
        
    def get_button_box(self):
         return self.buttonBox
    
    def on_search_text_changed(self, text: str) -> None:
        self.search_text_changed.emit(text)

    def get_item_from_row(self, row: int) -> dict | None:
        """
        Gets item data from a specific row.
        
        Args:
            row: Row index
        
        Returns:
            Dictionary with item data, or None if row is invalid
        """
        # Validate row index
        if row < 0 or row >= self.tableWidget.rowCount():
            return None 
        
        # Validate all columns have data
        if not all(self.tableWidget.item(row, col) for col in range(self.config.column_count)):
            return None
        
        # Extract data from the row
        item_data = {}
        for col in range(self.config.column_count):
            cell = self.tableWidget.item(row, col)
            if cell:
                # Use header as key (convert to snake_case)
                header = self.config.column_headers[col].lower().replace(" ", "_").replace("ó", "o").replace("í", "i")
                item_data[header] = cell.text()
        
        return item_data
    
    # Legacy method for compatibility
    def get_material_from_row(self, row: int) -> dict | None:
        """Legacy method. Use get_item_from_row() instead."""
        return self.get_item_from_row(row)
        
    def _on_item_double_clicked(self, row: int, column: int) -> None:
        """
        Handler for double-click on a table cell.
        Emits both signals (generic and legacy) for compatibility.
        """
        self.item_double_clicked.emit(row, column)
        self.material_double_clicked.emit(row, column)  # Legacy compatibility
    