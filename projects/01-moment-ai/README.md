# MOMent AI

**Your personal motherhood and family assistant.** A simple place to organise family reminders and everyday responsibilities.

## Live application

- **Live demo:** https://moment-rmt43v9kn-srisankarigit.vercel.app
- **Frontend:** Vercel
- **Backend API:** https://moment-ai-api-7l3t.onrender.com/api
- **Health check:** https://moment-ai-api-7l3t.onrender.com/api/health/

The live MVP is deployed and has been manually smoke-tested for account login, reminder creation, viewing, editing, and deletion. Reminder data remained available after logging out and signing in again. The dashboard was also checked in a mobile viewport.

## Current MVP features

- User registration and login
- Private, user-scoped reminders
- Create, view, edit, and delete reminders
- Reminder categories
- Required date/time form validation
- Responsive Next.js dashboard
- Django REST Framework API
- PostgreSQL database (Neon)

### Known limitation

During live testing, refreshing the browser returned the user to the login screen. Signing in again restored access to the saved reminders. Authentication/session persistence across a browser refresh needs further investigation.

## Roadmap

The following capabilities are planned and are **not currently available in the live MVP**:

- AI-assisted natural-language reminder drafting and clarification
- Recurring reminders
- Scheduled notifications
- WhatsApp integration

AI drafting is not configured in this release. An OpenAI API key is not required to use the current reminder features.

## Technology stack

- **Frontend:** Next.js (App Router), JavaScript
- **Backend:** Python, Django REST Framework
- **Database:** PostgreSQL on Neon
- **Frontend hosting:** Vercel
- **Backend hosting:** Render
- **Development approach:** AI-assisted development

## Project structure

- `backend/`: Django REST Framework API
- `frontend/`: Next.js App Router application
- `docs/`: product and architecture notes

## Local setup

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py test
python manage.py runserver
```

Without database environment variables, the backend uses SQLite for local development. For production, set `DATABASE_URL` to a PostgreSQL connection string.

### Frontend

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. The frontend expects the API at http://localhost:8000/api by default.

## Deployment

- **Backend:** Render, configured through `backend/render.yaml`. Set `DATABASE_URL` and `CORS_ALLOWED_ORIGINS` for the deployed environment.
- **Database:** Neon PostgreSQL; use a connection string with SSL.
- **Frontend:** Vercel; set the project root to `projects/01-moment-ai/frontend` and configure `NEXT_PUBLIC_API_URL` to the deployed backend API base, ending in `/api`.

## Security notes

Never commit `.env` files, API keys, database passwords, or production tokens. The current browser MVP stores access and refresh JWTs in localStorage. Review and strengthen the authentication/session design before broad production use; a secure HttpOnly-cookie backend-for-frontend, refresh-token rotation, and rate limiting are possible future hardening steps.

See [docs/DEPLOYMENT-CHECKLIST.md](docs/DEPLOYMENT-CHECKLIST.md) for deployment steps and public smoke tests.
