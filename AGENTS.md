# Notes for coding agents

Read this first. It saves you from breaking the things the tests protect.

## Map

- `backend/app/engine/`: all the maths and words. Pure pandas, no HTTP, no database. Change thresholds in `rank.py`, wording in `narrate.py`, file reading in `ingest.py`.
- `backend/app/routes/`, `backend/app/auth/`: HTTP. Every route that returns user data depends on `get_current_user` and filters by `user.id`.
- `backend/app/main.py`: middleware and error shapes. Order matters, see ARCHITECTURE.md.
- `frontend/src/api/client.js`: the only code that calls the server.
- `frontend/src/styles/tokens.css`: every colour, size and space. No literal colours elsewhere. `components/Layout.jsx` is the shell (sidebar, top bar, drawer).
- Fonts and textures are files in `frontend/public/` (`fonts/`, `textures/`). Do not link a font or image from another site: the CSP blocks it.

## Commands

```bash
make test        # backend tests
make lint        # ruff and eslint, zero warnings allowed
make security    # secret and unsafe-code scan
cd frontend && npm run build
```

## Rules that fail the build if broken

1. A new API route needs `Depends(get_current_user)` (or `admin`). A test walks every route and fails if one answers a signed-out caller.
2. A new query on user data filters by `user_id`. Return "not found" for another person's record, never "forbidden".
3. Backend errors are `AppError(status, code, plain sentence)`. Never put raw exception text in a response.
4. Frontend: new pages render inside the cotton sheet that `Layout` provides. Tables use `DataTable` so they restack on phones. No `innerHTML`, `dangerouslySetInnerHTML`, `eval`, inline `style=`, spinners, gradients, emoji, or text under 16px. `tests/test_project_rules.py` reads the source and fails on these.
5. Every form or action that sends a request uses `useSubmitLock`. The one exception is an optimistic delete where the row disappears first (History).
6. New settings go through `config.py` validation, then `.env.example`, then SECURITY.md if they affect safety.
7. No secret in `VITE_` variables. Everything named `VITE_` is public.
8. Do not add a dependency for a few lines. Pin exact versions.

## Before you say it is done

Run all four commands above. If you cannot run one, say so. Do not report a test as passing that you did not run.

## Things that look wrong but are on purpose

- Rate limits are in memory. SECURITY.md says why and when to move them.
- The token is in `localStorage`. SECURITY.md lists the trade-off.
- No source maps in the production build.
- No chart library. The waterfall is hand-drawn SVG.
- Narrative is templates, not a model, so output is repeatable.
