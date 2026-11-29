"""
Export service: repairs as CSV (e-mail export) or XLSX (download).
"""

import csv
from io import BytesIO, StringIO

from openpyxl import Workbook


def _repair_rows(repairs) -> tuple[list[str], list[dict]]:
    """Convert repairs to dicts; columns are the union of all keys in first-seen order."""
    rows = [repair.to_dict() for repair in repairs]
    columns: dict[str, None] = {}
    for row in rows:
        for key in row:
            columns.setdefault(key, None)
    return list(columns), rows


class ExportService:
    """Service for handling data export operations."""

    @staticmethod
    def repairs_to_csv(repairs) -> str:
        """Convert repair records to CSV text (header row + one row per repair)."""
        columns, rows = _repair_rows(repairs)
        buffer = StringIO()
        if columns:
            writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        return buffer.getvalue()

    @staticmethod
    def repairs_to_xlsx(repairs) -> BytesIO:
        """Convert repair records to an XLSX workbook (header row + one row per repair)."""
        columns, rows = _repair_rows(repairs)
        workbook = Workbook()
        sheet = workbook.active
        if columns:
            sheet.append(columns)
            for row in rows:
                sheet.append([row.get(column) for column in columns])
        buffer = BytesIO()
        workbook.save(buffer)
        buffer.seek(0)
        return buffer
