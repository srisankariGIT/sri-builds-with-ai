# Food Plate AI — food catalogue workflow

## Why the catalogue is reviewed

The API exposes only `FoodItem` records marked `is_verified=true`. Meal creation accepts a food ID and portion in grams; the backend calculates nutrients from that reviewed reference rather than trusting browser- or AI-supplied calorie values.

## Source and reuse policy

The preferred Indian reference is the **Indian Food Composition Tables 2017 (IFCT 2017)**, published by the National Institute of Nutrition, Indian Council of Medical Research. The official publication is available from NIN:

- https://www.nin.res.in/ebooks/IFCT2017_16122024.pdf
- ICMR overview: https://www.icmr.gov.in/advancing-biomedical-research

ICMR describes IFCT 2017 as covering 151 food components for 528 key Indian foods. The tables are primarily for raw foods (eggs are an exception), so do not label raw values as cooked-food values. Record the exact food state/preparation and source page/table when reviewing an entry.

**Important rights check:** IFCT 2017's publication notice states that reproducing its data electronically to create a product requires prior written permission from NIN. Do not copy IFCT nutrient values into this repository, database, or shipped product until the required permission has been obtained. A public PDF link is not permission to redistribute its contents. Keep any licensed extraction in an appropriately access-controlled workflow and record the permission details before production use.

Other sources must be evaluated for accuracy, food state, coverage, and redistribution rights before their values are imported. Do not estimate or invent missing nutrient values to fill catalogue gaps.

## CSV format

Start from `food_catalogue_template.csv`. Required fields:

- `name`, `category`, `preparation`
- calories, protein, carbohydrates, fat, and fibre per 100 g edible portion
- `source_name`, `source_reference`, `is_verified`

Optional `regional_names` is a JSON array encoded in one CSV cell, for example `[""idli arisi"", ""steamed rice cake""]`. This supports regional search without changing the canonical food name.

Use `is_verified=false` for unreviewed entries. Only a reviewer-approved row with a documented, legally usable source should be set to `true`.

## Import and review

From the backend directory:

```bash
python manage.py import_food_catalogue path/to/food_catalogue.csv --dry-run
python manage.py import_food_catalogue path/to/food_catalogue.csv
```

The importer supports `--update` for intentional exact-name updates. Review the dry-run output first. After import, verify the API search and a sample meal calculation before treating the catalogue as production-ready.

## Current launch limitation

An empty verified catalogue means food search will correctly return no matches and users cannot save a meal yet. Do not advertise meal logging as end-to-end ready until reviewed catalogue rows are available and the deployed API has been tested.
