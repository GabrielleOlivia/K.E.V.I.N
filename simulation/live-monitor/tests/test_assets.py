"""Keep the local server's allowlist in sync with the browser entry point."""
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import ROOT, STATIC


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and "src" in values:
            self.urls.append(values["src"])
        if tag == "link" and values.get("rel") == "stylesheet":
            self.urls.append(values["href"])


class MonitorAssets(unittest.TestCase):
    def test_scripts_and_styles_are_served(self):
        page = Assets()
        page.feed((ROOT / "index.html").read_text(encoding="utf-8"))
        self.assertTrue(page.urls)
        for url in page.urls:
            with self.subTest(url=url):
                route = "/" + url.lstrip("/")
                self.assertIn(route, STATIC)
                filename, _ = STATIC[route]
                self.assertTrue((ROOT / filename).is_file())
