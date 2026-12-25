# Architecture

How DipDetective is put together, why, and where to change things.

## The idea in one paragraph

A person uploads a sales CSV. The server compares two periods with plain arithmetic, ranks what caused the change,
and fills a sentence template with the numbers. No model guesses anything, so the same file always gives the same
answer. A React site shows the answer. Everything else (accounts, history, exports, admin) exists to make that one
loop safe and repeatable.

## Shape

```
 Browser (React, Vite build)                     Server (FastAPI, one process)
┌──────────────────────────────┐   JSON / HTTPS  ┌────────────────────────────────────────────┐
│ pages: sign in, start, new,  │ ──────────────▶ │ middleware: CORS, hosts, headers, size,    │
│ result, history, settings,   │                 │             global rate limit, catch-all   │
│ admin                        │ ◀────────────── │ routers:    auth, uploads, analyses,       │
│ api/client.js  (only caller) │                 │             sample, preferences, admin     │
│ memory cache, prefs, theme   │                 │ engine:     ingest → decompose → rank →    │
└──────────────────────────────┘                 │             narrate   (pandas, no I/O)     │
                                                 │ exporting:  CSV, PDF                       │
                                                 └───────────────┬────────────────────────────┘
                                                                 │ SQLAlchemy (bound values only)
                                                         SQLite file or MySQL
```

Two deployable parts: static files for the site, and one Python process for the API. They talk only through the
documented JSON API, so either can be replaced.

## Backend

```
backend/app/
  main.py            app, middleware stack, error handlers, start-up housekeeping
  config.py          every setting, validated at start-up (fails closed)
  database.py        engine, session, SQLite foreign keys on
  models.py          User, Upload, Analysis, Preference, RevokedToken, AuditLog
  migrate.py         creates tables and adds columns an older database lacks
  schemas.py         request models and the password rules
  errors.py          AppError, and the one error body shape
  ratelimit.py       in-memory limiter used per address, account and user
  audit.py           audit lines, caller address
  cli.py             create or demote admins (server only)
  exporting.py       CSV and PDF, spreadsheet-formula safe
  auth/              hashing, tokens, dependencies (current user, admin), routes
  routes/            upload, analyses, sample, preferences, admin
  engine/            the analysis, see below
```

**Layering rule.** Routes handle who is asking and what they may touch, then call the engine with plain data. The
engine never knows about users, HTTP or the database, which is why it is tested directly and fast.

### Middleware order, outermost first

1. CORS: only configured origins. Outermost so errors carry CORS headers too.
2. Trusted hosts (when `ALLOWED_HOSTS` is set).
3. Security headers: added to every response, including errors.
4. Request size: refuses a streamed body that has no length (`411`) and an oversized one from its header (`413`), before reading it.
5. Global rate limit: per address, before any work is spent.
6. Catch-all: logs a real error on the server and answers with a plain 500.

Every `403` and `429` is also written to the server log (address, method, path). Sign-in events go to the `audit_log` table.

### One request, signed in

`Authorization: Bearer <token>` → decode (HS256 only, issuer, expiry, required claims) → refuse if the token id was
revoked → load the account → refuse if deactivated → refuse if the token version differs from the account's →
route runs, always filtering by `user.id` → JSON out, `Cache-Control: no-store` unless the route sets its own.

## The engine

`engine/` takes a CSV and returns one JSON-safe dictionary.

| Step | File | What it does |
| --- | --- | --- |
| Read | `ingest.py` | Decode, sniff the delimiter, cap rows and columns, clean text, guess which column is which, parse dates (ISO first, then day-first; a UTC offset is dropped so the written day is kept) and money (`₹1,23,456`, `(500)`; anything above 1e12 is skipped), skip bad rows with a count, flag duplicates and refunds. |
| Periods | `periods.py` | Turn "this month" into two date ranges, counted from the latest sale. |
| Decompose | `decompose.py` | Change per product, location and week. Price, volume and mix per product, checked to add up exactly. |
| Rank | `rank.py` | Order by size, drop anything under 2% of the change, say whether it is concentrated (70% or more) or broad (under 40%), handle "no real change". |
| Narrate | `narrate.py` | Templates that fill in the numbers. Indian digit grouping for rupees. |
| Join | `__init__.py` | `analyze()` ties them together and builds the waterfall and tables. |

