from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from .models import FoodItem, Meal, MealItem
from .nutrition import create_meal_item


class FoodItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodItem
        fields = (
            "id", "name", "regional_names", "category", "preparation",
            "calories_kcal_per_100g", "protein_g_per_100g",
            "carbohydrates_g_per_100g", "fat_g_per_100g",
            "fibre_g_per_100g", "source_name", "source_reference",
        )


class MealItemInputSerializer(serializers.Serializer):
    food_id = serializers.UUIDField()
    portion_grams = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal("0.01"))

    def validate_portion_grams(self, value):
        if value > Decimal("5000"):
            raise serializers.ValidationError("Portion must not exceed 5000 g.")
        return value


class MealItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = MealItem
        fields = (
            "id", "food_id", "display_name", "portion_grams", "calories_kcal",
            "protein_g", "carbohydrates_g", "fat_g", "fibre_g",
        )


class MealSerializer(serializers.ModelSerializer):
    items = MealItemSerializer(many=True, read_only=True)
    totals = serializers.SerializerMethodField()

    class Meta:
        model = Meal
        fields = ("id", "meal_type", "consumed_at", "notes", "items", "totals", "created_at")

    def get_totals(self, meal):
        names = ("calories_kcal", "protein_g", "carbohydrates_g", "fat_g", "fibre_g")
        return {
            name: sum((getattr(item, name) for item in meal.items.all()), Decimal("0.00"))
            for name in names
        }


class MealCreateSerializer(serializers.ModelSerializer):
    items = MealItemInputSerializer(many=True, allow_empty=False)

    class Meta:
        model = Meal
        fields = ("id", "meal_type", "consumed_at", "notes", "items")
        read_only_fields = ("id",)

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items")
        meal = Meal.objects.create(owner=self.context["request"].user, **validated_data)
        for item_data in items_data:
            try:
                food = FoodItem.objects.get(id=item_data["food_id"], is_verified=True)
            except FoodItem.DoesNotExist:
                raise serializers.ValidationError({
                    "items": f"Food {item_data['food_id']} is unavailable or not verified."
                })
            create_meal_item(meal, food, item_data["portion_grams"])
        return meal
