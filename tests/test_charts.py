from decimal import Decimal

from expense_bot.charts import expenses_pie_chart

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def test_chart_is_png():
    image = expenses_pie_chart([("אוכל", Decimal(450)), ("תחבורה", Decimal(120))])
    assert image.startswith(PNG_SIGNATURE)


def test_chart_with_one_category():
    image = expenses_pie_chart([("קניות", Decimal("99.90"))])
    assert image.startswith(PNG_SIGNATURE)
    assert len(image) > 1000
