# Food Plate AI – API Design

**Version:** 1.0 (MVP draft)  
**Base path:** `/api/v1/`  
**Backend:** Django REST Framework  
**Format:** JSON over HTTPS; multipart upload for image files.

## 1. API conventions

- Require authentication for profile, family, meal, scan, and history endpoints.
- Use the authenticated account as the data owner. Never accept an owner user ID from the client.
- Return consistent JSON errors and appropriate HTTP status codes.
- Use UUID identifiers.
- Store timestamps in UTC and return ISO 8601 timestamps with timezone information.
- Validate all inputs on the server. The client must not submit authoritative nutrition totals.
- Paginate list endpoints.
- Version the API under `/api/v1/`.
- Keep AI-provider and image-storage integrations behind backend service interfaces.

## 2. Authentication

Authentication will use Django's selected authentication mechanism. The exact mechanism (session/CSRF or token-based) must be finalized before frontend integration.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/register/` | Create an account |
| POST | `/auth/login/` | Sign in |
| POST | `/auth/logout/` | Sign out |
| GET | `/auth/me/` | Current account and profile |

Do not return passwords, password hashes, provider secrets, or internal tokens in response bodies.

## 3. User profile

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/profile/` | Read current user's profile |
| PATCH | `/profile/` | Update optional measurements, activity, dietary preference and goal |

Example profile update:

```json
{
  "height_cm": "162.0",
  "weight_kg": "64.5",
  "activity_level": "moderate",
  "dietary_preference": "vegetarian",
  "primary_goal": "healthy_eating"
}
```

All measurements are optional. Explain why a field is requested and avoid collecting information that is not needed for the feature.

## 4. Family profiles

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/family-members/` | List profiles managed by the signed-in account |
| POST | `/family-members/` | Create a family profile |
| GET | `/family-members/{id}/` | Retrieve one owned profile |
| PATCH | `/family-members/{id}/` | Update an owned profile |
| DELETE | `/family-members/{id}/` | Deactivate a profile |

Family profiles are not separate login accounts in the MVP. Every operation must be scoped to the authenticated owner. Deletion should be a soft deactivation initially so meal history is retained.

## 5. Food reference search

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/foods/?search={term}` | Search verified food catalogue |
| GET | `/foods/{id}/` | Read one food reference |

Search should support canonical English names and curated regional aliases, including Tamil names. Only verified catalogue entries may supply automatic nutrition calculations.

## 6. Meal and scan workflow

### Recommended user journey

1. User chooses who the meal is for and selects meal type.
2. User takes or uploads a food photograph.
3. Backend creates a draft meal and scan record.
4. AI proposes one or more food identities and approximate portions.
5. Frontend displays the proposals and uncertainty; user can correct food names and portions.
6. Backend validates the user's selections and calculates nutrients from verified reference data.
7. User confirms; backend saves confirmed meal items and returns totals and goal-aware suggestions.

### Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/meals/` | Create a draft meal |
| GET | `/meals/` | List current user's meals; filter by date and meal type |
| GET | `/meals/{id}/` | Retrieve one owned meal with items |
| PATCH | `/meals/{id}/` | Update meal metadata while editable |
| DELETE | `/meals/{id}/` | Delete an owned draft or meal under retention rules |
| POST | `/meals/{id}/scan/` | Submit an image for food-identification proposals |
| GET | `/scans/{id}/` | Check scan status and retrieve proposals |
| POST | `/meals/{id}/confirm/` | Confirm reviewed foods and portions; calculate nutrition |
| POST | `/meals/{id}/items/` | Add a manually identified food item |
| PATCH | `/meals/{id}/items/{item_id}/` | Correct a food item or portion |
| DELETE | `/meals/{id}/items/{item_id}/` | Remove an item from an editable meal |

### Create a draft meal

```json
{
  "family_member_id": null,
  "meal_type": "lunch",
  "consumed_at": "2026-12-07T07:30:00Z"
}
```

### Submit an image

Use `multipart/form-data` with an `image` field. The backend must validate file type, size, and content; reject unsupported or unsafe uploads; and avoid logging image contents. The response may be asynchronous:

```json
{
  "scan_id": "uuid",
  "status": "pending"
}
```

### Example scan proposal

