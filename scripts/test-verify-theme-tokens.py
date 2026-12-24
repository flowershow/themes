#!/usr/bin/env python3
"""Behavior tests for the theme token check."""

from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts/verify-theme-tokens.py"


def check(css: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as directory:
        theme = Path(directory) / "theme.css"
        theme.write_text(css, encoding="utf-8")
        return subprocess.run(
            ["python3", str(VERIFIER), str(theme)], capture_output=True, text=True
        )


class ThemeTokenTests(unittest.TestCase):
    def assert_passes(self, css):
        result = check(css)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def assert_fails(self, css, *expected):
        result = check(css)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        for text in expected:
            self.assertIn(text, result.stdout)

    def test_every_theme_in_the_repo_passes(self):
        result = subprocess.run(["python3", str(VERIFIER)], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_dashboard_only_token_reference_fails_with_its_line(self):
        self.assert_fails(
            "/* two\nlines */\na { color: var(--color-primary-subtle); }",
            "line 3: var(--color-primary-subtle)",
        )

    def test_setting_a_color_nothing_reads_fails(self):
        self.assert_fails(":root { --color-primary: #363607; }", "line 1: --color-primary is set")

    def test_core_and_theme_defined_tokens_pass(self):
        self.assert_passes(
            ":root { --color-l-background: #fff; --mine: 1px; --color-brand: red; }"
            "a { color: var(--color-foreground-600); margin: var( --mine );"
            " background: var(--color-brand); }"
        )

    def test_fallback_makes_an_unknown_token_safe(self):
        self.assert_passes("a { color: var(--unknown, red); }")
        self.assert_fails("a { color: var(--unknown, var(--also-unknown)); }", "var(--also-unknown)")

    def test_optional_core_token_can_be_set_but_not_assumed(self):
        self.assert_passes(":root { --color-cta-bg: red; } a { color: var(--color-cta-bg); }")
        self.assert_fails("a { color: var(--color-cta-bg); }", "var(--color-cta-bg)")

    def test_comments_strings_and_tailwind_internals_are_ignored(self):
        self.assert_passes(
            "/* var(--gone) */ a::after { content: 'var(--gone)'; scale: var(--tw-scale-x); }"
        )


if __name__ == "__main__":
    unittest.main()
