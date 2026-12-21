"""Arka plan sinyal tarayıcı.

Uygulama açıkken piyasayı belirli aralıklarla tarar ve dikkate
değer hareketleri uyarıya çevirir. Arayüz bu uyarıları çeker ve
telefonda bildirim olarak gösterir.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from collections import deque

from market.binance import exchange_now_ms
from config import (
    ALERT_DUMP_PERCENT,
    ALERT_PUMP_PERCENT,
    ALERT_RETENTION_HOURS,
    ALERT_STORE_PATH,
    ALERT_VOLUME_RATIO,
    SCANNER_INTERVAL_SECONDS,
    SCANNER_MAX_ALERTS,
    TOP_LIMIT,
)


def retention_ms() -> int:
    return int(ALERT_RETENTION_HOURS * 3600 * 1000)


def keep_fresh(alerts: list[dict], now_ms: int) -> list[dict]:
    """Süresi dolmuş uyarıları eler.

    Uyarı listesi şimdiye kadar yalnızca bellekteydi: uygulama ya
    da sunucu kapanınca sıfırlanıyordu. Gece gelen bir hedef
    bildirimi sabah hiç olmamış gibi görünüyordu. Artık saklanıyor
    ve yaşı dolunca düşüyor — sayı sınırı da korunuyor.
    """

    limit = retention_ms()

    fresh = [
        alert
        for alert in alerts
        if now_ms - int(alert.get("created_at") or 0) < limit
    ]

    return fresh[-SCANNER_MAX_ALERTS:]


def detect_alerts(
    previous: dict[str, dict],
    current: list[dict],
    elapsed_seconds: float,
    top_gainers: set[str],
    top_losers: set[str],
    previous_top_gainers: set[str],
    previous_top_losers: set[str],
    watchlist: set[str],
) -> list[dict]:
    """İki tarama arasındaki farktan uyarı üretir.

    Ağdan bağımsızdır; test edilebilir olması için saf tutulmuştur.
    """

    alerts: list[dict] = []

    if elapsed_seconds <= 0:
        return alerts

    minutes = max(elapsed_seconds / 60, 0.25)

    for ticker in current:
        symbol = ticker["symbol"]
        before = previous.get(symbol)

        if not before or before.get("price", 0) <= 0:
            continue

        move = (
            (ticker["price"] - before["price"])
            / before["price"]
            * 100
        )

        volume_delta = ticker["quote_volume"] - before.get(
            "quote_volume",
            ticker["quote_volume"],
        )

        # Pencere başına beklenen hacim: 24 saatlik hacmin oranı.
        expected_volume = (
            ticker["quote_volume"] / (24 * 60) * minutes
        )

        volume_ratio = (
            volume_delta / expected_volume
            if expected_volume > 0
            else 1.0
        )

        watched = symbol in watchlist

        if move >= ALERT_PUMP_PERCENT:
            alerts.append({
                "type": "pump",
                "symbol": symbol,
                "base_asset": ticker["base_asset"],
                "tone": "positive",
                "title": f"{ticker['base_asset']} hızlı yükseliş",
                "message": (
                    f"Son {minutes:.0f} dakikada %{move:.2f} yükseldi. "
                    f"Fiyat {ticker['price']:.6g}."
                ),
                "value": round(move, 2),
                "watched": watched,
            })

        elif move <= ALERT_DUMP_PERCENT:
            alerts.append({
                "type": "dump",
                "symbol": symbol,
                "base_asset": ticker["base_asset"],
                "tone": "danger",
                "title": f"{ticker['base_asset']} sert düşüş",
                "message": (
                    f"Son {minutes:.0f} dakikada %{move:.2f} geriledi. "
                    f"Fiyat {ticker['price']:.6g}."
                ),
                "value": round(move, 2),
                "watched": watched,
            })

        elif volume_ratio >= ALERT_VOLUME_RATIO and abs(move) >= 0.8:
            alerts.append({
                "type": "volume",
                "symbol": symbol,
                "base_asset": ticker["base_asset"],
                "tone": "warning",
                "title": f"{ticker['base_asset']} hacim patlaması",
                "message": (
                    f"Hacim normalin {volume_ratio:.1f} katı, "
                    f"fiyat %{move:.2f} hareket etti."
                ),
                "value": round(volume_ratio, 2),
                "watched": watched,
            })

    for symbol in top_gainers - previous_top_gainers:
        ticker = next(
            (item for item in current if item["symbol"] == symbol),
            None,
        )

        if not ticker:
            continue

        alerts.append({
            "type": "top_gainer",
            "symbol": symbol,
            "base_asset": ticker["base_asset"],
            "tone": "positive",
            "title": f"{ticker['base_asset']} ilk {TOP_LIMIT} yükselene girdi",
            "message": (
                f"24 saatlik değişim %{ticker['change_percent']:.2f}."
            ),
            "value": round(ticker["change_percent"], 2),
            "watched": symbol in watchlist,
        })

    for symbol in top_losers - previous_top_losers:
        ticker = next(
            (item for item in current if item["symbol"] == symbol),
            None,
        )

        if not ticker:
            continue

        alerts.append({
            "type": "top_loser",
            "symbol": symbol,
            "base_asset": ticker["base_asset"],
            "tone": "danger",
            "title": f"{ticker['base_asset']} ilk {TOP_LIMIT} düşene girdi",
            "message": (
                f"24 saatlik değişim %{ticker['change_percent']:.2f}."
            ),
            "value": round(ticker["change_percent"], 2),
            "watched": symbol in watchlist,
        })

    # İzleme listesindeki coinler önce gösterilsin.
    alerts.sort(
        key=lambda alert: (not alert["watched"], -abs(alert["value"])),
    )

    return alerts


class MarketScanner:
    """Piyasayı arka planda tarayan basit döngü."""

    def __init__(
        self,
        snapshot_provider,
        interval_seconds: int = SCANNER_INTERVAL_SECONDS,
        journal=None,
        candle_provider=None,
        store_path: str | None = None,
    ) -> None:
        self.snapshot_provider = snapshot_provider
        self.interval_seconds = interval_seconds

        # Sinyal defteri: açık tahminlerin hedefine ya da
        # geçersizleme seviyesine değip değmediği burada bakılır.
        # Verilmezse tarayıcı yalnızca fiyat hareketi uyarır.
        self.journal = journal
        self.candle_provider = candle_provider

        self.alerts: deque[dict] = deque(maxlen=SCANNER_MAX_ALERTS)
        self.watchlist: set[str] = set()

        self._previous: dict[str, dict] = {}
        self._previous_gainers: set[str] = set()
        self._previous_losers: set[str] = set()
        self._previous_time = 0.0
        self._sequence = 0

        # Uyarılar diskte de tutulur: sunucu yeniden başlasa da
        # gün içindeki uyarılar kaybolmaz. Sıra numarası da geri
        # gelir; yoksa yeni uyarılar eski kimlikleri tekrar
        # kullanır ve arayüz onları "zaten görüldü" sayardı.
        self.store_path = str(store_path or ALERT_STORE_PATH)
        self._restore()

        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_error = ""
        self._last_run = 0.0

    # ----------------------------------------------------------

    def _restore(self) -> None:
        """Diskteki uyarıları geri yükler. Dosya bozuksa yok sayılır."""

        try:
            with open(self.store_path, encoding="utf-8") as handle:
                stored = json.load(handle)
        except (OSError, ValueError):
            return

        if not isinstance(stored, dict):
            return

        alerts = stored.get("alerts")

        if not isinstance(alerts, list):
            return

        fresh = keep_fresh(
            [item for item in alerts if isinstance(item, dict)],
            exchange_now_ms(),
        )

        self.alerts.extend(fresh)

        self._sequence = max(
            [int(item.get("id") or 0) for item in fresh] or [0]
        )

    def _persist(self) -> None:
        """Uyarıları atomik yazar: yarıda kesilen yazma dosyayı bozmasın."""

        payload = {
            "alerts": list(self.alerts),
            "sequence": self._sequence,
        }

        directory = os.path.dirname(os.path.abspath(self.store_path))

        try:
            os.makedirs(directory, exist_ok=True)

            handle = tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=directory,
                delete=False,
            )

            with handle:
                json.dump(payload, handle, ensure_ascii=False)

            os.replace(handle.name, self.store_path)
        except OSError:
            # Yazamamak analizi durdurmaz; uyarı bellekte kalır.
            pass

    def _expire(self, now_ms: int) -> None:
        fresh = keep_fresh(list(self.alerts), now_ms)

        if len(fresh) != len(self.alerts):
            self.alerts.clear()
            self.alerts.extend(fresh)

    # ----------------------------------------------------------

    def set_watchlist(self, symbols: list[str]) -> list[str]:
        with self._lock:
            self.watchlist = {
                symbol.upper()
                for symbol in symbols
                if symbol
            }

            return sorted(self.watchlist)

    def get_alerts(self, since: int = 0, limit: int = 40) -> dict:
        with self._lock:
            self._expire(exchange_now_ms())

            items = [
                alert
                for alert in self.alerts
                if alert["id"] > since
            ]

            return {
                "alerts": list(reversed(items))[:limit],
                "latest_id": self._sequence,
                "watchlist": sorted(self.watchlist),
                "last_run": int(self._last_run * 1000),
                "error": self._last_error,
            }

    def status(self) -> dict:
        with self._lock:
            return {
                "last_run": int(self._last_run * 1000),
                "watchlist": sorted(self.watchlist),
                "alert_count": len(self.alerts),
                "error": self._last_error,
                "interval_seconds": self.interval_seconds,
                "running": bool(
                    self._thread and self._thread.is_alive()
                ),
            }

    def clear(self) -> None:
        with self._lock:
            self.alerts.clear()
            self._persist()

    # ----------------------------------------------------------

    def run_once(self) -> int:
        snapshot = self.snapshot_provider()

        tickers = snapshot["tickers"]

        # İki ayrı saat: `now` süre farkı içindir (iki tarama
        # arasında kaç dakika geçti), `now_ms` zaman damgası
        # içindir ve borsadan okunur.
        now = time.time()
        now_ms = exchange_now_ms()

        gainers = {item["symbol"] for item in snapshot["gainers"]}
        losers = {item["symbol"] for item in snapshot["losers"]}

        with self._lock:
            previous = self._previous
            previous_time = self._previous_time
            previous_gainers = self._previous_gainers
            previous_losers = self._previous_losers
            watchlist = set(self.watchlist)

        produced: list[dict] = []

        if previous:
            produced = detect_alerts(
                previous,
                tickers,
                now - previous_time,
                gainers,
                losers,
                previous_gainers,
                previous_losers,
                watchlist,
            )

        produced.extend(self._signal_alerts(tickers, now_ms))

        with self._lock:
            for alert in produced:
                self._sequence += 1

                alert["id"] = self._sequence
                alert["created_at"] = now_ms

                self.alerts.append(alert)

            if produced:
                self._expire(now_ms)
                self._persist()

            self._previous = {
                item["symbol"]: item
                for item in tickers
            }

            self._previous_time = now
            self._previous_gainers = gainers
            self._previous_losers = losers
            self._last_run = now
            self._last_error = ""

        self._measure(now_ms)

        return len(produced)

    def _signal_alerts(
        self,
        tickers: list[dict],
        now_ms: int,
    ) -> list[dict]:
        """Açık sinyallerin hedef/geçersizleme durumunu bildirir.

        Ek ağ isteği yapmaz: tarayıcının zaten çektiği fiyatları
        kullanır. Defter yoksa sessizce boş döner.
        """

        if self.journal is None:
            return []

        prices = {
            ticker["symbol"]: ticker["price"] for ticker in tickers
        }

        try:
            return self.journal.alerts(prices, now_ms)
        except Exception as error:
            with self._lock:
                self._last_error = str(error)

            return []

    def _measure(self, now_ms: int) -> None:
        """Açık kayıtları gerçekleşen mumlarla kapatır.

        Uyarı üretmez; yalnızca karneyi günceller. Hata analizi
        durdurmaz.
        """

        if self.journal is None or self.candle_provider is None:
            return

        try:
            self.journal.evaluate(self.candle_provider, now_ms)
        except Exception as error:
            with self._lock:
                self._last_error = str(error)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception as error:
                with self._lock:
                    self._last_error = str(error)

            self._stop.wait(self.interval_seconds)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        self._stop.clear()

        self._thread = threading.Thread(
            target=self._loop,
            name="market-scanner",
            daemon=True,
        )

        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
