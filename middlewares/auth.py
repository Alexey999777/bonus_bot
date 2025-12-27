from utils.db import get_pool

async def get_user_role(tg_id: int):
    pool = get_pool()
    async with pool.acquire() as conn:
        admin = await conn.fetchrow("SELECT is_owner FROM admins WHERE tg_id = $1", tg_id)
        if admin:
            return "owner" if admin["is_owner"] else "admin"
        return "user"

class AuthMiddleware:
    async def __call__(self, handler, event, data):
        if hasattr(event, 'from_user'):
            user_id = event.from_user.id
            role = await get_user_role(user_id)
            data["role"] = role
            data["user_id"] = user_id
        return await handler(event, data)