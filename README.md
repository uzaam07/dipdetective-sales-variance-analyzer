# DipDetective

Upload a sales CSV. DipDetective compares two periods, works out which products, places and days caused the change,
and explains it in plain English. All the numbers come from Pandas arithmetic. There is no AI model in the loop, so the
same file always gives the same answer.

> Revenue fell by ₹60,658 (−6.5%) compared with last month. The drop is concentrated: the three biggest causes explain
> 97% of it. First, Rice fell ₹36,580 (most of it in Coimbatore), mostly because fewer units were sold. Second, Cooking
> Oil fell ₹30,420, mostly because the average price dropped. …

## Screenshots

These were taken from the real interface running in a headless browser, with the real engine output for the bundled
sample file.

| Sign in | Result |
| --- | --- |
| ![Sign in](docs/screenshots/login.png) | ![Result](docs/screenshots/result-desktop.png) |
| First visit | Result in dark mode |
| ![First visit](docs/screenshots/dashboard-new.png) | ![Dark result](docs/screenshots/result-dark.png) |
| Admin | |
| ![Admin](docs/screenshots/admin.png) | |

## Built to avoid the usual app mistakes

Each item below is handled, and most are checked by a test.

| # | Problem | What this project does |
| --- | --- | --- |
| 1 | Purple gradients | Warm grey paper, cotton sheets, an ink board and one coral accent (hue 30, never purple). No gradients anywhere (tested). |
| 2 | Excessive padding | Tight spacing scale, smaller page padding on phones. |
| 3 | Keyboard covers input fields | Focused fields scroll into view when the keyboard opens (`lib/keyboard.js`), the viewport meta tag resizes with the keyboard, and the layout uses `dvh` units. |
| 4 | Buttons too small | Every button, select, input, link in a list and nav link is at least 44 px high (browser-tested). |
| 5 | No caching | Results and lists show instantly from memory and refresh quietly in the background. Saved results also carry an `ETag`, so the server answers "unchanged" without resending them. Private data is never written to disk. |
| 6 | Text too small | Nothing under 16 px, anywhere, including the chart labels (tested). |
| 7 | Spinners everywhere | None. Loading shows grey shapes in the layout of what is coming, and buttons change their own words ("Reading the file…"). |
| 8 | Emojis everywhere | None, in the screens or the words it writes (tested). |
| 9 | Double submission on tap | A lock ignores a second tap while the first runs, on every form and action. The server also claims each upload once, so two quick requests cannot make two analyses. |
| 10 | Blank screen for new users | First visit shows what the app does in three steps and a one-tap sample. Empty history says what to do next. The upload page offers a sample CSV. |
| 11 | Text scaling issues | All sizes are in `rem` and nothing has a fixed height. Pages were checked at 200% text on desktop and 150% on a phone with no sideways scrolling. |
| 12 | Dark and light mode | Follows the device, or choose Light or Dark in Settings. Both palettes pass 4.5:1 text contrast, and the saved choice applies before the page paints, so there is no flash. |
| 13 | Raw error messages | Every error is a plain sentence. Server details, SQL, validation jargon and proxy error pages never reach the screen. A crash shows a calm page, not a blank one. |
| 14 | No tap animations | Buttons shrink slightly and fade while pressed. Turned off for people who ask for reduced motion. |
| 15 | Preferences get wiped | Theme, currency and usual comparison are saved on the device and on your account. Signing out removes only the sign-in token, and the settings are back on any device you sign in on. |

Security has its own page: see [SECURITY.md](SECURITY.md). How it is built: see [ARCHITECTURE.md](ARCHITECTURE.md).

The look is the Coral theme from the Hallmark design skill: cotton sheets on a felt desk, an ink sidebar you can hide,
Bricolage Grotesque for text and Geist Mono for figures (both self-hosted, SIL Open Font License), and one pressed mark.
See [DESIGN-SYSTEM.md](DESIGN-SYSTEM.md).

## What you need

- Python 3.11 or newer
- Node.js 18.18 or newer

## Run it

Two terminals.

**Backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt    # runtime packages plus test and audit tools
cp .env.example .env               # then set SECRET_KEY (see below)
uvicorn app.main:app --reload --port 8000 --no-server-header
```

Make a secret key with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and paste it into `.env`.
The API is now at http://localhost:8000 and its interactive docs at http://localhost:8000/docs.

**Frontend**

```bash
cd frontend
npm install
cp .env.example .env               # points the app at http://localhost:8000
npm run dev
```

Open http://localhost:5173.

**Admin account.** Nobody can sign up as an admin. On the server, run `make admin EMAIL=you@example.com` (or
`cd backend && python -m app.cli create-admin you@example.com`). Admins get an **Admin** link with accounts, a switch to
deactivate a member, and recent activity.

**Demo account.** On first start the backend creates `demo@dipdetective.app` with password `demo1234`, or you can
register your own. Press **Use sample data** on the start page to see a full result straight away. Set
`SEED_DEMO_USER=false` in `.env` for anything that is not a demo.

## Check it works

```bash
make test        # backend tests
make lint        # ruff and eslint
make security    # secrets, exposed files, unsafe settings, git history
make audit       # known vulnerabilities in your packages (needs the network)
cd frontend && npm install && npm run build
```

The backend tests include `tests/test_project_rules.py`, which reads the source and fails if someone adds a gradient,
an emoji, tiny text, a spinner, an inline style or `innerHTML`.

If you ran an earlier version of this project, keep your database. The new tables (`preferences`, `revoked_tokens`)
are created automatically on start.

## Using your own file

The CSV needs a header row and these columns. The names do not matter, you confirm the match on screen:

| Needed | Notes |
| --- | --- |
| Date | `2026-10-05`, `05/10/2026`, `5 Oct 2026` all work. Day comes first in `05/10/2026`. |
| Product | |
| Quantity | |
| Revenue | `1,23,456.50`, `₹2,000`, `Rs. 2,000`, `(500)` for a refund all work. |
| Location | Optional. Without it the location view is left out. |
| Unit price | Optional. Used only to fill in revenue where revenue is blank. |

Rows that cannot be read are skipped and counted in a warning. Exact duplicate rows are kept and flagged, never
dropped silently. Refunds (negative revenue) lower the totals. Files are limited to 10 MB, `.csv` only, and the
original is deleted as soon as the analysis is saved.

"This month" means the month of the latest sale in the file, so old files still work. When the latest month is only
partly over, it is compared with the same days of the month before.

## How the explanation is worked out

1. **Contribution.** For every product, location and week (or day), `change = current − previous`, and
   `share = change ÷ total change`. The shares in each view add up to 100%.
2. **Price, volume and mix**, per product, with price = revenue ÷ quantity:
   - volume = (units now − units before) × the overall average price before
   - price = (price now − price before) × units now
   - mix = the rest of the unit change: units moving between cheaper and pricier products

   The three add up exactly to the product's change (checked in code on every run). A product with no sales in one
   period is marked new or discontinued and its whole change goes under volume.
3. **Ranking.** Products are ranked by size of change. Anything under 2% of the total change is not called a driver.
   The top drivers are called *concentrated* if they explain 70% or more of the change, *broad* if under 40%.
4. **No real change.** If the total moves by less than 0.5%, the explanation says so and shows the largest movements
   that cancelled each other out instead of splitting a number near zero.
5. **Words.** Plain templates fill in the computed figures. Nothing is guessed.

Product is the main view for the headline drivers because price, volume and mix only make sense per product. Location
and time are reported next to it as extra findings, not added to the driver list, so the same rupees are never counted
twice.

## Choices worth knowing about

- **Passwords use `bcrypt` directly**, not `passlib`, and tokens use `PyJWT`, not `python-jose`. `passlib` breaks with
  current `bcrypt` and Python 3.13, and `python-jose` 3.3.0 has known token flaws.
- **Location is optional**, because many shops have only one.
- **Not built:** Tamil and Hindi narratives, shareable read-only links, and an optional AI rewrite of the narrative.
  The narrative is English only.
- **Dependencies are pinned** in `requirements.txt` and `package.json`. There is no `package-lock.json` yet; the first
  `npm install` creates one, so commit it.
- Rate limits are in memory, so they are per process. Put a proxy or Redis limit in front if you run several workers.
- Fonts are system fonts (Georgia-style serif, system sans). To use web fonts, add them yourself.

## API

All errors look like `{"error": {"code": "...", "message": "..."}}`. Everything except register and login needs
`Authorization: Bearer <token>`.

| Method and path | What it does |
| --- | --- |
| `POST /api/auth/register`, `POST /api/auth/login` | Return a token and the user |
| `GET /api/auth/me` | The signed-in user |
| `POST /api/uploads` | Upload a CSV (multipart `file`). Returns columns, a preview and guessed matches |
| `POST /api/analyses` | Run an analysis from an upload id, confirmed columns, period and currency |
| `POST /api/sample` | Run the bundled sample |
| `GET /api/analyses`, `GET /api/analyses/{id}`, `DELETE /api/analyses/{id}` | History, one result, delete |
| `GET /api/analyses/{id}/export?format=csv\|pdf` | Narrative and driver table. CSV cells that start with `= + - @` are neutralised |
| `POST /api/auth/logout`, `POST /api/auth/logout-all` | Revoke this token, or every token the account has |
| `POST /api/auth/password` | Change password. Signs every other device out |
| `GET /api/auth/export` | Everything kept about the signed-in person, as one JSON file. Limited to 5 a hour |
| `POST /api/auth/delete-account` | Remove the account, settings and analyses. Needs the password again. Admins are refused |
| `GET /api/admin/overview`, `/users`, `/audit`; `POST /api/admin/users/{id}/deactivate` or `/activate` | Admins only |
| `GET /api/preferences`, `PUT /api/preferences` | Theme, currency and usual comparison |
| `GET /api/health` | Liveness |

## Layout

```
backend/app/engine/     ingest.py  decompose.py  rank.py  narrate.py  periods.py   (all the maths and words)
backend/app/auth/       hashing, JWT, current-user dependency, routes
backend/app/routes/     uploads, analyses, sample
backend/tests/          engine, auth, API, export, security and project-rule tests
frontend/src/           pages (start, new, result, history, compare, help, your data, settings, admin), components, API client, one stylesheet
sample_data/            sales_sample.csv and what is inside it
scripts/                security_check.py: secrets, exposed files, unsafe settings, loose versions
SECURITY.md             what is protected, known limits, go-live checklist
ARCHITECTURE.md         how it is put together, and where to change things
PRD.md                  what it is for and what is built
AGENTS.md               rules for coding agents
DESIGN-SYSTEM.md        colours, type, components
docs/                   rules, tasks, project context (and pointers to the files above)
```

## Settings (`backend/.env`)

`APP_ENV`, `SECRET_KEY` (required), `SECRET_KEY_PREVIOUS`, `DATABASE_URL` (SQLite file by default; for MySQL install `pymysql==1.1.1` and use
`mysql+pymysql://user:pass@host/db`), `FRONTEND_ORIGINS` (browser origins allowed by CORS), `ACCESS_TOKEN_MINUTES`,
`MAX_UPLOAD_MB`, `MAX_JSON_KB`, `RATE_LIMIT_MAX`, `RATE_LIMIT_WINDOW_SECONDS`, `GLOBAL_RATE_LIMIT_PER_MINUTE`,
`LOGIN_MAX_FAILURES`, `LOCKOUT_MINUTES`, `BCRYPT_ROUNDS`, `ALLOWED_HOSTS`, `SEED_DEMO_USER`. See `.env.example`.
The app checks all of them at start-up and refuses to run on an unsafe value.

## Troubleshooting

- **"The app did not start because of unsafe or missing settings"**: it lists exactly what to fix. For a first run on
  your machine, keep `APP_ENV=development` in `backend/.env`. An unset `APP_ENV` counts as production.
- **The page says it cannot reach the server**: the backend is not running, or `FRONTEND_ORIGINS` does not include the
  address in your browser's address bar.
- **Signed out after an hour**: tokens last 60 minutes. Change `ACCESS_TOKEN_MINUTES`.
