# Food Plate AI — nutrition data sourcing policy

## First source to evaluate

**Indian Food Composition Tables (IFCT) 2017**, National Institute of Nutrition (ICMR), Hyderabad.

- Official NIN publications page: https://www.nin.res.in/downloads/
- Official IFCT 2017 PDF: https://www.nin.res.in/ebooks/IFCT2017.pdf
- FAO food-composition resource record: https://www.fao.org/food-composition/tables-and-databases/detail/%28country--date%29-title-9/en

IFCT 2017 reports composition for 528 key foods. Except for eggs, its food-component data are for raw foods. Therefore, raw ingredient values must not be labelled as cooked-food values or as complete recipe nutrition.

### Important reuse restriction

The IFCT 2017 copyright notice encourages use and dissemination, and permits reproduction for personal use with full acknowledgement. It also states that storing or reproducing any part of the publication in an electronic format to create a product requires prior written permission from the National Institute of Nutrition, Hyderabad.

**Decision for Food Plate AI:** do not bulk-copy, import, bundle, or redistribute IFCT nutrient rows in this application until written permission covering this product and its intended distribution is obtained. A public PDF, FAO catalogue entry, third-party package, or attribution alone is not that permission. Keep IFCT as a research/reference source until permission is documented.

## USDA FoodData Central — approved open-data candidate

USDA states that FoodData Central data are public domain under CC0 1.0 Universal. No permission is required for reuse; USDA requests source attribution. Official licensing: https://fdc.nal.usda.gov/api-guide/

Official downloads and field documentation: https://fdc.nal.usda.gov/download-datasets/

### Choose the correct USDA data type

- **Foundation Foods (October 2026):** analytically derived data for individual samples of commodity and commodity-derived minimally processed foods. Use for suitable ingredient records; do not assume a Foundation record describes a cooked dish.
- **FNDDS 2021–2023 (October 2024 release):** survey foods and beverages with nutrient values and portion weights. The official factsheet describes 5,432 main food/beverage descriptions and nutrient values for 64 nutrients/components. It can help identify prepared-food records, but its survey context is the United States and it is not an Indian recipe database.
- **SR Legacy (April 2018):** historic USDA food-component records. It includes useful cooked-food records but is a final, non-updating dataset. Use only when the exact food identity and preparation match.

Official data-type comparison: https://fdc.nal.usda.gov/data-documentation/
FNDDS factsheet: https://www.ars.usda.gov/ARSUserFiles/80400530/pdf/fndds/FNDDS_2021_2023_factsheet.pdf

### First candidate for manual review — not yet imported

- Food: Rice, white, long-grain, regular, unenriched, cooked without salt
- Dataset: USDA SR Legacy
- FDC ID: 169757
- Official record: https://fdc.nal.usda.gov/fdc-app.html#/food-details/169757/nutrients
- Intended use: a reference for that exact long-grain white rice preparation only.

This is **not** a substitute for sona masoori, ponni, or basmati rice. Do not map it to those varieties without a validated match. Nutrient values must be extracted from the official USDA record and checked against the CSV nutrient identifiers before import.

### Initial catalogue scope

Start with exact, well-supported generic matches (for example, plain cooked white rice, plain cooked oats, boiled egg, and selected plain cooked vegetables or legumes) only after checking the official record description, preparation, nutrient values, and source ID. These are review candidates, not approved entries. Do not imply they represent South Indian varieties or recipes.

For Indian dishes such as idli, dosa, sambar, rasam, pongal, biryani, and curries, prefer a licensed Indian recipe-composition source or calculate from a documented recipe with ingredient weights and cooking yield. Do not approximate a composite dish with a single generic ingredient record.

## Recipe data

The 2024 Indian Nutrient Databank research describes 1,095 individual food items and 1,014 Indian recipes. Its research paper is open access, but the paper's licence does not automatically grant permission to redistribute every underlying dataset. The public dataset repository does not provide a clear data redistribution licence.

- Research paper: https://pmc.ncbi.nlm.nih.gov/articles/PMC11277795/
- Data project: https://github.com/lindsayjaacks/Indian-Nutrient-Databank-INDB-

**Decision for Food Plate AI:** do not bundle or redistribute INDB records until the dataset authors and relevant upstream rights holders provide explicit permission or a clear applicable licence is verified.

## Alternative source review

Potential alternatives must be reviewed record-by-record for provenance, preparation state, accuracy, licence scope, attribution, and share-alike obligations before use.

- USDA FoodData Central data are public domain/CC0 and can help fill generic-food gaps, but should not be treated as a substitute for Indian-specific measurements.
- Open Food Facts uses ODbL for its database and DbCL for individual contents. Its user-contributed nutrition values are not guaranteed to be accurate or complete; evaluate whether its product-label data fit a particular packaged-food use case.
- Third-party datasets that claim CC BY or another open licence but reproduce IFCT/INDB-derived values must not be assumed to override upstream restrictions. Verify the authority to relicense the underlying data.

## Product rules

1. Every food record must identify its source and, where available, a source URL and original source record ID.
2. Record dataset name, release/version, licence name and URL, and the retrieval/review date for every imported dataset.
3. Only reviewed records with `is_verified=true` appear in food search or can be used to log a meal.
4. Store the preparation state explicitly. Raw, boiled, steamed, roasted and cooked entries are not interchangeable.
5. Do not invent missing nutrient values or fill them with values from a visually similar food.
6. Do not use a raw ingredient value as the nutrition value for a prepared composite dish.
7. Keep dataset attribution, licence name, licence URL, permission evidence/reference, and import date with each imported dataset.
8. User-entered portion weights are converted to nutrients on the server from the selected verified record. AI image recognition may suggest a food identity or portion, but it must not authoritatively set nutrition values.
9. Do not mark a record verified until both its nutritional provenance and its right to use it in this product have been reviewed.

## Import workflow

A CSV import command is available at:

```bash
python manage.py import_food_catalogue path/to/food-catalogue.csv --dry-run
python manage.py import_food_catalogue path/to/food-catalogue.csv
```

Use `--update` only when intentionally refreshing existing records by exact food name. The template is at `backend/data/food-catalogue-template.csv`.

Do not mark imported records verified until the food identity, preparation state, nutrient units, source and reuse rights have been reviewed.
