#!/usr/bin/env bash
# Signal Bot başlatıcı.
# Termux, Linux ve macOS üzerinde aynı şekilde çalışır.

set -e

cd "$(dirname "$0")"

# Termux'ta ekran kapanınca sunucunun durmaması için.
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock || true

PYTHON="python3"
command -v python3 >/dev/null 2>&1 || PYTHON="python"

export SIGNALBOT_HOST="${SIGNALBOT_HOST:-127.0.0.1}"
export SIGNALBOT_PORT="${SIGNALBOT_PORT:-8000}"

echo ""
echo "Signal Bot başlatılıyor"
echo "Adres: http://${SIGNALBOT_HOST}:${SIGNALBOT_PORT}"
echo "Ana ekrana eklemek için tarayıcı menüsünü kullanın."
echo "Durdurmak için CTRL + C"
echo ""

exec "$PYTHON" app.py
