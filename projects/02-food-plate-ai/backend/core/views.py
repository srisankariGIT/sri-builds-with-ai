from django.db import connection
from django.http import JsonResponse


def health_check(request):
    database_status = "connected"
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        database_status = "unavailable"

    status_code = 200 if database_status == "connected" else 503
    return JsonResponse(
        {
            "status": "ok" if status_code == 200 else "degraded",
            "service": "Food Plate AI API",
            "database": database_status,
        },
        status=status_code,
    )
