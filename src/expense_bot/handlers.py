"""Telegram message and button handlers for the bot."""

from decimal import Decimal

from aiogram import Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

from expense_bot.charts import expenses_pie_chart
from expense_bot.db import session_factory
from expense_bot.parsers import split_name_and_amount
from expense_bot.repositories import (
    create_invite_code,
    delete_transaction,
    find_category,
    get_or_create_account,
    join_account,
    month_summary,
    recent_transactions,
    save_with_category,
)

dp = Dispatcher()

pending: dict[tuple[int, int], tuple[str, Decimal, str]] = {}
awaiting_custom: dict[int, tuple[str, Decimal, str]] = {}

CATEGORIES = ["אוכל", "תחבורה", "קניות", "אחר"]

HELP_BUTTON = "עזרה"

WELCOME_TEXT = (
    "היי! 👋 אני כאן כדי לעזור לך לדעת לאן הכסף הולך.\n"
    "\n"
    "למטה יש כפתורים קבועים: סיכום, גרף, אחרונות, טעות ועזרה.\n"
    "עכשיו נעשה סיור קצר, צעד אחרי צעד 👇"
)

TOUR_STEPS = [
    (
        "צעד 1 מתוך 6: הוספת הוצאה או הכנסה 💸\n"
        "\n"
        "כותבים: הוצאה או הכנסה, אחר כך שם, ואז סכום.\n"
        "\n"
        "לדוגמה:\n"
        "הוצאה קפה 15\n"
        "הכנסה משכורת 8000\n"
        "\n"
        "בהוצאה חדשה תתבקש לבחור קטגוריה. "
        "בלחיצה על אחר אפשר לכתוב קטגוריה משלך. "
        "בפעם הבאה אזכור אותה לבד."
    ),
    (
        "צעד 2 מתוך 6: סיכום 📊\n"
        "\n"
        "לוחצים על הכפתור סיכום (או כותבים סיכום).\n"
        "תקבל את סך ההוצאות וההכנסות של החודש, "
        "וכמה הוצאת בכל קטגוריה."
    ),
    (
        "צעד 3 מתוך 6: גרף 🥧\n"
        "\n"
        "לוחצים על הכפתור גרף.\n"
        "תקבל תמונה של עוגה שמראה איך ההוצאות של החודש "
        "מתחלקות בין הקטגוריות, עם אחוזים."
    ),
    (
        "צעד 4 מתוך 6: אחרונות 🧾\n"
        "\n"
        "לוחצים על הכפתור אחרונות.\n"
        "תראה את 10 התנועות האחרונות. "
        "לחיצה על תנועה מוחקת אותה."
    ),
    (
        "צעד 5 מתוך 6: טעות ↩️\n"
        "\n"
        "התבלבלת בהוצאה האחרונה? לוחצים על טעות.\n"
        "התנועה האחרונה נמחקת, ואז פשוט כותבים אותה שוב נכון."
    ),
    (
        "צעד 6 מתוך 6: חשבון משותף 👫\n"
        "\n"
        "רוצים לנהל הוצאות יחד? כותבים:\n"
        "ליצור חשבון משותף\n"
        "\n"
        "תקבל קוד. השותף כותב לבוט:\n"
        "להצטרף עם הקוד\n"
    ),
]

TOUR_DONE_TEXT = (
    "סיימנו את הסיור ✅\n"
    "\n"
    "הכפתורים מחכים לך למטה. "
    "בכל רגע אפשר ללחוץ על עזרה כדי לראות את הסיור שוב."
)


