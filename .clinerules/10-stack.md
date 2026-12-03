# Stack and conventions

## Backend
- Framework: FastAPI, Pydantic (schemas), SQLAlchemy (models)
- Routes: backend/api/routes/ (one file per resource, for example auth.py)
- Route dependencies: backend/api/deps.py
- Business logic: backend/services/. Routes call services, not the database directly.
- Database models: backend/models/
- Request and response schemas: backend/schemas/
- Database session and base: backend/db/
- Security helpers: backend/core/
- Migrations: backend/alembic/. Create migrations only with `alembic revision`, never write migration files by hand.
- Tests: backend/tests/, one file per module, named test_<module>.py. Create the folder if it does not exist.
- The route example below shows the style only. Do not copy its file location.

## Frontend
- React with TypeScript, source in frontend/src/
- Code is organized by feature: frontend/src/features/<name>/ (auth, chat, ...)
- Shared UI components: frontend/src/components/ui/
- Layout components: frontend/src/components/layout/
- Pages: frontend/src/pages/<name>/
- API helpers and utilities: frontend/src/lib/
- Global styles: frontend/src/styles/

## Component conventions
- One component per file, file name in PascalCase (Button.tsx).
- Each component has a CSS Module next to it with the same name (Button.module.css).
- Styles are imported as: import styles from "./Button.module.css";
- Do not add global class names for component styles. Use the CSS Module.
- New feature code goes in its own folder under features/. Do not put it in components/ unless it is shared UI.

## Example route (style only)
```python
@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

## Example component (style only)
```tsx
import styles from "./Button.module.css";

type Props = { title: string };

export function Card({ title }: Props) {
  return <div className={styles.card}>{title}</div>;
}
```