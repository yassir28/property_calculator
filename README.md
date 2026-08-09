# Property Investment Calculator

German rental-property investment calculator: purchase price, financing, running costs
and tax → cash flow, yield, ROE and an equity/debt curve. Includes an optional
Claude-powered assistant (deal interpretation, German due-diligence checklist).

## Status quo

- **Single commit** (`Initial commit: property investment calculator`), no history to speak of yet.
- Working end-to-end locally-runnable app, but **never actually run/installed** in this checkout:
  - `backend/core/vendor/` not installed (no `composer install` yet)
  - `backend/core/.env` has no `APP_KEY` generated yet
- No tests exist anywhere (backend or frontend).
- No CI configured.

## Architecture

```
frontend/          static HTML/CSS/vanilla JS, served by nginx (Dockerfile)
backend/core/       Laravel 10 API (PHP 8.1+), serves only the assistant endpoints
backend/packages/assistant/   local Composer package (path repo), Anthropic API wrapper
docker-compose.yml  backend:8000, frontend:8081
```

- **All calculator math lives in the frontend** (`frontend/app.js` `compute()`), computed
  client-side, live on slider input. The Laravel backend is **not** used for the calculation
  itself — it exists solely to proxy two AI-assistant calls.
- **Assistant flow**: frontend bubble → `POST /api/assistant/interpret` or
  `/api/assistant/due-diligence` → `AssistantController` → Anthropic Messages API
  (`ANTHROPIC_API_KEY` from `backend/core/.env`, model via `ANTHROPIC_MODEL`,
  default `claude-sonnet-4-5`) → raw text returned to the UI.
- The assistant module is a **separate local Composer package**
  (`propcalc/assistant`, path-repo'd from `backend/core/composer.json`), its own
  routes/config/controller under `backend/packages/assistant/`. Otherwise it's a stock
  `laravel/laravel` skeleton — no custom models, migrations, or DB usage beyond Laravel defaults.

## Running it

```
cd backend/core && cp .env.example .env   # if .env missing/incomplete
composer install
php artisan key:generate
# set ANTHROPIC_API_KEY in backend/core/.env for the assistant buttons to work
docker compose up --build
```
Frontend → http://localhost:8081, backend API → http://localhost:8000/api.

Frontend talks to the backend via `API_BASE` (`window.API_BASE`, defaults to
`http://localhost:8000/api`) — override if the backend isn't on localhost:8000.

## Notable non-obvious things

- Acquisition-cost % auto-fills from a hardcoded per-Bundesland property-transfer-tax
  table in `app.js` (`NOTARY_BROKER_PCT = 5.5` added on top) — picking a state locks the
  acquisition % input; "Custom" unlocks manual entry.
- Equity/debt curve (`equityDebtCurve`) is a simple fixed-rate amortization projected
  15 years forward, recomputed entirely client-side.
- No auth, no persistence — every "case" is just the current slider state kept in
  `window.currentCase`, nothing is saved server-side or in a DB.

## Likely next steps

- Decide if the calculator logic should move server-side (currently only exists in JS,
  so no server-side validation/reuse e.g. for saved cases or an API consumer).
- Add tests (none exist).
- `composer install` + key:generate before first real run.
