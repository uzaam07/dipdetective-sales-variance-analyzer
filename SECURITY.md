# Security

What DipDetective does to stay safe, what it does not do, and what you must do before it faces the internet.
The design goal: a wrong or missing setting stops the app. It never quietly weakens it.

## Quick start for the careful

```bash
make security     # leaked secrets, files that must not ship, unsafe code, loose versions, git history
make audit        # known vulnerabilities in the Python and npm packages you depend on
make test         # backend tests, including the security tests listed below
git config core.hooksPath .githooks    # blocks a commit that contains a secret
```

## Your checklist, item by item

| You asked for | What is done | Where |
| --- | --- | --- |
| **Hide my API keys** | There are no third-party API keys in this project. Every secret (signing key, database URL) is read from the server's environment, never from code. Nothing secret can reach the browser: the only frontend variable is the public API address, and the scanner fails if a `VITE_` name contains `SECRET`, `KEY`, `TOKEN` or `PASSWORD` (everything named `VITE_` is sent to every visitor). Settings print as `hidden`, never as values. | `config.py`, `scripts/security_check.py` |
| **Check my env variables** | Every variable is validated at start-up and the app refuses to run on a bad one, listing all problems at once. In production it requires a real random `SECRET_KEY` of 32+ characters (not the example), `ALLOWED_HOSTS`, https-only `FRONTEND_ORIGINS` with no `*`, `BCRYPT_ROUNDS` of 12+, and no demo account. An unset `APP_ENV` counts as production. | `config.py`, `tests/test_config.py` |
| **Protect my admin routes** | Every `/api/admin/*` route needs a signed-in user whose admin flag is read **from the database on every request**, never from the token. Ordinary users get `403`, signed-out callers `401`. No web form can make an admin: admins are created on the server with `python -m app.cli create-admin you@example.com`. Admins cannot deactivate themselves or other admins, admin calls are rate-limited, and every admin action goes into the audit log. The admin page never shows password hashes or files. | `routes/admin.py`, `cli.py`, `tests/test_admin.py` |
| **Add proper authentication** | bcrypt passwords, signed tokens with expiry, issuer, id and version, server-side sign-out, "sign out everywhere", a password change that ends every older sign-in, account lockout after repeated wrong passwords, and silent upgrade of old password hashes. Details below. | `auth/`, `tests/test_accounts.py` |
| **Check user access** | Every query on analyses, uploads and preferences is filtered by the signed-in user, and a test walks **every** API route and fails if one answers a signed-out caller. Asking for another user's record returns "not found", the same as a record that does not exist. | `routes/`, `tests/test_admin.py`, `tests/test_api.py` |
| **Sanitize my forms** | Server: strict models with length limits and patterns (an upload id must be 32 hex characters), control characters and invisible text-direction marks removed from names and column headers, file names reduced to safe characters, emails and passwords length-limited, unknown fields refused. Browser: length limits, input types, `autocomplete` hints, and file type and size checked before upload. | `schemas.py`, `engine/ingest.py`, `routes/upload.py`, `tests/test_input_safety.py` |
| **Protect against XSS** | The API only sends JSON, with `nosniff` and a `default-src 'none'` policy. The page never uses `innerHTML`, `dangerouslySetInnerHTML`, `eval` or inline styles (a test and the scanner enforce it), and React escapes everything it shows. The production build adds a Content Security Policy: scripts, styles and data only from the site itself and your API. A hostile product name like `<img onerror=...>` is shown as text, which the browser test proves. | `main.py`, `vite.config.js` |
| **Add rate limiting** | A ceiling per address for every API call (300 a minute), a tighter one for sign-in and sign-up (10 per 5 minutes), a per-account limit on sign-in, per-user limits on uploads (30 an hour), analyses (60 an hour) and password changes (5 per 15 minutes), plus a database-backed lockout. `429` answers carry `Retry-After`. Streamed bodies with no length are refused (`411`). Every `403` and `429` is written to the server log. | `ratelimit.py`, `main.py` |
| **Secure my API endpoints** | Everything except register, login and health needs a valid token. Request bodies must declare a length, and it is checked before the body is read. CORS lists methods and headers, never wildcards. Errors never reveal internals. | `main.py`, `auth/dependencies.py` |
| **Check my CORS settings** | Only the origins in `FRONTEND_ORIGINS`, only the methods and headers the app uses, never credentials or cookies. The app refuses to start if an origin is `*`, malformed, or not https in production. A test checks that a stranger's origin gets no permission. | `config.py`, `main.py`, `tests/test_auth.py` |
| **Add security headers** | API: `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Content-Security-Policy`, `Cache-Control: no-store`, and `Strict-Transport-Security` in production, also on error responses. Website: the build ships a CSP, and the nginx block below adds the rest. | `main.py`, `frontend/public/_headers` |
| **Turn off debug mode** | `debug=False` is set in code, `/docs` and `/openapi.json` are off in production, the production command has no `--reload`, the server banner is removed with `--no-server-header`, and the scanner fails on `debug=True`. | `main.py`, `Makefile` |
| **Update dependencies** | Checked against published advisories in November 2026. **`python-jose` was removed**: 3.3.0 has two known flaws (token forgery by algorithm confusion, and a decompression denial of service). It is replaced by `PyJWT`. FastAPI and Starlette moved past the multipart upload slowdown. Vite is on 5.4.21, the last 5.x release with every known fix. `react-router-dom` is on 6.30.5, which fixes the open-redirect issue. Everything is pinned to exact versions. | `requirements.txt`, `package.json` |
| **Remove unused packages** | Test and audit tools moved to `requirements-dev.txt` so they never reach a server. `python-jose` and its helper packages are gone. `uvicorn[standard]` became plain `uvicorn`. Every remaining package is imported by the code. | `requirements*.txt` |
| **Check for exposed files** | The scanner fails on keys, logs, `.DS_Store`, secret-looking `VITE_` names, and on `.env` files or databases that git does not ignore or that git tracks. A developer's own git-ignored `.env` and local database are allowed, with a note not to zip or upload them. Source maps are off so your source is not published. The SQLite file is locked to its owner. Uploads live in the database, not in a folder a web server could serve. | `scripts/security_check.py`, `main.py` |
| **Secure my database** | Only the ORM with bound values, never text-built SQL (the scanner checks). Foreign keys enforced on SQLite. Uploaded files are deleted once analysed, after 2 hours at most, and capped at 5 per user. Audit lines are kept 180 days. For MySQL, use a user with rights on this one database only. | `models.py`, `database.py`, `routes/upload.py` |
| **Hash passwords properly** | bcrypt with a salt per password and 12 rounds (required in production), the 72-byte limit enforced, common passwords refused, a dummy hash for unknown emails so timing does not reveal which exist, and old weaker hashes rewritten at the next sign-in. | `auth/hashing.py`, `schemas.py` |
| **Check git for leaked secrets** | `make security` scans every file and, when a `.git` folder exists, the whole history, for private keys, cloud keys, tokens, database URLs with passwords and hard-coded secrets. `.githooks/pre-commit` runs it before every commit. | `scripts/security_check.py`, `.githooks/` |

