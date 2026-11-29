import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("generate_articles.py")
SPEC = importlib.util.spec_from_file_location("generate_articles", SCRIPT)
GEN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GEN)


class FeedParserTests(unittest.TestCase):
    def test_rss_item_extracts_source_and_stable_id(self):
        xml = b"""<rss><channel><item><title>Example story</title><link>https://example.org/story</link><description>Useful summary</description><guid>story-1</guid></item></channel></rss>"""
        first = GEN.parse_feed(xml, "Example Source", "science")
        second = GEN.parse_feed(xml, "Example Source", "science")
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["url"], "https://example.org/story")
        self.assertEqual(first[0]["source"], "Example Source")
        self.assertEqual(first[0]["category"], "science")
        self.assertEqual(first[0]["id"], second[0]["id"])

    def test_atom_link_uses_href(self):
        xml = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Atom story</title><link href="https://example.org/atom"/><summary>Atom summary</summary><id>atom-1</id></entry></feed>"""
        items = GEN.parse_feed(xml, "Atom Source", "tech")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://example.org/atom")
        self.assertEqual(items[0]["title"], "Atom story")

    def test_rejects_malformed_http_urls(self):
        for url in (b"http-not-a-scheme://example.org/story", b"https:///missing-host"):
            xml = b"<rss><channel><item><title>Bad URL</title><link>" + url + b"</link></item></channel></rss>"
            self.assertEqual(GEN.parse_feed(xml, "Example", "science"), [])

    def test_rejects_entries_without_http_source(self):
        xml = b"""<rss><channel><item><title>Unsafe story</title><link>javascript:alert(1)</link></item></channel></rss>"""
        self.assertEqual(GEN.parse_feed(xml, "Example", "science"), [])


if __name__ == "__main__":
    unittest.main()
