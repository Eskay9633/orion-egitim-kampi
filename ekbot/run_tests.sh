#!/usr/bin/env bash
# Tüm testleri çalıştırır. İnternet bağlantısı gerektirmez.

set -e

cd "$(dirname "$0")"

PYTHON="python3"
command -v python3 >/dev/null 2>&1 || PYTHON="python"

exec "$PYTHON" -m unittest discover -s tests -v
