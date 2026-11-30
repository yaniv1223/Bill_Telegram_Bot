from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from expense_bot.exports import HEADERS, transactions_workbook


def open_sheet(data):
    return load_workbook(BytesIO(data)).active


def test_workbook_is_xlsx_zip():
    assert transactions_workbook([]).startswith(b"PK")


def test_empty_workbook_has_only_headers():
    sheet = open_sheet(transactions_workbook([]))
    assert [cell.value for cell in sheet[1]] == HEADERS
    assert sheet.max_row == 1


def test_workbook_rows():
    rows = [
        (
            datetime(2026, 11, 5, 9, 30, tzinfo=UTC),
            "expense",
            "אוכל",
            Decimal("15.50"),
            "קפה",
        ),
        (
            datetime(2026, 11, 10, 8, 0, tzinfo=UTC),
            "income",
            "הכנסה",
            Decimal(8000),
            None,
        ),
    ]
    sheet = open_sheet(transactions_workbook(rows))
    assert sheet.max_row == 3
    first = [cell.value for cell in sheet[2]]
    assert first == [datetime(2026, 11, 5, 9, 30), "הוצאה", "אוכל", 15.5, "קפה"]
    second = [cell.value for cell in sheet[3]]
    assert second[1] == "הכנסה"
    assert second[3] == 8000
    assert second[4] is None


def test_workbook_is_right_to_left():
    sheet = open_sheet(transactions_workbook([]))
    assert sheet.sheet_view.rightToLeft is True
