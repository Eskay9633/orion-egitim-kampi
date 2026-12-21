"""Testler için sentetik mum ve emir defteri üreticisi."""

from __future__ import annotations

import math
import random
import time

from config import INTERVAL_MINUTES
from market.binance import summarize_order_book


def make_candles(
    count: int = 300,
    start: float = 100.0,
    drift: float = 0.0,
    noise: float = 0.005,
    volume: float = 1000.0,
    taker_share: float = 0.5,
    seed: int = 42,
    interval_ms: int = 900_000,
) -> list[dict]:
    generator = random.Random(seed)

    price = start
    candles: list[dict] = []
    open_time = 1_700_000_000_000

    for _ in range(count):
        previous = price
        price = max(price * (1 + drift + generator.gauss(0, noise)), 0.0001)

        high = max(previous, price) * (
            1 + abs(generator.gauss(0, noise * 0.6))
        )

        low = min(previous, price) * (
            1 - abs(generator.gauss(0, noise * 0.6))
        )

        candle_volume = volume * generator.uniform(0.6, 1.6)
        quote_volume = candle_volume * price

        candles.append({
            "open_time": open_time,
            "open": previous,
            "high": high,
            "low": low,
            "close": price,
            "volume": candle_volume,
            "close_time": open_time + interval_ms - 1,
            "quote_volume": quote_volume,
            "trade_count": 500,
            "taker_buy_base": candle_volume * taker_share,
            "taker_buy_quote": quote_volume * taker_share,
        })

        open_time += interval_ms

    return candles


def make_order_book(
    price: float,
    imbalance: float = 0.0,
    levels: int = 40,
    wall_index: int | None = None,
    wall_multiplier: float = 8.0,
) -> dict:
    """imbalance > 0 alış tarafını ağırlaştırır."""

    bid_weight = 1 + imbalance
    ask_weight = 1 - imbalance

    bids = [
        {
            "price": price * (1 - 0.0004 * (index + 1)),
            "quantity": 10.0 * bid_weight,
            "value": price * 10.0 * bid_weight,
        }
        for index in range(levels)
    ]

    asks = [
        {
            "price": price * (1 + 0.0004 * (index + 1)),
            "quantity": 10.0 * ask_weight,
            "value": price * 10.0 * ask_weight,
        }
        for index in range(levels)
    ]

    if wall_index is not None and 0 <= wall_index < levels:
        asks[wall_index]["quantity"] *= wall_multiplier
        asks[wall_index]["value"] *= wall_multiplier

    return summarize_order_book(bids, asks)


# --------------------------------------------------------------
# Binance REST taklidi — testler ağa çıkmadan uçtan uca çalışır
# --------------------------------------------------------------

FAKE_SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "PEPEUSDT")


def _fake_exchange_info() -> dict:
    return {
        "symbols": [
            {
                "symbol": symbol,
                "baseAsset": symbol.removesuffix("USDT"),
                "quoteAsset": "USDT",
                "status": "TRADING",
                "isSpotTradingAllowed": True,
                "quotePrecision": 8,
                "filters": [
                    {
                        "filterType": "PRICE_FILTER",
                        "tickSize": "0.01000000",
                    },
                ],
            }
            for symbol in FAKE_SYMBOLS
        ],
    }


def _fake_ticker(symbol: str, index: int) -> dict:
    change = (index - 1) * 4.5
    price = 100.0 + index * 10

    return {
        "symbol": symbol,
        "lastPrice": f"{price:.8f}",
        "priceChangePercent": f"{change:.2f}",
        "priceChange": f"{price * change / 100:.8f}",
        "openPrice": f"{price / (1 + change / 100):.8f}",
        "highPrice": f"{price * 1.05:.8f}",
        "lowPrice": f"{price * 0.95:.8f}",
        "volume": "125000.00000000",
        "quoteVolume": f"{50_000_000 + index * 1_000_000:.8f}",
        "count": 90_000 + index,
    }


