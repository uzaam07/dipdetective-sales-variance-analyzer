# Project context

Background for anyone (or any agent) picking this project up cold.

- **What:** DipDetective explains why sales changed between two periods. Built for small shop owners in India.
- **Stack:** FastAPI, SQLAlchemy, SQLite by default (MySQL supported), pandas, ReportLab. React 18 and Vite. No chart library, no state library.
- **Why templates, not an AI model:** the same file must always give the same answer, and nothing should be invented. A model rewrite is a listed idea, not a plan.
- **Why `PyJWT` and `bcrypt` directly:** `python-jose` 3.3.0 has known token flaws, and `passlib` breaks on current `bcrypt`.
- **Token in `localStorage`:** chosen so the site and API can live on different domains without CSRF. The trade-off is written in SECURITY.md.
- **Admins:** only from the command line (`make admin EMAIL=...`).
- **Demo account:** `demo@dipdetective.app`, development and test only. The app refuses to start in production with it on.
- **Look:** the Coral theme from the Hallmark design skill (app scope). Bricolage Grotesque stands in for General Sans because nothing can be downloaded; Geist Mono is used for figures.
- **Not verified in the review sandbox:** anything needing FastAPI, SQLAlchemy, pytest, Vite or a browser. See `tasks.md`, "Needs you to run".
- **Dates:** day comes first in `05/10/2026`. A UTC offset on a timestamp is ignored so the written day is kept.
- **Limits:** 10 MB upload, 500,000 rows, 100 columns, amounts up to 1e12, 5 stored uploads per person, 500 saved analyses per person.
