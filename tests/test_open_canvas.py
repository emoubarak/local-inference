"""Open-canvas calm chrome contract for page/index.html and page/ai.css.

Checks the resolved CSS declarations and markup interactions rather than the presence of a
specific patch line: headers/tabs carry no divider bars, tabs have no leftover top-only radius,
status banners are inline dot + text (not boxed cards) with a single indicator, the working dot
is a lightweight animation that reduced motion disables, and coarse-pointer touch rules stay.
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "page", "index.html")
AI_CSS = os.path.join(ROOT, "page", "ai.css")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def parse_css(css):
    """Return [(media, selector, decls)] for every style rule, recursing into @media."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []

    def decls(text):
        result = {}
        for part in text.split(";"):
            if ":" not in part:
                continue
            prop, value = part.split(":", 1)
            result[prop.strip().lower()] = " ".join(value.strip().split())
        return result

    def walk(text, media):
        i = 0
        while True:
            j = text.find("{", i)
            if j < 0:
                break
            head = text[i:j].strip()
            depth, k = 1, j + 1
            while depth and k < len(text):
                if text[k] == "{":
                    depth += 1
                elif text[k] == "}":
                    depth -= 1
                k += 1
            body = text[j + 1:k - 1]
            if head.startswith("@media") or head.startswith("@supports"):
                walk(body, head)
            elif not head.startswith("@"):
                for selector in head.split(","):
                    out.append((media, " ".join(selector.split()), decls(body)))
            i = k

    walk(css, None)
    return out


def css_of_index(html):
    styles = re.findall(r"<style>(.*?)</style>", html, flags=re.S)
    return "\n".join(styles)


