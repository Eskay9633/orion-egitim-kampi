"""Diğer borsalardan spot fiyat okuma.

Amaç Binance'i değiştirmek değil, onun fiyatının sağlamasını
yapmaktır: aynı coin birkaç borsada aynı yerde mi duruyor?

Kurallar:
  - Hepsi herkese açık uçtur, API anahtarı istemez.
  - Yalnızca son fiyat okunur; emir gönderilmez.
  - Yanıt vermeyen borsa sessizce atlanır, analiz durmaz.
  - Zaman aşımı kısadır; yan veri 5 saniyelik bütçeyi yemez.
"""

from __future__ import annotations

import http.client
import json
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from config import QUOTES_ENABLED, QUOTES_TIMEOUT

# Her borsa için: sembol biçimi, uç ve fiyatın yanıttaki yeri.
#
# "color" arayüzdeki rozetin rengi, "mark" ise rozetin üstündeki
# harftir. Logolar uygulamanın içinde SVG olarak çizilir; dışarıdan
# görsel indirilmez (APK tek başına çalışmalı).
EXCHANGES = (
    {
        "key": "binance",
        "name": "Binance Global",
        "short": "Binance",
        "host": "api.binance.com",
        "path": "/api/v3/ticker/price",
        "format": "JOINED",
        "param": "symbol",
        "field": ("price",),
        "color": "#f0b90b",
        "mark": "B",
    },
    {
        "key": "okx",
        "name": "OKX",
        "short": "OKX",
        "host": "www.okx.com",
        "path": "/api/v5/market/ticker",
        "format": "DASH",
        "param": "instId",
        "field": ("data", 0, "last"),
        "color": "#1f2937",
        "mark": "O",
    },
    {
        "key": "bybit",
        "name": "Bybit",
        "short": "Bybit",
        "host": "api.bybit.com",
        "path": "/v5/market/tickers",
        "format": "JOINED",
        "param": "symbol",
        "extra": {"category": "spot"},
        "field": ("result", "list", 0, "lastPrice"),
        "color": "#f7a600",
        "mark": "Y",
    },
    {
        "key": "kucoin",
        "name": "KuCoin",
        "short": "KuCoin",
        "host": "api.kucoin.com",
        "path": "/api/v1/market/orderbook/level1",
        "format": "DASH",
        "param": "symbol",
        "field": ("data", "price"),
        "color": "#24ae8f",
        "mark": "K",
    },
    {
        "key": "mexc",
        "name": "MEXC",
        "short": "MEXC",
        "host": "api.mexc.com",
        "path": "/api/v3/ticker/price",
        "format": "JOINED",
        "param": "symbol",
        "field": ("price",),
        "color": "#1972f5",
        "mark": "M",
    },
    {
        "key": "gate",
        "name": "Gate.io",
        "short": "Gate",
        "host": "api.gateio.ws",
        "path": "/api/v4/spot/tickers",
        "format": "UNDERSCORE",
        "param": "currency_pair",
        "field": (0, "last"),
        "color": "#2354e6",
        "mark": "G",
    },
)


def split_symbol(symbol: str) -> tuple[str, str]:
    """BTCUSDT -> (BTC, USDT). Yalnızca USDT pariteleri okunur."""

    symbol = symbol.upper()

    for quote in ("USDT", "USDC", "FDUSD", "TRY", "BTC", "ETH"):
        if symbol.endswith(quote) and len(symbol) > len(quote):
            return symbol[: -len(quote)], quote

    return symbol, ""


def format_symbol(symbol: str, style: str) -> str:
    base, quote = split_symbol(symbol)

    if not quote:
        return symbol.upper()

    if style == "DASH":
        return f"{base}-{quote}"

    if style == "UNDERSCORE":
        return f"{base}_{quote}"

    return f"{base}{quote}"


def dig(payload: object, field: tuple) -> object:
    """Yanıtın içinden fiyatı çeker; yol bozuksa None döner."""

    current = payload

    for step in field:
        if isinstance(step, int):
            if not isinstance(current, list) or len(current) <= step:
                return None

            current = current[step]
        else:
            if not isinstance(current, dict) or step not in current:
                return None

            current = current[step]

    return current


def fetch_price(exchange: dict, symbol: str) -> dict | None:
    """Tek borsadan fiyat okur. Hata durumunda None döner."""

    params = dict(exchange.get("extra", {}))
    params[exchange["param"]] = format_symbol(symbol, exchange["format"])

    query = urllib.parse.urlencode(params)
    target = f"{exchange['path']}?{query}"

    connection = None

    try:
        connection = http.client.HTTPSConnection(
            exchange["host"],
            timeout=QUOTES_TIMEOUT,
        )

        connection.request(
            "GET",
            target,
            headers={
                "User-Agent": "SignalBot/5.4",
                "Accept": "application/json",
            },
        )

        response = connection.getresponse()
        body = response.read()

        if response.status != 200:
            return None

        payload = json.loads(body.decode("utf-8"))
        raw = dig(payload, exchange["field"])

        if raw is None:
            return None

        price = float(raw)

        if price <= 0:
            return None

        return {
            "exchange": exchange["key"],
            "name": exchange["name"],
            "short": exchange["short"],
            "price": price,
            "color": exchange["color"],
            "mark": exchange["mark"],
        }

    except Exception:
        # Yan veridir: yanıt vermeyen borsa analizi durdurmaz.
        return None

    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass


def collect(symbol: str) -> list[dict]:
    """Tüm borsalardan paralel fiyat okur."""

    if not QUOTES_ENABLED:
        return []

    with ThreadPoolExecutor(max_workers=len(EXCHANGES)) as executor:
        results = executor.map(
            lambda exchange: fetch_price(exchange, symbol),
            EXCHANGES,
        )

    return [row for row in results if row]


def catalog() -> list[dict]:
    """Arayüzün rozet çizmek için ihtiyaç duyduğu bilgi."""

    return [
        {
            "key": exchange["key"],
            "name": exchange["name"],
            "short": exchange["short"],
            "color": exchange["color"],
            "mark": exchange["mark"],
        }
        for exchange in EXCHANGES
    ]
