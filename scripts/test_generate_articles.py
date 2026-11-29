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

    def valid_article(self):
        paragraph = "This paragraph contains supported explanatory detail. " * 7
        return {
            "title_ar": "عنوان عربي صالح للاختبار والتحقق من جودة المحتوى",
            "title_en": "A Valid English Article Title",
            "summary_ar": "ملخص عربي يشرح موضوع المقال ومصدره بصورة واضحة.",
            "summary_en": "An English summary explaining the article topic and source clearly.",
            "body_ar": "\n\n".join([paragraph + str(i) for i in range(3)]),
            "body_en": "\n\n".join([paragraph + str(i) for i in range(3)]),
            "category": "science",
        }

    def test_accepts_complete_three_paragraph_bilingual_article(self):
        article = GEN.validate_article(self.valid_article(), {"url": "https://example.org/story", "category": "science"})
        self.assertEqual(article["category"], "science")
        self.assertEqual(len(article["body_ar"].split("\n\n")), 3)

    def test_rejects_short_bilingual_body(self):
        article = self.valid_article()
        article["body_en"] = "This body is deliberately shorter than the required minimum."
        with self.assertRaisesRegex(ValueError, "900 characters"):
            GEN.validate_article(article, {"url": "https://example.org/story", "category": "science"})

    def test_rejects_fewer_than_three_paragraphs(self):
        article = self.valid_article()
        article["body_ar"] = article["body_ar"].replace("\\n\\n", " ")
        with self.assertRaisesRegex(ValueError, "3 paragraphs"):
            GEN.validate_article(article, {"url": "https://example.org/story", "category": "science"})

    def test_rejects_invalid_source_url_before_publication(self):
        with self.assertRaisesRegex(ValueError, "source URL is invalid"):
            GEN.validate_article(self.valid_article(), {"url": "javascript:alert(1)", "category": "science"})

    def test_rejects_entries_without_http_source(self):
        xml = b"""<rss><channel><item><title>Unsafe story</title><link>javascript:alert(1)</link></item></channel></rss>"""
        self.assertEqual(GEN.parse_feed(xml, "Example", "science"), [])


if __name__ == "__main__":
    unittest.main()
