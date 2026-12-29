"""Open-canvas chrome: header dividers are gone and statuses are quiet inline dot + text."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, "page", name), encoding="utf-8") as fh:
        return fh.read()


def rule(css, selector):
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    if not match:
        raise AssertionError("missing CSS rule for " + selector)
    return match.group(1)


class OpenCanvas(unittest.TestCase):
    def setUp(self):
        self.html = read("index.html")
        self.css = read("ai.css")

    def test_headers_have_no_divider_bars(self):
        for selector in ("dialog header", ".menu-head"):
            body = rule(self.html, selector)
            self.assertNotIn("border-bottom", body, selector + " keeps a divider bar")
            self.assertNotIn("border-top", body, selector + " keeps a divider bar")
        self.assertNotIn("border-top", rule(self.html, ".menu label"))
        tabs = rule(self.css, ".tabs")
        self.assertNotIn("border-bottom", tabs, ".tabs keeps a divider bar")
        self.assertNotIn("border-top", tabs, ".tabs keeps a divider bar")

    def test_statuses_are_inline_dot_and_text(self):
        state = rule(self.html, ".state")
        self.assertIn("background:none", state)
        self.assertIn("padding:0", state)
        self.assertNotIn("--bg2", state)
        dot = rule(self.html, ".state::before")
        self.assertIn("border-radius:50%", dot)
        self.assertIn("background:currentColor", dot)
        for selector in (".state.failed",
                         ".state.partial,.state.activating,.state.deactivating,.state.busy,.state.reloading"):
            self.assertIn("background:none", rule(self.html, selector))
        alert = rule(self.css, ".alert")
        self.assertIn("background:none", alert)
        self.assertNotIn("--badb", alert)
        self.assertIn("border-radius:50%", rule(self.css, ".alert::before"))

    def test_touch_rules_still_win(self):
        self.assertIn("@media (pointer:coarse)", self.html)
        self.assertIn(".pick{min-height:44px}", self.html)
        self.assertIn("@media (pointer:coarse)", self.css)
        self.assertIn(".app{min-height:44px}", self.css)
        self.assertIn("prefers-reduced-motion:reduce", self.html)
        self.assertIn("prefers-reduced-motion:reduce", self.css)


if __name__ == "__main__":
    unittest.main()
