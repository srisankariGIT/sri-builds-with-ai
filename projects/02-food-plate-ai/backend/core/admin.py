import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.db import transaction

from .models import FoodItem, Meal, MealItem


@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    change_list_template = "admin/core/fooditem/change_list.html"
    list_display = ("name", "category", "preparation", "is_verified", "source_name", "updated_at")
    list_filter = ("category", "is_verified")
    search_fields = ("name", "regional_names", "source_name", "source_record_id")
    ordering = ("name",)
    list_per_page = 50
    readonly_fields = ("updated_at",)
    fieldsets = (
        ("Food details", {"fields": ("name", "regional_names", "category", "preparation")}),
        ("Nutrition per 100 g edible portion", {"fields": (
            "calories_kcal_per_100g", "protein_g_per_100g",
            "carbohydrates_g_per_100g", "fat_g_per_100g", "fibre_g_per_100g",
        )}),
        ("Source and verification", {"fields": (
            "source_name", "source_reference", "source_record_id",
            "dataset_name", "dataset_version", "license_name", "license_url",
            "source_retrieved_at", "permission_reference", "is_verified",
        )}),
        ("System", {"fields": ("updated_at",)}),
    )
    actions = ("mark_as_unverified", "mark_as_verified")

    def get_urls(self):
        custom_urls = [
            path(
                "import-csv/",
                self.admin_site.admin_view(self.import_csv),
                name="core_fooditem_import_csv",
            ),
        ]
        return custom_urls + super().get_urls()

    @admin.action(description="Mark selected foods as unverified")
    def mark_as_unverified(self, request, queryset):
        count = queryset.update(is_verified=False)
        self.message_user(request, f"{count} food record(s) marked unverified.", messages.SUCCESS)

    @admin.action(description="Verify selected foods (only complete source records)")
    def mark_as_verified(self, request, queryset):
        required = (
            "source_name", "source_reference", "source_record_id",
            "dataset_name", "dataset_version", "license_name", "license_url",
        )
        verified = 0
        rejected = []
        for food in queryset:
            missing = [field for field in required if not getattr(food, field)]
            if missing:
                rejected.append(food.name)
                continue
            food.is_verified = True
            food.save(update_fields=("is_verified", "updated_at"))
            verified += 1
        if verified:
            self.message_user(request, f"{verified} food record(s) verified.", messages.SUCCESS)
        if rejected:
            self.message_user(
                request,
                "Not verified because source/licence details are incomplete: " + ", ".join(rejected[:10]),
                messages.WARNING,
            )

    def import_csv(self, request):
        if not self.has_add_permission(request) or not self.has_change_permission(request):
            self.message_user(request, "You do not have permission to import food records.", messages.ERROR)
            return HttpResponseRedirect(reverse("admin:core_fooditem_changelist"))

        if request.method == "POST":
            uploaded = request.FILES.get("csv_file")
            if not uploaded:
                self.message_user(request, "Choose a CSV file first.", messages.ERROR)
            else:
                try:
                    content = uploaded.read().decode("utf-8-sig")
                    reader = csv.DictReader(io.StringIO(content))
                    required_columns = {
                        "name", "category", "preparation", "calories_kcal_per_100g",
                        "protein_g_per_100g", "carbohydrates_g_per_100g",
                        "fat_g_per_100g", "fibre_g_per_100g", "source_name",
                        "source_reference", "is_verified",
                    }
                    missing_columns = required_columns - set(reader.fieldnames or [])
                    if missing_columns:
                        raise ValueError("Missing CSV columns: " + ", ".join(sorted(missing_columns)))

                    nutrient_fields = (
                        "calories_kcal_per_100g", "protein_g_per_100g",
                        "carbohydrates_g_per_100g", "fat_g_per_100g", "fibre_g_per_100g",
                    )
                    provenance_fields = (
                        "source_record_id", "dataset_name", "dataset_version",
                        "license_name", "license_url", "source_retrieved_at",
                        "permission_reference",
                    )
                    valid_categories = {choice[0] for choice in FoodItem.Category.choices}
                    rows = []
                    for line, row in enumerate(reader, start=2):
                        name = (row.get("name") or "").strip()
                        if not name:
                            raise ValueError(f"Line {line}: food name is required.")
                        category = (row.get("category") or "other").strip()
                        if category not in valid_categories:
                            raise ValueError(f"Line {line}: invalid category '{category}'.")
                        values = {
                            "name": name,
                            "category": category,
                            "preparation": (row.get("preparation") or "").strip(),
                            "source_name": (row.get("source_name") or "").strip(),
                            "source_reference": (row.get("source_reference") or "").strip(),
                        }
                        if not values["source_name"]:
                            raise ValueError(f"Line {line}: source_name is required.")
                        for field in nutrient_fields:
                            try:
                                number = Decimal((row.get(field) or "").strip())
                            except (InvalidOperation, AttributeError):
                                raise ValueError(f"Line {line}: {field} must be a valid number.")
                            if not number.is_finite() or number < 0:
                                raise ValueError(f"Line {line}: {field} must be non-negative.")
                            values[field] = number
                        raw_names = (row.get("regional_names") or "").strip()
                        try:
                            regional_names = json.loads(raw_names) if raw_names else []
                        except json.JSONDecodeError:
                            raise ValueError(f"Line {line}: regional_names must be a JSON array.")
                        if not isinstance(regional_names, list) or any(
                            not isinstance(item, str) or not item.strip() for item in regional_names
                        ):
                            raise ValueError(f"Line {line}: regional_names must contain text values.")
                        values["regional_names"] = regional_names
                        for field in provenance_fields:
                            values[field] = (row.get(field) or "").strip()
                        if values["source_retrieved_at"]:
                            try:
                                values["source_retrieved_at"] = date.fromisoformat(values["source_retrieved_at"])
                            except ValueError:
                                raise ValueError(f"Line {line}: source_retrieved_at must be YYYY-MM-DD.")
                        else:
                            values["source_retrieved_at"] = None
                        verified_value = (row.get("is_verified") or "false").strip().lower()
                        if verified_value not in ("true", "false"):
                            raise ValueError(f"Line {line}: is_verified must be true or false.")
                        values["is_verified"] = verified_value == "true"
                        if values["is_verified"]:
                            required_source = (
                                "source_reference", "source_record_id", "dataset_name",
                                "dataset_version", "license_name", "license_url",
                            )
                            absent = [field for field in required_source if not values.get(field)]
                            if absent:
                                raise ValueError(
                                    f"Line {line}: verified rows require source/licence details: "
                                    + ", ".join(absent)
                                )
                        if len(values["name"]) > 160:
                            raise ValueError(f"Line {line}: food name exceeds 160 characters.")
                        rows.append(values)

                    if not rows:
                        raise ValueError("The CSV contains no food records.")
                    update_existing = request.POST.get("update_existing") == "on"
                    created = updated = skipped = 0
                    with transaction.atomic():
                        for values in rows:
                            existing = FoodItem.objects.filter(name=values["name"]).first()
                            if existing and not update_existing:
                                skipped += 1
                                continue
                            if existing:
                                for field, value in values.items():
                                    setattr(existing, field, value)
                                existing.full_clean()
                                existing.save()
                                updated += 1
                            else:
                                item = FoodItem(**values)
                                item.full_clean()
                                item.save()
                                created += 1
                    self.message_user(
                        request,
                        f"CSV import complete: {created} added, {updated} updated, {skipped} skipped.",
                        messages.SUCCESS,
                    )
                    return HttpResponseRedirect(reverse("admin:core_fooditem_changelist"))
                except (UnicodeDecodeError, csv.Error, ValueError, ValidationError) as exc:
                    self.message_user(request, f"CSV import failed. No records were imported: {exc}", messages.ERROR)

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Import food catalogue from CSV",
            "changelist_url": reverse("admin:core_fooditem_changelist"),
        }
        return TemplateResponse(request, "admin/core/fooditem/import_csv.html", context)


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
