import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class FoodItem(models.Model):
    """Reviewed nutrition reference entry; nutrient values are per 100 g edible portion."""

    class Category(models.TextChoices):
        GRAIN = "grain", "Grain"
        PULSE = "pulse", "Pulse"
        VEGETABLE = "vegetable", "Vegetable"
        FRUIT = "fruit", "Fruit"
        DAIRY = "dairy", "Dairy"
        EGG = "egg", "Egg"
        MEAT = "meat", "Meat"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160, unique=True)
    regional_names = models.JSONField(default=list, blank=True)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    preparation = models.CharField(max_length=120, blank=True)
    calories_kcal_per_100g = models.DecimalField(max_digits=8, decimal_places=2)
    protein_g_per_100g = models.DecimalField(max_digits=8, decimal_places=2)
    carbohydrates_g_per_100g = models.DecimalField(max_digits=8, decimal_places=2)
    fat_g_per_100g = models.DecimalField(max_digits=8, decimal_places=2)
    fibre_g_per_100g = models.DecimalField(max_digits=8, decimal_places=2)
    source_name = models.CharField(max_length=200)
    source_reference = models.URLField(blank=True)
    source_record_id = models.CharField(max_length=120, blank=True)
    dataset_name = models.CharField(max_length=200, blank=True)
    dataset_version = models.CharField(max_length=120, blank=True)
    license_name = models.CharField(max_length=120, blank=True)
    license_url = models.URLField(blank=True)
    source_retrieved_at = models.DateField(null=True, blank=True)
    permission_reference = models.URLField(blank=True)
    is_verified = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=Q(calories_kcal_per_100g__gte=0), name="food_calories_nonnegative"),
            models.CheckConstraint(condition=Q(protein_g_per_100g__gte=0), name="food_protein_nonnegative"),
            models.CheckConstraint(condition=Q(carbohydrates_g_per_100g__gte=0), name="food_carbs_nonnegative"),
            models.CheckConstraint(condition=Q(fat_g_per_100g__gte=0), name="food_fat_nonnegative"),
            models.CheckConstraint(condition=Q(fibre_g_per_100g__gte=0), name="food_fibre_nonnegative"),
        ]

    def __str__(self):
        return self.name


class Meal(models.Model):
    class MealType(models.TextChoices):
        BREAKFAST = "breakfast", "Breakfast"
        LUNCH = "lunch", "Lunch"
        SNACK = "snack", "Snack"
        DINNER = "dinner", "Dinner"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="food_plate_meals")
    meal_type = models.CharField(max_length=20, choices=MealType.choices)
    consumed_at = models.DateTimeField(default=timezone.now)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-consumed_at", "-created_at"]
        indexes = [models.Index(fields=["owner", "-consumed_at"], name="meal_owner_consumed_idx")]

    def __str__(self):
        return f"{self.get_meal_type_display()} - {self.consumed_at:%Y-%m-%d}"


class MealItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="items")
    food = models.ForeignKey(FoodItem, on_delete=models.PROTECT, related_name="meal_items")
    display_name = models.CharField(max_length=160)
    portion_grams = models.DecimalField(max_digits=8, decimal_places=2)
    calories_kcal = models.DecimalField(max_digits=10, decimal_places=2)
    protein_g = models.DecimalField(max_digits=10, decimal_places=2)
    carbohydrates_g = models.DecimalField(max_digits=10, decimal_places=2)
    fat_g = models.DecimalField(max_digits=10, decimal_places=2)
    fibre_g = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(portion_grams__gt=0), name="meal_item_portion_positive"),
        ]

    def __str__(self):
        return f"{self.display_name} ({self.portion_grams} g)"
