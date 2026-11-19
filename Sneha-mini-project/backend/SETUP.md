# Backend setup

## 1. Environment variables

Copy the sample env and edit with your values:

```bash
cp .env.example .env
```

Edit `.env` and set:

- **DATABASE_URL**: your PostgreSQL connection string (see "Create database" below).
- **JWT_SECRET_KEY**: any long random string (e.g. `openssl rand -hex 32`).
- **STRIPE_SECRET_KEY**: from [Stripe Dashboard → API keys](https://dashboard.stripe.com/test/apikeys) (use **Test** key, starts with `sk_test_`).

If you run the app from the **project root** (e.g. `uvicorn backend.app.main:app --reload`), either put `.env` in the project root or set `ENV_FILE` / run from the `backend/` directory so `.env` is loaded.

---

## 2. Create the database with pgAdmin 4

1. Open **pgAdmin 4** and connect to your PostgreSQL server (e.g. localhost).

2. **Create a database**
   - Right‑click **Databases** → **Create** → **Database**.
   - **Database**: `food_delivery_db` (or any name you use in `DATABASE_URL`).
   - **Owner**: your PostgreSQL user (e.g. `postgres`).
   - Click **Save**.

3. **Connection string**
   - **Host**: `localhost` (or your server).
   - **Port**: `5432` (default).
   - **User**: e.g. `postgres`.
   - **Password**: the one you set for that user.

   Build `DATABASE_URL` as:
   ```text
   postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DATABASE_NAME
   ```
   Example:
   ```text
   postgresql+asyncpg://postgres:mypassword@localhost:5432/food_delivery_db
   ```
   If the password has special characters (e.g. `#`, `@`, `%`), URL‑encode them (e.g. `%40` for `@`).

4. **Tables**  
   The app creates tables automatically on first run (`Base.metadata.create_all`). You do **not** need to create them manually in pgAdmin.

   If you already had a database and added new columns (e.g. `users.profile_image_url`, `users.date_of_birth`, `products.is_vegetarian`), run in pgAdmin (Query Tool) or `psql`:
   ```sql
   ALTER TABLE users ADD COLUMN IF NOT EXISTS profile_image_url VARCHAR;
   ALTER TABLE users ADD COLUMN IF NOT EXISTS date_of_birth DATE;
   ALTER TABLE products ADD COLUMN IF NOT EXISTS is_vegetarian BOOLEAN NOT NULL DEFAULT true;
   ```

---

## 3. Run the backend

From the project root (with venv activated):

```bash
uvicorn backend.app.main:app --reload
```

Or from the `backend/` directory:

```bash
cd backend
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs
