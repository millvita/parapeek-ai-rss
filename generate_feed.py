#!/usr/bin/env python3
"""
MILL専用 AIニュースRSSジェネレータ
- 標準ライブラリのみ（pip install不要）
- 複数の公式RSSを集約し、重複削除・新着順ソートして RSS 2.0 を docs/feed.xml に出力する
- 時計表示向けに「タイトル＋短い概要＋元記事リンク」だけに留める（本文転載はしない）
"""
import gzip
import html
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path

# ============ ここを編集すればカスタマイズできます ============
FEED_TITLE = "MILL AIニュース"
FEED_DESCRIPTION = "AI・生成AI・ガジェットの新着を集約した個人用フィード"
FEED_LINK = "https://example.github.io/parapeek-ai-rss/"  # 公開後に自分のURLへ変更
MAX_ITEMS = 30          # フィード全体の最大件数
MAX_PER_SOURCE = 6      # 1媒体あたりの最大件数（偏り防止）
MAX_AGE_DAYS = 21       # これより古い記事は入れない
DESC_LENGTH = 200       # 概要の最大文字数

# ai_only=True  : AI専門面なので全件通す
# ai_only=False : 総合面なのでキーワードに一致した記事だけ通す
SOURCES = [
    {"name": "OpenAI",        "url": "https://openai.com/news/rss.xml", "ai_only": True},
    {"name": "Google DeepMind", "url": "https://deepmind.google/blog/rss.xml", "ai_only": True},
    {"name": "Google AI Blog",  "url": "https://blog.google/technology/ai/rss/", "ai_only": True},
    {"name": "Hugging Face",  "url": "https://huggingface.co/blog/feed.xml", "ai_only": True},
    {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "ai_only": True},
    {"name": "The Verge AI",  "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "ai_only": True},
    {"name": "ITmedia AI+",   "url": "https://rss.itmedia.co.jp/rss/2.0/aiplus.xml", "ai_only": True},
    {"name": "Google News JP", "url": "https://news.google.com/rss/search?q=%E7%94%9F%E6%88%90AI+OR+ChatGPT+OR+Claude+OR+Gemini+when:7d&hl=ja&gl=JP&ceid=JP:ja", "ai_only": True},
    {"name": "GIGAZINE",      "url": "https://gigazine.net/news/rss_2.0/", "ai_only": False},
]

KEYWORDS = [
    "ai", "人工知能", "生成ai", "生成ａｉ", "llm", "chatgpt", "gemini", "claude",
    "gpt", "openai", "anthropic", "deepmind", "機械学習", "ディープラーニング",
    "画像生成", "動画生成", "音楽生成", "gpu", "nvidia", "半導体", "ロボット",
]
# ============================================================

NS = {"atom": "http://www.w3.org/2005/Atom", "dc": "http://purl.org/dc/elements/1.1/"}
OUT_DIR = Path(__file__).parent / "docs"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "mill-ai-rss/1.0 (+personal use)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = r.read()
        # サーバがgzipで返してきた場合は展開する（DeepMind等で時々発生）
        if r.headers.get("Content-Encoding") == "gzip" or data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        return data


def fetch_and_parse(url: str, source_name: str):
    """一時的な取得・解析失敗に備えて最大3回リトライする"""
    last_ex = None
    for attempt in range(3):
        try:
            return parse_feed(fetch(url), source_name)
        except Exception as ex:
            last_ex = ex
            if attempt < 2:
                time.sleep(2)
    raise last_ex


def clean_text(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def parse_date(text: str):
    if not text:
        return None
    text = text.strip()
    try:
        dt = parsedate_to_datetime(text)
        if dt:
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def parse_feed(data: bytes, source_name: str):
    """RSS 2.0 / RSS 1.0 / Atom をざっくり共通形式に変換する"""
    root = ET.fromstring(data)
    items = []

    # RSS 2.0 / 1.0 : channel/item, Atom: entry
    entries = root.findall(".//item")
    is_atom = False
    if not entries:
        entries = root.findall(".//atom:entry", NS)
        is_atom = True

    for e in entries:
        if is_atom:
            title_el = e.find("atom:title", NS)
            title = clean_text(title_el.text if title_el is not None else "")
            link = ""
            for l in e.findall("atom:link", NS):
                if l.get("rel") in (None, "alternate"):
                    link = l.get("href", "")
                    break
            date_text = ""
            for tag in ("atom:published", "atom:updated"):
                el = e.find(tag, NS)
                if el is not None and el.text:
                    date_text = el.text
                    break
            desc_el = e.find("atom:summary", NS)
            desc = clean_text(desc_el.text if desc_el is not None else "")
        else:
            title = clean_text(e.findtext("title", ""))
            link = clean_text(e.findtext("link", ""))
            date_text = e.findtext("pubDate") or e.findtext("dc:date", "", NS) or ""
            desc = clean_text(e.findtext("description", ""))

        if title and link:
            items.append({
                "title": title, "link": link,
                "date": parse_date(date_text),
                "desc": desc[:DESC_LENGTH],
                "source": source_name,
            })
    return items


def keyword_match(item) -> bool:
    hay = (item["title"] + " " + item["desc"]).lower()
    return any(k in hay for k in KEYWORDS)


def main() -> int:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=MAX_AGE_DAYS)
    all_items, seen = [], set()
    failures = []

    for src in SOURCES:
        try:
            items = fetch_and_parse(src["url"], src["name"])
        except Exception as ex:
            failures.append(f"{src['name']}: {ex}")
            print(f"[WARN] {src['name']} 取得失敗: {ex}", file=sys.stderr)
            continue
        kept = 0
        for it in items:
            if it["date"] and it["date"] < cutoff:
                continue
            if not src["ai_only"] and not keyword_match(it):
                continue
            key = it["link"].split("?")[0].rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            all_items.append(it)
            kept += 1
        print(f"[OK] {src['name']}: {kept}件採用（取得 {len(items)}件）")

    # 日付なしは末尾、日付ありは新しい順
    all_items.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    # 媒体ごとの偏りを防ぐラウンドロビンで選ぶ
    # （更新頻度の高い媒体だけだと、公式発表のような低頻度・重要ソースが埋もれるため）
    by_source = {}
    for it in all_items:  # all_itemsは新着順なので各媒体内でも新着順になる
        by_source.setdefault(it["source"], []).append(it)
    selected = []
    rank = 0
    while len(selected) < MAX_ITEMS and rank < MAX_PER_SOURCE:
        progressed = False
        for src_items in by_source.values():
            if rank < len(src_items):
                selected.append(src_items[rank])
                progressed = True
                if len(selected) >= MAX_ITEMS:
                    break
        if not progressed:
            break
        rank += 1
    # フィード内は新着順に戻す
    selected.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    # RSS 2.0 を組み立てる
    rss = ET.Element("rss", {"version": "2.0"})
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = FEED_TITLE
    ET.SubElement(ch, "link").text = FEED_LINK
    ET.SubElement(ch, "description").text = FEED_DESCRIPTION
    ET.SubElement(ch, "language").text = "ja"
    ET.SubElement(ch, "lastBuildDate").text = format_datetime(now)
    for it in selected:
        item = ET.SubElement(ch, "item")
        ET.SubElement(item, "title").text = f"[{it['source']}] {it['title']}"
        ET.SubElement(item, "link").text = it["link"]
        ET.SubElement(item, "description").text = it["desc"]
        ET.SubElement(item, "category").text = it["source"]
        guid = ET.SubElement(item, "guid", {"isPermaLink": "true"})
        guid.text = it["link"]
        if it["date"]:
            ET.SubElement(item, "pubDate").text = format_datetime(it["date"].astimezone(timezone.utc))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    xml_bytes = ET.tostring(rss, encoding="utf-8", xml_declaration=True)
    (OUT_DIR / "feed.xml").write_bytes(xml_bytes)

    # 確認用の簡易トップページ
    rows = "\n".join(
        f'<li><a href="{html.escape(it["link"])}">{html.escape(it["title"])}</a> '
        f'<small>{html.escape(it["source"])}</small></li>' for it in selected
    )
    (OUT_DIR / "index.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>MILL AIニュース</title>"
        "<h1>MILL AIニュース</h1><p><a href='feed.xml'>feed.xml（RSS）</a></p>"
        f"<p>最終生成: {now.astimezone().strftime('%Y-%m-%d %H:%M')} / {len(selected)}件</p>"
        f"<ul>{rows}</ul>", encoding="utf-8")

    print(f"\n生成完了: {len(selected)}件 -> docs/feed.xml")
    if failures:
        print("失敗した収集元:", "; ".join(failures))
    return 0 if selected else 1


if __name__ == "__main__":
    raise SystemExit(main())
