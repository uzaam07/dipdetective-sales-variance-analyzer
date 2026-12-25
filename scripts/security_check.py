#!/usr/bin/env python3
"""Checks the project for the mistakes that get apps hacked: leaked secrets, files that must not ship,
unsafe settings, unpinned packages. Run it before every commit and every release.

    python scripts/security_check.py            # checks files, and git history if there is a .git folder
    python scripts/security_check.py --no-git   # files only

Exit code 0 means nothing was found. Anything else lists what to fix.
"""

import json
import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "node_modules", "dist", "__pycache__", ".venv", ".pytest_cache", ".ruff_cache", "screenshots"}
SELF = {Path(__file__).resolve(), ROOT / "backend" / "tests" / "test_repo_security.py"}
TEXT_SUFFIXES = {".py", ".js", ".jsx", ".json", ".md", ".toml", ".txt", ".html", ".css", ".yml", ".yaml", ".example", ".cfg", ".ini", ""}

# Shapes of real credentials. Each is specific, so a hit is worth reading.
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    "Stripe live key": re.compile(r"\b[sr]k_live_[0-9a-zA-Z]{20,}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "OpenAI or Anthropic key": re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{32,}\b"),
    "JSON web token": re.compile(r"\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\b"),
    "database URL with a password": re.compile(r"\b(?:mysql|postgres(?:ql)?|mongodb)(?:\+\w+)?://[^\s:/@]+:(?!pass\b|password|changeme|xxx|secret|use-a-real|<)[^\s@]{4,}@(?!localhost)[^\s/]+"),
    "hard-coded secret": re.compile(r"""(?i)\b(?:secret|passwd|password|api[_-]?key|token)\b["']?\s*[:=]\s*["'](?!replace-this|change|example|your|test|demo|xxx|\*|<|\$)[A-Za-z0-9/+=_-]{20,}["']"""),
}
FORBIDDEN_FILES = [".env", ".env.local", ".env.production", "*.db", "*.sqlite", "*.sqlite3", "*.pem", "*.key", "*.p12", "*.pfx",
                   "id_rsa", "id_ed25519", ".DS_Store", "*.log"]
UNSAFE_CODE = {
    "debug mode switched on": re.compile(r"\bdebug\s*=\s*True\b"),
    "wildcard CORS": re.compile(r"allow_origins\s*=\s*\[\s*[\"']\*[\"']"),
    "TLS checking switched off": re.compile(r"verify\s*=\s*False"),
    "eval of text": re.compile(r"(?<![\w.])eval\("),
    "unsafe HTML": re.compile(r"dangerouslySetInnerHTML|\.innerHTML\s*="),
    "SQL built from text": re.compile(r"""(?:execute|text)\(\s*f["'].*\b(?:select|insert|update|delete)\b""", re.I),
}


def ignored_by_git(p: Path) -> bool:
    """True when .gitignore covers the file, so it can never be committed (a developer's own .env, a local database)."""
    gi = ROOT / ".gitignore"
    patterns = [l.strip().rstrip("/") for l in gi.read_text(encoding="utf-8").splitlines()] if gi.exists() else []
    parts = p.relative_to(ROOT).parts
    return any(pat and not pat.startswith(("#", "!")) and "/" not in pat and any(fnmatch(part, pat) for part in parts) for pat in patterns)


def is_forbidden(p: Path) -> bool:
    return any(p.match(pattern) for pattern in FORBIDDEN_FILES) and not p.name.endswith(".example")


def files() -> list[Path]:
    return [p for p in ROOT.rglob("*") if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS)]


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return ""


