from expense_bot.handlers import (
    HELP_BUTTON,
    TOUR_STEPS,
    category_keyboard,
    confirmation_text,
    main_keyboard,
    tour_keyboard,
)


def button_texts(markup):
    return [button.text for row in markup.keyboard for button in row]


def inline_data(markup):
    return [button.callback_data for row in markup.inline_keyboard for button in row]


def test_main_keyboard_buttons():
    texts = button_texts(main_keyboard())
    for text in [
        "סיכום",
        "גרף",
        "אחרונות",
        "טעות",
        "תקציב",
        "גרף חודשים",
        "ייצוא",
        HELP_BUTTON,
    ]:
        assert text in texts


def test_tour_steps_numbered():
    total = len(TOUR_STEPS)
    for index, step in enumerate(TOUR_STEPS, start=1):
        assert step.startswith(f"צעד {index} מתוך {total}")


def test_tour_first_step_only_next():
    assert inline_data(tour_keyboard(0)) == ["tour:1"]


def test_tour_middle_step_back_and_next():
    assert inline_data(tour_keyboard(2)) == ["tour:1", "tour:3"]


def test_tour_last_step_done():
    last = len(TOUR_STEPS) - 1
    assert inline_data(tour_keyboard(last)) == [f"tour:{last - 1}", "tour:done"]


def test_category_keyboard():
    assert inline_data(category_keyboard()) == [
        "cat:אוכל",
        "cat:תחבורה",
        "cat:קניות",
        "cat:אחר",
    ]


def test_confirmation_text():
    assert confirmation_text("expense", "קפה", 15) == "נוספה הוצאה: קפה בסכום של 15"
    assert confirmation_text("income", "משכורת", 8000) == (
        "נוספה הכנסה: משכורת בסכום של 8000"
    )
