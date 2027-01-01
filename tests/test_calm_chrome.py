"""Calm chrome: no divider bars around headers and list edges, page statuses inline instead of filled boxes."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, "page", name), encoding="utf-8") as fh:
        return fh.read()


def styles():
    """selector -> [(property, value)], from the page styles in the order the server ships them."""
    css = re.search(r"<style>(.*?)</style>", read("index.html"), re.S).group(1) + read("ai.css")
    rules = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        decls = [tuple(x.strip() for x in d.split(":", 1)) for d in body.split(";") if ":" in d]
        for selector in selectors.split(","):
            rules.setdefault(selector.strip(), []).extend(decls)
    return rules


class CalmChrome(unittest.TestCase):
    def setUp(self):
        self.css = styles()

    def test_no_divider_bars_around_headers_and_list_edges(self):
        for selector in ("dialog header", ".tabs", ".menu-head", ".card", ".empty"):
            bars = [(p, v) for p, v in self.css[selector]
                    if p.startswith(("border-top", "border-bottom")) and v not in ("0", "none")]
            self.assertEqual(bars, [], selector)

    def test_statuses_are_inline_not_filled_boxes(self):
        for selector in (".banner", ".alert", ".pinrow"):
            filled = [(p, v) for p, v in self.css[selector] if p in ("background", "background-color")]
            self.assertEqual(filled, [], selector)
        self.assertIn(("background", "var(--danger)"), self.css.get(".banner::before", []), "status dot")


if __name__ == "__main__":
    unittest.main()
