"""Build chart images for the bot."""

from decimal import Decimal
from io import BytesIO

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


def expenses_pie_chart(by_category: list[tuple[str, Decimal]]) -> bytes:
    """Return a PNG pie chart of expenses by category."""
    labels = [category for category, _ in by_category]
    values = [float(total) for _, total in by_category]

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.pie(values, labels=labels, autopct="%1.0f%%", startangle=90)
    ax.set_title("הוצאות החודש לפי קטגוריה")
    ax.axis("equal")

    buffer = BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()
