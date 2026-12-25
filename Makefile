.PHONY: backend backend-prod frontend test lint security audit admin
backend:
	cd backend && uvicorn app.main:app --reload --port 8000 --no-server-header
# Production: no reload, one trusted proxy in front, no Server header. Change 127.0.0.1 to your proxy address.
backend-prod:
	cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-server-header --proxy-headers --forwarded-allow-ips 127.0.0.1
frontend:
	cd frontend && npm run dev
test:
	cd backend && python -m pytest
lint:
	cd backend && ruff check .
	cd frontend && npm run lint
# Leaked secrets, files that must not ship, unsafe settings, loose versions, git history
security:
	python scripts/security_check.py
# Known vulnerabilities in the packages you depend on
audit:
	cd backend && pip-audit -r requirements.txt
	cd frontend && npm run audit
# make admin EMAIL=you@example.com
admin:
	cd backend && python -m app.cli create-admin $(EMAIL)
