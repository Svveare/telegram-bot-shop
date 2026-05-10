from __future__ import annotations

from aiogram import Bot, Router, F
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto

from database import storage
from keyboards.inline import categories_kb, product_nav_kb
from utils.catalog_view import catalog_text_and_categories
from utils.formatting import product_caption

router = Router(name="catalog")


def _split_nav(data: str) -> tuple[str, int]:
    _, slug, ix = data.split(":", 2)
    return slug, int(ix)


async def _maybe_media_payload(product: dict) -> str | FSInputFile:
    if product.get("photo_file_id"):
        return str(product["photo_file_id"])
    path = storage.resolve_photo_absolute(product.get("photo_path"))
    if path is not None:
        return FSInputFile(path)
    raise RuntimeError(f"нет фото для товара #{product['id']}")


async def _send_product_card(
    bot: Bot,
    chat_id: int,
    *,
    slug: str,
    idx: int,
    items: list[dict],
) -> None:
    item = items[idx]
    pid = int(item["id"])
    bogo = await storage.get_bogo_for_product(pid)
    pct = await storage.get_percent_promo_for_product(pid)
    caption = product_caption(item, bogo=bogo, percent=pct)
    kb = product_nav_kb(slug, idx, len(items), pid)
    media = await _maybe_media_payload(item)
    await bot.send_photo(
        chat_id=chat_id,
        photo=media,
        caption=caption,
        parse_mode="HTML",
        reply_markup=kb,
    )


async def _edit_product_card(bot: Bot, cb: CallbackQuery, *, slug: str, idx: int, items: list[dict]) -> None:
    item = items[idx]
    pid = int(item["id"])
    bogo = await storage.get_bogo_for_product(pid)
    pct = await storage.get_percent_promo_for_product(pid)
    caption = product_caption(item, bogo=bogo, percent=pct)
    kb = product_nav_kb(slug, idx, len(items), pid)
    msg = cb.message
    media = await _maybe_media_payload(item)
    media_obj = InputMediaPhoto(media=media, caption=caption, parse_mode="HTML")
    if msg is None:
        return
    await msg.edit_media(media=media_obj, reply_markup=kb)


@router.callback_query(F.data.startswith("cat:"))
async def open_category(callback: CallbackQuery, bot: Bot) -> None:
    slug = callback.data.split(":", 1)[1]
    cat = await storage.get_category_by_slug(slug)
    if not cat:
        await callback.answer("Категория не найдена", show_alert=True)
        return
    items = await storage.list_products_for_category(cat["id"], active_only=True)
    if not items:
        await callback.answer("Пока пусто.", show_alert=True)
        return

    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass

    chat_id = callback.message.chat.id
    await _send_product_card(bot, chat_id, slug=slug, idx=0, items=items)


@router.callback_query(F.data.startswith("nav:"))
async def browse_product_nav(callback: CallbackQuery, bot: Bot) -> None:
    slug, idx = _split_nav(callback.data)
    cat = await storage.get_category_by_slug(slug)
    if not cat:
        await callback.answer("Категория не найдена", show_alert=True)
        return
    items = await storage.list_products_for_category(cat["id"], active_only=True)
    if not items:
        await callback.answer("Пусто", show_alert=True)
        return

    idx %= len(items)

    msg = callback.message
    await callback.answer()
    if msg and msg.photo:
        await _edit_product_card(bot, callback, slug=slug, idx=idx, items=items)
        return

    chat_id = msg.chat.id if msg else callback.from_user.id
    await _send_product_card(bot, chat_id, slug=slug, idx=idx, items=items)


@router.callback_query(F.data.startswith("buy:"))
async def add_one_to_cart(callback: CallbackQuery) -> None:
    pid = int(callback.data.split(":", 1)[1])
    await storage.add_to_cart(callback.from_user.id, pid, qty=1)
    await callback.answer("Добавлено в корзину 🛒")


@router.callback_query(F.data.startswith("qty:"))
async def tweak_qty_quick(callback: CallbackQuery) -> None:
    payload = callback.data.split(":")
    pid = int(payload[1])
    direction = payload[2]
    user_id = callback.from_user.id
    lines = await storage.get_cart_lines(user_id)
    current_qty = next((int(ln["qty"]) for ln in lines if int(ln["product_id"]) == pid), 0)

    if direction == "+":
        await storage.add_to_cart(user_id, pid, qty=1)
        await callback.answer("+1 шт.", show_alert=False)
        return
    if direction == "-":
        if current_qty <= 0:
            await callback.answer("В корзине 0", show_alert=False)
            return
        await storage.set_cart_qty(user_id, pid, max(0, current_qty - 1))
        if current_qty <= 1:
            await callback.answer("Позиция убрана", show_alert=False)
        else:
            await callback.answer("−1 шт.", show_alert=False)
        return

    await callback.answer()


@router.callback_query(F.data == "back_cats")
async def back_to_categories(callback: CallbackQuery, bot: Bot) -> None:
    await callback.answer()
    chat_id = callback.message.chat.id
    try:
        await callback.message.delete()
    except Exception:
        pass
    text, cats = await catalog_text_and_categories()
    await bot.send_message(
        chat_id,
        text,
        reply_markup=categories_kb(cats),
        parse_mode="HTML",
    )
