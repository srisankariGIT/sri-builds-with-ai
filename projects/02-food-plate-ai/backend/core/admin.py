from django.contrib import admin

from .models import FoodItem, Meal, MealItem


@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_verified", "source_name", "updated_at")
    list_filter = ("category", "is_verified")
    search_fields = ("name",)
    readonly_fields = ("updated_at",)


class MealItemInline(admin.TabularInline):
    model = MealItem
    extra = 0
    readonly_fields = (
        "display_name", "portion_grams", "calories_kcal", "protein_g",
        "carbohydrates_g", "fat_g", "fibre_g",
    )


@admin.register(Meal)
class MealAdmin(admin.ModelAdmin):
    list_display = ("meal_type", "owner", "consumed_at", "created_at")
    list_filter = ("meal_type",)
    search_fields = ("owner__username", "notes")
    inlines = (MealItemInline,)
