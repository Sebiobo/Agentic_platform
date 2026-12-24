---
name: frontend-workflow
description: Repository-specific guidance for implementing or reviewing React frontend changes
---

## Scope and architecture

- Frontend code lives in `frontend/`; read the root `AGENTS.md` and inspect nearby code before changing files.
- Organize feature code under `frontend/src/features/<name>/`; route-level views belong in `frontend/src/pages/`.
- Keep the dependency direction `pages` -> `features` -> `components` and `lib`. Shared `components` and `lib` must not import from `features`.
- Follow existing React Context and hook patterns, including separate `context.ts` and `use*.ts` files where appropriate.
- Use `apiFetch` from `frontend/src/lib/apiClient.ts` for backend calls. Keep request and response types aligned with the backend API contract; report contract mismatches to the parent agent.

## UI and styling

- Use a same-named `*.module.css` file for each page or component, following the repository convention.
- Use CSS variables from `frontend/src/styles/tokens.css` when a token exists. Keep global styles in `frontend/src/styles/`.
- Preserve existing accessibility, responsive, loading, empty, and error-state patterns; do not introduce a new UI dependency without approval.
- For new pages or visual redesigns, also load the `frontend-design` skill for visual direction. This skill and `AGENTS.md` win on conflict: use existing tokens and patterns instead of inventing a new palette or type system.
- Keep one React component per file and follow the existing TypeScript formatting and naming conventions.

## Completion report

- List changed files and the user-visible behavior changed.
- Mention checks only when actually run. Available scripts include `npm run check` and `npm run build`, run from `frontend/`.
- State any API assumptions, unresolved UI states, and cross-layer work the parent agent needs to handle.
