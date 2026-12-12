from django.urls import path

from .auth_views import csrf_token, current_user, register, session_login, session_logout
from .views import FoodListView, MealListCreateView, health_check

urlpatterns = [
    # Accept both URL forms because the Vercel API proxy can normalize away
    # a trailing slash before forwarding the request to Django.
    path("health", health_check, name="health-check-no-slash"),
    path("health/", health_check, name="health-check"),
    path("auth/csrf", csrf_token, name="auth-csrf-no-slash"),
    path("auth/csrf/", csrf_token, name="auth-csrf"),
    path("auth/register", register, name="auth-register-no-slash"),
    path("auth/register/", register, name="auth-register"),
    path("auth/login", session_login, name="auth-login-no-slash"),
    path("auth/login/", session_login, name="auth-login"),
    path("auth/logout", session_logout, name="auth-logout-no-slash"),
    path("auth/logout/", session_logout, name="auth-logout"),
    path("auth/me", current_user, name="auth-me-no-slash"),
    path("auth/me/", current_user, name="auth-me"),
    path("foods", FoodListView.as_view(), name="food-list-no-slash"),
    path("foods/", FoodListView.as_view(), name="food-list"),
    path("meals", MealListCreateView.as_view(), name="meal-list-create-no-slash"),
    path("meals/", MealListCreateView.as_view(), name="meal-list-create"),
]
