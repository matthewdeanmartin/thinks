"""Tests for the feed generator."""

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from thinks import generate_own_feed as feed  # noqa: E402

COMMIT = "https://github.com/a/b/commit/" + "1" * 40


class ParseTest(unittest.TestCase):
    def test_splits_thinks_and_pulls_out_links_and_images(self):
        thinks = feed.parse(
            f"- One `x`\n  wraps.\n  - [Post comment]({COMMIT})\n\n"
            '- Two\n<img alt="A &amp; B"\n src="https://e.test/i.jpg"/>\n'
            "- Three ![alt](https://e.test/j.png).\n",
            "2022-10",
        )
        self.assertEqual([t.text for t in thinks], ["One `x` wraps.", "Two", "Three"])
        self.assertEqual(thinks[0].comment_url, COMMIT)
        self.assertEqual((thinks[1].image_url, thinks[1].image_alt), ("https://e.test/i.jpg", "A & B"))
        self.assertEqual(thinks[2].image_url, "https://e.test/j.png")

    def test_text_is_escaped(self):
        page = feed.to_html(feed.parse("- <script>alert(1)</script> & `<b>`\n", "2022-10"))
        self.assertNotIn("<script>", page)
        self.assertIn("<code>&lt;b&gt;</code>", page)
        self.assertIn("October 2022", page)


class BuildTest(unittest.TestCase):
    def test_builds_this_repo(self):
        with tempfile.TemporaryDirectory() as folder:
            count = feed.build(Path(folder))
            page = (Path(folder) / "index.html").read_text(encoding="utf-8")
            self.assertEqual(page.count("<article>"), count)
            ET.parse(Path(folder) / "feed.xml")


if __name__ == "__main__":
    unittest.main()
