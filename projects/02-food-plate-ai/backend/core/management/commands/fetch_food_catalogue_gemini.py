import csv
import json
import os
import time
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
    ("Chapati", "grain", "whole-wheat flatbread"),
    ("Ven pongal", "grain", "cooked rice and moong dal"),
    ("Rava upma", "grain", "cooked semolina"),
    ("Cooked toor dal", "pulse", "boiled"),
    ("Cooked moong dal", "pulse", "boiled"),
    ("Cooked chickpeas", "pulse", "boiled"),
    ("Cooked rajma", "pulse", "boiled kidney beans"),
    ("Cooked black chana", "pulse", "boiled black chickpeas"),
    ("Carrot", "vegetable", "raw"),
    ("Beetroot", "vegetable", "raw"),
    ("Potato", "vegetable", "boiled"),
    ("Tomato", "vegetable", "raw"),
    ("Cucumber", "vegetable", "raw"),
    ("Spinach (Keerai)", "vegetable", "cooked"),
    ("Cauliflower", "vegetable", "cooked"),
    ("Banana", "fruit", "raw edible portion"),
    ("Apple", "fruit", "raw edible portion"),
    ("Papaya", "fruit", "raw edible portion"),
    ("Orange", "fruit", "raw edible portion"),
    ("Guava", "fruit", "raw edible portion"),
    ("Plain curd", "dairy", "plain fermented curd"),
    ("Cow milk", "dairy", "whole milk"),
    ("Boiled whole egg", "egg", "boiled"),
    ("Paneer", "dairy", "plain fresh paneer"),
    ("Cooked chicken breast", "meat", "cooked, skinless"),
    ("Almonds", "other", "raw"),
    ("Peanuts", "other", "raw"),
]

BATCH_SIZE = 5
MAX_RETRIES = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
NUTRIENT_KEYS = (
    "calories_kcal_per_100g",
    "protein_g_per_100g",
    "carbohydrates_g_per_100g",
    "fat_g_per_100g",
    "fibre_g_per_100g",
)


def _is_retryable_error(error):
    """Return whether a Gemini API error is likely to succeed on retry."""
    status_code = getattr(error, "code", None) or getattr(error, "status_code", None)
    if status_code in RETRYABLE_STATUS_CODES:
        return True

    message = str(error).upper()
    return any(
        marker in message
        for marker in (
            "429", "500", "502", "503", "504",
            "RESOURCE_EXHAUSTED", "UNAVAILABLE",
            "INTERNAL", "DEADLINE_EXCEEDED",
        )
    )


def _generate_content_with_retries(client, model, prompt, sleep=time.sleep):
    """Retry transient Gemini service/rate-limit errors with exponential backoff."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            from google.genai import types

            return client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
        except Exception as error:
            if attempt >= MAX_RETRIES or not _is_retryable_error(error):
                raise
            delay = min(2 ** (attempt + 1), 20)
            sleep(delay)


def _build_prompt(food_batch):
    requested_foods = [
        {
            "requested_name": name,
            "category_hint": category,
            "preparation": preparation or "commonly consumed preparation",
        }
        for name, category, preparation in food_batch
    ]
    return f"""
Create preliminary, UNVERIFIED nutrition-data research drafts for the foods below.
Use learned knowledge only. Do not claim to browse, search, consult, or cite an
external source. Never invent source URLs, publication names, or quotations.

Requested foods:
{json.dumps(requested_foods, ensure_ascii=False)}

Return one JSON object with a "foods" array. Include exactly one object per
requested food, using these keys:
requested_name, status, name, category, preparation,
calories_kcal_per_100g, protein_g_per_100g, carbohydrates_g_per_100g,
fat_g_per_100g, fibre_g_per_100g, regional_names.

