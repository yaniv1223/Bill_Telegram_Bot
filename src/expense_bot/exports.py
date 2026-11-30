"""Build Excel files for the bot."""

from datetime import datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

HEADERS = ["תאריך", "סוג", "קטגוריה", "סכום", "הערה"]
KIND_LABELS = {"expense": "הוצאה", "income": "הכנסה"}
COLUMN_WIDTHS = {"A": 18, "B": 10, "C": 16, "D": 12, "E": 30}


def transactions_workbook(
    rows: list[tuple[datetime, str, str, Decimal, str | None]],
) -> bytes:
    """Return an .xlsx file with a header row and one row per transaction."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "תנועות"
    sheet.sheet_view.rightToLeft = True

    sheet.append(HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)

    for created_at, kind, category, amount, note in rows:
        sheet.append(
            [
                created_at.replace(tzinfo=None),
                KIND_LABELS.get(kind, kind),
                category,
                amount,
                note or "",
            ]
        )
        sheet.cell(row=sheet.max_row, column=1).number_format = "dd/mm/yyyy hh:mm"
        sheet.cell(row=sheet.max_row, column=4).number_format = "#,##0.00"

    for column, width in COLUMN_WIDTHS.items():
        sheet.column_dimensions[column].width = width

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
