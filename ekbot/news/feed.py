"""Açık kaynak kripto haber toplayıcı.

RSS beslemeleri stdlib ile okunur; ek paket gerekmez. Başlıklar
basit bir sözlükle olumlu/olumsuz olarak etiketlenir ve coin
bazında filtrelenebilir.
"""

from __future__ import annotations

import html
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

from config import NEWS_CACHE_SECONDS, NEWS_FEEDS, NEWS_LIMIT, REQUEST_TIMEOUT
from news.links import coin_keywords
from news.translate import localize

POSITIVE_WORDS = (
    "surge", "rally", "soar", "gain", "bull", "record", "high",
    "adoption", "approval", "approved", "partnership", "upgrade",
    "inflow", "inflows", "buy", "boost", "jump", "breakout",
    "launch", "etf", "institutional", "accumulate",
)

NEGATIVE_WORDS = (
    "crash", "plunge", "drop", "fall", "bear", "hack", "exploit",
    "lawsuit", "sec sues", "ban", "outflow", "outflows", "sell-off",
    "selloff", "liquidation", "liquidations", "dump", "fraud",
    "scam", "warning", "delist", "delisting", "halt", "collapse",
)

_cache: dict = {
    "created_at": 0.0,
    "items": [],
    "errors": [],
}

_lock = threading.Lock()

# Haber çekimi ağ beklemesi demektir; coin analizini geciktirmemesi
# için arka planda yenilenir, istek anında elde ne varsa o verilir.
_refreshing = threading.Event()


def refresh_async() -> None:
    if _refreshing.is_set():
        return

    def worker() -> None:
        try:
            refresh(force=True)
        except Exception:
            pass
        finally:
            _refreshing.clear()

    _refreshing.set()

    threading.Thread(
        target=worker,
        name="news-refresh",
        daemon=True,
    ).start()


def cached_snapshot() -> dict:
    """Anında dönen, ağ beklemeyen haber görünümü."""

    now = time.time()

    with _lock:
        items = list(_cache["items"])
        created_at = _cache["created_at"]
        errors = list(_cache["errors"])

    if now - created_at >= NEWS_CACHE_SECONDS:
        refresh_async()

    return {
        "items": items,
        "errors": errors,
        "updated_at": int(created_at * 1000),
        "ready": bool(items),
    }


def strip_tags(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    text = html.unescape(text)

    return re.sub(r"\s+", " ", text).strip()


def parse_timestamp(value: str) -> int:
    if not value:
        return 0

    try:
        return int(parsedate_to_datetime(value).timestamp() * 1000)
    except (TypeError, ValueError):
        pass

    # Atom biçimi: 2026-08-23T10:00:00Z
    match = re.match(
        r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})",
        value,
    )

    if not match:
        return 0

    from calendar import timegm

    parts = [int(group) for group in match.groups()]

    return int(
        timegm((parts[0], parts[1], parts[2], parts[3], parts[4], parts[5], 0, 0, 0))
        * 1000
    )


def classify_tone(title: str, summary: str) -> str:
    text = f"{title} {summary}".lower()

    positive = sum(1 for word in POSITIVE_WORDS if word in text)
    negative = sum(1 for word in NEGATIVE_WORDS if word in text)

    if positive > negative:
        return "positive"

    if negative > positive:
        return "danger"

    return "neutral"


def parse_feed(source: str, payload: bytes) -> list[dict]:
    root = ElementTree.fromstring(payload)

    items: list[dict] = []

    # RSS 2.0
    for item in root.iter("item"):
        title = strip_tags(item.findtext("title", ""))
        link = (item.findtext("link", "") or "").strip()

        summary = strip_tags(
            item.findtext("description", "")
            or item.findtext("summary", "")
        )

        published = parse_timestamp(
            item.findtext("pubDate", "")
            or item.findtext("published", "")
        )

        if title and link:
            items.append({
                "source": source,
                "title": title,
                "link": link,
                "summary": summary[:280],
                "published_at": published,
                "tone": classify_tone(title, summary),
            })

    # Atom
    namespace = "{http://www.w3.org/2005/Atom}"

    for entry in root.iter(f"{namespace}entry"):
        title = strip_tags(entry.findtext(f"{namespace}title", ""))

        link_element = entry.find(f"{namespace}link")
        link = (
            link_element.get("href", "")
            if link_element is not None
            else ""
        )

        summary = strip_tags(
            entry.findtext(f"{namespace}summary", "")
            or entry.findtext(f"{namespace}content", "")
        )

        published = parse_timestamp(
            entry.findtext(f"{namespace}published", "")
            or entry.findtext(f"{namespace}updated", "")
        )

        if title and link:
            items.append({
                "source": source,
                "title": title,
                "link": link,
                "summary": summary[:280],
                "published_at": published,
                "tone": classify_tone(title, summary),
            })

    # Başlıklar İngilizce gelir; arayüz Türkçedir. Etiket ve
    # çeviri burada eklenir, orijinal başlık korunur.
    return [localize(item) for item in items]


