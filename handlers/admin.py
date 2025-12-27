from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, BufferedInputFile
from aiogram.fsm.context import FSMContext
from fsm.states import ManagePoints, SetTarget, ManageAdmin, Broadcast
from keyboards.inline import (
    admin_menu,
    owner_menu,
    admin_action_menu,
    admin_list_keyboard,
    confirm_delete_admin
)
from utils.db import get_pool
from io import BytesIO
from openpyxl import Workbook

router = Router()

# === Вход в панель ===
@router.message(F.text == "/admin")
async def admin_panel(message: Message, role: str):
    if role not in ("admin", "owner"):
        await message.answer("Доступ запрещён.")
        return
    await message.answer("Панель администратора:", reply_markup=admin_menu())

@router.message(F.text == "/owner")
async def owner_panel(message: Message, role: str):
    if role != "owner":
        await message.answer("Доступ запрещён.")
        return
    await message.answer("Панель владельца:", reply_markup=owner_menu())

@router.callback_query(F.data == "owner_menu")
async def back_to_owner_menu(callback: CallbackQuery):
    await callback.message.edit_text("Панель владельца:", reply_markup=owner_menu())

# === Начисление / списание баллов ===
@router.callback_query(F.data.in_(["add_points", "remove_points"]))
async def points_action_start(callback: CallbackQuery, state: FSMContext):
    action = "add" if callback.data == "add_points" else "remove"
    await state.update_data(action=action)
    await callback.message.edit_text("Введите ID клиента:")
    await state.set_state(ManagePoints.user_id)

@router.message(ManagePoints.user_id)
async def process_user_id(message: Message, state: FSMContext):
    user_id = message.text.strip()
    if not user_id.isdigit():
        await message.answer("ID должен быть числом. Попробуйте снова:")
        return

    pool = get_pool()
    async with pool.acquire() as conn:
        user = await conn.fetchrow("SELECT tg_id FROM users WHERE identifier = $1", user_id)
        if not user:
            await message.answer("Клиент не найден.")
            return

    await state.update_data(user_id=user_id)
    action = (await state.get_data())["action"]
    await message.answer(f"Сколько баллов {'начислить' if action == 'add' else 'списать'}?")
    await state.set_state(ManagePoints.amount)

@router.message(ManagePoints.amount)
async def process_amount(message: Message, state: FSMContext):
    try:
        amount = int(message.text)
        if amount <= 0:
            raise ValueError
    except:
        await message.answer("Введите положительное число:")
        return

    data = await state.get_data()
    user_id = data["user_id"]
    action = data["action"]

    pool = get_pool()
    async with pool.acquire() as conn:
        user = await conn.fetchrow("SELECT tg_id, bonus_points FROM users WHERE identifier = $1", user_id)
        if not user:
            await message.answer("Клиент не найден.")
            return

        current = user["bonus_points"]
        if action == "add":
            new_points = current + amount
            await conn.execute("UPDATE users SET bonus_points = $1 WHERE tg_id = $2", new_points, user["tg_id"])
            await message.answer(f"✅ Начислено {amount} баллов клиенту {user_id}. Теперь у него {new_points} баллов.")
        else:  # remove
            if amount > current:
                await message.answer(f"❌ Нельзя списать больше, чем есть. У клиента {current} баллов.")
                return
            new_points = current - amount
            # Обновляем и баланс, и сумму списанных
            await conn.execute(
                "UPDATE users SET bonus_points = $1, spent_points = spent_points + $2 WHERE tg_id = $3",
                new_points, amount, user["tg_id"]
            )
            await message.answer(f"✅ Списано {amount} баллов у клиента {user_id}. Осталось {new_points}.")

    await state.clear()
    await message.answer("Панель администратора:", reply_markup=admin_menu())

# === Установка целевого лимита (владелец) ===
@router.callback_query(F.data == "set_target")
async def set_target_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Введите целевое количество баллов (например, 10):")
    await state.set_state(SetTarget.waiting_for_target)

@router.message(SetTarget.waiting_for_target)
async def set_target_value(message: Message, state: FSMContext):
    try:
        target = int(message.text)
        if target <= 0:
            raise ValueError
    except:
        await message.answer("Введите положительное число:")
        return

    pool = get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE settings SET value = $1 WHERE key = 'target_points'", str(target))
    await message.answer(f"✅ Целевой лимит установлен: {target} баллов.")
    await state.clear()
    await message.answer("Панель владельца:", reply_markup=owner_menu())

# === Управление админами ===
@router.callback_query(F.data == "manage_admins")
async def manage_admins(callback: CallbackQuery):
    await callback.message.edit_text("Выберите действие:", reply_markup=admin_action_menu())

@router.callback_query(F.data == "admin_add")
async def admin_add_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Введите Telegram ID нового админа:")
    await state.set_state(ManageAdmin.admin_id)

@router.message(ManageAdmin.admin_id)
async def add_admin_final(message: Message, state: FSMContext):
    try:
        admin_id = int(message.text.strip())
    except ValueError:
        await message.answer("Введите корректный Telegram ID (число):")
        return

    pool = get_pool()
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO admins (tg_id) VALUES ($1) ON CONFLICT DO NOTHING", admin_id)
    await message.answer(f"✅ Админ {admin_id} добавлен.")
    await state.clear()
    await message.answer("Панель владельца:", reply_markup=owner_menu())

