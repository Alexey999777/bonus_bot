import datetime
import random
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from keyboards.inline import user_menu
from utils.db import get_pool

router = Router()


def generate_user_id():
    return str(random.randint(1, 999999))


@router.message(F.text == "/start")
async def cmd_start(message: Message, role: str):
    # Если админ или владелец — показываем панель
    if role == "owner":
        from handlers.admin import owner_panel
        await owner_panel(message, role)
        return
    elif role == "admin":
        from handlers.admin import admin_panel
        await admin_panel(message, role)
        return

    # Обычный пользователь
    telegram_user = message.from_user
    full_name = (telegram_user.first_name or "") + (" " + telegram_user.last_name if telegram_user.last_name else "")
    username = telegram_user.username

    pool = get_pool()
    async with pool.acquire() as conn:
        # Получаем данные пользователя из БД
        db_user = await conn.fetchrow("SELECT identifier, bonus_points FROM users WHERE tg_id = $1", telegram_user.id)

        if not db_user:
            # Создаём нового пользователя
            ident = generate_user_id()
            while await conn.fetchrow("SELECT 1 FROM users WHERE identifier = $1", ident):
                ident = generate_user_id()
            await conn.execute(
                "INSERT INTO users (tg_id, identifier, full_name, username) VALUES ($1, $2, $3, $4)",
                telegram_user.id, ident, full_name.strip() or None, username
            )
            target = await conn.fetchval("SELECT value FROM settings WHERE key = 'target_points'")
            await message.answer(
                f"Ваш ID: <b>{ident}</b>\n"
                f"Баллы: <b>0</b>\n"
                f"Вы уже набрали <b>0</b> из <b>{target}</b> баллов\n"
                f"<i>Обновлено: {datetime.datetime.now().strftime('%H:%M:%S')}</i>",
                parse_mode="HTML",
                reply_markup=user_menu()
            )
        else:
            # Обновляем имя и username (на случай изменения)
            await conn.execute(
                "UPDATE users SET full_name = $1, username = $2 WHERE tg_id = $3",
                full_name.strip() or None, username, telegram_user.id
            )
            target = await conn.fetchval("SELECT value FROM settings WHERE key = 'target_points'")
            await message.answer(
                f"Ваш ID: <b>{db_user['identifier']}</b>\n"
                f"Баллы: <b>{db_user['bonus_points']}</b>\n"
                f"Вы уже набрали <b>{db_user['bonus_points']}</b> из <b>{target}</b> баллов\n"
                f"<i>Обновлено: {datetime.datetime.now().strftime('%H:%M:%S')}</i>",
                parse_mode="HTML",
                reply_markup=user_menu()
            )


@router.callback_query(F.data == "show_points")
async def show_points(callback: CallbackQuery):
    pool = get_pool()
    async with pool.acquire() as conn:
        db_user = await conn.fetchrow("SELECT identifier, bonus_points FROM users WHERE tg_id = $1",
                                      callback.from_user.id)
        if db_user:
            target = await conn.fetchval("SELECT value FROM settings WHERE key = 'target_points'")
            now = datetime.datetime.now().strftime("%H:%M:%S")
            await callback.message.edit_text(
                f"Ваш ID: <b>{db_user['identifier']}</b>\n"
                f"Баллы: <b>{db_user['bonus_points']}</b>\n"
                f"Вы уже набрали <b>{db_user['bonus_points']}</b> из <b>{target}</b> баллов\n"
                f"<i>Обновлено: {now}</i>",
                parse_mode="HTML",
                reply_markup=user_menu()
            )
        else:
            await callback.message.edit_text("Пользователь не найден.")