"""
One-shot migration: add `role` column to `users` table if missing.
Run once after pulling the admin-feature changes:
  cd backend && python migrate_role.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

DATABASE_URL = os.getenv("DATABASE_URL", "")
if DATABASE_URL.strip().upper().startswith("DATABASE_URL="):
    DATABASE_URL = DATABASE_URL.split("=", 1)[1].strip().strip('"').strip("'")


async def run():
    engine = create_async_engine(DATABASE_URL)
    async with engine.begin() as conn:
        # Check if column exists
        check = await conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name='users' AND column_name='role'"
            )
        )
        if check.first():
            print("Column 'role' already present on users table.")
            return
        await conn.execute(
            text("ALTER TABLE users ADD COLUMN role VARCHAR NOT NULL DEFAULT 'user'")
        )
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_role ON users(role)"))
        print("Added 'role' column to users table.")


if __name__ == "__main__":
    asyncio.run(run())
