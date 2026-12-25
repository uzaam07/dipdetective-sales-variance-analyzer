"""Guards for the design and safety rules this project promises. They read the source files, so a
careless edit that breaks a rule fails here before anyone sees it."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "frontend" / "src"
CSS = "\n".join(p.read_text(encoding="utf-8") for p in sorted((SRC / "styles").glob("*.css")))
CODE = {p: p.read_text(encoding="utf-8") for p in list(SRC.rglob("*.js")) + list(SRC.rglob("*.jsx"))}
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")


def test_no_gradients_and_no_purple():
    assert "gradient" not in CSS.lower()
    for chroma, hue in re.findall(r"oklch\(\s*[\d.]+%?\s+([\d.]+)\s+([\d.]+)", CSS):
        assert not (float(chroma) > 0.04 and 270 <= float(hue) <= 330), f"purple-ish colour, hue {hue}"
    for value in re.findall(r"#([0-9a-fA-F]{6})\b", CSS):
        r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
        assert not (b > r + 30 and b > g + 30 and r > g + 30), f"purple-ish colour #{value}"


def test_no_emoji_in_the_interface_or_the_words_it_writes():
    files = list(CODE) + [ROOT / "backend" / "app" / "engine" / "narrate.py", ROOT / "frontend" / "index.html"]
    for path in files:
        assert not EMOJI.search(path.read_text(encoding="utf-8")), path


def test_text_is_never_smaller_than_16px():
    for line in CSS.splitlines():
        m = re.match(r"\s*(?:font-size|font):\s*(?:\d{3}\s+)?(?:clamp\()?([\d.]+)(rem|px|em)", line)
        if m:
            size = float(m.group(1)) * (16 if m.group(2) != "px" else 1)
            assert size >= 16, line


def test_touch_comfort_rules_are_in_the_stylesheet():
    assert "min-height: 2.75rem" in CSS  # 44px targets
    assert "touch-action: manipulation" in CSS
    assert ":active" in CSS and "transform: scale(" in CSS  # press feedback
    assert "100dvh" in CSS and "scroll-margin-block" in CSS and "scroll-padding-block" in CSS  # keyboard
    assert "prefers-reduced-motion" in CSS
    assert "prefers-color-scheme: dark" in CSS and "data-theme='dark'" in CSS
    assert "rem" in CSS and not re.search(r"font-size:\s*[\d.]+px", CSS)  # text can be scaled by the user


def test_every_form_that_submits_uses_the_double_tap_lock():
    for path, text in CODE.items():
        if "onSubmit=" in text or "api.sample(" in text or "api.download(" in text:
            assert "useSubmitLock" in text, path


def test_no_spinners():
    for path, text in CODE.items():
        assert "spinner" not in text.lower(), path
    assert "spin" not in re.findall(r"@keyframes\s+(\w+)", CSS)


def test_preferences_are_never_wiped():
    for path, text in CODE.items():
        assert "localStorage.clear" not in text and "sessionStorage.clear" not in text, path
    client = CODE[SRC / "api" / "client.js"]
    clear_token = client[client.index("export function clearToken"):]
    assert "removeItem(TOKEN_KEY)" in clear_token.split("}\n}")[0]


def test_no_unsafe_browser_apis():
    for path, text in CODE.items():
        for banned in ("dangerouslySetInnerHTML", "innerHTML", "eval(", "document.write", "new Function("):
            assert banned not in text, (path, banned)
        assert "style={" not in text, path  # inline styles would break the strict CSP


def test_nothing_stores_the_private_cache_on_disk():
    client = CODE[SRC / "api" / "client.js"]
    assert "new Map()" in client
    assert "localStorage.setItem(`" not in client and "sessionStorage" not in client
