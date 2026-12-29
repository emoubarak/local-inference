"""Installed models appear before Model services in the Services page."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class SectionOrder(unittest.TestCase):
    def test_installed_models_before_model_services(self):
        with open(os.path.join(ROOT, "page", "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn('id="lib"', html)
        self.assertIn('id="groups"', html)
        self.assertLess(html.index('id="lib"'), html.index('id="groups"'))


if __name__ == "__main__":
    unittest.main()
