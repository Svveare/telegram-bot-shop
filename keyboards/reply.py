from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


def reply_kb_main(*, admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text="🛍️ Товары"), KeyboardButton(text="🧺 Корзина")],
        [KeyboardButton(text="💬 Поддержка"), KeyboardButton(text="ℹ️ О нас")],
    ]
    if admin:
        rows.append([KeyboardButton(text="⚙️ Админка")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


# Обратная совместимость
reply_kb_start = reply_kb_main(admin=False)
