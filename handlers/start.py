from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from config import ADMIN_IDS
from keyboards.inline import admin_root_kb
from keyboards.reply import reply_kb_main

router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    admin = uid in ADMIN_IDS
    await message.answer(
        "👋 <b>SvveareShop</b>\n\nВыберите раздел ниже 👇",
        parse_mode="HTML",
        reply_markup=reply_kb_main(admin=admin),
    )


@router.message(Command("cancel"))
async def cancel_any(message: Message, state: FSMContext) -> None:
    await state.clear()
    admin = message.from_user is not None and message.from_user.id in ADMIN_IDS
    await message.answer("❌ Сценарий остановлен.", reply_markup=reply_kb_main(admin=admin))


@router.message(Command("admin"))
async def admin_entry_command(message: Message, state: FSMContext) -> None:
    if not ADMIN_IDS or message.from_user is None:
        await message.answer("Команда недоступна.")
        return
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("Команда недоступна.")
        return

    await state.clear()
    await message.answer(
        "⚙️ <b>Панель администратора</b>\nВыберите действие:", parse_mode="HTML", reply_markup=admin_root_kb()
    )


@router.message(StateFilter(None), F.text == "⚙️ Админка")
async def admin_from_menu(message: Message, state: FSMContext) -> None:
    if not ADMIN_IDS or message.from_user is None or message.from_user.id not in ADMIN_IDS:
        await message.answer("Недоступно.")
        return
    await state.clear()
    await message.answer(
        "⚙️ <b>Админка</b>\nВыберите действие ниже 👇",
        parse_mode="HTML",
        reply_markup=admin_root_kb(),
    )