def main_keyboard() -> ReplyKeyboardMarkup:
    """Return the persistent keyboard with the main buttons."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="סיכום"),
                KeyboardButton(text="גרף"),
                KeyboardButton(text="אחרונות"),
                KeyboardButton(text="טעות"),
            ],
            [KeyboardButton(text=HELP_BUTTON)],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def tour_keyboard(step: int) -> InlineKeyboardMarkup:
    """Return the back/next buttons for a tour step."""
    buttons = []
    if step > 0:
        buttons.append(
            InlineKeyboardButton(text="⬅️ הקודם", callback_data=f"tour:{step - 1}")
        )
    if step < len(TOUR_STEPS) - 1:
        buttons.append(
            InlineKeyboardButton(text="הבא ➡️", callback_data=f"tour:{step + 1}")
        )
    else:
        buttons.append(InlineKeyboardButton(text="סיום ✅", callback_data="tour:done"))
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def category_keyboard() -> InlineKeyboardMarkup:
    """Return inline buttons for choosing a category."""
    buttons = [
        InlineKeyboardButton(text=c, callback_data=f"cat:{c}") for c in CATEGORIES
    ]
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def confirmation_text(kind: str, name: str, price: Decimal) -> str:
    """Return the message that confirms a saved transaction."""
    label = "הוצאה" if kind == "expense" else "הכנסה"
    return f"נוספה {label}: {name} בסכום של {price}"


async def save_transaction(message: Message, text: str, kind: str) -> None:
    """Parse the text and save it, asking for a category if unknown."""
    awaiting_custom.pop(message.from_user.id, None)
    if len(text.split()) < 2:
        await message.answer("חסר שם או סכום, בדוק את ההודעה שוב\n")
        return
    result = split_name_and_amount(text)
    if result is None:
        await message.answer("לא הצלחתי לקרוא את הסכום\n")
        return
    name, price = result
    if not price.is_finite() or price <= 0:
        await message.answer("הסכום חייב להיות מספר גדול מאפס\n")
        return

    category = "הכנסה"
    if kind == "expense":
        async with session_factory() as session:
            account = await get_or_create_account(session, message.from_user.id)
            found = await find_category(session, account.user_id, name)
            await session.commit()
        if found is None:
            sent = await message.answer(
                f"איזו קטגוריה ל-{name}?", reply_markup=category_keyboard()
            )
            pending[(message.chat.id, sent.message_id)] = (name, price, kind)
            return
        category = found

    await save_with_category(message.from_user.id, name, price, kind, category)
    await message.answer(confirmation_text(kind, name, price))


@dp.callback_query(F.data.startswith("cat:"))
async def category_chosen(callback: CallbackQuery) -> None:
    """Save the pending expense with the chosen category."""
    if callback.message is None or callback.data is None:
        await callback.answer()
        return
    category = callback.data.removeprefix("cat:")
    key = (callback.message.chat.id, callback.message.message_id)
    item = pending.pop(key, None)
    if item is None:
        await callback.answer("הבקשה פגה, שלח את ההוצאה שוב", show_alert=True)
        return
    name, price, kind = item
    if category == "אחר":
        awaiting_custom[callback.from_user.id] = item
        await callback.message.edit_text(f"כתוב את שם הקטגוריה ל-{name}:")
        await callback.answer()
        return
    await save_with_category(
        callback.from_user.id, name, price, kind, category, remember=True
    )
    await callback.message.edit_text(confirmation_text(kind, name, price))
    await callback.answer()


@dp.message(CommandStart())
async def handle_start(message: Message) -> None:
    """Send the welcome message and start the tour."""
    await message.answer(WELCOME_TEXT, reply_markup=main_keyboard())
    await message.answer(TOUR_STEPS[0], reply_markup=tour_keyboard(0))


@dp.message(Command("help"))
@dp.message(F.text == HELP_BUTTON)
async def handle_help(message: Message) -> None:
    """Show the tour again from the first step."""
    await message.answer(TOUR_STEPS[0], reply_markup=tour_keyboard(0))


@dp.callback_query(F.data.startswith("tour:"))
async def tour_step(callback: CallbackQuery) -> None:
    """Move the tour to another step or finish it."""
    if callback.message is None or callback.data is None:
        await callback.answer()
        return
    value = callback.data.removeprefix("tour:")
    if value == "done":
        await callback.message.edit_text(TOUR_DONE_TEXT)
        await callback.message.answer("בהצלחה! 🙂", reply_markup=main_keyboard())
        await callback.answer()
        return
    step = int(value)
    if not 0 <= step < len(TOUR_STEPS):
        await callback.answer()
        return
    await callback.message.edit_text(TOUR_STEPS[step], reply_markup=tour_keyboard(step))
    await callback.answer()


@dp.message(F.text.startswith("הוצאה "))
async def expense_text_handler(message: Message) -> None:
    """Save an expense written as free text."""
    await save_transaction(message, message.text.removeprefix("הוצאה "), "expense")


@dp.message(F.text.startswith("הכנסה "))
async def income_text_handler(message: Message) -> None:
    """Save an income written as free text."""
    await save_transaction(message, message.text.removeprefix("הכנסה "), "income")


@dp.message(F.text == "ליצור חשבון משותף")
async def create_shared_account(message: Message) -> None:
    """Send the invite code for sharing the account."""
    code = await create_invite_code(message.from_user.id)
    await message.answer(
        f"החשבון המשותף מוכן! 🎉\nהקוד להצטרפות: {code}\n"
        f"שלח אותו לבן/בת הזוג, והם יכתבו לבוט: להצטרף {code}"
    )


@dp.message(F.text.startswith("להצטרף"))
async def join_shared_account(message: Message) -> None:
    """Join a shared account with an invite code."""
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("צריך לכתוב: להצטרף ואז הקוד, למשל: להצטרף 4821")
        return
    joined = await join_account(message.from_user.id, parts[1])
    if joined:
        await message.answer("הצטרפת לחשבון המשותף ✅")
    else:
        await message.answer("הקוד לא נמצא. בדוק אותו ונסה שוב.")


@dp.message(F.text == "סיכום")
async def summary_handler(message: Message) -> None:
    """Send the month summary."""
    expenses, income, by_category = await month_summary(message.from_user.id)
    lines = [
        "סיכום החודש:",
        f"הוצאות: {expenses:,.2f}",
        f"הכנסות: {income:,.2f}",
    ]
    if by_category:
        lines.append("")
        lines.append("לפי קטגוריה:")
        lines.extend(f"{category}: {total:,.2f}" for category, total in by_category)
    await message.answer("\n".join(lines))


@dp.message(F.text == "גרף")
async def chart_handler(message: Message) -> None:
    """Send a pie chart of this month's expenses."""
    _, _, by_category = await month_summary(message.from_user.id)
    if not by_category:
        await message.answer("אין הוצאות החודש")
        return
    image = expenses_pie_chart(by_category)
    await message.answer_photo(BufferedInputFile(image, filename="chart.png"))


