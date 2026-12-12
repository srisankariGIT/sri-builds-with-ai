# Food Plate AI – Database Design

**Version:** 1.0 (MVP draft)  
**Database:** PostgreSQL  
**Backend:** Django REST Framework

## 1. Design principles

- Use Django's configured authentication user as the account identity; do not create a second password table.
- Keep each account's data isolated by ownership checks in the API.
- Support a single user and optional family-member profiles.
- Keep the nutrition reference dataset separate from user meal records.
- Store nutrient snapshots on meal items so historical meal totals do not silently change when reference data is updated.
- Treat AI output as a proposal. Persist only after the user reviews and confirms the identified foods and portions.
- Store image object keys/URLs, not image binary data, in PostgreSQL. Use private storage and access controls when an image-storage provider is selected.

## 2. Entities and relationships

### UserProfile
One-to-one with Django User.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| user_id | FK, unique | Django user |
| date_of_birth | Date, nullable | Optional; collect only if needed |
| height_cm | Decimal, nullable | Optional |
| weight_kg | Decimal, nullable | Optional |
| activity_level | Choice, nullable | User-selected |
| dietary_preference | Choice | vegetarian, eggetarian, non_vegetarian, vegan, other |
| primary_goal | Choice | healthy_eating, weight_management, muscle_building |
| created_at / updated_at | Timestamps | Audit |

### FamilyMember
A profile managed by an account owner. It is not a separate login in the MVP.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| owner_user_id | FK | Account that manages this profile |
| display_name | Varchar | Required |
| date_of_birth | Date, nullable | Optional |
| dietary_preference | Choice, nullable | Per-member preference |
| primary_goal | Choice, nullable | Per-member goal |
| is_active | Boolean | Soft-disable profile |
| created_at / updated_at | Timestamps | Audit |

### FoodItem
Curated food reference data. Nutrients are normalized to a 100 g edible-portion basis.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| name | Varchar | Canonical name |
| regional_names | JSONB | Tamil and other regional aliases |
| category | Choice | grain, pulse, vegetable, fruit, dairy, egg, meat, other |
| preparation | Varchar, nullable | e.g. cooked, boiled, fried |
| calories_kcal_per_100g | Decimal | Reference value |
| protein_g_per_100g | Decimal | Reference value |
| carbohydrates_g_per_100g | Decimal | Reference value |
| fat_g_per_100g | Decimal | Reference value |
| fibre_g_per_100g | Decimal | Reference value |
| source_name | Varchar | Dataset/source attribution |
| source_reference | Varchar, nullable | Source identifier or URL |
| is_verified | Boolean | Reviewed reference entry |
| updated_at | Timestamp | Dataset maintenance |

### Meal
A meal event owned by an account, optionally associated with a family member.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| owner_user_id | FK | Data owner |
| family_member_id | FK, nullable | Must belong to owner |
| meal_type | Choice | breakfast, lunch, snack, dinner, other |
| consumed_at | Timestamp | User-local meal time stored consistently |
| image_storage_key | Varchar, nullable | Private object-storage key |
| status | Choice | draft, confirmed, failed |
| notes | Text, nullable | Optional user note |
| created_at / updated_at | Timestamps | Audit |

### MealScan
Tracks an AI scan attempt and its review state.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| meal_id | FK | Associated meal |
| provider | Varchar | AI provider identifier |
| model_version | Varchar, nullable | Model/version used |
| status | Choice | pending, completed, needs_review, failed |
| raw_result | JSONB | Structured provider output; exclude secrets |
| error_code | Varchar, nullable | Safe diagnostic code |
| created_at / completed_at | Timestamps | Audit |

### MealItem
A confirmed food item and portion within a meal.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| meal_id | FK | Parent meal |
| food_item_id | FK, nullable | Null for user-entered unmatched food |
| display_name | Varchar | Confirmed food name |
| portion_grams | Decimal | User-confirmed edible portion |
| identification_confidence | Decimal, nullable | AI confidence if available |
| calories_kcal | Decimal | Calculated snapshot |
| protein_g | Decimal | Calculated snapshot |
| carbohydrates_g | Decimal | Calculated snapshot |
| fat_g | Decimal | Calculated snapshot |
| fibre_g | Decimal | Calculated snapshot |
| calculation_basis | JSONB | Reference item/version and calculation details |
| confirmed_by_user | Boolean | Only confirmed items count in final totals |
| created_at / updated_at | Timestamps | Audit |

### MealRecommendation
Stores goal-aware suggestions associated with a meal.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| meal_id | FK | Associated meal |
| goal | Choice | healthy_eating, weight_management, muscle_building |
| recommendation_type | Choice | add, reduce, swap, general |
| message | Text | Plain-language suggestion |
| rationale | Text, nullable | Explain the basis |
| created_at | Timestamp | Audit |

## 3. Relationships

- Django User 1 → 1 UserProfile
- Django User 1 → many FamilyMembers
- Django User 1 → many Meals
- FamilyMember 1 → many Meals (optional association)
- Meal 1 → many MealScans
- Meal 1 → many MealItems
- FoodItem 1 → many MealItems
- Meal 1 → many MealRecommendations

## 4. Data integrity and security

1. Every meal query must be scoped to the authenticated owner.
2. A family_member_id supplied for a meal must belong to the authenticated owner.
3. Never trust owner_user_id from request payloads; derive it from the authenticated user.
4. Use UUID primary keys and timezone-aware timestamps.
5. Validate portion_grams as positive and enforce sensible upper bounds.
6. Nutrient snapshots are calculated server-side from verified reference values and confirmed portions.
7. Reject or flag unknown foods instead of inventing nutrient values.
8. Restrict image access; do not expose public image URLs by default.
9. Define retention and deletion behavior for uploaded photographs.
10. Do not store passwords, API keys, or provider secrets in these tables.

## 5. Nutrition calculation

For a food reference value expressed per 100 g:

nutrient_amount = nutrient_per_100g × confirmed_portion_grams / 100

Calculate each nutrient on the backend using decimal arithmetic and a documented rounding policy. Meal totals are the sum of confirmed MealItem snapshots. Mixed dishes should have their own verified reference entries or be represented as user-reviewable ingredient components; do not assume a generic recipe is exact.

## 6. Indexes and constraints

- Unique constraint on UserProfile.user_id.
- Index Meal(owner_user_id, consumed_at).
- Index Meal(owner_user_id, meal_type, consumed_at).
- Index FamilyMember(owner_user_id, is_active).
- Index MealItem(meal_id).
- Index FoodItem(name) and appropriate alias/search support.
- Check constraints for positive portions and non-negative nutrient values.
- Enforce family-member ownership in application validation and, where practical, database-level constraints.

## 7. MVP scope notes

- Family members are managed profiles, not independent authenticated accounts.
- Food reference data starts with a small, reviewed Indian-food catalogue and expands iteratively.
- Daily summaries are derived from confirmed meal items; a separate daily-total table is not required initially.
- Weight history, medical conditions, prescriptions, barcode scanning, meal planning, and clinical diet advice are outside MVP scope.
- Any age-specific or health-condition-specific nutrition guidance requires additional safeguards and is not part of the initial release.

## 8. Open implementation choices

Before production implementation, decide the image storage provider, initial verified nutrition dataset and AI provider based on availability, privacy, licensing, and genuinely free-tier limits. Keep these integrations replaceable.
