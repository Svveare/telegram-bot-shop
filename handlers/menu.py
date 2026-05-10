from __future__ import annotations

from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.types import Message

from keyboards.inline import categories_kb
from utils.catalog_view import catalog_text_and_categories

router = Router()


@router.message(StateFilter(None), F.text == "🛍️ Товары")
async def show_products(message: Message) -> None:
    text, cats = await catalog_text_and_categories()
    await message.answer(text, reply_markup=categories_kb(cats), parse_mode="HTML")


@router.message(StateFilter(None), F.text == "🧺 Корзина")
async def show_cart(message: Message) -> None:
    from handlers.cart import render_cart_message

    body, markup = await render_cart_message(message.from_user.id)
    await message.answer(body, parse_mode="HTML", reply_markup=markup)


@router.message(StateFilter(None), F.text == "💬 Поддержка")
async def show_support(message: Message) -> None:
    await message.answer(
        "💬 <b>Поддержка</b>\n\nЕсли нужна помощь по заказу — напишите администратору:\n"
        "👉 @svveare_admin\n\n"
        "⚡ Отвечаем как можно быстрее.",
        parse_mode="HTML",
    )


@router.message(StateFilter(None), F.text == "ℹ️ О нас")
async def show_about(message: Message) -> None:
    await message.answer(
        "ℹ️ <b>SvveareShop</b>\n\nУдобный каталог энергетиков и быстрый заказ через чат.",
        parse_mode="HTML",
    )
