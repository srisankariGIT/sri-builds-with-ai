# Food Plate AI Backend

Django REST Framework API for Food Plate AI.

## Local setup

Use Python 3.11 or newer.

1. Create and activate a virtual environment.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set a secure `DJANGO_SECRET_KEY`.
4. Set `DATABASE_URL` to a PostgreSQL connection string. If it is omitted, SQLite is used only as a temporary local-development fallback.
5. Run checks and migrations:

   ```bash
   python manage.py check
   python manage.py migrate
   python manage.py runserver
   ```

6. Open `http://127.0.0.1:8000/api/health/`.

The health endpoint checks both the API process and database connectivity. A successful PostgreSQL setup returns `database: connected`.

## Environment variables

See `.env.example`. Never commit real secrets or database credentials.

## Deployment note

Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and a PostgreSQL `DATABASE_URL` in the hosting provider's environment settings before production deployment.