Product is the main view because price, volume and mix only mean something per product. Location and week are
reported next to it, not added to the driver list, so the same rupees are never counted twice.

## Data

| Table | Holds | Notes |
| --- | --- | --- |
| `users` | email, bcrypt hash, admin and active flags, failed-login count, lock time, token version | Admin flag set only by the command line. |
| `uploads` | a CSV waiting for the person to confirm columns | Deleted when analysed, after 2 hours, capped at 5 each. |
| `analyses` | title, totals, and the full result as JSON | The JSON is the source for the page and both exports. Indexed on `(user_id, created_at)` for the history list, and `migrate.py` adds that index to older databases. |
| `preferences` | theme, currency, usual comparison | Per user. |
| `revoked_tokens` | ids of tokens signed out early | Cleaned once expired. |
| `audit_log` | who did what, from which address | No passwords, tokens or file contents. Kept 180 days. |

`migrate.py` adds any missing `users` column and the history index on start-up, so an older database upgrades itself.

## Frontend

```
frontend/src/
  main.jsx, App.jsx   providers (error boundary, auth, preferences, display settings) and routes
  AuthContext.jsx     user, sign in/out, session-ended state, cross-tab sign-out
  PrefsContext.jsx    theme, currency, comparison: kept on the device and the account
  UiContext.jsx       sidebar, text size, spacing, movement: this device only (lib/ui.js)
  api/client.js       the only code that calls the server; friendly errors; in-memory cache
  lib/                format (₹ grouping), insights (stats, search and sort, product joins), ui (device display choices), useWide, useResource, useSubmitLock, keyboard
  components/         Layout (sidebar, top bar, drawer), Icon, AuthShell, route guard, fields, tables, chart, status shapes
  pages/              Login, Register, Dashboard, NewAnalysis, Result, History, Compare, Help, Privacy ("Your data"), Settings, SignedOut, Admin
  styles/             tokens.css (all colour and spacing), base.css, app.css
```

- **Pages added in November 2026.** All use the existing API only, so the backend did not change. `Compare` (`/compare?a=1&b=2`) loads two saved analyses and joins their product tables in the browser. `Help` (`/help`) and `Privacy` (`/data`) are static. History searches, filters and sorts in the browser (the list is capped at 500). The result page adds jump links, cause cards from `drivers`, a tick list from `next_steps` (not saved), copy, print and delete. A print stylesheet hides the controls and forces a light palette.
- **State.** No state library. Auth and preferences are two small contexts. Data screens use `useResource`, which
  shows what is already in memory and refreshes it quietly.
- **Cache.** In memory only, so private data is gone when the tab closes or the person signs out. Saved results also
  use `ETag`, so the server can answer "unchanged".
- **One-tap safety.** `useSubmitLock` ignores a second tap while the first runs, and the server claims each upload
  once, so two quick requests cannot make two analyses.
- **Shell.** `Layout` draws an ink sidebar (fixed, eight places in three groups), a sticky top bar and one cotton sheet
  per page. The sidebar hides with "Hide sidebar" and comes back with "Show sidebar" (kept in `localStorage` under
  `dipdetective.ui`). Under 60rem it is a drawer with Escape, scrim and focus handling. `/signed-out` is a public page
  that sign out and "sign out everywhere" land on. `theme-init.js` sets theme, text size, spacing, movement and a `js`
  class before first paint.