# --- Удалить админа (со списком) ---
@router.callback_query(F.data == "admin_remove")
async def remove_admin_start(callback: CallbackQuery):
    pool = get_pool()
    async with pool.acquire() as conn:
        admin_records = await conn.fetch("SELECT tg_id FROM admins WHERE is_owner = FALSE")
        if not admin_records:
            await callback.message.edit_text("Нет админов для удаления.", reply_markup=owner_menu())
            return

        admin_list = []
        for record in admin_records:
            try:
                chat = await callback.bot.get_chat(record['tg_id'])
                username = chat.username or chat.first_name or f"ID{record['tg_id']}"
            except Exception:
                username = f"ID{record['tg_id']}"
            admin_list.append({'tg_id': record['tg_id'], 'username': username})

        await callback.message.edit_text(
            "Выберите администратора для удаления:",
            reply_markup=admin_list_keyboard(admin_list, callback.from_user.id)
        )

@router.callback_query(F.data.startswith("del_admin_"))
async def confirm_delete_admin_handler(callback: CallbackQuery):
    tg_id = int(callback.data.split("_")[-1])
    try:
        chat = await callback.bot.get_chat(tg_id)
        name = chat.username or chat.first_name or f"ID{tg_id}"
    except Exception:
        name = f"ID{tg_id}"
    await callback.message.edit_text(
        f"Вы уверены, что хотите удалить админа <b>{name}</b>?",
        parse_mode="HTML",
        reply_markup=confirm_delete_admin(tg_id)
    )

@router.callback_query(F.data.startswith("confirm_del_"))
async def delete_admin_confirmed(callback: CallbackQuery):
    tg_id = int(callback.data.split("_")[-1])
    pool = get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute("DELETE FROM admins WHERE tg_id = $1 AND is_owner = FALSE", tg_id)
        if result.split()[1] == "0":
            await callback.message.edit_text("❌ Админ не найден или является владельцем.", reply_markup=owner_menu())
        else:
            await callback.message.edit_text("✅ Админ успешно удалён.", reply_markup=owner_menu())

# === РАССЫЛКА ===
@router.callback_query(F.data == "broadcast_all")
async def broadcast_all_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Введите сообщение для рассылки всем пользователям:")
    await state.set_state(Broadcast.message_all)

@router.message(Broadcast.message_all)
async def broadcast_all_send(message: Message, state: FSMContext):
    pool = get_pool()
    async with pool.acquire() as conn:
        users = await conn.fetch("SELECT tg_id FROM users")
        success = 0
        for user in users:
            try:
                await message.bot.send_message(user['tg_id'], message.text)
                success += 1
            except Exception:
                pass
        await message.answer(f"✅ Рассылка отправлена {success} из {len(users)} пользователей.")
    await state.clear()
    await message.answer("Панель владельца:", reply_markup=owner_menu())

@router.callback_query(F.data == "message_user")
async def message_user_start(callback: CallbackQuery, state: FSMContext):
    pool = get_pool()
    async with pool.acquire() as conn:
        users = await conn.fetch("SELECT identifier, full_name, username FROM users ORDER BY identifier")
        if not users:
            await callback.message.edit_text("Нет пользователей.", reply_markup=owner_menu())
            return

        text = "Выберите пользователя (или введите ID):\n\n"
        for u in users[:20]:
            name = (u['full_name'] or u['username'] or "—")
            text += f"{u['identifier']} — {name}\n"
        if len(users) > 20:
            text += f"\n... и ещё {len(users) - 20} пользователей"

        text += "\n\nВведите ID клиента:"
        await callback.message.edit_text(text)
    await state.set_state(Broadcast.user_id)

@router.message(Broadcast.user_id)
async def process_message_user_id(message: Message, state: FSMContext):
    user_id = message.text.strip()
    pool = get_pool()
    async with pool.acquire() as conn:
        user = await conn.fetchrow("SELECT tg_id FROM users WHERE identifier = $1", user_id)
        if not user:
            await message.answer("Пользователь не найден. Попробуйте снова:")
            return
    await state.update_data(target_tg_id=user['tg_id'])
    await message.answer("Введите сообщение:")
    await state.set_state(Broadcast.message_single)

@router.message(Broadcast.message_single)
async def send_message_to_user(message: Message, state: FSMContext):
    data = await state.get_data()
    tg_id = data['target_tg_id']
    try:
        await message.bot.send_message(tg_id, message.text)
        await message.answer("✅ Сообщение отправлено!")
    except Exception as e:
        await message.answer(f"❌ Не удалось отправить: {str(e)}")
    await state.clear()
    await message.answer("Панель владельца:", reply_markup=owner_menu())

# === ЭКСПОРТ В EXCEL ===
@router.callback_query(F.data == "owner_stats")
async def send_stats(callback: CallbackQuery):
    pool = get_pool()
    async with pool.acquire() as conn:
        records = await conn.fetch("""
            SELECT identifier, full_name, username, bonus_points, spent_points
            FROM users
            ORDER BY bonus_points DESC
        """)

    wb = Workbook()
    ws = wb.active
    ws.title = "Статистика"
    ws.append(["ID клиента", "Имя", "Никнейм", "Баллы", "Списано баллов"])
    for r in records:
        ws.append([
            r["identifier"],
            r["full_name"] or "—",
            r["username"] or "—",
            r["bonus_points"],
            r["spent_points"]
        ])

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    await callback.message.answer_document(
        BufferedInputFile(buffer.read(), filename="bonus_stats.xlsx")
    )
    await callback.message.answer("Панель владельца:", reply_markup=owner_menu())