def scan(root: Path = ROOT, check_git: bool = True) -> list[str]:
    found: list[str] = []
    allfiles = files()

    for p in allfiles:
        rel = p.relative_to(ROOT).as_posix()
        # A forbidden file that git ignores is a developer's own local file (the .env from the setup steps). It is
        # reported when git tracks it (below) or when .gitignore stops ignoring it (also below). One that git does
        # not ignore is a real problem.
        if is_forbidden(p) and not ignored_by_git(p):
            found.append(f"{rel}: this kind of file must never be committed or shipped")
        if p in SELF or p.suffix not in TEXT_SUFFIXES:
            continue
        text = read(p)
        for label, rx in SECRET_PATTERNS.items():
            if m := rx.search(text):
                found.append(f"{rel}: looks like a {label} ({m.group(0)[:12]}...)")
        if p.suffix in {".py", ".js", ".jsx"} and "tests" not in p.parts:
            for label, rx in UNSAFE_CODE.items():
                if rx.search(text):
                    found.append(f"{rel}: {label}")

    gi = (ROOT / ".gitignore").read_text(encoding="utf-8") if (ROOT / ".gitignore").exists() else ""
    for needed in (".env", "*.db", "node_modules", "dist", ".venv"):
        if needed not in gi:
            found.append(f".gitignore: does not ignore {needed}")

    example = read(ROOT / "backend" / ".env.example")
    if "replace-this" not in example:
        found.append("backend/.env.example: SECRET_KEY must stay a clear placeholder")
    if re.search(r"(?m)^SEED_DEMO_USER=true", example) and "production" in example.lower() and "APP_ENV=production" in example:
        found.append("backend/.env.example: demo user must not be on in a production example")

    for env_file in (ROOT / "frontend").glob(".env*"):
        if env_file.name != ".env.example" and not ignored_by_git(env_file):
            found.append(f"frontend/{env_file.name}: environment files must not be shipped")
    for p in (ROOT / "frontend").glob(".env*"):
        for name in re.findall(r"(?m)^\s*(VITE_\w+)", read(p)):
            if re.search(r"SECRET|KEY|TOKEN|PASSWORD|PRIVATE", name):
                found.append(f"frontend/{p.name}: {name} would be public. Everything named VITE_ is sent to every visitor")

    for line in read(ROOT / "backend" / "requirements.txt").splitlines() + read(ROOT / "backend" / "requirements-dev.txt").splitlines():
        line = line.strip()
        if line and not line.startswith(("#", "-r")) and "==" not in line:
            found.append(f"backend requirements: {line!r} is not pinned to one exact version")
    try:
        pkg = json.loads(read(ROOT / "frontend" / "package.json") or "{}")
    except ValueError:
        pkg = {}
    for group in ("dependencies", "devDependencies", "optionalDependencies"):
        for name, version in pkg.get(group, {}).items():
            if not re.fullmatch(r"\d+\.\d+\.\d+", version):
                found.append(f"frontend/package.json: {name} uses the loose version {version!r}")

    vite = read(ROOT / "frontend" / "vite.config.js")
    if "sourcemap: false" not in vite:
        found.append("frontend/vite.config.js: build.sourcemap must be false, or your source is published")
    dist = ROOT / "frontend" / "dist"
    if dist.exists() and any(dist.rglob("*.map")):
        found.append("frontend/dist: source maps are present in the build")

    if check_git and (ROOT / ".git").exists():
        try:
            tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
            for name in tracked:
                if name and any(Path(name).match(p) for p in FORBIDDEN_FILES) and not name.endswith(".example"):
                    found.append(f"git: {name} is tracked")
            history = subprocess.run(["git", "-C", str(ROOT), "log", "-p", "--all", "--no-color"], capture_output=True, text=True, check=True).stdout
            for label, rx in SECRET_PATTERNS.items():
                if m := rx.search(history):
                    found.append(f"git history: looks like a {label} ({m.group(0)[:12]}...). Remove it from history and change the secret")
        except (subprocess.CalledProcessError, FileNotFoundError):
            found.append("git: could not read the history, so it was not checked")
    return found


if __name__ == "__main__":
    problems = scan(check_git="--no-git" not in sys.argv)
    for p in problems:
        print("FOUND  " + p)
    local = [p.relative_to(ROOT).as_posix() for p in files() if is_forbidden(p) and ignored_by_git(p)]
    if local:  # fine on a developer's machine, but never zip or upload the folder with these inside
        print("NOTE   local files git ignores: " + ", ".join(local) + ". Leave them out of any zip or upload.")
    print("\nNothing found." if not problems else f"\n{len(problems)} problem(s) found.")
    sys.exit(1 if problems else 0)
