"""Regression tests for the published division-guide directory and links."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "vanman_v2" / "static" / "guides"
EXPECTED = {
    "maina-ai.html",
    "vanguard-logistics.html",
    "business-os.html",
    "marketing.html",
    "cybershield-ai.html",
    "subsidiary-portfolio.html",
}


class DivisionGuideTests(unittest.TestCase):
    def test_all_six_guides_exist_and_are_nonempty(self):
        for filename in EXPECTED:
            with self.subTest(filename=filename):
                path = GUIDES / filename
                self.assertTrue(path.is_file(), f"Missing guide: {filename}")
                self.assertGreater(path.stat().st_size, 300)

    def test_directory_links_to_every_guide(self):
        directory = (GUIDES / "index.html").read_text(encoding="utf-8")
        for filename in EXPECTED:
            with self.subTest(filename=filename):
                self.assertIn(f'href="{filename}"', directory)

    def test_each_guide_is_html_with_a_title(self):
        for filename in EXPECTED:
            with self.subTest(filename=filename):
                content = (GUIDES / filename).read_text(encoding="utf-8")
                self.assertIn("<html", content.lower())
                self.assertIn("<title>", content.lower())


if __name__ == "__main__":
    unittest.main()