## How sign-in works

1. Passwords are checked with bcrypt. Five wrong passwords lock that account for 15 minutes (`LOGIN_MAX_FAILURES`, `LOCKOUT_MINUTES`). The lock is stored in the database, so a restart or a second server does not reset it.
2. A token is signed with `HS256` only. It carries issuer, expiry, a random id and the account's **token version**. A token with another algorithm or issuer, or without a version, is refused.
3. On every request the server loads the account. A deactivated account, a revoked token id or a token version that no longer matches stops the request with `401`.
4. Changing the password, "sign out everywhere" and deactivation all raise the token version. Every older sign-in ends at once, with no clock involved.
5. To change the signing key, put the new key in `SECRET_KEY` and the old one in `SECRET_KEY_PREVIOUS` for one token lifetime, then remove it. Old keys can verify tokens but never sign them.

## If something goes wrong

- **A secret leaked:** change it first, then clean history. For the signing key, set a new `SECRET_KEY` (without listing the old one) and restart. Everyone is signed out.
- **An account is compromised:** deactivate it on the Admin page. It is signed out everywhere at once.
- **You suspect abuse:** read recent activity on the Admin page, or query the `audit_log` table.
- **An admin account must go:** `python -m app.cli demote them@example.com`.

## Known limits

These are real. Read them.

