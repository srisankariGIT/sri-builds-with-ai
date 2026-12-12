import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="FoodItem",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=160, unique=True)),
                ("regional_names", models.JSONField(blank=True, default=list)),
                ("category", models.CharField(choices=[("grain", "Grain"), ("pulse", "Pulse"), ("vegetable", "Vegetable"), ("fruit", "Fruit"), ("dairy", "Dairy"), ("egg", "Egg"), ("meat", "Meat"), ("other", "Other")], default="other", max_length=20)),
                ("preparation", models.CharField(blank=True, max_length=120)),
                ("calories_kcal_per_100g", models.DecimalField(decimal_places=2, max_digits=8)),
                ("protein_g_per_100g", models.DecimalField(decimal_places=2, max_digits=8)),
                ("carbohydrates_g_per_100g", models.DecimalField(decimal_places=2, max_digits=8)),
                ("fat_g_per_100g", models.DecimalField(decimal_places=2, max_digits=8)),
                ("fibre_g_per_100g", models.DecimalField(decimal_places=2, max_digits=8)),
                ("source_name", models.CharField(max_length=200)),
                ("source_reference", models.URLField(blank=True)),
                ("is_verified", models.BooleanField(default=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="Meal",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("meal_type", models.CharField(choices=[("breakfast", "Breakfast"), ("lunch", "Lunch"), ("snack", "Snack"), ("dinner", "Dinner"), ("other", "Other")], max_length=20)),
                ("consumed_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("notes", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="food_plate_meals", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-consumed_at", "-created_at"]},
        ),
        migrations.CreateModel(
            name="MealItem",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("display_name", models.CharField(max_length=160)),
                ("portion_grams", models.DecimalField(decimal_places=2, max_digits=8)),
                ("calories_kcal", models.DecimalField(decimal_places=2, max_digits=10)),
                ("protein_g", models.DecimalField(decimal_places=2, max_digits=10)),
                ("carbohydrates_g", models.DecimalField(decimal_places=2, max_digits=10)),
                ("fat_g", models.DecimalField(decimal_places=2, max_digits=10)),
                ("fibre_g", models.DecimalField(decimal_places=2, max_digits=10)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("food", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="meal_items", to="core.fooditem")),
                ("meal", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="core.meal")),
            ],
            options={"ordering": ["created_at"]},
        ),
        migrations.AddConstraint(model_name="fooditem", constraint=models.CheckConstraint(condition=models.Q(("calories_kcal_per_100g__gte", 0)), name="food_calories_nonnegative")),
        migrations.AddConstraint(model_name="fooditem", constraint=models.CheckConstraint(condition=models.Q(("protein_g_per_100g__gte", 0)), name="food_protein_nonnegative")),
        migrations.AddConstraint(model_name="fooditem", constraint=models.CheckConstraint(condition=models.Q(("carbohydrates_g_per_100g__gte", 0)), name="food_carbs_nonnegative")),
        migrations.AddConstraint(model_name="fooditem", constraint=models.CheckConstraint(condition=models.Q(("fat_g_per_100g__gte", 0)), name="food_fat_nonnegative")),
        migrations.AddConstraint(model_name="fooditem", constraint=models.CheckConstraint(condition=models.Q(("fibre_g_per_100g__gte", 0)), name="food_fibre_nonnegative")),
        migrations.AddConstraint(model_name="mealitem", constraint=models.CheckConstraint(condition=models.Q(("portion_grams__gt", 0)), name="meal_item_portion_positive")),
        migrations.AddIndex(model_name="meal", index=models.Index(fields=["owner", "-consumed_at"], name="meal_owner_consumed_idx")),
    ]
