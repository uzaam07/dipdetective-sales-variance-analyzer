"""Every setting comes from environment variables (or backend/.env), and every one is checked at start-up.
A wrong or unsafe value stops the app with a plain message instead of running in a weak state."""

import logging
import os
import re
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")  # never overrides variables that are already set

log = logging.getLogger("dipdetective.config")
ORIGIN = re.compile(r"^https?://[A-Za-z0-9.-]+(:\d{1,5})?$")
PLACEHOLDERS = ("replace-this", "change-me", "changeme", "your-secret", "example")


class ConfigError(RuntimeError):
    pass


class Settings:
    def __init__(self, env: Mapping[str, str] | None = None) -> None:
        env = os.environ if env is None else env
        problems: list[str] = []
        self.warnings: list[str] = []

        def number(name: str, default: int, low: int, high: int) -> int:
            raw = env.get(name, str(default)).strip()
            if not raw.lstrip("-").isdigit() or not low <= int(raw) <= high:
                problems.append(f"{name} must be a whole number from {low} to {high}.")
                return default
            return int(raw)

        def flag(name: str, default: bool) -> bool:
            return env.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")

        # --- environment name. Anything that is not clearly a dev or test run is treated as production.
        self.app_env = env.get("APP_ENV", "production").strip().lower()
        if self.app_env not in ("development", "test", "production"):
            problems.append("APP_ENV must be development, test or production.")
        self.is_production = self.app_env == "production"

        # --- signing secret
        self.secret_key = env.get("SECRET_KEY", "").strip()
        need = 32 if self.is_production else 16
        if len(self.secret_key) < need:
            problems.append(f"SECRET_KEY is missing or shorter than {need} characters. Make one with: "
                            'python -c "import secrets; print(secrets.token_urlsafe(48))"')
        if self.is_production and (any(p in self.secret_key.lower() for p in PLACEHOLDERS) or len(set(self.secret_key)) < 12):
            problems.append("SECRET_KEY still looks like the example value. Generate a real random one.")
        # Old keys that may still verify tokens while a new key rolls out. Never used for signing.
        self.secret_key_previous = [k.strip() for k in env.get("SECRET_KEY_PREVIOUS", "").split(",") if k.strip()]

        # --- database
        self.database_url = env.get("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'dipdetective.db').as_posix()}").strip()
        if not self.database_url.startswith(("sqlite:", "mysql+pymysql:")):
            problems.append("DATABASE_URL must start with sqlite: or mysql+pymysql:")
        if self.is_production and self.database_url.startswith("sqlite:"):
            self.warnings.append("Running production on SQLite. Fine for one small server, not for several.")

        # --- who may call the API from a browser
        origins = [o.strip().rstrip("/") for o in env.get("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
        for o in origins:
            if o == "*" or not ORIGIN.match(o):
                problems.append(f"FRONTEND_ORIGINS has an invalid entry: {o!r}. Use full origins like https://app.example.com, never *.")
            elif self.is_production and not o.startswith("https://"):
                problems.append(f"FRONTEND_ORIGINS entry {o!r} must use https in production.")
        self.frontend_origins = origins

        hosts = [h.strip() for h in env.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
        if "*" in hosts:
            problems.append("ALLOWED_HOSTS must not be *.")
        if self.is_production and not hosts:
            problems.append("ALLOWED_HOSTS is required in production, for example api.example.com.")
        self.allowed_hosts = hosts

        # --- limits
        self.access_token_minutes = number("ACCESS_TOKEN_MINUTES", 60, 5, 1440)
        self.max_upload_bytes = number("MAX_UPLOAD_MB", 10, 1, 50) * 1024 * 1024
        self.max_json_bytes = number("MAX_JSON_KB", 64, 4, 1024) * 1024
        self.rate_limit_max = number("RATE_LIMIT_MAX", 10, 1, 10000)
        self.rate_limit_window = number("RATE_LIMIT_WINDOW_SECONDS", 300, 10, 86400)
        self.global_rate_limit = number("GLOBAL_RATE_LIMIT_PER_MINUTE", 300, 10, 100000)
        self.login_max_failures = number("LOGIN_MAX_FAILURES", 5, 3, 20)
        self.lockout_minutes = number("LOCKOUT_MINUTES", 15, 1, 1440)
        self.max_stored_uploads = 5
        self.max_saved_analyses = 500
        self.audit_keep_days = 180

        # --- password hashing
        self.bcrypt_rounds = number("BCRYPT_ROUNDS", 12, 4, 16)
        if self.is_production and self.bcrypt_rounds < 12:
            problems.append("BCRYPT_ROUNDS must be at least 12 in production.")

        # --- demo account: on by default only outside production
        self.seed_demo_user = flag("SEED_DEMO_USER", not self.is_production)
        if self.is_production and self.seed_demo_user:
            problems.append("SEED_DEMO_USER must be false in production. The demo password is public.")
        self.demo_email = env.get("DEMO_EMAIL", "demo@dipdetective.app").strip().lower()
        self.demo_password = env.get("DEMO_PASSWORD", "demo1234")
        self.sample_csv = BASE_DIR / "sample_data" / "sales_sample.csv"

        if problems:
            raise ConfigError("The app did not start because of unsafe or missing settings in backend/.env:\n- " + "\n- ".join(problems))
        for w in self.warnings:
            log.warning(w)

    def __repr__(self) -> str:  # never print secrets or connection strings
        return f"Settings(app_env={self.app_env!r}, secrets=hidden)"


settings = Settings()
