# Food Plate AI Backend

Django REST Framework API for Food Plate AI.

## Local setup (Windows PowerShell)

Use Python 3.11 or newer.

1. Open PowerShell in this `backend` folder.
2. Create a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Copy the example environment file and edit `.env`:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set a private, randomly generated `DJANGO_SECRET_KEY`. For PostgreSQL, set `DATABASE_URL` to your own connection string. Do not share or commit your real `.env` file.

5. Run checks, tests and migrations:

   ```powershell
   python manage.py check
   python manage.py test
   python manage.py migrate
   ```

6. Start the development server:

   ```powershell
   python manage.py runserver
   ```

7. Open `http://127.0.0.1:8000/api/health/`.

The health endpoint checks both the API process and database connectivity. A successful database check returns `database: connected`.

## Database configuration

If `DATABASE_URL` is omitted, SQLite is used only as a temporary local-development fallback so the starter project can run before PostgreSQL is configured. Set `DATABASE_URL` to PostgreSQL for the intended application setup and all deployed environments.

## Deployment note

Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and a PostgreSQL `DATABASE_URL` in the hosting provider's environment settings before production deployment. Never commit credentials or secrets.
