from __future__ import annotations

from aiogram import Bot, Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_IDS
from database import storage
from keyboards.inline import (
    admin_root_kb,
    cancel_inline_kb,
    category_pick_kb,
    product_edit_kb,
    products_mini_pick_kb,
    products_pick_kb,
    promo_action_kb,
    promos_root_kb,
    promotions_list_kb,
)
from keyboards.reply import reply_kb_main
from states.admin_states import (
    AdminProductStates,
    EditField,
    EditProductPhotoState,
    PromoBannerStates,
    PromoBogoStates,
    PromoPercentStates,
)
from utils.formatting import esc, money

router = Router(name="admin")


def _format_manage_product(pid: int, p: dict) -> str:
    oldp = p.get("old_price")
    old_line = ""
    if oldp is not None:
        old_line = f"\n<code>стар.</code> <s>{esc(money(float(oldp)))}</s>"
    hidden = ""
    if not int(p["is_active"]):
        hidden = "\n⚠️ <i>Не в каталоге (архив)</i>"
    return (
        f"📦 <b>{esc(str(p['name']))}</b>\n<code>id:</code> <code>{pid}</code>\n"
        f"{esc(str(p.get('description') or '')).strip()}"
        f"{hidden}\n\n"
        f"💵 <b>{esc(money(float(p['price'])))}</b>{old_line}"
    ).strip()


async def _show_manage_product(bot: Bot, base_message: Message, pid: int, p: dict) -> None:
    text = _format_manage_product(pid, p)
    try:
        await base_message.edit_text(text, reply_markup=product_edit_kb(pid), parse_mode="HTML")
    except Exception:
        await bot.send_message(base_message.chat.id, text, reply_markup=product_edit_kb(pid), parse_mode="HTML")


def _is_admin(uid: int | None) -> bool:
    return bool(uid is not None and ADMIN_IDS and uid in ADMIN_IDS)


async def _safe_edit_notice(cb: CallbackQuery, bot: Bot, text: str, **kw) -> None:
    try:
        await cb.message.edit_text(text, **kw)
    except Exception:
        await bot.send_message(cb.message.chat.id, text, **kw)


async def admin_prompt_root(cb: CallbackQuery, bot: Bot) -> None:
    await _safe_edit_notice(
        cb,
        bot,
        "⚙️ <b>Панель администратора</b>\nВыберите действие 👇",
        parse_mode="HTML",
        reply_markup=admin_root_kb(),
    )


# --- callbacks: root ---


@router.callback_query(F.data == "adm:cancel")
async def adm_cancel(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer("Нет доступа.", show_alert=True)
        return
    await cb.answer()
    await state.clear()
    await admin_prompt_root(cb, bot)


@router.callback_query(F.data == "adm:back_admin")
async def adm_back_root(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    await state.clear()
    await admin_prompt_root(cb, bot)


@router.callback_query(F.data == "adm:add_product")
async def adm_add_product(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer("Нет доступа.", show_alert=True)
        return
    await cb.answer()
    await state.clear()

    cats = await storage.list_categories()
    if not cats:
        await bot.send_message(cb.message.chat.id, "❌ Нет категорий. Добавьте их в data/catalog.json.")
        return

    pairs = [(str(c["slug"]), str(c["title"])) for c in cats]

    await cb.message.answer(
        "📦 <b>Новый товар</b>\nШаг 1/5 — выберите категорию:",
        reply_markup=category_pick_kb(pairs),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("apcat:"))
async def adm_pick_category_for_new(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer("Нет доступа.", show_alert=True)
        return
    slug = cb.data.split(":", 1)[1]
    cat = await storage.get_category_by_slug(slug)
    if not cat:
        await cb.answer("Не найдено", show_alert=True)
        return
    await cb.answer()
    await state.clear()
    await state.update_data(new_cat_id=int(cat["id"]))
    await state.set_state(AdminProductStates.name)
    chat_id = cb.message.chat.id
    try:
        await cb.message.delete()
    except Exception:
        pass
    await bot.send_message(
        chat_id,
        "Шаг 2/5 — <b>название товара</b> (до 128 символов):",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(AdminProductStates.name, F.text)
async def adm_new_name(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    nm = message.text.strip()
    if len(nm) < 2 or len(nm) > 128:
        await message.answer("❌ 2–128 символов, попробуйте ещё раз.")
        return
    await state.update_data(new_name=nm)
    await state.set_state(AdminProductStates.description)
    await message.answer(
        "Шаг 3/5 — <b>краткое описание</b> (до 350 символов):",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(AdminProductStates.description, F.text)
async def adm_new_desc(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    d = message.text.strip()
    if len(d) > 350:
        await message.answer("❌ Слишком длинно. До 350 символов.")
        return
    await state.update_data(new_desc=d)
    await state.set_state(AdminProductStates.price)
    await message.answer(
        "Шаг 4/5 — <b>текущая цена</b> (число, например 5.99):",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


def _parse_float(raw: str) -> float | None:
    try:
        v = float(raw.replace(",", "."))
    except ValueError:
        return None
    if v <= 0 or v > 1_000_000:
        return None
    return v


@router.message(AdminProductStates.price, F.text)
async def adm_new_price(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    p = _parse_float(message.text.strip())
    if p is None:
        await message.answer("❌ Введите положительное число цены.")
        return
    await state.update_data(new_price=p)
    await state.set_state(AdminProductStates.old_price)
    await message.answer(
        "Шаг 5a/5 — <b>старую цену для скидки</b>\nЧтобы её не было — напишите <code>нет</code>. Пример акции с зачёркнутой ценой: старая 7, актуальная 5.",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(AdminProductStates.old_price, F.text)
async def adm_new_old_price(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    t = message.text.strip().lower()
    old_raw: float | None
    if t in {"нет", "-", "no", "ничего"}:
        old_raw = None
    else:
        old_raw = _parse_float(message.text.strip())
        data = await state.get_data()
        price = float(data["new_price"])
        if old_raw is None:
            await message.answer("❌ Не удалось понять число. Повторите или напишите <code>нет</code>", parse_mode="HTML")
            return
        if old_raw <= price:
            await message.answer("❌ Старая цена должна быть больше новой.")
            return

    await state.update_data(new_old_price=old_raw)
    await state.set_state(AdminProductStates.photo)
    await message.answer(
        "Финальный шаг — отправьте <b>обложку</b> (одно фото). Можно сделать камерой в Telegram 📷",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(AdminProductStates.photo, F.photo)
async def adm_new_photo(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    data = await state.get_data()

    fid = message.photo[-1].file_id
    pid_inserted = await storage.insert_product(
        int(data["new_cat_id"]),
        str(data["new_name"]),
        str(data["new_desc"]),
        float(data["new_price"]),
        data.get("new_old_price"),
        fid,
        None,
        sort_order=0,
        is_active=1,
    )

    await message.answer(
        f"✅ Товар <b>{esc(str(data['new_name']))}</b> создан (id=<code>{pid_inserted}</code>).",
        parse_mode="HTML",
        reply_markup=reply_kb_main(admin=True),
    )
    await message.answer(
        "Можно добавить ещё товар через меню «📦 Новый товар».",
        reply_markup=admin_root_kb(),
    )

    await state.clear()


@router.callback_query(F.data == "adm:list_products")
async def adm_list_products(cb: CallbackQuery, bot: Bot) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    rows_all = await storage.list_products_admin()
    rows = rows_all[:40]
    lines = []
    for r in rows:
        badge = "" if int(r["is_active"]) else " (архив)"
        lines.append(
            f"<code>{r['id']:>3}</code> · {esc(str(r['category_title']))}: "
            f"<b>{esc(str(r['name']))}</b>{badge} — <b>{esc(money(float(r['price'])))}</b>"
        )
    txt = (
        "<b>Ваши товары</b> (первые 40 строк)\n"
        + ("\n".join(lines) if lines else "Товаров нет.")
        + "\n\nНажмите позицию в клавиатуре ниже для правок 👇"
    )
    try:
        await cb.message.edit_text(txt, reply_markup=products_pick_kb(rows), parse_mode="HTML")
    except Exception:
        await bot.send_message(cb.message.chat.id, txt, reply_markup=products_pick_kb(rows), parse_mode="HTML")


@router.callback_query(F.data.startswith("apick:"))
async def adm_pick_manage_product(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    pid = int(cb.data.split(":", 1)[1])
    p = await storage.get_product(pid)
    await cb.answer()
    if not p:
        await bot.send_message(cb.message.chat.id, "Не найдено.")
        await state.clear()
        return

    await _show_manage_product(bot, cb.message, pid, p)
    await state.clear()


def _efx_split(data: str) -> tuple[int, str]:
    # efd:12:name
    _, pid_raw, field = data.split(":", 2)
    return int(pid_raw), field


@router.callback_query(F.data.startswith("efd:"))
async def adm_edit_buttons(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    pid, field = _efx_split(cb.data)
    p = await storage.get_product(pid)
    await cb.answer()
    if not p:
        await bot.send_message(cb.message.chat.id, "Товар недоступен.")
        await state.clear()
        return

    if field == "del":
        await storage.delete_product(pid)
        try:
            await cb.message.edit_text(f"✅ Товар #{pid} удалён.", reply_markup=admin_root_kb(), parse_mode="HTML")
        except Exception:
            await bot.send_message(cb.message.chat.id, f"✅ Товар #{pid} удалён.", reply_markup=admin_root_kb())
        await state.clear()
        return

    if field == "tog":
        new_val = 0 if int(p["is_active"]) else 1
        await storage.update_product(pid, is_active=new_val)
        refreshed = await storage.get_product(pid)
        if refreshed:
            await _show_manage_product(bot, cb.message, pid, refreshed)
        await state.clear()
        return

    if field == "photo":
        await state.clear()
        await state.update_data(edit_pid=pid)
        await state.set_state(EditProductPhotoState.wait_photo)
        await cb.message.answer(
            "Отправьте новое фото для обложки (одно сообщение):",
            reply_markup=cancel_inline_kb(),
        )
        return

    prompt = ""
    if field == "name":
        prompt = "Новое <b>название</b>:"
    elif field == "desc":
        prompt = "Новое <b>описание</b>:"
    elif field == "price":
        prompt = "Новая <b>цена</b> (число):"
    elif field == "oldp":
        prompt = (
            "Новая <b>старая цена</b> или <code>нет</code> чтобы убрать зачёркнутое значение:"
        )
    else:
        await bot.send_message(cb.message.chat.id, "Неизвестное поле.")
        return

    await state.clear()
    await state.update_data(edit_pid=pid, edit_field=field)
    await state.set_state(EditField.awaiting)
    await bot.send_message(cb.message.chat.id, prompt, parse_mode="HTML", reply_markup=cancel_inline_kb())


@router.message(EditField.awaiting, F.text)
async def adm_edit_save_text(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    data = await state.get_data()
    pid = int(data["edit_pid"])
    field = str(data["edit_field"])
    text = message.text.strip()

    if field == "name":
        if len(text) < 2 or len(text) > 128:
            await message.answer("❌ 2–128 символов.")
            return
        await storage.update_product(pid, name=text)
    elif field == "desc":
        if len(text) > 350:
            await message.answer("❌ Слишком длинное описание.")
            return
        await storage.update_product(pid, description=text)
    elif field == "price":
        v = _parse_float(text)
        if v is None:
            await message.answer("❌ Нужно положительное число.")
            return
        await storage.update_product(pid, price=v)
        # ensure old_price > price invariant if exists
        p = await storage.get_product(pid)
        oldp = p.get("old_price") if p else None
        if oldp is not None and float(oldp) <= v:
            await storage.update_product(pid, old_price=None)
            await message.answer("ℹ️ Старая цена удалена — она не была больше новой.")
    elif field == "oldp":
        low = text.lower()
        if low in {"нет", "-", "no"}:
            await storage.update_product(pid, old_price=None)
        else:
            v = _parse_float(text)
            p = await storage.get_product(pid)
            price = float(p["price"]) if p else None
            if v is None or price is None:
                await message.answer("❌ Некорректное число.")
                return
            if v <= price:
                await message.answer("❌ Старая цена должна быть больше текущей.")
                return
            await storage.update_product(pid, old_price=v)
    else:
        await message.answer("❌ Поле не поддерживается.")

    await message.answer(f"✅ Товар #{pid} обновлён.", reply_markup=admin_root_kb())
    await state.clear()


@router.message(EditProductPhotoState.wait_photo, F.photo)
async def adm_edit_save_photo(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    data = await state.get_data()
    pid = int(data["edit_pid"])
    fid = message.photo[-1].file_id
    await storage.update_product(pid, photo_file_id=fid)
    await message.answer(f"📷 Обложка товара #{pid} заменена.", reply_markup=admin_root_kb())
    await state.clear()


@router.callback_query(F.data == "adm:promos")
async def adm_promo_root(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    await state.clear()
    await _safe_edit_notice(
        cb,
        bot,
        "🎯 <b>Акции</b>\n\n"
        "<b>Баннер</b> — текст в верхней части каталога.\n"
        "<b>2=1</b> — платите только за указанную часть набора одинакового товара.\n"
        "<b>Скидка %</b> — уменьшает строку в корзине.\n\n"
        "<i>Скидка и BOGO суммируются по формуле: сначала наборная цена, затем процент.</i>",
        parse_mode="HTML",
        reply_markup=promos_root_kb(),
    )


@router.callback_query(F.data == "prm:banner")
async def promo_banner_enter(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    await state.clear()
    await state.set_state(PromoBannerStates.title)
    await cb.message.answer(
        "Заголовок баннера (до 140 символов):",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(PromoBannerStates.title, F.text)
async def promo_banner_title(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    ttl = message.text.strip()
    if len(ttl) < 3 or len(ttl) > 140:
        await message.answer("❌ 3–140 символов.")
        return
    await state.update_data(pb_title=ttl)
    await state.set_state(PromoBannerStates.body)
    await message.answer(
        "Тело баннера (до 500 символов) или отправьте <code>нет</code>.",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(PromoBannerStates.body, F.text)
async def promo_banner_body(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    data = await state.get_data()
    ttl = str(data["pb_title"])
    body_raw = message.text.strip()
    body = None if body_raw.lower() in {"нет", "-", "no"} else body_raw[:500]
    prid = await storage.insert_promotion(ttl, "banner", body=body)

    await message.answer(
        f"✅ Баннер сохранён (id=<code>{prid}</code>).",
        reply_markup=promos_root_kb(),
        parse_mode="HTML",
    )
    await state.clear()


@router.callback_query(F.data == "prm:bogo")
async def promo_bogo_pick(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    rows = [r for r in await storage.list_products_admin() if int(r["is_active"])][:35]
    if not rows:
        await bot.send_message(cb.message.chat.id, "❌ Нет активных товаров.")
        return
    kb = products_mini_pick_kb(rows, data_prefix="bmp", back_cd="adm:promos")
    await bot.send_message(cb.message.chat.id, "Выберите товар для акции формата <b>N по цене M</b>:", reply_markup=kb, parse_mode="HTML")
    await state.clear()


@router.callback_query(F.data.startswith("bmp:"))
async def promo_bogo_pick_done(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    pid = int(cb.data.split(":", 1)[1])
    await cb.answer()
    await state.clear()
    await state.update_data(bogo_pid=pid)
    await state.set_state(PromoBogoStates.title)
    await bot.send_message(
        cb.message.chat.id,
        "Короткий заголовок акции (напр. «2 по цене 1 🎉»):",
        reply_markup=cancel_inline_kb(),
    )


@router.message(PromoBogoStates.title, F.text)
async def promo_bogo_title(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    ttl = message.text.strip()
    if len(ttl) < 3:
        await message.answer("❌ Короткий заголовок не подходит.")
        return
    await state.update_data(bogo_title=ttl)
    await state.set_state(PromoBogoStates.buy_qty)
    await message.answer(
        "Сколько штучек в акционном блоке участвует? Например, для классической «два по цене одного» введите <code>2</code>",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(PromoBogoStates.buy_qty, F.text)
async def promo_bogo_buy(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    if not message.text.isdigit() or int(message.text) < 2:
        await message.answer("❌ Целое число ≥ 2.")
        return
    await state.update_data(bogo_buy=int(message.text))
    await state.set_state(PromoBogoStates.pay_qty)
    await message.answer(
        "За сколько штук из этого набора платите? Для классической схемы введите <code>1</code>",
        parse_mode="HTML",
        reply_markup=cancel_inline_kb(),
    )


@router.message(PromoBogoStates.pay_qty, F.text)
async def promo_bogo_pay(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    if not message.text.isdigit():
        await message.answer("❌ Целое число.")
        return
    pay = int(message.text)
    data = await state.get_data()
    buy = int(data["bogo_buy"])
    pid = int(data["bogo_pid"])
    ttl = str(data["bogo_title"])

    if pay < 1 or pay >= buy:
        await message.answer(
            "❌ «Платите как за …» должно быть меньше размера набора.\n"
            "Примеры: блок 2 → платите 1; блок 3 → платите 2.",
        )
        return

    await storage.insert_promotion(
        ttl,
        "bogo",
        product_id=pid,
        buy_qty=buy,
        pay_qty=pay,
        body=f"Комбо: блок {buy} шт оплачивается как {pay} шт",
    )

    await message.answer("✅ Акция BOGO сохранена.", reply_markup=promos_root_kb())
    await state.clear()


@router.callback_query(F.data == "prm:pct")
async def promo_pct_pick(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    await state.clear()
    rows = [r for r in await storage.list_products_admin() if int(r["is_active"])][:35]
    kb = products_mini_pick_kb(rows, data_prefix="pctm", back_cd="adm:promos")
    await bot.send_message(
        cb.message.chat.id,
        "Выберите товар для скидки в процентах:",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("pctm:"))
async def promo_pct_chosen(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    pid = int(cb.data.split(":", 1)[1])
    await cb.answer()
    await state.clear()
    await state.update_data(pct_pid=pid)
    await state.set_state(PromoPercentStates.percent)
    await bot.send_message(
        cb.message.chat.id,
        "Введите процент без знака, например <code>15</code> за скидку 15%",
        reply_markup=cancel_inline_kb(),
        parse_mode="HTML",
    )


@router.message(PromoPercentStates.percent, F.text)
async def promo_pct_value(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    raw = message.text.replace(",", ".").strip()
    try:
        p = float(raw)
    except ValueError:
        await message.answer("❌ Это должно быть число.")
        return
    if p <= 0 or p >= 90:
        await message.answer("❌ Допустимо 0 < процент < 90.")
        return
    await state.update_data(pct_value=p)
    await state.set_state(PromoPercentStates.title)
    await message.answer(
        "Короткое описание промо для карточки товара (до 140 символов):",
        reply_markup=cancel_inline_kb(),
    )


@router.message(PromoPercentStates.title, F.text)
async def promo_pct_title(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    ttl = message.text.strip()
    data = await state.get_data()
    pid = int(data["pct_pid"])
    pct_val = float(data["pct_value"])
    if len(ttl) < 3:
        await message.answer("❌ Чуть содержательнее 🙂")
        return

    await storage.insert_promotion(
        ttl[:140],
        "percent",
        product_id=pid,
        percent_off=pct_val,
    )

    await message.answer("✅ Процентная скидка сохранена.", reply_markup=promos_root_kb())
    await state.clear()


@router.callback_query(F.data == "prm:list")
async def promo_list(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    await state.clear()
    rows = await storage.list_promotions_admin()

    txt_lines = []
    for r in rows[:20]:
        prod = ""
        if r.get("product_name"):
            prod = f"\n└ товар: {esc(str(r['product_name']))}"
        pct = ""
        if r.get("promo_type") == "percent" and r.get("percent_off") is not None:
            pct = f" −{money(float(r['percent_off']))}%"
        badge = "" if int(r["is_active"]) else " (выключена)"
        body = ""
        if r.get("body"):
            snippet = str(r["body"])[:240]
            body = f"\n└ {esc(snippet)}"
        bogo_bits = ""
        if r["promo_type"] == "bogo" and r.get("buy_qty") and r.get("pay_qty"):
            bogo_bits = f"\n└ блок {r['buy_qty']} → платите как за {r['pay_qty']} шт"
        txt_lines.append(
            f"• [{r['promo_type']}] <b>{esc(str(r['title']))}</b>{pct}{badge}{prod}{body}{bogo_bits}"
        )

    text = "<b>Все промо-кампании:</b>\n\n" + ("\n\n".join(txt_lines) if txt_lines else "(пусто)")
    kb = promotions_list_kb(rows)

    await _safe_edit_notice(cb, bot, text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(F.data.startswith("prmrow:"))
async def promo_row_details(cb: CallbackQuery, bot: Bot) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    pr_id = int(cb.data.split(":", 1)[1])
    rows = await storage.list_promotions_admin()
    row = next((r for r in rows if int(r["id"]) == pr_id), None)
    await cb.answer()
    if not row:
        await bot.send_message(cb.message.chat.id, "Не найдено.")
        return
    extras = ""
    if row.get("buy_qty"):
        extras += f"\nНабор: {row['buy_qty']} платите как за {row.get('pay_qty')}"
    if row.get("percent_off"):
        extras += f"\nСкидка: {money(float(row['percent_off']))}%"
    text = f"<code>id:</code> {row['id']}\n<code>type:</code> {esc(str(row['promo_type']))}\n<b>{esc(str(row['title']))}</b>{extras}"
    kb = promo_action_kb(row["id"], is_active=bool(int(row["is_active"])))
    await _safe_edit_notice(cb, bot, text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(F.data.startswith("prmt:"))
async def promo_toggle(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    pr_id = int(cb.data.split(":", 1)[1])
    rows = await storage.list_promotions_admin()
    row = next((r for r in rows if int(r["id"]) == pr_id), None)
    await cb.answer()
    if not row:
        return

    active = bool(int(row["is_active"]))
    new_active = not active
    await storage.set_promotion_active(pr_id, new_active)

    kb = promo_action_kb(pr_id, is_active=new_active)
    await _safe_edit_notice(cb, bot, f"⚡ Промо #{pr_id}: <b>{'включено' if new_active else 'выключено'}</b>", parse_mode="HTML", reply_markup=kb)


@router.callback_query(F.data.startswith("prmdel:"))
async def promo_delete(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    pr_id = int(cb.data.split(":", 1)[1])
    await storage.delete_promotion(pr_id)
    await cb.answer("Удалено")
    rows = await storage.list_promotions_admin()
    kb = promotions_list_kb(rows)
    txt = "<b>Все промо-кампании:</b>"
    await _safe_edit_notice(cb, bot, txt, parse_mode="HTML", reply_markup=kb)


@router.callback_query(F.data == "adm:dump_ids")
async def adm_dump(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer()
        return
    await cb.answer()
    rows = await storage.list_products_admin()
    text = "<b>Справочник id товаров</b>\n" + "\n".join(f"<code>{r['id']}</code> — {esc(str(r['name']))}" for r in rows[:200])

    await bot.send_message(cb.message.chat.id, text[:3500], parse_mode="HTML")
    await state.clear()
