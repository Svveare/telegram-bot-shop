import asyncio
from aiogram import Bot, Dispatcher
from app.config import config
from app.handlers.user import start

async def main():
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher()

    dp.include_router(start.router)

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
    print("Бот запущен")