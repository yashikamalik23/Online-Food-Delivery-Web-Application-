"""
One-time migration: add columns to existing tables if they were created before
profile_image_url, date_of_birth (users) and is_vegetarian (products) were added.

Run from backend directory:
  cd backend && python -m scripts.add_missing_columns
"""
import asyncio
import os
import sys

# Run from backend/ so app.database and .env are found
_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.basename(_backend_dir) == "backend" and _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)
os.chdir(_backend_dir)

from sqlalchemy import text

from app.database import engine


async def run():
    sql = """
    ALTER TABLE users ADD COLUMN IF NOT EXISTS profile_image_url VARCHAR;
    ALTER TABLE users ADD COLUMN IF NOT EXISTS date_of_birth DATE;
    ALTER TABLE products ADD COLUMN IF NOT EXISTS is_vegetarian BOOLEAN NOT NULL DEFAULT true;
    """
    async with engine.begin() as conn:
        for stmt in sql.strip().split(";"):
            stmt = stmt.strip()
            if stmt:
                await conn.execute(text(stmt))
    print("Missing columns added successfully.")


if __name__ == "__main__":
    asyncio.run(run())
