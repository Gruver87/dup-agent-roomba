"""Dashboard UX markers — chrome kit + Roomba actions."""

from __future__ import annotations

import unittest
from pathlib import Path

STATIC = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "agent_roomba"
    / "dashboard"
    / "static"
    / "index.html"
)


class ConsoleUxTests(unittest.TestCase):
    def test_console_has_shell_and_roomba_actions(self) -> None:
        html = STATIC.read_text(encoding="utf-8")
        self.assertIn('translate="no"', html)
        self.assertIn("setLang", html)
        self.assertIn("btn_open", html)
        self.assertIn("data-theme-set", html)
        self.assertIn('data-lang="es"', html)
        self.assertIn("tickClocks", html)
        self.assertIn("X-Roomba-Token", html)
        self.assertIn("helpPanel", html)
        self.assertIn("/api/browse-folder", html)
        self.assertIn("Dashboard", html)
        self.assertIn("title_dashboard", html)
        self.assertNotIn("ready=false", html)
        self.assertIn("btn_scan", html)
        self.assertNotIn("SILENT_GREEN", html)
        self.assertNotIn("faultline", html.lower())


if __name__ == "__main__":
    unittest.main()
