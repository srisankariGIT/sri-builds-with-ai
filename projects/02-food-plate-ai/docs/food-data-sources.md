# Food Plate AI — nutrition data sourcing policy

## First source to evaluate

**Indian Food Composition Tables (IFCT) 2017**, National Institute of Nutrition (ICMR), Hyderabad.

- Official NIN publications page: https://www.nin.res.in/downloads/
- Official IFCT 2017 PDF: https://www.nin.res.in/ebooks/IFCT2017.pdf
- FAO food-composition resource record: https://www.fao.org/food-composition/tables-and-databases/detail/%28country--date%29-title-9/en

IFCT 2017 reports composition for 528 key foods. Except for eggs, its food-component data are for raw foods. Therefore, raw ingredient values must not be labelled as cooked-food values or as complete recipe nutrition.

## Recipe data

The 2024 Indian Nutrient Databank research describes 1,095 individual food items and 1,014 Indian recipes. Its research paper is open access, but the paper's licence does not automatically grant permission to redistribute every underlying dataset. Confirm the dataset's own reuse terms before bundling recipe values in this public application.

- Research paper: https://pmc.ncbi.nlm.nih.gov/articles/PMC11277795/
- Data project: https://github.com/lindsayjaacks/Indian-Nutrient-Databank-INDB-

## Product rules

1. Every food record must identify its source and, where available, a source URL.
2. Only reviewed records with `is_verified=true` appear in food search or can be used to log a meal.
3. Store the preparation state explicitly. Raw, boiled, steamed, roasted and cooked entries are not interchangeable.
4. Do not invent missing nutrient values or fill them with values from a visually similar food.
5. Do not use a raw ingredient value as the nutrition value for a prepared composite dish.
6. Keep dataset attribution and licence information with each imported dataset.
7. User-entered portion weights are converted to nutrients on the server from the selected verified record. AI image recognition may suggest a food identity or portion, but it must not authoritatively set nutrition values.

## Import workflow

A CSV import command is available at:

```bash
python manage.py import_food_catalogue path/to/food-catalogue.csv --dry-run
python manage.py import_food_catalogue path/to/food-catalogue.csv
```

Use `--update` only when intentionally refreshing existing records by exact food name. The template is at `backend/data/food-catalogue-template.csv`.

Do not mark imported records verified until the food identity, preparation state, nutrient units, source and reuse rights have been reviewed.