def fake_request_json(path: str, params: dict | None = None, timeout: int = 15):
    params = params or {}

    if path.endswith("/exchangeInfo"):
        return _fake_exchange_info()

    if path.endswith("/ticker/24hr"):
        symbol = params.get("symbol")

        if symbol:
            index = FAKE_SYMBOLS.index(symbol)
            return _fake_ticker(symbol, index)

        return [
            _fake_ticker(symbol, index)
            for index, symbol in enumerate(FAKE_SYMBOLS)
        ]

    if path.endswith("/klines"):
        symbol = params.get("symbol", "BTCUSDT")
        limit = int(params.get("limit", 300))
        interval = str(params.get("interval", "15m"))

        drift = 0.002 if symbol in ("BTCUSDT", "SOLUSDT") else -0.002

        step_ms = INTERVAL_MINUTES.get(interval, 15) * 60_000

        # Mum ne kadar uzunsa içindeki hareket o kadar büyüktür.
        #
        # Sabit gürültüyle üretilen sahte veride günlük mum da
        # 15 dakikalık mum da aynı yüzdeyi oynardı. O zaman üç
        # vadenin hedefleri kaçınılmaz olarak birbirine yapışır
        # ve hiçbir test vade ayrımının bozulduğunu göremez —
        # gerçek veride ayrım tam da buradan gelir. Rassal
        # yürüyüşte oynaklık süreyle karekök büyür.
        scale = math.sqrt(step_ms / 900_000)

        candles = make_candles(
            count=limit,
            drift=drift,
            noise=0.005 * scale,
            seed=len(symbol) + len(interval),
            interval_ms=step_ms,
        )

        # Gerçek Binance gibi: son mum hâlâ oluşuyor, öncekiler
        # kapanmış ve zaman damgaları güncel.
        now = int(time.time() * 1000)
        last_open = now - now % step_ms

        shift = last_open - candles[-1]["open_time"]

        for candle in candles:
            candle["open_time"] += shift
            candle["close_time"] += shift

        return [
            [
                candle["open_time"],
                f"{candle['open']:.8f}",
                f"{candle['high']:.8f}",
                f"{candle['low']:.8f}",
                f"{candle['close']:.8f}",
                f"{candle['volume']:.8f}",
                candle["close_time"],
                f"{candle['quote_volume']:.8f}",
                candle["trade_count"],
                f"{candle['taker_buy_base']:.8f}",
                f"{candle['taker_buy_quote']:.8f}",
                "0",
            ]
            for candle in candles
        ]

    if path.endswith("/depth"):
        price = 110.0

        return {
            "bids": [
                [f"{price * (1 - 0.0005 * (index + 1)):.8f}", "12.00000000"]
                for index in range(int(params.get("limit", 50)))
            ],
            "asks": [
                [f"{price * (1 + 0.0005 * (index + 1)):.8f}", "10.00000000"]
                for index in range(int(params.get("limit", 50)))
            ],
        }

    if path.endswith("/aggTrades"):
        return [
            {
                "a": index,
                "p": "110.00000000",
                "q": "1.50000000",
                "T": 1_700_000_000_000 + index * 1000,
                "m": index % 3 == 0,
            }
            for index in range(int(params.get("limit", 500)))
        ]

    if path.endswith("/trades"):
        return [
            {
                "id": index,
                "price": "110.00000000",
                "qty": "1.50000000",
                "time": 1_700_000_000_000 + index * 1000,
                "isBuyerMaker": index % 3 == 0,
            }
            for index in range(int(params.get("limit", 50)))
        ]

    raise AssertionError(f"Beklenmeyen istek: {path}")


def fake_futures_request_json(path: str, params: dict | None = None, timeout=15):
    """Vadeli uç noktalarının test karşılığı."""

    params = params or {}

    if path.endswith("/premiumIndex"):
        return {
            "symbol": params.get("symbol", "BTCUSDT"),
            "markPrice": "110.20000000",
            "indexPrice": "110.00000000",
            "lastFundingRate": "0.00080000",
            "nextFundingTime": 1_700_000_000_000,
        }

    if path.endswith("/openInterestHist"):
        return [
            {
                "symbol": params.get("symbol", "BTCUSDT"),
                "sumOpenInterest": f"{1000 + index * 20:.8f}",
                "timestamp": 1_700_000_000_000 + index * 300_000,
            }
            for index in range(int(params.get("limit", 12)))
        ]

    if path.endswith("/globalLongShortAccountRatio"):
        return [
            {
                "symbol": params.get("symbol", "BTCUSDT"),
                "longShortRatio": "2.60000000",
                "timestamp": 1_700_000_000_000,
            }
        ]

    raise AssertionError(f"Beklenmeyen vadeli istek: {path}")


# ------------------------------------------------------------------
# Diğer borsalar — çoklu kaynak karşılaştırması için
# ------------------------------------------------------------------
#
# Gerçek borsalara testte çıkılmaz. Her borsa Binance fiyatının
# yakınında, kendine özgü küçük bir sapmayla yanıt verir; böylece
# karşılaştırma mantığı gerçekçi veriyle sınanır.

FAKE_EXCHANGE_OFFSETS = {
    "binance": 0.0,
    "okx": 0.0012,
    "bybit": -0.0008,
    "kucoin": 0.0015,
    "mexc": -0.0011,
    "gate": 0.0009,
}

# Yanıt vermeyen borsayı taklit etmek için bu kümeye ad eklenir.
FAKE_EXCHANGE_DOWN: set = set()


def fake_exchange_price(exchange: dict, symbol: str):
    """market.exchanges.fetch_price yerine geçer."""

    key = exchange["key"]

    if key in FAKE_EXCHANGE_DOWN:
        return None

    ticker = fake_request_json("/api/v3/ticker/24hr", {"symbol": symbol})

    if not isinstance(ticker, dict) or "lastPrice" not in ticker:
        return None

    base = float(ticker["lastPrice"])
    offset = FAKE_EXCHANGE_OFFSETS.get(key, 0.0)

    return {
        "exchange": key,
        "name": exchange["name"],
        "short": exchange["short"],
        "price": base * (1 + offset),
        "color": exchange["color"],
        "mark": exchange["mark"],
    }
