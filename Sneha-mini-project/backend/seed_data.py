"""
Seed categories, products, and an admin user. Run from project root with:
  cd backend && python seed_data.py
Requires .env with DATABASE_URL set.

Admin login (default):
  email:    admin@quickbite.com
  password: admin123
"""
import asyncio
import os
import sys

# ensure backend/app is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# load env from backend/.env
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from app.database import Base
from app.models import Category, Product, User
from app.services.auth import get_password_hash

DATABASE_URL = os.getenv("DATABASE_URL", "")
if not DATABASE_URL or "asyncpg" not in DATABASE_URL:
    print("Set DATABASE_URL in backend/.env (postgresql+asyncpg://...)")
    sys.exit(1)

if DATABASE_URL.strip().upper().startswith("DATABASE_URL="):
    DATABASE_URL = DATABASE_URL.split("=", 1)[1].strip().strip('"').strip("'")

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@quickbite.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
ADMIN_NAME = os.getenv("ADMIN_NAME", "Admin")


async def seed():
    engine = create_async_engine(DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        # Admin user
        admin_existing = await session.execute(select(User).where(User.email == ADMIN_EMAIL))
        if admin_existing.scalar_one_or_none() is None:
            admin = User(
                email=ADMIN_EMAIL,
                password_hash=get_password_hash(ADMIN_PASSWORD),
                name=ADMIN_NAME,
                role="admin",
                is_active=True,
            )
            session.add(admin)
            await session.commit()
            print(f"Created admin user: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        else:
            print(f"Admin user already exists: {ADMIN_EMAIL}")

        # Categories + Products
        r = await session.execute(select(Category))
        if r.scalars().first() is not None:
            print("Categories already exist, skipping product seed.")
            return

        c1 = Category(name="Burgers", slug="burgers")
        c2 = Category(name="Pizza", slug="pizza")
        c3 = Category(name="Drinks", slug="drinks")
        session.add_all([c1, c2, c3])
        await session.flush()

        session.add_all([
            Product(category_id=c1.id, name="Classic Burger", description="Beef patty with lettuce and tomato", price=9.99),
            Product(category_id=c1.id, name="Cheese Burger", description="Beef patty with cheddar", price=10.99),
            Product(category_id=c2.id, name="Margherita Pizza", description="Tomato and mozzarella", price=12.99),
            Product(category_id=c2.id, name="Pepperoni Pizza", description="Spicy pepperoni", price=14.99),
            Product(category_id=c3.id, name="Cola", description="Cold drink", price=2.49),
            Product(category_id=c3.id, name="Lemonade", description="Fresh lemonade", price=3.49),
        ])
        await session.commit()
        print("Seeded categories and products.")


if __name__ == "__main__":
    asyncio.run(seed())
