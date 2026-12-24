#!/usr/bin/env python3
"""Fail when a theme uses a custom property the public site doesn't define.

    python3 scripts/verify-theme-tokens.py [theme.css ...]     # default: */theme.css
    python3 scripts/verify-theme-tokens.py --update default-theme.css

A var() naming an unknown property is not a CSS error: the declaration is
silently dropped when the page renders. Two mistakes are reported:

  * var(--x) without a fallback, where neither the theme nor core defines --x
  * setting a --color-* property that neither core nor the theme ever reads

Core's tokens are a snapshot in scripts/core-tokens.txt. Refresh it with
--update and apps/flowershow/styles/default-theme.css from flowershow/flowershow.
--tw-* properties are Tailwind internals and are ignored.
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "scripts/core-tokens.txt"

DEFINITION = re.compile(r"(?<![\w-])(--[\w-]+)\s*:")
REFERENCE = re.compile(r"var\(\s*(--[\w-]+)\s*([,)])")


def scan(css: str) -> tuple[dict[str, int], list[tuple[str, bool, int]]]:
    """Return {defined token: line} and [(read token, has fallback, line)]."""
    # Blank comments and strings, keeping newlines so line numbers stay right.
    css = re.sub(
        r"/\*.*?\*/|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'",
        lambda match: "\n" * match.group().count("\n"),
        css,
        flags=re.S,
    )

    def line(match: re.Match) -> int:
        return css.count("\n", 0, match.start()) + 1

    defined: dict[str, int] = {}
    for match in DEFINITION.finditer(css):
        if not match[1].startswith("--tw-"):
            defined.setdefault(match[1], line(match))
    read = [
        (match[1], match[2] == ",", line(match))
        for match in REFERENCE.finditer(css)
        if not match[1].startswith("--tw-")
    ]
    return defined, read


def snapshot(css: str) -> str:
    defined, read = scan(css)
    optional = {name for name, _, _ in read} - defined.keys()
    lines = [
        "# Custom properties of the public-site stylesheet. Generated: see",
        "# scripts/verify-theme-tokens.py --update. \"optional\" tokens are read by",
        "# core but have no default, so a theme may set them but not rely on them.",
    ]
    lines += sorted(defined) + [f"{name} optional" for name in sorted(optional)]
    return "\n".join(lines) + "\n"


def load_snapshot(text: str) -> tuple[set[str], set[str]]:
    defined, optional = set(), set()
    for line in text.splitlines():
        if line and not line.startswith("#"):
            name, *flag = line.split()
            (optional if flag else defined).add(name)
    return defined, optional


def problems(css: str, core: set[str], optional: set[str]) -> list[str]:
    defined, read = scan(css)
    found = [
        (line, f"var({name}) is not defined by the theme or the public site")
        for name, has_fallback, line in read
        if not has_fallback and name not in core and name not in defined
    ]
    used = core | optional | {name for name, _, _ in read}
    found += [
        (line, f"{name} is set but nothing on the public site reads it")
        for name, line in defined.items()
        if name.startswith("--color-") and name not in used
    ]
    return [f"line {line}: {message}" for line, message in sorted(found)]


def main(argv: list[str]) -> int:
    if argv[:1] == ["--update"]:
        if len(argv) != 2:
            print("usage: verify-theme-tokens.py --update DEFAULT_THEME_CSS", file=sys.stderr)
            return 2
        SNAPSHOT.write_text(snapshot(Path(argv[1]).read_text(encoding="utf-8")), encoding="utf-8")
        return 0

    core, optional = load_snapshot(SNAPSHOT.read_text(encoding="utf-8"))
    themes = [Path(arg) for arg in argv] or sorted(ROOT.glob("*/theme.css"))
    if not themes:
        print("no theme.css files found", file=sys.stderr)
        return 2
    failed = False
    for theme in themes:
        for problem in problems(theme.read_text(encoding="utf-8"), core, optional):
            failed = True
            print(f"{theme}: {problem}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