def recent_keyboard(
    rows: list[tuple[int, str | None, Decimal, str]],
) -> InlineKeyboardMarkup:
    """Return one delete button per recent transaction."""
    buttons = []
    for transaction_id, note, amount, kind in rows:
        sign = "-" if kind == "expense" else "+"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"🗑 {note or ''} {sign}{amount:,.2f}",
                    callback_data=f"del:{transaction_id}",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@dp.message(F.text == "אחרונות")
async def recent_handler(message: Message) -> None:
    """Send the latest transactions with delete buttons."""
    rows = await recent_transactions(message.from_user.id)
    if not rows:
        await message.answer("אין עדיין תנועות")
        return
    await message.answer(
        "התנועות האחרונות (לחיצה מוחקת):", reply_markup=recent_keyboard(rows)
    )


@dp.callback_query(F.data.startswith("del:"))
async def delete_chosen(callback: CallbackQuery) -> None:
    """Delete the chosen transaction and refresh the list."""
    if callback.message is None or callback.data is None:
        await callback.answer()
        return
    transaction_id = int(callback.data.removeprefix("del:"))
    deleted = await delete_transaction(callback.from_user.id, transaction_id)
    if not deleted:
        await callback.answer("התנועה לא נמצאה", show_alert=True)
        return
    rows = await recent_transactions(callback.from_user.id)
    if rows:
        await callback.message.edit_reply_markup(reply_markup=recent_keyboard(rows))
    else:
        await callback.message.edit_text("אין עדיין תנועות")
    await callback.answer("נמחק")


@dp.message(F.text == "טעות")
async def undo_last_handler(message: Message) -> None:
    """Delete the latest transaction and ask to enter it again."""
    rows = await recent_transactions(message.from_user.id, limit=1)
    if not rows:
        await message.answer("אין מה למחוק")
        return
    await delete_transaction(message.from_user.id, rows[0][0])
    await message.answer("תכניס בבקשה שוב את ההוצאה האחרונה")


@dp.message(F.text)
async def custom_category_handler(message: Message) -> None:
    """Save the pending expense with a typed custom category."""
    item = awaiting_custom.pop(message.from_user.id, None)
    if item is None:
        return
    name, price, kind = item
    category = message.text.strip()
    if not category:
        awaiting_custom[message.from_user.id] = item
        await message.answer("שם הקטגוריה ריק, כתוב אותו שוב")
        return
    await save_with_category(
        message.from_user.id, name, price, kind, category, remember=True
    )
    await message.answer(confirmation_text(kind, name, price))
