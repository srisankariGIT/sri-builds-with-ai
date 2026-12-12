from decimal import Decimal, ROUND_HALF_UP

from .models import MealItem

TWO_PLACES = Decimal("0.01")


def calculate_nutrients(food, portion_grams):
    """Calculate from a reviewed reference entry; never use free-form AI nutrition values."""
    factor = Decimal(portion_grams) / Decimal("100")
    fields = {
        "calories_kcal": food.calories_kcal_per_100g,
        "protein_g": food.protein_g_per_100g,
        "carbohydrates_g": food.carbohydrates_g_per_100g,
        "fat_g": food.fat_g_per_100g,
        "fibre_g": food.fibre_g_per_100g,
    }
    return {
        key: (Decimal(value) * factor).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        for key, value in fields.items()
    }


def create_meal_item(meal, food, portion_grams):
    nutrients = calculate_nutrients(food, portion_grams)
    return MealItem.objects.create(
        meal=meal,
        food=food,
        display_name=food.name,
        portion_grams=portion_grams,
        **nutrients,
    )
