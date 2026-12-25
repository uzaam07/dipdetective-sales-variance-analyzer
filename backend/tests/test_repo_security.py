"""Runs the repository scanner, and proves it really does catch a leak."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("security_check", ROOT / "scripts" / "security_check.py")
security_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(security_check)


def test_the_project_is_clean():
    assert security_check.scan(check_git=False) == []


def test_a_developers_own_ignored_env_file_is_not_a_leak_but_an_unignored_key_file_is():
    env = ROOT / "backend" / ".env"
    key = ROOT / "backend" / "_planted.pfx"  # git does not ignore .pfx files, so this one must be caught
    had_env = env.exists()
    try:
        if not had_env:
            env.write_text("APP_ENV=development\n", encoding="utf-8")
        key.write_text("not a real key\n", encoding="utf-8")
        found = " ".join(security_check.scan(check_git=False))
        assert "backend/.env:" not in found
        assert "backend/_planted.pfx" in found
    finally:
        key.unlink(missing_ok=True)
        if not had_env:
            env.unlink(missing_ok=True)


def test_the_scanner_catches_planted_leaks():
    leak = ROOT / "backend" / "_planted_leak.txt"
    junk_env = ROOT / "frontend" / ".env"
    try:
        leak.write_text("aws = AKIA" + "ABCDEFGHIJKLMNOP\npassword = \"" + "Zq8rT2vXw9LmN4pB7cD1eF5g" + "\"\n", encoding="utf-8")
        junk_env.write_text("VITE_API_SECRET=abc\n", encoding="utf-8")
        found = " ".join(security_check.scan(check_git=False))
        assert "AWS access key" in found and "hard-coded secret" in found
        assert "frontend/.env" in found and "VITE_API_SECRET" in found
    finally:
        leak.unlink(missing_ok=True)
        junk_env.unlink(missing_ok=True)