class OpenCanvasChrome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read(INDEX)
        cls.index_css = css_of_index(cls.html)
        cls.ai_css = read(AI_CSS)
        cls.rules = parse_css(cls.index_css) + parse_css(cls.ai_css)
        # Re-tag rules parsed from each source so we can address them separately.
        cls.index_rules = parse_css(cls.index_css)
        cls.ai_rules = parse_css(cls.ai_css)

    def values(self, selector, prop, rules=None):
        out = []
        for _media, sel, ds in rules if rules is not None else self.rules:
            if sel == selector and prop in ds:
                out.append(ds[prop])
        return out

    def assert_unboxed(self, prefix, rules, label):
        for _media, sel, ds in rules:
            if sel == prefix or (sel.startswith(prefix + ".") and not sel.startswith(prefix + "-")):
                for prop in ("background", "background-color"):
                    value = ds.get(prop)
                    if value is not None:
                        self.assertIn(value.lower(), ("none", "transparent"),
                                      f"{label}: {sel} has boxed {prop}: {value}")

    def test_headers_and_tabs_have_no_divider_bars(self):
        for selector in ("dialog header", ".menu-head", ".tabs"):
            found = False
            for _media, sel, ds in self.rules:
                if sel != selector:
                    continue
                found = True
                for prop in ("border-bottom", "border-top", "border"):
                    value = ds.get(prop, "")
                    self.assertTrue(value in ("", "0", "none"),
                                    f"{selector} still draws a divider via {prop}: {value}")
            self.assertTrue(found, f"missing style rule for {selector}")

    def test_tabs_are_not_top_rounded_underlines(self):
        radii = self.values(".tabs button", "border-radius")
        self.assertTrue(radii, "tabs buttons need an explicit radius")
        for radius in radii:
            if "var(" in radius:
                continue
            tokens = radius.split()
            self.assertTrue(len(tokens) in (1, 4) and (len(tokens) == 1 or len(set(tokens)) == 1),
                            f"tabs keep a leftover top-only or mixed corner radius: {radius}")
            self.assertNotIn("0", tokens, f"tabs keep a square corner: {radius}")
        self.assertFalse(self.values(".tabs", "border-bottom"), "tabs must not carry a bottom divider")

    def test_service_statuses_are_inline_not_boxed(self):
        self.assert_unboxed(".state", self.index_rules, "service status")
        # A status text must not draw its own second dot next to the row's leading dot.
        for _media, sel, ds in self.rules:
            if re.search(r"\.state(?::|::)(?:before|after)$", sel) and "content" in ds:
                self.assertIn(ds["content"], ('""', "''", "none"),
                              f".state pseudo-element adds a duplicate status marker: {sel}")

    def test_notice_and_alerts_are_inline_dot_statuses(self):
        self.assert_unboxed(".banner", self.index_rules, "server notice")
        self.assert_unboxed(".alert", self.ai_rules, "hardware alert")
        banner_before = [ds for _m, sel, ds in self.index_rules if sel == ".banner::before"]
        self.assertTrue(banner_before and "border-radius" in banner_before[0],
                        ".banner should carry one inline status dot")
        alert_before = [ds for _m, sel, ds in self.ai_rules if sel == ".alert::before"]
        self.assertTrue(alert_before and "border-radius" in alert_before[0],
                        ".alert should carry one inline status dot")
        # The alert markup already renders warning SVG through si("warn"); when CSS adds a dot,
        # the SVG must be hidden or the row shows two markers.
        hidden = self.values(".alert>svg", "display", self.ai_rules) or self.values(".alert > svg", "display", self.ai_rules)
        self.assertIn("none", hidden, ".alert SVG must be hidden when the CSS dot is shown")
        self.assertIn('class="alert">${si("warn")}', read(os.path.join(ROOT, "page", "ai.js")))

    def test_working_dot_is_lightweight_and_animated(self):
        animated = [sel for _m, sel, ds in self.rules
                    if re.fullmatch(r"\.dot\.(?:busy|activating|reloading)", sel) and "animation" in ds]
        self.assertTrue(animated, "busy service dot needs a lightweight inline animation")
        keyframes = re.findall(r"@keyframes\s+([\w-]+)\s*\{", self.index_css + self.ai_css)
        used = " ".join(self.values(animated[0], "animation")).split()[0]
        self.assertIn(used, keyframes, "the working dot animation must name a real keyframes block")
        self.assertRegex(self.index_css + self.ai_css,
                         r"@media\s*\(prefers-reduced-motion:\s*reduce\)[\s\S]*animation:\s*none",
                         "reduced motion must still disable the working animation")

    def test_coarse_pointer_touch_rules_are_preserved(self):
        coarse = [(sel, ds) for media, sel, ds in self.index_rules
                  if media and "pointer:coarse" in media.replace(" ", "")]
        self.assertTrue(coarse, "index.html keeps its @media (pointer:coarse) block")
        button_heights = [ds.get("min-height") for sel, ds in coarse if "button" in sel]
        self.assertIn("44px", button_heights)
        pick_heights = [ds.get("min-height") for sel, ds in coarse if sel == ".pick"]
        self.assertIn("44px", pick_heights)
        # Compact tab/status selectors must not shrink touch targets in their max-width blocks.
        for media, sel, ds in self.rules:
            if media and "max-width" in media and sel in (".pick", ".tabs button", ".state"):
                height = ds.get("min-height")
                if height is not None:
                    self.assertTrue(height.endswith("px") and int(height[:-2]) >= 44,
                                    f"{media} {sel} shrinks a coarse touch target below 44px: {height}")

    def test_audit_records_per_view_open_canvas_decisions(self):
        audit = read(os.path.join(ROOT, "docs", "ui-audit.md"))
        pos = audit.find("Open Canvas calm chrome review")
        self.assertNotEqual(pos, -1, "docs/ui-audit.md records the Open Canvas review")
        section = audit[pos:]
        low = section.lower()
        for view in ("header", "service", "hardware", "dialog", "composer"):
            self.assertIn(view, low, f"missing per-view decision for {view}")
        self.assertIn("partial", low)
        self.assertIn("not applicable", low)
        self.assertRegex(low, r"\bapply\b")


if __name__ == "__main__":
    unittest.main()
