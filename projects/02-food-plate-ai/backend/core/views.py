from django.db import DatabaseError, connection
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework import status

from .models import FoodItem, Meal
from .serializers import FoodItemSerializer, MealCreateSerializer, MealSerializer


@require_GET
def health_check(request):
    database_status = "connected"
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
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


class FoodListView(generics.ListAPIView):
    serializer_class = FoodItemSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = FoodItem.objects.filter(is_verified=True)
        search = self.request.query_params.get("search", "").strip()
        if len(search) > 100:
            raise ValidationError({"search": "Search must be 100 characters or fewer."})
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(regional_names__icontains=search)
            )
        return queryset


class MealListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def create(self, request, *args, **kwargs):
        input_serializer = self.get_serializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        meal = input_serializer.save()
        output_serializer = MealSerializer(meal, context=self.get_serializer_context())
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    def get_queryset(self):
        return Meal.objects.filter(owner=self.request.user).prefetch_related("items")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return MealCreateSerializer
        return MealSerializer
