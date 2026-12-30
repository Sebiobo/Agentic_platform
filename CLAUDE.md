# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

@AGENTS.md

AGENTS.md (imported above) holds setup, commands, layout and code conventions. This file covers how the pieces work together. For UI work, see "Frontend design" below.

## Runtime requirements

- PostgreSQL through `asyncpg`; `backend/.env.example` lists every setting. `SECRET_KEY` must be at least 32 characters and not a known placeholder, or the app fails at import.
- `GEMINI_API_KEY` is required for planning. Building needs `GROQ_API_KEY` and/or `GEMINI_API_KEY`.
- Docker must be running for builds and previews. Generated code never runs on the host.

## Core flow: conversation -> plan -> build -> preview

`Project.status` is the state machine that ties everything together:

```
planning -> needs_clarification | ready_for_approval -> approved -> generating -> preview_ready | failed
```

1. **Plan**: `services/planner.py` turns the stored conversation into a `ProjectPlan` using `services/llm.py` (Gemini). A plan with `open_questions` leads to `needs_clarification`. Plans can't be changed once approved, except after `failed`. The chat endpoints only store user messages; no LLM replies in chat.
2. **Build**: `services/build.py` owns `Build` rows (`queued -> running -> succeeded | failed`) and all related project status changes. The route returns 202 and runs `builder/runner.py:run_build` as an in-process FastAPI background task. There is no external queue, so a restart orphans builds; `reconcile_stale_builds` fails them once they exceed a time threshold, at startup and before each new build.
3. **Generate/repair loop**: the runner writes a fixed scaffold (`SCAFFOLD_FILES`) plus LLM files, compiles them with `docker build` (`sandbox/runner.py:build_app`, no network during the compile step), and sends compiler errors back to the LLM for up to `BUILD_MAX_REPAIR_ROUNDS` rounds. `builder/llm.py` tries Groq first and falls back to Gemini.
4. **Edit**: a `Build` with `kind="edit"`, allowed only from `preview_ready`. It starts from the last good sources. A failed edit returns the project to `preview_ready`, not `failed`, so the last good build stays usable.
5. **Preview**: `services/preview.py` -> `sandbox/runner.py` serves the image the build produced (tagged with the build attempt) from one container per project on a random `127.0.0.1` port. Starting a preview replaces a container that is running an older attempt.

### Workspace on disk (`BUILD_WORKSPACE_DIR`, default `workspace/`)

Builds are staged in `.attempts/<build_id>` and promoted to `<project_id>/` only on success, without `node_modules` and `dist`. Failed attempts are deleted. Lookups fall back to a `<build_id>/` folder for older workspaces; the builder and sandbox each implement this, so keep them in sync.

## Backend constraints

- LLM output is untrusted. Generated paths must go through `_validate_generated_path` and `safe_destination`, which allow only `index.html` and `src/**`. The LLM must never control `package.json`, build config or commands.
- Don't hold a DB connection across LLM or Docker calls: extract plain values, then commit or close the session first. Re-check state afterwards, as the planner does. Background code opens its own `async_session()`.
- Run subprocesses with synchronous `subprocess.run` inside `asyncio.to_thread`; asyncio subprocesses fail on the Windows Selector event loop.
- Services raise domain exceptions and routes map them to HTTP errors. Ownership is enforced by filtering on `user_id` in services; a resource owned by someone else returns 404.
- `core/rate_limit.py` is in-memory, so limits hold only with a single worker process.
- JWTs carry a `tv` claim matched against `User.token_version`; revoking a user's tokens relies on that version.
- `RESPONSE_SCHEMA` in `services/llm.py` is a handwritten mirror of `schemas.project.ProjectPlan`. `builder/llm.py` likewise has separate Gemini and Groq schemas mirroring `GeneratedFiles`. Update them together.
- Import new models in `models/__init__.py`, or Alembic autogenerate won't see them.
- Bump `BUILD_TEMPLATE_VERSION` in `services/build.py` when the scaffold changes. If LLM timeouts or retries change, revisit `_PROVIDER_CALL_SECONDS` there too.

## Frontend design

The product is called BuildAI. One terminal panel (`components/ui/Terminal.tsx`) runs through every screen and moves with a transform while the page color flips:

- Light page, black terminal: home, sign-up, describing, planning and building. Dark page, white terminal: sign-in and an open preview.
- `data-theme="dark"` in `styles/tokens.css` remaps the color tokens for everything inside a dark surface. Use the normal tokens in components; don't add dark variants per component.
- Yellow is the only accent. Use `--accent-text`, not `--accent`, for text.
- Copy is short and plain. Don't show build IDs, paths, Docker, server or provider wording; raw build errors go behind "Show details". No invented claims, stats, customers or progress.
- Motion respects `prefers-reduced-motion`. Layouts must hold at 390px.

## Frontend state

`AuthStage` is the layout route for `/`, `/signin` and `/signup`. It keeps the terminal mounted across them so it can slide (the `key="terminal"` in both returns matters), and renders the workspace at `/` only for signed-in users.

The `/` route nests `ChatProvider` > `PlannerProvider` > `BuildProvider`, and each inner provider depends on the outer ones: the active conversation determines the project, which determines the build and preview.

- `BuildProvider` polls the latest build every 2 seconds while it is queued or running. Preview state is not polled. `PublicPage` starts the preview itself only when a first build finishes while the user is watching.
- Async handlers use ref tokens (`loadTokenRef` and similar) to discard responses that arrive after the project changed. Keep this pattern when adding requests.
- TypeScript API types in `features/*/api.ts` and `features/chat/context.ts` are handwritten copies of the backend schemas; change both sides together.
- `BuildProvider` matches on backend 409 `detail` text ("active build", "no plan"), so rewording those messages changes the UI.
- `apiFetch` attaches the token and, on a 401, clears it and calls the registered unauthorized handler.
