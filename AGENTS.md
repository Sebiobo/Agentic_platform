# AGENTS.md

## Project overview

BuildAI is a full-stack application generator project with:

- a FastAPI + SQLAlchemy async backend in `backend/`
- a React + TypeScript + Vite frontend in `frontend/`

The root `README.md` is currently empty. The frontend has its own README at
`frontend/README.md`.

## Setup

### Backend

Requirements: Python >= 3.12 and `uv`.

```bash
cd backend
uv sync
```

The backend reads these environment variables from `backend/.env`:

- `DATABASE_URL`
- `SECRET_KEY`
- `ALGORITHM`
- `ACCESS_TOKEN_EXPIRE_MINUTES`

See `backend/config.py`. Never commit `.env`.

Apply migrations:

```bash
cd backend
uv run alembic upgrade head
```

A typical development server command, inferred from the project layout and the
`uvicorn` dependency (not documented in a README):

```bash
cd backend
uv run uvicorn main:app --reload --no-proxy-headers
```

`--no-proxy-headers` stops clients from faking their IP through
`X-Forwarded-For`, which the login rate limit relies on. Leave it out only
behind a trusted proxy that overwrites that header.

Run commands from `backend/` because imports are top-level
(`from api...`, `from core...`, etc.).

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

The Vite dev server proxies `/api` to `http://localhost:8000`.

## Commands

### Frontend

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start Vite dev server |
| `npm run build` | Type-check and production build |
| `npm run lint` | Run Oxlint |
| `npm run typecheck` | Run TypeScript type-check only |
| `npm run check` | Type-check and lint |

### Backend

Ruff is the backend lint tool listed in `backend/pyproject.toml`. No script or
Makefile documents the exact invocation; the inferred command is:

```bash
cd backend
uv run ruff check .
```

Do not claim a backend type-check or test suite exists: none is currently
configured.

## Directory structure

### Backend

- `backend/main.py` — FastAPI app and router registration.
- `backend/api/routes/` — one route module per resource.
- `backend/api/deps.py` — shared FastAPI dependencies.
- `backend/services/` — business logic and database operations.
- `backend/models/` — SQLAlchemy ORM models.
- `backend/schemas/` — Pydantic request/response schemas.
- `backend/db/` — SQLAlchemy base, engine, and session.
- `backend/core/` — security helpers.
- `backend/alembic/` — Alembic configuration and migrations.

### Frontend

- `frontend/src/pages/` — route-level pages.
- `frontend/src/features/<name>/` — feature-specific API, context, hooks, and components.
- `frontend/src/components/ui/` — shared generic UI.
- `frontend/src/components/layout/` — layout/shell components.
- `frontend/src/lib/` — shared infrastructure such as `apiClient` and token storage.
- `frontend/src/styles/` — global reset, base styles, and design tokens.

Dependency direction must remain:

`pages` -> `features` -> `components` and `lib`

`components` and `lib` must not import from `features`.

## Architecture rules

### Backend

- Routes call services; routes should not query the database directly.
- Put business logic in `backend/services/`.
- Put ORM models in `backend/models/`.
- Put Pydantic contracts in `backend/schemas/`.
- Use async SQLAlchemy and the `DbSession` / `CurrentUser` dependencies from
  `backend/api/deps.py`.
- Use `Annotated` dependencies, `response_model`, and explicit HTTP status codes
  in route definitions.
- Create migrations with Alembic, never by hand:

```bash
cd backend
uv run alembic revision --autogenerate -m "describe change"
```

- Review generated migrations before applying them.

### Frontend

- Organize new feature code under `frontend/src/features/<name>/`.
- Put shared generic UI in `frontend/src/components/ui/`.
- Put layout components in `frontend/src/components/layout/`.
- Use React Context providers and separate `context.ts` / `use*.ts` hooks,
  following the existing features (`auth`, `chat`, `projects`, `builds`,
  `planner`).
- Use the shared `apiFetch` helper from `frontend/src/lib/apiClient.ts`.
- Keep the frontend dependency direction one-way.

## Code conventions

- Write code, variable names, and comments in English.
- Change only the files required by the task.
- Do not refactor unrelated code.
- Do not add dependencies without asking first.
- Read a file before editing it.
- Search the repository before inventing a path or symbol.
- Do not modify tests to make them pass unless explicitly asked.
- Follow the existing Python style: 4 spaces, double quotes, type annotations,
  async functions where I/O is involved.
- Follow the existing TypeScript style: 2 spaces, double quotes, semicolons.
- One React component per file, PascalCase filename.
- Every component/page gets a same-named `*.module.css` file.
- Use CSS Modules for component styles; do not add global class names for
  component styles.
- Global styles belong only in `frontend/src/styles/`.
- Use CSS variables from `frontend/src/styles/tokens.css`; do not hard-code
  colors, spacing, motion, etc. when a token exists.

## Testing

- No frontend test runner is configured.
- No backend test suite or pytest dependency is currently configured.
- If backend tests are added, place them in `backend/tests/`, one file per
  module, named `test_<module>.py`.
- Do not claim tests pass unless a test command actually ran.

## Generated files and files not to edit directly

- `backend/alembic/versions/*.py` — generated migrations; create with Alembic.
- `backend/alembic/script.py.mako` — migration template scaffolding.
- `backend/uv.lock` and `frontend/package-lock.json` — generated lockfiles.
- `backend/.venv/`, `frontend/node_modules/`, `frontend/dist/`,
  `__pycache__/`, `.ruff_cache/`, `*.tsbuildinfo` — generated/ignored output.
- `backend/.env` — local secrets/configuration; never commit.

## Known unknowns

- Backend run command is not documented; the `uvicorn` command above is inferred.
- No backend type-checker is configured.
- No test suite is configured.
- No CI/CD or deployment configuration is present.
- Database provider/version is unknown beyond the required `DATABASE_URL`.
