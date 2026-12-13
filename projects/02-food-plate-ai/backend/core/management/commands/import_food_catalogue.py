import csv
import json
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError

from core.models import FoodItem


REQUIRED_COLUMNS = {
    "name", "category", "preparation", "calories_kcal_per_100g",
    "protein_g_per_100g", "carbohydrates_g_per_100g", "fat_g_per_100g",
    "fibre_g_per_100g", "source_name", "source_reference", "is_verified",
}
NUTRIENT_COLUMNS = (
    "calories_kcal_per_100g", "protein_g_per_100g",
    "carbohydrates_g_per_100g", "fat_g_per_100g", "fibre_g_per_100g",
)


class Command(BaseCommand):
    help = "Import reviewed food composition values from a provenance-labelled CSV."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--update", action="store_true", help="Update existing entries by exact food name.")

    def handle(self, *args, **options):
        path = options["csv_path"]
        dry_run = options["dry_run"]
        update = options["update"]
        try:
            handle = open(path, "r", encoding="utf-8-sig", newline="")
        except OSError as exc:
            raise CommandError(f"Could not open CSV file: {exc}") from exc

        created = updated = skipped = 0
        with handle:
            reader = csv.DictReader(handle)
            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            if missing:
                raise CommandError("CSV is missing columns: " + ", ".join(sorted(missing)))

            for line_number, row in enumerate(reader, start=2):
                name = (row.get("name") or "").strip()
                source = (row.get("source_name") or "").strip()
                if not name or not source:
                    raise CommandError(f"Line {line_number}: name and source_name are required.")

                regional_names = []
                raw_regional_names = (row.get("regional_names") or "").strip()
                if raw_regional_names:
                    try:
                        regional_names = json.loads(raw_regional_names)
                    except json.JSONDecodeError as exc:
                        raise CommandError(
                            f"Line {line_number}: regional_names must be a JSON array of strings."
                        ) from exc
                    if (
                        not isinstance(regional_names, list)
                        or any(not isinstance(value, str) or not value.strip() for value in regional_names)
                    ):
                        raise CommandError(
                            f"Line {line_number}: regional_names must be a JSON array of non-empty strings."
                        )
                    regional_names = list(dict.fromkeys(value.strip() for value in regional_names))

                values = {
                    "name": name,
                    "source_name": source,
                    "regional_names": regional_names,
                }
                for column in NUTRIENT_COLUMNS:
                    try:
                        value = Decimal((row.get(column) or "").strip())
                    except (InvalidOperation, AttributeError):
                        raise CommandError(f"Line {line_number}: {column} must be a valid decimal.")
                    if not value.is_finite() or value < 0:
                        raise CommandError(f"Line {line_number}: {column} must be finite and non-negative.")
                    values[column] = value

                verified_value = (row.get("is_verified") or "").strip().lower()
                if verified_value not in {"true", "false"}:
                    raise CommandError(f"Line {line_number}: is_verified must be true or false.")
                values["is_verified"] = verified_value == "true"
                values["category"] = (row.get("category") or "other").strip() or "other"
                values["preparation"] = (row.get("preparation") or "").strip()
                values["source_reference"] = (row.get("source_reference") or "").strip()

                existing = FoodItem.objects.filter(name=name).first()
                if existing and not update:
                    skipped += 1
                    self.stdout.write(self.style.WARNING(f"Skipped existing food: {name}"))
                    continue
                if dry_run:
                    if existing:
                        updated += 1
                    else:
                        created += 1
                    continue
                if existing:
                    for field, value in values.items():
                        setattr(existing, field, value)
                    existing.save()
                    updated += 1
                else:
                    FoodItem.objects.create(**values)
                    created += 1

        action = "Would import" if dry_run else "Imported"
        self.stdout.write(self.style.SUCCESS(
            f"{action}: {created} new, {updated} updated, {skipped} skipped."
        ))
