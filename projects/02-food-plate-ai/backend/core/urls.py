from django.urls import path

from .views import FoodListView, MealListCreateView, health_check

urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("foods/", FoodListView.as_view(), name="food-list"),
    path("meals/", MealListCreateView.as_view(), name="meal-list-create"),
]
