import pytest

from app.config import ConfigError, Settings

GOOD = {
    "APP_ENV": "production",
    "SECRET_KEY": "k7Qx9pL2mVn4rTz8WbYc3HdJf6GsA1uE0oPiZ5",
    "ALLOWED_HOSTS": "api.example.com",
    "FRONTEND_ORIGINS": "https://app.example.com",
}


def problems(**patch):
    try:
        Settings({**GOOD, **patch})
    except ConfigError as err:
        return str(err)
    return ""


def test_a_correct_production_setup_starts():
    s = Settings(GOOD)
    assert s.is_production and not s.seed_demo_user and "hidden" in repr(s) and GOOD["SECRET_KEY"] not in repr(s)


def test_unsafe_production_settings_stop_the_app():
    assert "example value" in problems(SECRET_KEY="replace-this-with-a-long-random-string-abc")
    assert "shorter than 32" in problems(SECRET_KEY="tooshort")
    assert "never *" in problems(FRONTEND_ORIGINS="*")
    assert "https" in problems(FRONTEND_ORIGINS="http://app.example.com")
    assert "ALLOWED_HOSTS is required" in problems(ALLOWED_HOSTS="")
    assert "ALLOWED_HOSTS must not be *" in problems(ALLOWED_HOSTS="*")
    assert "SEED_DEMO_USER" in problems(SEED_DEMO_USER="true")
    assert "BCRYPT_ROUNDS" in problems(BCRYPT_ROUNDS="8")
    assert "DATABASE_URL" in problems(DATABASE_URL="postgres://x")
    assert "MAX_UPLOAD_MB" in problems(MAX_UPLOAD_MB="abc")
    assert "APP_ENV" in problems(APP_ENV="staging")


def test_an_unset_environment_is_treated_as_production():
    with pytest.raises(ConfigError):
        Settings({"SECRET_KEY": "x" * 40})  # no APP_ENV, no hosts: refuses to start


def test_development_is_relaxed_but_still_needs_a_secret():
    assert Settings({"APP_ENV": "development", "SECRET_KEY": "x" * 20}).seed_demo_user is True
    with pytest.raises(ConfigError):
        Settings({"APP_ENV": "development"})