def fetch_feed(source: str, url: str) -> tuple[list[dict], str]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "SignalBot/3.0 (+rss)",
            "Accept": "application/rss+xml, application/xml, text/xml",
        },
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            payload = response.read()

        return parse_feed(source, payload), ""

    except Exception as error:
        return [], f"{source}: {error}"


def refresh(force: bool = False) -> dict:
    now = time.time()

    with _lock:
        if (
            not force
            and _cache["items"]
            and now - _cache["created_at"] < NEWS_CACHE_SECONDS
        ):
            return {
                "items": list(_cache["items"]),
                "errors": list(_cache["errors"]),
                "cached": True,
                "updated_at": int(_cache["created_at"] * 1000),
            }

    items: list[dict] = []
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = executor.map(
            lambda feed: fetch_feed(feed[0], feed[1]),
            NEWS_FEEDS,
        )

        for feed_items, error in results:
            items.extend(feed_items)

            if error:
                errors.append(error)

    # Aynı başlık farklı kaynaklarda tekrar edebilir.
    seen: set[str] = set()
    unique: list[dict] = []

    for item in sorted(
        items,
        key=lambda entry: entry["published_at"],
        reverse=True,
    ):
        key = item["title"].lower()[:90]

        if key in seen:
            continue

        seen.add(key)
        unique.append(item)

    with _lock:
        # Tüm kaynaklar düşerse eldeki listeyi koru.
        if unique or not _cache["items"]:
            _cache["items"] = unique
            _cache["created_at"] = now

        _cache["errors"] = errors

    return {
        "items": list(_cache["items"]),
        "errors": errors,
        "cached": False,
        "updated_at": int(_cache["created_at"] * 1000),
    }


def get_news(
    limit: int = NEWS_LIMIT,
    blocking: bool = True,
) -> dict:
    data = refresh() if blocking else cached_snapshot()

    return {
        "items": data["items"][:limit],
        "errors": data["errors"],
        "updated_at": data["updated_at"],
        "sources": [name for name, _ in NEWS_FEEDS],
    }


def matches_coin(item: dict, keywords: list[str]) -> bool:
    text = f"{item['title']} {item['summary']}"
    lowered = text.lower()

    for keyword in keywords:
        if len(keyword) <= 5:
            # Kısa semboller (BTC, SOL) kelime sınırıyla aranır ki
            # rastgele kelime içinde eşleşmesin.
            if re.search(
                rf"(?<![a-z0-9]){re.escape(keyword.lower())}(?![a-z0-9])",
                lowered,
            ):
                return True
        elif keyword.lower() in lowered:
            return True

    return False


def get_coin_news(
    base_asset: str,
    limit: int = 12,
    blocking: bool = True,
) -> dict:
    data = refresh() if blocking else cached_snapshot()
    keywords = coin_keywords(base_asset)

    matched = [
        item
        for item in data["items"]
        if matches_coin(item, keywords)
    ]

    return {
        "base_asset": base_asset.upper(),
        "keywords": keywords,
        "items": matched[:limit],
        "general": data["items"][:limit] if not matched else [],
        "errors": data["errors"],
        "updated_at": data["updated_at"],
    }


def sentiment_summary(items: list[dict]) -> dict:
    if not items:
        return {
            "tone": "neutral",
            "label": "Haber akışı sakin",
            "positive": 0,
            "negative": 0,
            "total": 0,
        }

    positive = sum(1 for item in items if item["tone"] == "positive")
    negative = sum(1 for item in items if item["tone"] == "danger")

    if positive > negative * 1.5 and positive >= 2:
        tone, label = "positive", "Haber akışı olumlu"
    elif negative > positive * 1.5 and negative >= 2:
        tone, label = "danger", "Haber akışı olumsuz"
    else:
        tone, label = "neutral", "Haber akışı dengeli"

    return {
        "tone": tone,
        "label": label,
        "positive": positive,
        "negative": negative,
        "total": len(items),
    }
