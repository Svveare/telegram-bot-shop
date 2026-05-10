from __future__ import annotations

from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from database import storage
from utils.formatting import esc, cart_subtotal_for_line, money, CURRENCY_SUFFIX

router = Router(name="cart")


async def render_cart_message(user_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    lines_rows = await storage.get_cart_lines(user_id)
    if not lines_rows:
        return ("🛒 <b>Корзина пуста</b>\n\nТапните 🛍️ Товары и добавьте что-нибудь.", None)

    lines_txt: list[str] = []
    grand = 0.0
    for ln in lines_rows:
        pid = int(ln["product_id"])
        qty = int(ln["qty"])
        name = ln["name"]
        price = float(ln["price"])
        row_sum = await cart_subtotal_for_line(pid, price, qty)
        grand += row_sum
        qty_label = f"x{qty}"
        strike_old = ""
        oldp = ln.get("old_price")
        if oldp is not None and float(oldp) > price:
            strike_old = f"<s>{esc(money(float(oldp)))}{CURRENCY_SUFFIX}</s> → "
        line = (
            f"• <b>{esc(str(name))}</b> ({qty_label})\n"
            f"  {strike_old}<b>{esc(money(price))}{CURRENCY_SUFFIX}</b> · "
            f"строкой: <b>{esc(money(row_sum))}{CURRENCY_SUFFIX}</b>"
        )
        lines_txt.append(line)

    text = (
        "🛒 <b>Ваша корзина</b>\n\n"
        + "\n\n".join(lines_txt)
        + "\n\n"
        + "──────────\n"
        + f"Итого: <b>{esc(money(grand))}{CURRENCY_SUFFIX}</b>\n\n"
        + "<i>Оформление — напишите в поддержку или администратору.</i>"
    )
    markup = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🧹 Очистить корзину", callback_data="cartclr")]]
    )
    return text, markup


@router.callback_query(F.data == "cartclr")
async def cart_clear_click(callback: CallbackQuery) -> None:
    await storage.clear_cart(callback.from_user.id)
    await callback.answer("Корзина очищена")
    chat_id = callback.message.chat.id
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.bot.send_message(
        chat_id, "✅ Корзина пуста. Загляните в 🛍️ Товары.", parse_mode="HTML"
    )
