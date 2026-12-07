# Food Plate AI – System Architecture

**Version:** 1.0 (MVP draft)  
**Product:** Food Plate AI  
**Initial market:** India, with an initial focus on Indian and South Indian foods  
**Architecture style:** Modular web application with a replaceable AI integration

## 1. Architecture goals

- Deliver a useful MVP without depending on paid AI services.
- Keep nutrition calculations deterministic and server-side.
- Treat image AI as an optional identification assistant, not a source of authoritative nutrition facts.
- Keep user confirmation between AI proposals and saved meal records.
- Isolate each account's data and support family profiles.
- Keep provider integrations replaceable to avoid vendor lock-in.
- Deploy using free-tier services only where their current limits and terms permit.

## 2. High-level system

    Mobile / Desktop Browser
              |
              | HTTPS
              v
    Next.js + Tailwind Frontend
              |
              | JSON API / multipart image upload
              v
    Django REST Framework Backend
              |
              +------ Authentication & Authorization
              |
              +------ Profile / Family / Meal Services
              |
              +------ Food Catalogue & Nutrition Calculator
              |
              +------ Scan Orchestration Service
              |                 |
              |                 v
              |          Replaceable AI Provider
              |
              +------ Recommendation Rules
              |
              v
    PostgreSQL Database

    Image upload --> Private object storage (provider to be selected)

The browser communicates with the backend API. It must never connect directly to PostgreSQL or hold private AI-provider credentials.

## 3. Frontend

**Technology:** Next.js, React and Tailwind CSS.

Responsibilities:
- Responsive sign-up, sign-in and profile screens.
- Optional family-member selection and management.
- Camera capture and image upload, subject to browser/device permission.
- Manual food search and entry.
- Review screen for AI-proposed foods and portions.
- Editing food names and portion sizes before confirmation.
- Meal totals, daily summaries, history and goal-aware suggestions.
- Clear estimate labels, empty states, loading states and recoverable errors.

Design direction:
- Dark navy foundation with electric green accents.
- Mobile-first layout with readable nutrition figures and accessible contrast.
- Do not rely on colour alone to communicate warnings or nutrition status.
- Avoid presenting a single score as a medical or definitive health judgement.

## 4. Backend modules

**Technology:** Python, Django and Django REST Framework.

| Module | Responsibility |
|---|---|
| accounts | Authentication and user profile |
| family | Family-member profiles and ownership |
| foods | Verified food catalogue and regional aliases |
| meals | Meal records, meal items and history |
| nutrition | Decimal-based nutrient calculations and summaries |
| scans | Image validation, scan lifecycle and AI proposals |
| recommendations | Explainable, goal-aware rules |
| common | Shared permissions, validation, errors and utilities |

Keep business logic in service functions rather than placing complex calculations in API views or frontend components.

## 5. Data and nutrition flow

### Manual entry (first implementation)

1. User chooses a food from the verified catalogue or enters a supported manual selection.
2. User supplies or adjusts the edible portion in grams.
3. Backend validates the food and portion.
4. Backend calculates calories, protein, carbohydrates, fat and fibre from reference values per 100 g.
5. User confirms the meal.
6. Backend saves nutrient snapshots and returns meal totals.

Formula:

nutrient amount = reference value per 100 g × portion grams / 100

Use decimal arithmetic and a documented rounding policy. If no verified reference is available, show nutrition as unavailable rather than fabricating a value.

### Image-assisted entry (later MVP stage)

1. User grants camera/photo access and selects an image.
2. Frontend uploads the image securely to the backend.
3. Backend validates file content, format and size.
4. Scan service sends only necessary image data to the configured AI provider.
5. Provider returns candidate food labels and, if supported, portion estimates.
6. Backend maps candidates to the verified food catalogue.
7. Frontend asks the user to review and correct candidates and portions.
8. Backend calculates nutrition from verified catalogue values only after confirmation.

AI confidence is an indicator for review, not a guarantee. Image-based portion estimation can be inaccurate, especially for hidden ingredients, mixed dishes, oils and food depth.

## 6. AI provider boundary

Define a provider-neutral interface, for example:

- identify_foods(image)
- Return structured candidate labels and optional estimates.
- Normalize provider errors into safe internal error codes.
- Support timeouts, retries with limits, and rate-limit handling.
- Never allow provider output to write directly to meal or nutrition tables.

