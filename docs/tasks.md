# Tasks and progress

Updated 15 November 2026.

## Done

- Auth: bcrypt, signed tokens with revocation and version, lockout, sign out everywhere, password change
- Engine: ingest, periods, price-volume-mix, ranking, narrative, exports
- Pages: sign in, register, start, new analysis, result, history, settings, admin
- Security: config that fails closed, headers, CORS, rate limits, audit log, repo scanner, pre-commit hook
- Review fixes (SECURITY.md has the table): streamed bodies refused, date offsets kept, huge amounts skipped, `Retry-After` on global limit, `403` and `429` logged, history index, optimistic delete, UTF-16 CSVs, history list covers all 500 saved analyses

- Accounts (17 December 2026): export my data, delete my account, an account-deleted page, a custom favicon set (SVG, ICO, 180 and 512 PNG, manifest)
- Redesign (17 November 2026): the Coral theme, a hideable sidebar with a phone drawer, a top bar, a signed-out page, receipt-style sign-in, settings in four sections with device display options, restacked tables on phones, self-hosted fonts and textures
- UI pass (15 November 2026): Compare, Help and Your data pages; history search, filter, sort, compare and per-row PDF and CSV; result causes, jump links, tick list, copy, print and delete; start-page stats; theme button; footer; print stylesheet

## Needs you to run

- [ ] `cd backend && pip install -r requirements-dev.txt && make test`. New in December: `tests/test_account_data.py` (export and delete) is written but has never been run. The API, auth, admin, security and input tests were never run in a sandbox. Two tests were added in this review (`test_streamed_body_without_a_length_is_refused`, `test_history_index_exists_and_an_old_database_gets_it`).
- [ ] `cd frontend && npm install && npm run lint && npm run build`, then commit `package-lock.json`
- [ ] `make security`, `make audit`
- [ ] Open the app in a browser. Check sign in, sample, upload, result, history delete (rows should vanish at once), PDF and CSV download, dark mode, a phone-width window

## Next

1. Pick a mail provider, then email verification and password reset (and show the same message for known and unknown emails)
2. Move the signing token out of `localStorage` into an `HttpOnly` cookie with CSRF protection, if the site and API can share a domain
3. Swap Bricolage Grotesque for General Sans if you buy or self-host it (the Coral theme names it)
4. Redis rate limits, only when running more than one worker
5. Read-only share link for a result
6. Tamil and Hindi narratives
7. Bundle a Unicode font so the PDF export can print Tamil and Hindi product names
8. Move off Vite 5 to a current major after a clean build

## Later

Two-factor sign-in, workspaces for owners with several shops, scheduled re-analysis.
