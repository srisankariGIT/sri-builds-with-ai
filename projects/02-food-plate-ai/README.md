# Food Plate AI

**Your AI Food & Nutrition Assistant**  
Part of **Sri Builds with AI**.

## Product direction

Food Plate AI helps individuals and families understand Indian meals through food-photo analysis, estimated nutrition, balanced-plate feedback, and goal-aware recommendations.

### Confirmed MVP decisions

- **Audience:** Individuals and families
- **Goals:** Healthy eating, weight management, and muscle building
- **Business model:** Completely free MVP
- **Initial market:** India
- **Food focus:** Indian meals, with strong South Indian support
- **Visual theme:** Dark navy with electric green accents

## MVP capabilities

1. User accounts and nutrition profiles
2. Food photo upload and camera capture
3. Multi-item food identification
4. User-correctable portion estimates
5. Nutrition estimates for calories, protein, carbohydrates, fat, and fibre
6. Balanced-plate assessment
7. Goal-aware recommendations
8. Daily meal logging and history
9. Separate family member profiles

## Technical direction

- Frontend: Next.js and Tailwind CSS
- Backend: Django REST Framework
- Database: PostgreSQL
- AI: Replaceable vision-provider integration
- Nutrition: Reference food database and deterministic backend calculations
- Deployment target: Vercel (frontend) and Render (backend), subject to free-tier verification

## Accuracy and safety principles

- AI proposes food identities; users can correct them.
- Nutrition values come from a reference dataset and transparent portion calculations, not free-form LLM guesses.
- Estimates must be labelled as estimates and show uncertainty where appropriate.
- Do not present the app as a medical diagnosis or treatment tool.
- No paid services or payment-card requirement in the MVP.

## Project structure (planned)

```text
02-food-plate-ai/
├── README.md
├── docs/
│   ├── requirements.md
│   ├── architecture.md
│   ├── database-design.md
│   └── api-design.md
├── frontend/
└── backend/
```

## Development status

**Day 1 – Foundation**

- [x] Confirm product decisions
- [x] Create isolated project workspace
- [ ] Finalize database schema
- [ ] Finalize API contract
- [ ] Scaffold frontend and backend
- [ ] Add initial test plan

This project is maintained independently from MOMent AI within the Sri Builds with AI repository.