- **Design.** The Coral theme from the Hallmark skill, documented in `DESIGN-SYSTEM.md`: cotton sheets on a felt desk, an
  ink board, Bricolage Grotesque and Geist Mono (self-hosted in `public/fonts/`), one coral accent and one pressed mark.
  Textures are generated SVG files in `public/textures/`. A dark counterpart keeps the same hues. Colour is never the
  only signal: changes also carry a sign and the word up or down. All colours live in `tokens.css`.
- **Build.** Vite, no source maps, and a Content Security Policy added at build time from `VITE_API_URL`.

## Security in one picture

```
browser ──(CSP, no inline code, escaped output)──▶ site files
   │
   └─ token ─▶ proxy (TLS, request limit) ─▶ middleware ─▶ auth ─▶ owner filter ─▶ engine / database
                                              limits, size,  token, version,  every query
                                              headers        active, admin   has user_id
```

Full detail, limits and the go-live list are in `SECURITY.md`.

## Decisions and trade-offs

| Decision | Why | Cost |
| --- | --- | --- |
| Template narrative, no language model | Same input gives the same output, nothing to leak, nothing invented. | Less fluent than a model, English only. |
| Token in the `Authorization` header | No cookies, so no cross-site request forgery. Works with the site and API on different domains. | Stored in `localStorage`, see `SECURITY.md`. |
| Token version instead of a clock | Revocation that cannot race. | One more number on the account. |
| Admins only from the command line | Nobody can sign up as admin. | No web page to promote people. |
| Role read from the database each request | Demotion takes effect at once. | One lookup per request, already needed. |
| In-memory rate limits plus a database lockout | Simple, fast, and the part that matters most survives restarts. | Counters reset on restart and are per process. |
| SQLite by default | Zero setup for a first run. | One machine only. MySQL is supported. |
| Uploads stored in the database, then deleted | No folder on disk to expose or forget. | Large blobs in the database for a short time. |
| Hand-drawn SVG chart | Nothing to load, nothing to audit, fits the content policy. | Only the one chart type. |
| System font stacks | Fonts can be added without changing the content policy. | Looks different on machines without the named fonts. |

## Where to change things

| You want to | Change |
| --- | --- |
| Add a column type or date format | `engine/ingest.py` |
| Change how a driver is described | `engine/narrate.py` |
| Change the thresholds (2%, 70%, 40%, 0.5%) | `engine/rank.py` |
| Add a currency | `engine/narrate.py` (`SYMBOLS`), `schemas.py` (`Currency`), `frontend/src/lib/format.js` |
| Add an endpoint | A router in `routes/`, with `Depends(get_current_user)`. The route-by-route test will fail until you do. |
| Add an admin action | `routes/admin.py`, using the `admin` dependency, and call `audit.record` |
| Change a colour or size | `frontend/src/styles/tokens.css` |
| Add a setting | `config.py` (validate it there), then `.env.example` and `SECURITY.md` if it affects safety |
| Support another database | `migrate.py` column types, and the driver in `DATABASE_URL` checks in `config.py` |

## More documents

`PRD.md` what and why. `SECURITY.md` protections, limits and the review log. `AGENTS.md` rules for coding agents. `DESIGN-SYSTEM.md` tokens and components. `docs/` holds the working set: `rules.md`, `tasks.md`, `memory.md`, and short pointers (`prd.md`, `architecture.md`, `design.md`) to the files above so nothing is written twice.

## Testing map

| What | Where | Needs |
| --- | --- | --- |
| Maths, edge cases, text | `tests/test_engine.py`, `test_sample_and_export.py` | Python and pandas only |
| Settings validation, repo scanner, design and safety rules | `test_config.py`, `test_repo_security.py`, `test_project_rules.py` | Python only |
| Sign-in, accounts, admin, access, input safety, API | `test_auth.py`, `test_accounts.py`, `test_admin.py`, `test_security.py`, `test_input_safety.py`, `test_api.py` | The full backend install |
| The interface | Driven in a headless browser during the build | Chromium |
