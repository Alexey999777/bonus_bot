import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv
import os

from utils.db import init_db
from middlewares.auth import AuthMiddleware
from handlers import user, admin

load_dotenv()
logging.basicConfig(level=logging.INFO)

async def main():
    bot = Bot(token=os.getenv("BOT_TOKEN"), default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    await init_db()
    print("✅ База данных инициализирована.")

    await bot.delete_webhook(drop_pending_updates=True)

    dp.message.middleware(AuthMiddleware())
    dp.callback_query.middleware(AuthMiddleware())

    dp.include_routers(user.router, admin.router)

    bot_info = await bot.get_me()
    print(f"🚀 Бот @{bot_info.username} запущен и ожидает сообщения...")

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())