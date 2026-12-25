# Coding rules

## Backend (Python 3.11+)

- Routes handle who is asking and what they may touch, then call the engine with plain data. The engine never imports HTTP, the database or settings.
- Every user-data route depends on `get_current_user` and filters by `user.id`. Missing or someone else's record is `404`.
- Raise `AppError(status, code, "plain sentence")`. Never return `str(exception)`.
- SQLAlchemy ORM with bound values only. No SQL built from text. Schema changes also go in `migrate.py`, so an older database upgrades itself.
- A new setting is read and validated in `config.py`. A bad value must stop the app, not weaken it.
- Rate-limit anything a person can repeat cheaply (`ratelimit.hit`). Audit anything an admin does (`audit.record`).
- Pin exact versions. Test and audit tools go in `requirements-dev.txt`.
- `ruff check .` clean. Line length 120.
- New logic that can fail gets a test that fails when it breaks. A bug fix gets a regression test that names the input.

## Frontend (React 18, Vite)

- Only `src/api/client.js` talks to the server. Pages never call `fetch`.
- Colours, sizes and spacing come from `tokens.css`. No literals.
- No `innerHTML`, `dangerouslySetInnerHTML`, `eval`, inline styles, spinners, gradients, emoji, or text under 16px. A test enforces these.
- Forms and actions that send a request use `useSubmitLock`.
- Show cached data first, refresh quietly (`useResource`). Optimistic updates roll back with a plain message on failure.
- Every control has a label, a visible focus state and a 44px target.
- No new dependency for a few lines. `eslint --max-warnings 0`.

## Git

- `git config core.hooksPath .githooks` once per clone. The pre-commit hook runs the secret scan.
- Never commit `.env`, a database, a key or a log.
- Commit `package-lock.json` once `npm install` has made it.
