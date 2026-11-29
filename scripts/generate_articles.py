#!/usr/bin/env python3
"""Create one reviewed bilingual article from a reputable RSS source.

Requires GEMINI_API_KEY. The script fails closed: it never publishes a draft
unless the model returns complete Arabic and English copy with source metadata.
"""
import json, os, re, sys, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
ARTICLES = CONTENT / "articles.json"
SEEN = CONTENT / "seen.json"
MODEL = (os.getenv("GEMINI_MODEL") or "gemini-3.8-flash").strip()
FEEDS = [
    ("NASA", "https://www.nasa.gov/news-release/feed/", "science"),
    ("World Health Organization", "https://www.who.int/rss-feeds/news-english.xml", "science"),
    ("Google AI", "https://blog.google/technology/ai/rss/", "tech"),
]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SmartInfoEncyclopedia/1.0 (RSS reader)"})
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read(2_000_000)

def parse_feed(xml_bytes, source, category):
    root = ET.fromstring(xml_bytes)
    items = root.findall(".//item")
    if not items:
        items = [e for e in root.iter() if e.tag.endswith("}entry")]
    found = []
    for item in items[:12]:
        def val(names):
            for child in list(item):
                if child.tag.split("}")[-1].lower() in names and child.text:
                    return child.text.strip()
            return ""
        title = val({"title"})
        link = val({"link"})
        if not link:
            for child in list(item):
                if child.tag.split("}")[-1] == "link":
                    link = child.attrib.get("href", "")
        desc = val({"description", "summary", "content"})
        guid = val({"guid", "id"}) or link or title
        if title and link.startswith("http"):
            found.append({"title": title[:300], "url": link, "summary": re.sub(r"<[^>]+>", " ", desc)[:1800],
                          "source": source, "category": category,
                          "id": hashlib.sha256(guid.encode()).hexdigest()})
    return found

def gemini(prompt):
    key = os.environ["GEMINI_API_KEY"]
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":generateContent?key=" + urllib.parse.quote(key)
    payload = {"contents":[{"parts":[{"text":prompt}]}],
               "generationConfig":{"temperature":0.35,"responseMimeType":"application/json"}}
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type":"application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as response:
        result = json.loads(response.read().decode())
    text = result["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)

def main():
    if not os.getenv("GEMINI_API_KEY"):
        print("SKIP: GEMINI_API_KEY is not configured. No article was published.")
        return 0
    CONTENT.mkdir(exist_ok=True)
    articles = json.loads(ARTICLES.read_text("utf-8")) if ARTICLES.exists() else []
    seen = set(json.loads(SEEN.read_text("utf-8"))) if SEEN.exists() else set()
    candidates = []
    for source, url, category in FEEDS:
        try:
            candidates.extend(parse_feed(fetch(url), source, category))
        except Exception as exc:
            print(f"Feed unavailable: {source}: {exc}")
    candidates = [x for x in candidates if x["id"] not in seen]
    if not candidates:
        print("No new eligible RSS stories. Nothing published.")
        return 0
    item = candidates[0]
    prompt = """You are the bilingual editorial desk of Smart Info Encyclopedia.
Write one original, useful, factual educational article based ONLY on the source
details below. Do not invent facts, statistics, quotes, dates, or claims. If the
source lacks enough evidence, return {\"reject\":true}. Do not give medical,
financial or legal advice. Do not copy source wording. Return JSON only with:
title_ar (Arabic), title_en (English), summary_ar, summary_en, body_ar,
body_en, category (one of tech,cars,money,science,travel,life,apps).
Both bodies must be substantive (at least 3 paragraphs, each language at least
900 characters). Clearly distinguish confirmed facts from context. Include no
unsupported claims. Source details: """ + json.dumps(item, ensure_ascii=False)
    article = gemini(prompt)
    if article.get("reject"):
        seen.add(item["id"])
        SEEN.write_text(json.dumps(sorted(seen), ensure_ascii=False, indent=2), "utf-8")
        print("Rejected: source did not support a safe, useful article.")
        return 0
    required = ["title_ar","title_en","summary_ar","summary_en","body_ar","body_en"]
    if any(not isinstance(article.get(k), str) or len(article[k].strip()) < 25 for k in required):
        raise ValueError("Quality gate failed: missing bilingual fields.")
    if len(article["body_ar"]) < 900 or len(article["body_en"]) < 900:
        raise ValueError("Quality gate failed: article body is too short.")
    category = article.get("category", item["category"])
    if category not in {"tech","cars","money","science","travel","life","apps"}:
        category = item["category"]
    slug = re.sub(r"[^a-z0-9]+", "-", article["title_en"].lower()).strip("-")[:70] or item["id"][:12]
    record = {
        "id": item["id"], "slug": slug, "category": category,
        "title_ar": article["title_ar"].strip(), "title_en": article["title_en"].strip(),
        "summary_ar": article["summary_ar"].strip(), "summary_en": article["summary_en"].strip(),
        "body_ar": article["body_ar"].strip(), "body_en": article["body_en"].strip(),
        "source_name": item["source"], "source_url": item["url"],
        "source_title": item["title"], "published_at": datetime.now(timezone.utc).isoformat()
    }
    articles.insert(0, record)
    ARTICLES.write_text(json.dumps(articles[:200], ensure_ascii=False, indent=2) + "\n", "utf-8")
    seen.add(item["id"])
    SEEN.write_text(json.dumps(sorted(seen), ensure_ascii=False, indent=2) + "\n", "utf-8")
    print("Published candidate:", slug)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("SAFE STOP — no publication completed:", str(exc), file=sys.stderr)
        sys.exit(1)
