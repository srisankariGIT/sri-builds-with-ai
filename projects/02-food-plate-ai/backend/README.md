# Food Plate AI API

Django REST Framework backend for the Food Plate AI MVP.

## Current API

- `GET /api/health/` — API and database health.
- `GET /api/foods/?search=rice` — search reviewed food references.
- `GET /api/meals/` — list the signed-in account's meals.
- `POST /api/meals/` — create a meal and calculate nutrient totals server-side.

Meal creation example (authenticated request):

```json
{
  "meal_type": "lunch",
  "notes": "Home-cooked meal",
  "items": [
    {
      "food_id": "FOOD-UUID",
      "portion_grams": "150.00"
    }
  ]
}
```

The API accepts only verified food reference entries. Nutrients are calculated from per-100 g reference values using decimal arithmetic. Client-submitted nutrition totals are never trusted.

## Local development

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Add reviewed food reference records through Django admin. Every entry must include its source and be marked verified before it appears in public search or can be used in a meal.

## Tests

```powershell
python manage.py test core
```

## Deployment

Set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and `DATABASE_URL` in the hosting environment. Run `python manage.py migrate` as a release/deploy step and start with:

```bash
gunicorn config.wsgi:application
```

Do not mark the service production-ready until migrations, authentication, CORS, HTTPS, database backups, and deployment health checks have been verified.
