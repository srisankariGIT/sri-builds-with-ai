# Food Plate AI frontend

Next.js 15 + React 19 + TypeScript + Tailwind CSS.

## Run locally

```bash
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_BASE_URL` to the Django API root, including `/api` (for example, `https://your-api.example.com/api`). The default is `http://localhost:8000/api`.

## Current scope

- Responsive product landing page using the agreed dark navy / electric green identity.
- Verified food catalogue search connected to `GET /api/foods/`.
- Graceful handling for an empty catalogue and unavailable API.

## Not implemented yet

Authentication, family profiles, photo upload/recognition, meal logging, nutrition goals, and history are not wired yet. Do not advertise this scaffold as a complete production MVP until those flows, food data, deployment configuration, and end-to-end tests are complete.