For each item, status must be "found" or "not_found". If any nutrient value
cannot be responsibly estimated, use "not_found" and null nutrient values.
For "found", all five nutrient values must be numeric estimates per 100 g edible
portion. Each macro/fibre value must be between 0 and 100 g per 100 g, and
calories must be between 0 and 1000 kcal per 100 g. regional_names must be an
array of strings. These values are preliminary research leads only and are NOT verified food-composition data. Do not add foods that were not requested.
"""


def _parse_draft_rows(response_text, requested_batch):
    """Validate Gemini output and return only rows tied to requested foods."""
    payload = json.loads((response_text or "").strip())
    if not isinstance(payload, dict) or not isinstance(payload.get("foods"), list):
        raise ValueError("Gemini response must be a JSON object containing a foods array.")

    requested = {
        name.strip().casefold(): (name, category, preparation)
        for name, category, preparation in requested_batch
    }
    seen = set()
    rows = []

    for item in payload["foods"]:
        if not isinstance(item, dict):
            continue

        requested_name = item.get("requested_name")
        if not isinstance(requested_name, str):
            continue
        lookup_name = requested_name.strip().casefold()
        if lookup_name not in requested or lookup_name in seen:
            continue
        seen.add(lookup_name)

        if item.get("status") != "found":
            continue

        original_name, category, preparation = requested[lookup_name]
        display_name = str(item.get("name") or original_name).strip()
        if not display_name or len(display_name) > 160:
            continue

        nutrient_values = {}
        valid = True
        for key in NUTRIENT_KEYS:
            try:
                value = Decimal(str(item.get(key)))
            except (InvalidOperation, TypeError, ValueError):
                valid = False
                break
            if not value.is_finite() or value < 0:
                valid = False
                break
            maximum = Decimal("1000") if key == "calories_kcal_per_100g" else Decimal("100")
            if value > maximum:
                valid = False
                break
            nutrient_values[key] = str(value)

        if not valid:
            continue

        regional_names = item.get("regional_names") or []
        if not isinstance(regional_names, list):
            regional_names = []
        regional_names = list(dict.fromkeys(
            value.strip()
            for value in regional_names
            if isinstance(value, str) and value.strip()
        ))

        rows.append({
            "name": display_name,
            "category": category or "other",
            "preparation": preparation,
            **nutrient_values,
            "source_name": "Gemini AI draft (not an authoritative source)",
            "source_reference": "",
            "is_verified": "false",
            "regional_names": json.dumps(regional_names, ensure_ascii=False),
            "source_evidence": (
                "Gemini-generated preliminary estimate; no external source checked."
            ),
        })

    return rows


class Command(BaseCommand):
    help = (
        "Use the Gemini API free tier to draft candidate food composition rows. "
        "Drafts are unverified and require authoritative source review."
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
        parser.add_argument(
            "--batch-size",
            type=int,
            default=BATCH_SIZE,
            help=f"Foods per Gemini request (1-10; default {BATCH_SIZE}).",
        )

    def handle(self, *args, **options):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise CommandError(
                "GEMINI_API_KEY is not configured. Add it as a secret environment "
                "variable before running this command; never commit the key."
            )

        try:
            from google import genai
        except ImportError as exc:
            raise CommandError(
                "Gemini SDK is missing. Install requirements.txt first."
            ) from exc

        batch_size = options["batch_size"]
        if not 1 <= batch_size <= 10:
            raise CommandError("--batch-size must be between 1 and 10.")

        requested = []
        if options["foods"]:
            for name in options["foods"].split(","):
                clean_name = name.strip()
                if clean_name:
                    requested.append((clean_name, "other", ""))
        else:
            requested = DEFAULT_FOODS

        if not requested:
            raise CommandError("Provide at least one food name.")

        client = genai.Client(api_key=api_key)
        rows = []
        batches = [
            requested[index:index + batch_size]
            for index in range(0, len(requested), batch_size)
        ]

        for batch_number, food_batch in enumerate(batches, start=1):
            names = ", ".join(name for name, _, _ in food_batch)
            self.stdout.write(
                f"Drafting batch {batch_number}/{len(batches)}: {names}"
            )
            try:
                response = _generate_content_with_retries(
                    client,
                    options["model"],
                    _build_prompt(food_batch),
                )
                batch_rows = _parse_draft_rows(response.text, food_batch)
                rows.extend(batch_rows)
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Batch {batch_number}: validated {len(batch_rows)} draft rows."
                    )
                )
            except Exception as error:
                self.stderr.write(self.style.WARNING(
                    f"Batch {batch_number} failed after retry handling: {error}"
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
            f"Created {len(rows)} unverified AI-draft rows at {output}"
        ))
        self.stdout.write(
            "These are AI-generated estimates, not sourced or verified nutrition facts. "
            "Find and record an authoritative source, check every value, and only then "
            "change is_verified to true and import into the live catalogue."
        )
