# utils/db.py
import asyncpg
import os
from dotenv import load_dotenv

load_dotenv()
_pool = None

async def init_db():
    global _pool
    _pool = await asyncpg.create_pool(os.getenv("DATABASE_URL"))

    await _pool.execute("""
    CREATE TABLE IF NOT EXISTS users (
    tg_id BIGINT PRIMARY KEY,
    identifier TEXT UNIQUE NOT NULL,
    bonus_points INTEGER DEFAULT 0,
    spent_points INTEGER DEFAULT 0,  -- ← новое поле
    full_name TEXT,
    username TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

    CREATE TABLE IF NOT EXISTS admins (
        tg_id BIGINT PRIMARY KEY,
        is_owner BOOLEAN DEFAULT FALSE
    );

    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """)

    # Инициализация настроек: по умолчанию цель = 10
    async with _pool.acquire() as conn:
        await conn.execute("INSERT INTO settings (key, value) VALUES ('target_points', '10') ON CONFLICT DO NOTHING")

    # Добавляем владельца
    owner_id = int(os.getenv("OWNER_ID"))
    await _pool.execute(
        "INSERT INTO admins (tg_id, is_owner) VALUES ($1, TRUE) ON CONFLICT (tg_id) DO UPDATE SET is_owner = TRUE",
        owner_id
    )

def get_pool():
    return _pool