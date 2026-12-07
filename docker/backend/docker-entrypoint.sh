#!/bin/sh
set -eu

python3 - <<'PY'
import os
import time
import urllib.request

uploads = os.environ.get("UPLOADS_DIR", "/app/.data/uploads")
os.makedirs(uploads, exist_ok=True)

database_url = os.environ.get("DATABASE_URL", "")
marker = ":///"
if "sqlite" in database_url and marker in database_url:
    database_path = database_url.split(marker, 1)[1]
    parent = os.path.dirname(database_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

if os.environ.get("AITOS_SKIP_TIKA_WAIT") == "1":
    print("Skipping the Tika wait.")
else:
    tika = os.environ.get("TIKA_URL", "http://tika:9998").rstrip("/") + "/version"
    for attempt in range(1, 31):
        try:
            with urllib.request.urlopen(tika, timeout=2) as response:
                if response.status == 200:
                    print("Tika server is ready!")
                    break
        except Exception:
            print(f"Waiting for Tika server... (attempt {attempt}/30)")
            time.sleep(2)
    else:
        print("Tika did not become ready after 30 tries; continuing.")
PY

if [ "${AITOS_ENV:-}" = "dev" ]; then
  uv sync --frozen --no-default-groups --group dev --extra server
else
  uv sync --frozen --no-default-groups --extra server
fi

uv run alembic upgrade head
exec "$@"
