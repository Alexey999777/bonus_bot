from aiogram.fsm.state import State, StatesGroup

class ManagePoints(StatesGroup):
    action = State()        # 'add' или 'remove'
    user_id = State()
    amount = State()

class SetTarget(StatesGroup):
    waiting_for_target = State()

class ManageAdmin(StatesGroup):
    action = State()
    admin_id = State()

class Broadcast(StatesGroup):
    message_all = State()
    user_id = State()
    message_single = State()