```json
{
  "scan_id": "uuid",
  "status": "needs_review",
  "proposals": [
    {
      "candidate_name": "idli",
      "matched_food_id": "uuid",
      "estimated_portion_grams": "120.0",
      "confidence": 0.87,
      "needs_user_confirmation": true
    },
    {
      "candidate_name": "sambar",
      "matched_food_id": "uuid",
      "estimated_portion_grams": "150.0",
      "confidence": 0.74,
      "needs_user_confirmation": true
    }
  ],
  "notice": "Food identification and portion sizes are estimates. Please review before saving."
}
```

The proposal structure is illustrative. The backend must not treat AI confidence as proof of correctness or expose unsupported confidence values as calibrated probabilities.

### Confirm reviewed foods

```json
{
  "items": [
    {
      "food_item_id": "uuid",
      "display_name": "Idli",
      "portion_grams": "120.0"
    },
    {
      "food_item_id": "uuid",
      "display_name": "Sambar",
      "portion_grams": "150.0"
    }
  ]
}
```

The backend resolves verified reference values, validates portions, calculates nutrient snapshots using decimal arithmetic, and saves the confirmed items in a database transaction. If an item cannot be matched to a verified reference, request manual selection or mark nutrition unavailable; do not invent values.

## 7. Nutrition summary and recommendations

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/meals/{id}/nutrition/` | Totals for confirmed items in one meal |
| GET | `/daily-summary/?date=YYYY-MM-DD&family_member_id={id}` | Confirmed daily totals |
| GET | `/meals/{id}/recommendations/` | Goal-aware suggestions for a meal |

Example nutrition response:

```json
{
  "meal_id": "uuid",
  "status": "confirmed",
  "totals": {
    "calories_kcal": "320.0",
    "protein_g": "11.4",
    "carbohydrates_g": "58.2",
    "fat_g": "4.1",
    "fibre_g": "5.8"
  },
  "is_estimate": true,
  "notice": "Values are estimates based on the confirmed foods, portions and available reference data."
}
```

The figures above are sample response values only, not nutrition facts for a particular meal. Goal recommendations should be explainable, non-medical, and based on the selected goal and confirmed meal data. Do not label a meal healthy or unhealthy based on a single score.

## 8. History

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/history/meals/?from=YYYY-MM-DD&to=YYYY-MM-DD` | Meal history for the current account |
| GET | `/history/daily/?from=YYYY-MM-DD&to=YYYY-MM-DD` | Daily confirmed nutrition summaries |

Support optional filters for meal type and family member. Enforce account ownership on every query and avoid leaking whether another account's UUID exists.

## 9. Standard error format

```json
{
  "error": {
    "code": "validation_error",
    "message": "Please review the highlighted fields.",
    "fields": {
      "portion_grams": ["Enter a portion greater than zero."]
    }
  }
}
```

Use appropriate HTTP status codes, including 400 for validation errors, 401 for unauthenticated requests, 403 for forbidden actions, 404 for resources not owned or not found, 413 for oversized uploads, and 429 for rate limits.

## 10. Security, privacy and reliability

- Enforce authentication and object-level ownership checks for every private resource.
- Validate uploaded images by content, size and allowed formats; do not trust filename or MIME type alone.
- Apply upload rate limits and reasonable request timeouts.
- Keep provider keys in server-side environment variables; never expose them to the browser.
- Do not send personal profile details to an AI provider unless necessary and explicitly disclosed.
- Define image retention, deletion, and provider-processing policies before enabling photo scanning.
- Do not log passwords, access tokens, raw images, or unnecessary personal data.
- Use transactions for meal confirmation and nutrient snapshot creation.
- Make scan retries safe; avoid creating duplicate meal items on repeated confirmation requests.
- Add automated tests for cross-account access, family-member ownership, upload validation, scan failures, corrections, confirmation, and nutrient calculations.

## 11. MVP implementation order

1. Authentication and profile endpoints.
2. Family-member CRUD and ownership validation.
3. Verified food catalogue and search.
4. Manual meal creation, food selection, portion entry and deterministic nutrition calculation.
5. Meal history and daily summaries.
6. Image upload and replaceable AI identification provider.
7. Review/confirmation flow and goal-aware recommendations.
8. Automated tests, privacy checks and responsive frontend integration.

**Important:** Build and test manual food entry and nutrition calculation before depending on image AI. This gives the MVP a useful, testable core even when a free AI provider is unavailable or rate-limited.
