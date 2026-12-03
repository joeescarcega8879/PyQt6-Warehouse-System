from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView


class FormatComponents:
    """A utility class for formatting UI components."""

    @staticmethod
    def format_qtablewidget(qtable_widget: QTableWidget, headers: list[str], lst_data: list[tuple]) -> None:
        """
        Format a QTableWidget with headers and data (theme handles colors and fonts).

        :param qtable_widget: The QTableWidget to format.
        :param headers: A list of header strings.
        :param lst_data: A list of tuples containing the data for each row.
        :raises ValueError: If data rows don't match the number of headers.
        """
        num_cols = len(headers)
        num_rows = len(lst_data)

        if lst_data and any(len(row) != num_cols for row in lst_data):
            raise ValueError(f"All data rows must have {num_cols} columns to match headers")

        qtable_widget.setColumnCount(num_cols)
        qtable_widget.setRowCount(num_rows)
        qtable_widget.setHorizontalHeaderLabels([str(h).upper() for h in headers])

        qtable_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        qtable_widget.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        qtable_widget.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        qtable_widget.verticalHeader().hide()
        qtable_widget.verticalHeader().setDefaultSectionSize(44)
        qtable_widget.setShowGrid(False)
        qtable_widget.setAlternatingRowColors(False)
        header = qtable_widget.horizontalHeader()
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        for row in range(num_rows):
            for column in range(num_cols):
                value = lst_data[row][column]
                item = QTableWidgetItem("" if value is None else str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                qtable_widget.setItem(row, column, item)

        for column in range(num_cols):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