- **The token lives in `localStorage`.** Script running on the page could read it. The strict policy, escaping, no inline code and short token life lower the risk without removing it. An `HttpOnly` cookie with CSRF protection is stronger, but needs the site and API under one domain.
- **Registering reveals whether an email is taken**, and a locked account answers differently from an unknown one after five wrong tries. Hiding both needs email verification, which this project does not have.
- **No email verification, password reset or two-factor sign-in.** Anyone can create an ordinary account. Add these before a public launch.
- **Rate limits live in memory,** per process, and reset on restart. With several workers, add a limit at your proxy or move the counters to Redis. The account lockout is in the database and does not have this problem.
- **Run behind one trusted proxy.** The real visitor address comes from `uvicorn --proxy-headers --forwarded-allow-ips <proxy>`. With `--forwarded-allow-ips '*'` anyone can fake an address and slip past the limits.
- **SQLite is for one machine.** Use MySQL with TLS and backups for anything bigger. The app does not encrypt data at rest: use disk or database encryption.
- **Vite 5 no longer gets updates.** 5.4.21 has every fix published so far. Plan a move to a current major after running the build.
- **`npm install` creates `package-lock.json`.** Commit it.
- **No outside review.** There has been no penetration test and no load test.

## Before you go live

1. `APP_ENV=production`. The app refuses to start until the settings below are right.
2. A real `SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
3. `SEED_DEMO_USER=false`. Make your own admin: `python -m app.cli create-admin you@example.com`.
4. HTTPS only, with plain HTTP redirected. Set `FRONTEND_ORIGINS` and `ALLOWED_HOSTS` to your real names.
5. Run `make backend-prod`, with your proxy's address in `--forwarded-allow-ips`.
6. Build the site with `VITE_API_URL` set to your API, so the Content Security Policy names it.
7. Add the headers below to the server that serves the website files.
8. Use a real database with a least-privilege user, TLS and backups, and run the app as an ordinary user.
9. Add a request limit at the proxy too, for example 60 a minute per address.
10. `make security`, `make audit`, `make test` and `make lint` all clean.

### Headers for the website (nginx)

```nginx
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "DENY" always;
add_header Referrer-Policy "no-referrer" always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=(), payment=()" always;
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
add_header Cross-Origin-Opener-Policy "same-origin" always;
add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' https://api.example.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'" always;
server_tokens off;
location /assets/ { add_header Cache-Control "public, max-age=31536000, immutable"; }
location / { try_files $uri /index.html; add_header Cache-Control "no-cache"; }
```

Replace `https://api.example.com` with your API address. `frontend/public/_headers` holds the same list for hosts that read that file. Inside a `location` block, `add_header` lines replace the ones above it, so repeat the security headers there if you use it.

## How this was checked

Two passes. Be clear about what each one could and could not run.

**Original build.** Engine, config, scanner and project-rule tests were run. The API, auth and admin tests were written but not run, because FastAPI could not be installed offline.

**Review of 15 November 2026** (static read of every backend and frontend file, in a sandbox with no network, so no FastAPI, SQLAlchemy, pytest, bcrypt or Vite):

| Ran and passed | Not run, so not proven |
| --- | --- |
| Engine, sample and export, config, project-rule and repo-scanner tests (48 checks, through a small stand-in for pytest) | `test_api`, `test_auth`, `test_accounts`, `test_admin`, `test_security`, `test_input_safety` (need FastAPI and SQLAlchemy) |
| `python scripts/security_check.py --no-git`: nothing found | `npm install`, `npm run build`, `npm run lint`, a browser run |
| Every Python file compiles | `pip-audit`, `npm audit`, a git-history scan (the zip has no `.git` folder) |

Run `make test`, `make lint`, `make security`, `make audit` and `npm run build` on your own machine before you deploy. Until then, treat the API changes below as reviewed but untested.

### What the review found and changed

