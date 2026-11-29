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
        parsed_link = urllib.parse.urlparse(link)
        if title and parsed_link.scheme in {"http", "https"} and parsed_link.netloc:
            found.append({"title": title[:300], "url": link, "summary": re.sub(r"<[^>]+>", " ", desc)[:1800],
                          "source": source, "category": category,
                          "id": hashlib.sha256(guid.encode()).hexdigest()})
    return found

def gemini(prompt):
    """Discover models enabled for this API key, then retry transient failures."""
    import time
    key = os.environ["GEMINI_API_KEY"]
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    base = "https://generativelanguage.googleapis.com/v1beta"
    payload = {"contents":[{"parts":[{"text":prompt}]}],
               "generationConfig":{"temperature":0.35,"responseMimeType":"application/json"}}

    # Ask the API which models this exact key/project can use; never guess a model ID.
    list_req = urllib.request.Request(base + "/models?pageSize=1000",
                                      headers={"x-goog-api-key": key})
    try:
        with urllib.request.urlopen(list_req, timeout=45) as response:
            available = json.loads(response.read().decode()).get("models", [])
    except Exception as exc:
        raise RuntimeError("Could not retrieve models enabled for this Gemini API key: " + str(exc))

    usable = []
    preferred = [MODEL, "gemini-3.8-flash", "gemini-3.5-flash-lite"]
    for model in available:
        name = model.get("name", "")
        methods = model.get("supportedGenerationMethods", [])
        if name.startswith("models/") and "generateContent" in methods:
            model_id = name.split("/", 1)[1]
            low = model_id.lower()
            blocked = ("image", "tts", "audio", "embedding", "veo", "live", "robotics")
            if "flash" in low and not any(token in low for token in blocked) and model_id not in usable:
                usable.append(model_id)
    ordered = [m for m in preferred if m in usable]
    ordered += [m for m in usable if m not in ordered]
    if not ordered:
        raise RuntimeError("This API key has no available Flash model supporting generateContent.")

    last_error = None
    # One text model per scheduled run protects the free quota.
    for model in ordered[:1]:
        url = base + "/models/" + urllib.parse.quote(model, safe="-._") + ":generateContent"
        data = json.dumps(payload).encode()
        for attempt in range(2):
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=120) as response:
                    result = json.loads(response.read().decode())
                candidates = result.get("candidates") or []
                if not candidates:
                    raise RuntimeError("Gemini returned no candidates: " + json.dumps(result)[:800])
                parts = candidates[0].get("content", {}).get("parts", [])
                answer = next((part.get("text", "") for part in parts if part.get("text")), "")
                if not answer:
                    raise RuntimeError("Gemini returned an empty response.")
                return json.loads(answer)
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:1000]
                last_error = RuntimeError(f"{model}: HTTP {exc.code}: {detail}")
                if exc.code == 429:
                    raise RuntimeError(f"Gemini quota reached (HTTP 429). Wait for quota reset. {detail}")
                if exc.code in (500, 502, 503, 504):
                    if attempt == 0:
                        delay = 20
                        print(f"{model} temporarily unavailable (HTTP {exc.code}); one retry in {delay}s.")
                        time.sleep(delay)
                        continue
                    break
                if exc.code in (400, 404):
                    print(f"{model} is not usable for this request; stopping without spending quota on another model.")
                    break
                raise last_error
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_error = RuntimeError(f"{model}: request/response error: {exc}")
                if attempt == 0:
                    print(f"{model} request timed out or returned invalid JSON; one retry after 15s.")
                    time.sleep(15)
                    continue
                break
    raise RuntimeError("Selected text model failed. No additional model was attempted to protect the free quota. Last error: " + str(last_error))


def validate_article(article, item):
    """Fail closed unless the generated bilingual article meets editorial minimums."""
    if not isinstance(article, dict):
        raise ValueError("Quality gate failed: response must be a JSON object.")
    if article.get("reject") is True:
        return None
    required = ("title_ar", "title_en", "summary_ar", "summary_en", "body_ar", "body_en")
    if any(not isinstance(article.get(key), str) or len(article[key].strip()) < 25 for key in required):
        raise ValueError("Quality gate failed: missing or too-short bilingual fields.")
    for language in ("ar", "en"):
        body = article["body_" + language].strip()
        paragraphs = [part.strip() for part in re.split(r"\\n\\s*\\n", body) if part.strip()]
        if len(body) < 900 or len(paragraphs) < 3:
            raise ValueError("Quality gate failed: each language needs at least 900 characters and 3 paragraphs.")
        if len(set(paragraphs)) != len(paragraphs):
            raise ValueError("Quality gate failed: repeated paragraphs detected.")
    source_url = item.get("url", "")
    parsed = urllib.parse.urlparse(source_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Quality gate failed: source URL is invalid.")
    allowed_categories = {"tech", "cars", "money", "science", "travel", "life", "apps"}
    category = article.get("category", item.get("category", "science"))
    if category not in allowed_categories:
        category = item.get("category", "science")
    return {
        "category": category,
        **{key: article[key].strip() for key in required},
    }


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
    try:
        article = gemini(prompt)
    except RuntimeError as exc:
        if "Gemini quota reached (HTTP 429)" in str(exc):
            print("SKIP: Gemini free quota is exhausted. No article was published; the next scheduled run will try again.")
            return 0
        raise
    normalized = validate_article(article, item)
    if normalized is None:
        seen.add(item["id"])
        SEEN.write_text(json.dumps(sorted(seen), ensure_ascii=False, indent=2), "utf-8")
        print("Rejected: source did not support a safe, useful article.")
        return 0
    article = normalized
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
