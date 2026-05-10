from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import TOKEN
from database import storage
from handlers.admin import router as admin_router
from handlers.cart import router as cart_router
from handlers.menu import router as menu_router
from handlers.products import router as catalog_router
from handlers.start import router as start_router

logging.basicConfig(level=logging.INFO)


async def main() -> None:
    await storage.init_db()

    bot = Bot(token=TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(start_router)
    dp.include_router(admin_router)
    dp.include_router(menu_router)
    dp.include_router(cart_router)
    dp.include_router(catalog_router)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
