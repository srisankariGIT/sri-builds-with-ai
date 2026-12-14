import csv
import json
import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError


FIELDS = [
    "name", "category", "preparation",
    "calories_kcal_per_100g", "protein_g_per_100g",
    "carbohydrates_g_per_100g", "fat_g_per_100g", "fibre_g_per_100g",
    "source_name", "source_reference", "is_verified", "regional_names",
    "source_evidence",
]

DEFAULT_FOODS = [
    ("Cooked white rice", "grain", "boiled"),
    ("Idli", "grain", "steamed"),
    ("Plain dosa", "grain", "pan-cooked"),
    ("Boiled whole egg", "egg", "boiled"),
    ("Cooked toor dal", "pulse", "boiled"),
    ("Cooked moong dal", "pulse", "boiled"),
    ("Plain curd", "dairy", "fermented"),
    ("Cow milk", "dairy", "whole"),
    ("Boiled potato", "vegetable", "boiled"),
    ("Tomato", "vegetable", "raw"),
]


class Command(BaseCommand):
    help = (
        "Use the Gemini API free tier to draft candidate food composition rows. "
        "No external search is performed; every value is unverified and requires source review."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--foods",
            help="Comma-separated food names. Defaults to a small Indian staple list.",
        )
        parser.add_argument(
            "--output",
            default="data/food_catalogue_gemini_draft.csv",
            help="Output CSV path, relative to the backend directory unless absolute.",
        )
        parser.add_argument("--model", default="gemini-3.8-flash")

    def handle(self, *args, **options):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise CommandError(
                "GEMINI_API_KEY is not configured. Add it as a secret environment "
                "variable before running this command; never commit the key."
            )

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise CommandError(
                "Gemini SDK is missing. Install requirements.txt first."
            ) from exc

        requested = []
        if options["foods"]:
            for name in options["foods"].split(","):
                clean_name = name.strip()
                if clean_name:
                    requested.append((clean_name, "other", ""))
        else:
            requested = DEFAULT_FOODS

        client = genai.Client(api_key=api_key)
        rows = []
        for name, category, preparation in requested:
            self.stdout.write(f"Searching authoritative nutrition source: {name}")
            prompt = f"""
Create a PRELIMINARY, UNVERIFIED nutrition-data draft for {name!r}.
Return estimated nutrient composition per 100 g edible portion for the exact
preparation below. Use your learned knowledge only; do not claim to browse,
search, consult, or cite an external source. Do not invent source URLs,
publication names, or quotations. If you cannot provide a reasonable
preliminary estimate, return status="not_found" and null nutrient values.

Preparation: {preparation or "the commonly consumed preparation"}.
Category hint: {category}.

Return only one JSON object with these keys:
status, name, category, preparation, calories_kcal_per_100g,
protein_g_per_100g, carbohydrates_g_per_100g, fat_g_per_100g,
fibre_g_per_100g, regional_names.
All five nutrient values must be numeric estimates for 100 g; if any value
cannot be estimated responsibly, use status="not_found". These values are
research leads only, NOT verified food-composition data.
"""

            try:
                response = client.models.generate_content(
                    model=options["model"],
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                    ),
                )
                raw = (response.text or "").strip()
                data = json.loads(raw)

                if data.get("status") != "found":
                    self.stdout.write(self.style.WARNING(f"No complete sourced record: {name}"))
                    continue

                nutrient_keys = (
                    "calories_kcal_per_100g", "protein_g_per_100g",
                    "carbohydrates_g_per_100g", "fat_g_per_100g",
                    "fibre_g_per_100g",
                )
                valid = True
                for key in nutrient_keys:
                    try:
                        value = Decimal(str(data.get(key)))
                        if not value.is_finite() or value < 0:
                            valid = False
                    except (InvalidOperation, TypeError, ValueError):
                        valid = False
                if not valid:
                    self.stdout.write(self.style.WARNING(
                        f"Skipped {name}: one or more nutrient values were missing or invalid."
                    ))
                    continue

                # Do not present model output as a source. Provenance must be
                # completed by a human reviewer before any row can be verified.
                evidence = "Gemini-generated preliminary estimate; no external source checked."
                source_name = "Gemini AI draft (not an authoritative source)"
                source_url = ""

                regional_names = data.get("regional_names") or []
                if not isinstance(regional_names, list) or any(
                    not isinstance(value, str) for value in regional_names
                ):
                    regional_names = []

                row = {
                    "name": str(data.get("name") or name).strip(),
                    "category": str(data.get("category") or category).strip(),
                    "preparation": str(data.get("preparation") or preparation).strip(),
                    **{key: str(Decimal(str(data[key]))) for key in nutrient_keys},
                    "source_name": source_name,
                    "source_reference": source_url,
                    # Never auto-approve model-extracted nutrition values.
                    "is_verified": "false",
                    "regional_names": json.dumps(regional_names, ensure_ascii=False),
                    "source_evidence": evidence,
                }
                rows.append(row)
            except Exception as exc:
                self.stderr.write(self.style.WARNING(
                    f"Could not create a draft row for {name}: {exc}"
                ))

        output = Path(options["output"])
        if not output.is_absolute():
            output = Path(__file__).resolve().parents[3] / output
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)

        self.stdout.write(self.style.SUCCESS(
            f"Created {len(rows)} unverified, source-linked draft rows at {output}"
        ))
        self.stdout.write(
            "These are AI-generated estimates, not sourced or verified nutrition facts. "
            "Find and record an authoritative source, check every value, and only then "
            "change is_verified to true and import into the live catalogue."
        )
