"""Signal Bot — HTTP katmanı.

Tek amacı vardır: piyasayı tarayıp sinyal üretmek ve bunu
uygulama arayüzüne sunmak. Ek paket gerektirmez, standart
kütüphane ile çalışır.
"""

from __future__ import annotations

import json
import mimetypes
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from config import HOST, PORT, SCANNER_ENABLED
from market.binance import MarketDataError, is_supported
from signals import service
from signals.scanner import MarketScanner

ROOT = Path(__file__).parent
WEB = ROOT / "web"

MAX_BODY_BYTES = 64 * 1024

scanner = MarketScanner(
    service.scanner_snapshot,
    journal=service.journal,
    candle_provider=service.journal_candles,
)


class SignalBotHandler(BaseHTTPRequestHandler):
    server_version = "SignalBot/3.0"
    protocol_version = "HTTP/1.1"

    # ----------------------------------------------------------
    # Yanıt yardımcıları
    # ----------------------------------------------------------

    def send_payload(
        self,
        content: bytes,
        content_type: str,
        status: int = 200,
        cache_control: str = "no-store",
    ) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", cache_control)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()

            if self.command != "HEAD":
                self.wfile.write(content)

        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def send_json(self, data: object, status: int = 200) -> None:
        self.send_payload(
            json.dumps(data, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            status,
        )

    def send_file(self, path: Path) -> None:
        # Dizin dışına çıkma denemelerini engelle.
        try:
            resolved = path.resolve()
            resolved.relative_to(WEB.resolve())
        except (ValueError, OSError):
            self.send_json({"error": "Geçersiz dosya yolu."}, 403)
            return

        if not resolved.is_file():
            self.send_json({"error": "Dosya bulunamadı."}, 404)
            return

        mime_type = (
            mimetypes.guess_type(resolved.name)[0]
            or "application/octet-stream"
        )

        if resolved.suffix == ".webmanifest":
            mime_type = "application/manifest+json"

        if mime_type.startswith("text/") or mime_type.endswith("json"):
            mime_type = f"{mime_type}; charset=utf-8"

        # Kabuk dosyaları ve service worker her zaman taze gelmeli.
        cache_control = (
            "no-cache"
            if resolved.suffix in (".html", ".js", ".webmanifest")
            else "public, max-age=86400"
        )

        self.send_payload(
            resolved.read_bytes(),
            mime_type,
            200,
            cache_control,
        )

    # ----------------------------------------------------------
    # Yönlendirme
    # ----------------------------------------------------------

    def read_symbol(self, path: str, prefix: str) -> str:
        return unquote(path[len(prefix) :]).strip().upper()

    def ensure_symbol(self, symbol: str) -> bool:
        if not symbol:
            self.send_json({"error": "Coin belirtilmedi."}, 400)
            return False

        if not is_supported(symbol):
            self.send_json(
                {
                    "error": (
                        f"{symbol} desteklenen bir Binance Spot "
                        "USDT paritesi değil."
                    ),
                },
                404,
            )
            return False

        return True

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = parse_qs(parsed.query)

        def first(name: str, default: str = "") -> str:
            values = query.get(name)
            return values[0] if values else default

        try:
            # -------------------- statik --------------------
            if path == "/":
                self.send_file(WEB / "index.html")
                return

            if path in ("/sw.js", "/manifest.webmanifest"):
                self.send_file(WEB / path.lstrip("/"))
                return

            if path.startswith("/static/"):
                self.send_file(WEB / path[len("/static/") :])
                return

            # -------------------- api --------------------
            if path == "/api/health":
                self.send_json(service.health(scanner))
                return

            if path == "/api/market":
                self.send_json(
                    service.build_market_snapshot(
                        watchlist=scanner.watchlist,
                    )
                )
                return

            if path == "/api/search":
                self.send_json({
                    "results": service.search_symbols(first("q")),
                })
                return

            if path == "/api/news":
                self.send_json(
                    service.build_news(
                        first("symbol") or None,
                        blocking=first("wait", "0") == "1",
                    )
                )
                return

            if path == "/api/alerts":
                try:
                    since = int(first("since", "0"))
                except ValueError:
                    since = 0

                self.send_json(scanner.get_alerts(since=since))
                return

            if path == "/api/journal":
                self.send_json(service.journal_stats())
                return

            if path.startswith("/api/coin/"):
                symbol = self.read_symbol(path, "/api/coin/")

                if not self.ensure_symbol(symbol):
                    return

                self.send_json(
                    service.build_coin_detail(
                        symbol,
                        first("interval") or None,
                        include_news=first("news", "1") != "0",
                        fast=first("fast", "0") == "1",
                    )
                )
                return

            if path.startswith("/api/forecast/"):
                symbol = self.read_symbol(path, "/api/forecast/")

                if not self.ensure_symbol(symbol):
                    return

                self.send_json(service.build_forecast(symbol))
                return

            if path.startswith("/api/live/"):
                symbol = self.read_symbol(path, "/api/live/")

                if not self.ensure_symbol(symbol):
                    return

                self.send_json(
                    service.build_live_update(
                        symbol,
                        first("interval") or None,
                    )
                )
                return

            if path.startswith("/api/book/"):
                symbol = self.read_symbol(path, "/api/book/")

                if not self.ensure_symbol(symbol):
                    return

                self.send_json(service.build_book_update(symbol))
                return

            if path == "/api/signals":
                self.send_json(service.build_signals())
                return

            if path == "/api/spark":
                symbols = [
                    item
                    for item in (first("symbols") or "").split(",")
                    if item
                ]

                self.send_json(service.build_spark(symbols))
                return

            if path.startswith("/api/candles/"):
                symbol = self.read_symbol(path, "/api/candles/")

                if not self.ensure_symbol(symbol):
                    return

                try:
                    limit = int(first("limit", "180"))
                except ValueError:
                    limit = 180

                self.send_json(
                    service.build_candles(
                        symbol,
                        first("interval") or None,
                        limit,
                    )
                )
                return

            self.send_json({"error": "Bilinmeyen adres."}, 404)

        except MarketDataError as error:
            self.send_json(
                {
                    "error": str(error),
                    "type": "MarketDataError",
                },
                503,
            )

        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

        except Exception as error:
            traceback.print_exc()

            self.send_json(
                {"error": str(error), "type": type(error).__name__},
                500,
            )

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0

        if length > MAX_BODY_BYTES:
            self.send_json({"error": "Gövde çok büyük."}, 413)
            return

        raw = self.rfile.read(length) if length else b"{}"

        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self.send_json({"error": "Geçersiz JSON."}, 400)
            return

        try:
            if path == "/api/watchlist":
                symbols = body.get("symbols", [])

                if not isinstance(symbols, list):
                    self.send_json(
                        {"error": "symbols bir liste olmalı."},
                        400,
                    )
                    return

                saved = scanner.set_watchlist(
                    [str(symbol) for symbol in symbols][:50]
                )

                self.send_json({"watchlist": saved})
                return

            if path == "/api/alerts/clear":
                scanner.clear()
                self.send_json({"cleared": True})
                return

            if path == "/api/journal/clear":
                self.send_json(service.journal_clear())
                return

            self.send_json({"error": "Bilinmeyen adres."}, 404)

        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

        except Exception as error:
            traceback.print_exc()

            self.send_json(
                {"error": str(error), "type": type(error).__name__},
                500,
            )

    def log_message(self, format_string: str, *args: object) -> None:
        message = format_string % args

        if "Broken pipe" in message:
            return

        print(f"[WEB] {self.address_string()} {message}")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), SignalBotHandler)
    server.daemon_threads = True

    if SCANNER_ENABLED:
        scanner.start()

    print("")
    print("  SIGNAL BOT")
    print(f"  Adres        : http://{HOST}:{PORT}")
    print("  Liste        : ilk 20 yükselen / ilk 20 düşen")
    print("  Odak         : seçili coin için derin analiz")
    print("  Tahmin       : kısa / orta / uzun vade hedef bölgeleri")
    print(
        "  Tarayıcı     : "
        + ("açık" if SCANNER_ENABLED else "kapalı")
    )
    print("  Durdurmak için CTRL + C")
    print("")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nKapatılıyor...")
    finally:
        scanner.stop()
        server.shutdown()


if __name__ == "__main__":
    main()
