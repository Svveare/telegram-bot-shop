from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def categories_kb(categories: list[dict]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=c["title"], callback_data=f"cat:{c['slug']}")]
        for c in categories
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_nav_kb(slug: str, index: int, total: int, product_id: int) -> InlineKeyboardMarkup:
    prev_i = (index - 1) % total
    next_i = (index + 1) % total
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="◀️", callback_data=f"nav:{slug}:{prev_i}"),
                InlineKeyboardButton(text="🛒 В корзину", callback_data=f"buy:{product_id}"),
                InlineKeyboardButton(text="▶️", callback_data=f"nav:{slug}:{next_i}"),
            ],
            [
                InlineKeyboardButton(text="➖", callback_data=f"qty:{product_id}:-"),
                InlineKeyboardButton(text="➕", callback_data=f"qty:{product_id}:+"),
            ],
            [InlineKeyboardButton(text="🔙 К категориям", callback_data="back_cats")],
        ]
    )


def admin_root_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📦 Новый товар", callback_data="adm:add_product")],
            [InlineKeyboardButton(text="📝 Список товаров", callback_data="adm:list_products")],
            [InlineKeyboardButton(text="🎯 Акции", callback_data="adm:promos")],
            [InlineKeyboardButton(text="📊 Выгрузить ID товаров", callback_data="adm:dump_ids")],
        ]
    )


def cancel_inline_kb(cb_data: str = "adm:cancel") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="◀️ Отмена", callback_data=cb_data)]]
    )


def category_pick_kb(slugs_and_titles: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=title, callback_data=f"apcat:{slug}")] for slug, title in slugs_and_titles
    ]
    rows.append([InlineKeyboardButton(text="◀️ Отмена", callback_data="adm:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def products_mini_pick_kb(rows: list[dict], *, data_prefix: str, back_cd: str) -> InlineKeyboardMarkup:
    inline = []
    for r in rows:
        pid = int(r["id"])
        nm = str(r["name"])[:48]
        inline.append(
            [InlineKeyboardButton(text=f"{pid}: {nm}", callback_data=f"{data_prefix}:{pid}")]
        )
    inline.append([InlineKeyboardButton(text="◀️ Назад", callback_data=back_cd)])
    return InlineKeyboardMarkup(inline_keyboard=inline)


def products_pick_kb(rows: list[dict]) -> InlineKeyboardMarkup:
    return products_mini_pick_kb(rows, data_prefix="apick", back_cd="adm:back_admin")


def product_edit_kb(product_id: int) -> InlineKeyboardMarkup:
    pid = product_id
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Изменить название", callback_data=f"efd:{pid}:name")],
            [InlineKeyboardButton(text="Изменить описание", callback_data=f"efd:{pid}:desc")],
            [
                InlineKeyboardButton(
                    text="Изменить цену",
                    callback_data=f"efd:{pid}:price",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Изменить старую цену (−)",
                    callback_data=f"efd:{pid}:oldp",
                )
            ],
            [InlineKeyboardButton(text="📷 Новое фото", callback_data=f"efd:{pid}:photo")],
            [InlineKeyboardButton(text="🚫 Архив/восстановление", callback_data=f"efd:{pid}:tog")],
            [InlineKeyboardButton(text="🗑 Удалить навсегда", callback_data=f"efd:{pid}:del")],
            [InlineKeyboardButton(text="◀️ К списку", callback_data="adm:list_products")],
        ]
    )


def promos_root_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📣 Баннер в каталоге", callback_data="prm:banner")],
            [InlineKeyboardButton(text="🎁 2=1 (BOGO)", callback_data="prm:bogo")],
            [InlineKeyboardButton(text="📉 Скидка % на товар", callback_data="prm:pct")],
            [InlineKeyboardButton(text="📋 Все акции", callback_data="prm:list")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="adm:back_admin")],
        ]
    )


def promotions_list_kb(promos: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for pr in promos:
        pid = pr["id"]
        label = pr["promo_type"] + " · "
        label += str(pr["title"])[:40]
        rows.append([InlineKeyboardButton(text=label[:60], callback_data=f"prmrow:{pid}")])
    rows.append([InlineKeyboardButton(text="◀️ Назад", callback_data="adm:promos")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def promo_action_kb(prid: int, *, is_active: bool) -> InlineKeyboardMarkup:
    toggle_text = "⏸ Скрыть акцию" if is_active else "▶️ Включить акцию"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=toggle_text, callback_data=f"prmt:{prid}")],
            [
                InlineKeyboardButton(
                    text="🗑 Удалить",
                    callback_data=f"prmdel:{prid}",
                )
            ],
            [InlineKeyboardButton(text="◀️ К списку", callback_data="prm:list")],
        ]
    )
