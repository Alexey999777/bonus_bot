from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def user_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Мои баллы", callback_data="show_points")]
    ])

def admin_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить бал", callback_data="add_points")],
        [InlineKeyboardButton(text="➖ Списать балы", callback_data="remove_points")],
    ])

def owner_menu():
    kb = admin_menu().inline_keyboard.copy()
    kb.append([InlineKeyboardButton(text="🎯 Установить лимит", callback_data="set_target")])
    kb.append([InlineKeyboardButton(text="📨 Рассылка всем", callback_data="broadcast_all")])
    kb.append([InlineKeyboardButton(text="✉️ Сообщение пользователю", callback_data="message_user")])
    kb.append([InlineKeyboardButton(text="📈 Статистика + Excel", callback_data="owner_stats")])
    kb.append([InlineKeyboardButton(text="👤 Управление админами", callback_data="manage_admins")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def admin_action_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить админа", callback_data="admin_add")],
        [InlineKeyboardButton(text="🗑 Удалить админа", callback_data="admin_remove")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="owner_menu")]
    ])

# === НОВЫЕ ФУНКЦИИ ДЛЯ УДАЛЕНИЯ АДМИНОВ ===
def admin_list_keyboard(admins_list, current_tg_id):
    buttons = []
    for admin in admins_list:
        if admin['tg_id'] == current_tg_id:
            continue
        name = admin['username'] or f"ID{admin['tg_id']}"
        buttons.append([
            InlineKeyboardButton(
                text=f"❌ Удалить {name} ({admin['tg_id']})",
                callback_data=f"del_admin_{admin['tg_id']}"
            )
        ])
    buttons.append([InlineKeyboardButton(text="⬅️ Отмена", callback_data="owner_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def confirm_delete_admin(tg_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirm_del_{tg_id}"),
            InlineKeyboardButton(text="❌ Нет", callback_data="owner_menu")
        ]
    ])