The first implementation should work without an AI provider through manual food selection. Select a vision provider only after checking free-tier limits, availability, image-processing terms, privacy, regional access and whether a payment method is required. Do not promise that a provider will remain free.

## 7. Recommendation engine

Start with transparent backend rules rather than an LLM deciding nutritional advice.

Inputs:
- User-selected goal.
- Dietary preference.
- Confirmed meal items and calculated nutrients.
- Optional profile data only when relevant and appropriate.

Outputs:
- Simple suggestions such as considering a protein-rich accompaniment or adding vegetables.
- A short explanation of which confirmed meal information informed the suggestion.
- No diagnosis, disease treatment, guaranteed weight outcomes or rigid prescriptions.

The same confirmed meal data can be used for healthy eating, weight management or muscle building; only the recommendation framing changes with the user's selected goal.

## 8. Database and storage

**Database:** PostgreSQL.

- Store accounts, profiles, family members, food references, meals, scan metadata, confirmed meal items and recommendations.
- Use UUID identifiers, ownership checks, indexes and timezone-aware timestamps.
- Store nutrient snapshots with confirmed meal items.
- Do not store uploaded image binaries in PostgreSQL.

**Image storage:** Provider not selected yet.

Before choosing storage, verify free-tier quotas, private-object access, upload limits, deletion controls, data location and terms. Do not use permanent public image URLs for private meal photos by default. Define a retention period and deletion workflow before launch.

## 9. Deployment topology

Proposed deployment, subject to free-tier verification:

- Frontend: Vercel.
- Backend: Render or another suitable free-tier Python host.
- Database: PostgreSQL service with a verified free tier.
- Image storage: selected private object-storage service, only if a suitable free option is available.

Important operational constraints:
- Free services may sleep, have usage limits, restrict background jobs or change terms.
- A sleeping backend can make the first request slow.
- Do not add a paid dependency or request payment-card details for the MVP.
- Keep environment variables and secrets on the server.
- Configure CORS, HTTPS, allowed hosts, database backups and health checks.
- Do not claim production readiness until deployment, security and recovery tests pass.

## 10. Security and privacy boundaries

- Enforce authentication and account ownership on every private API endpoint.
- Derive account ownership from the authenticated session/token.
- Validate family-member ownership before associating a meal.
- Validate uploaded files by actual content and enforce size limits.
- Keep provider secrets out of frontend bundles and Git history.
- Minimize personal data sent to third-party AI services.
- Disclose external image processing before users upload photographs.
- Define image retention and deletion behavior.
- Avoid logging tokens, raw photographs or unnecessary personal details.
- Use secure transport and appropriate CSRF/session or token protections.
- Test cross-account access and file access controls.

## 11. Testing strategy

### Backend
- Unit tests for nutrient calculations, rounding and totals.
- API tests for authentication and profile validation.
- Ownership tests for meals, scans and family members.
- Food catalogue search and alias tests.
- Upload validation and scan-provider failure tests.
- Confirmation transaction and duplicate-submission tests.
- Recommendation rule tests.

### Frontend
- Mobile and desktop responsive checks.
- Camera permission denied and unsupported-browser states.
- Upload progress, provider timeout and retry states.
- Food correction and portion-editing flows.
- Accessible labels, keyboard navigation and readable contrast.

### End-to-end
- Register, sign in and create a profile.
- Add a meal manually, confirm it and verify calculated totals.
- Review and correct a scan proposal when AI is configured.
- Verify meal history and daily summaries.
- Verify that one account cannot access another account's records.

## 12. Implementation milestones

1. Repository foundation and product documentation.
2. Django project, PostgreSQL connection and environment setup.
3. Authentication, profile and family APIs.
4. Verified food catalogue and search.
5. Manual meal creation and nutrition calculation.
6. Meal history and daily summary.
7. Responsive Next.js screens and API integration.
8. Image upload and provider-neutral scan workflow.
9. User review/confirmation and recommendations.
10. Automated tests, privacy/security checks and free-tier deployment.

## 13. Decisions still to confirm

- Exact authentication approach.
- Verified initial nutrition dataset and its licensing/source attribution.
- Image storage provider and retention period.
- Vision AI provider, if a genuinely suitable free tier is available.
- Hosting/database combination after checking current free-tier conditions.

These choices remain open intentionally; the architecture should not depend on a provider before it is evaluated.