| # | Finding | Fix | Where |
| --- | --- | --- | --- |
| 1 | **Size limits skipped by a streamed body.** The size check reads `Content-Length`. A request sent with `Transfer-Encoding: chunked` has none, so anyone, signed in or not, could stream an unbounded body: to `/api/uploads` (the parser writes it all to disk before the sign-in check runs) or to any JSON route (held in memory). | Chunked bodies get `411`. Browsers always send a length for forms and JSON, so real users are not affected. | `main.py`, `test_security.py` |
| 2 | **Wrong day for timestamps with a time zone.** `2026-10-06T00:30+05:30` was converted to UTC and filed under the 5th. Any export with Indian offsets could move sales across a day or month edge and change the answer. | The date is kept as written. Day-first dates such as `10-05-2026` are not mistaken for an offset. | `engine/ingest.py`, `test_engine.py` |
| 3 | **A crash from huge numbers.** Two rows of `1e308` overflowed to infinity and the analysis died with a `500`. | Amounts above 1e12 are skipped and counted in the warning. If every row is out of range the person gets a plain message. | `engine/ingest.py`, `test_engine.py` |
| 4 | The global rate limit answered `429` without `Retry-After`, which this page says every `429` carries. | Header added (60 seconds). | `main.py` |
| 5 | Abuse left no trace in the server log. Sign-in attempts were in the audit table, but `403` and `429` answers were not logged anywhere. | One warning line per `403` and `429`, with address and path. The audit table is unchanged. | `main.py` |
| 6 | The history page sorts one user's analyses by date with no index that covers both. | Composite index `ix_analyses_user_created`, created on start-up for older databases too. | `models.py`, `migrate.py`, `test_security.py` |

Also fixed in a second pass (not security, found by feeding the engine 40 awkward files and 8 real-world header sets; no crash came out of it):

- A UTF-16 file, which is what Excel's "Unicode Text" export makes, was refused as "not a text CSV". It is read now.
- The history list stopped at 200 analyses while a person may keep 500, so the oldest 300 could not be reached or deleted. It now returns up to the 500 cap.

Known and left alone: the PDF export uses built-in fonts, so product names in Tamil, Hindi or other non-Latin scripts print as `?` in the PDF (the CSV export and the screen are fine). Bundle a Unicode font to fix it.

Checked and found sound: every query on `analyses`, `uploads` and `preferences` filters by the signed-in user (no insecure direct object reference); admin routes read the role from the database each request; no query is built from text; there is no N+1 pattern (the history and admin lists are single queries); no secret reaches the frontend.

### Account lifecycle (17 December 2026)

Create account, sign in, sign out, sign out everywhere, change password, export your data and delete your account all exist and
are covered by tests (`test_auth`, `test_accounts`, `test_account_data`). What each one guarantees:

| Action | What the server does |
| --- | --- |
| Create account | Email lower-cased and checked, password 8 to 72 bytes with a letter and a number, common passwords refused, bcrypt hash only, 10 an IP every 5 minutes |
| Sign in | Same plain answer for an unknown email and a wrong password, a dummy hash is checked so the time matches, 5 failures lock the account for 15 minutes, 10 tries an IP and an email every 5 minutes |
| Sign out | The token's id goes on a revoked list. Sign out everywhere also raises the account's token version, which kills every other token |
| Export | `GET /api/auth/export`, signed in only, 5 an hour. Holds the person's own account, settings, analyses and sign-in record. Never the password hash, tokens, or anyone else's rows |
| Delete account | `POST /api/auth/delete-account`, signed in and the password again, 5 tries in 15 minutes (a wrong answer is audited). Deletes analyses, waiting files, settings and the account in one transaction, so every token stops working at once. The sign-in record keeps its 180 days but loses the person's id and email. Admin accounts are refused here (use `demote` first) so the site is never left with no admin |

Where the user database could be exposed, and what stops it: no route returns a password hash (the user schema has only id, email and
admin flag); the user list and the activity log are admin-only and read the role from the database on every request; the SQLite
file is created with owner-only permissions, is ignored by git (`*.db`) and lives beside the backend, never in the folder the
website is served from; a production start refuses placeholder secrets, debug mode and the demo account.

### Asked for, and not built (on purpose)

- **Email verification, password reset, two-factor sign-in.** These need a mail provider (SMTP host, sender domain, SPF and DKIM) and a decision on wording and expiry. Shipping them without being able to run the API or send a real email would add untested sign-in code to the most sensitive part of the app. Until they exist, the lock-out after five wrong passwords can be used to lock someone else out for 15 minutes, and a forgotten password needs an admin. Build them together, with the mail provider chosen first.
- **Redis cache.** Nothing here is slow or repeated: results are saved JSON, the browser revalidates them with `ETag`, and the history query is now indexed. Redis would add a server to run for no measured gain. Add it only for shared rate limits when you run more than one worker.
- **Pinned lock file.** `package-lock.json` can only be made by `npm install` with network access. Run it once and commit the file.

## Reporting a problem

Tell the person who runs your deployment, or use a private security advisory on your code host. Please do not post details in public. Say what you did, what you expected and what happened.
