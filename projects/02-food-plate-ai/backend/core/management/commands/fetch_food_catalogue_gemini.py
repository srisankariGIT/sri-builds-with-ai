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
        "Use Gemini Search grounding to draft source-linked food composition rows. "
        "Every generated row is unverified and requires human review."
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
        parser.add_argument("--model", default="gemini-2.5-flash")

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
Find a trustworthy, directly citable food-composition source for {name!r}.
Return nutrient composition per 100 g edible portion for the exact preparation
specified below. Prefer official Indian government/NIN/ICMR food-composition
references for Indian foods, or USDA FoodData Central for foods it covers.
Do not estimate, average unrelated preparations, or fill missing values from
memory. If a complete source with all five values cannot be found, return
status="not_found" and null nutrient values.

Preparation: {preparation or "the commonly consumed preparation"}.
Category hint: {category}.

Return only one JSON object with these keys:
status, name, category, preparation, calories_kcal_per_100g,
protein_g_per_100g, carbohydrates_g_per_100g, fat_g_per_100g,
fibre_g_per_100g, source_name, source_reference, source_evidence,
regional_names.
source_reference must be the exact URL of the source page found in this search.
source_evidence must be a short verbatim excerpt or table identifier showing
where the values came from. Do not invent a URL or evidence. Use null for every
nutrient value if the source does not explicitly provide it.
"""

            try:
                response = client.models.generate_content(
                    model=options["model"],
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        tools=[types.Tool(google_search=types.GoogleSearch())],
                    ),
                )
                raw = (response.text or "").strip()
                raw = re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$", "", raw, flags=re.I)
                data = json.loads(raw)
                candidate = response.candidates[0] if response.candidates else None
                metadata = getattr(candidate, "grounding_metadata", None)
                grounded_urls = set()
                if metadata:
                    for chunk in (getattr(metadata, "grounding_chunks", None) or []):
                        web_ref = getattr(chunk, "web", None)
                        uri = getattr(web_ref, "uri", None) if web_ref else None
                        if uri:
                            grounded_urls.add(uri)

                if data.get("status") != "found":
                    self.stdout.write(self.style.WARNING(f"No complete sourced record: {name}"))
                    continue

                source_url = (data.get("source_reference") or "").strip()
                if not source_url or source_url not in grounded_urls:
                    self.stdout.write(self.style.WARNING(
                        f"Skipped {name}: source URL was not present in Gemini grounding metadata."
                    ))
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

                evidence = (data.get("source_evidence") or "").strip()
                source_name = (data.get("source_name") or "").strip()
                if not evidence or not source_name:
                    self.stdout.write(self.style.WARNING(
                        f"Skipped {name}: source title/evidence was missing."
                    ))
                    continue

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
            "Review every row against its source before changing is_verified to true "
            "and importing it into the live catalogue."
        )
