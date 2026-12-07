#!/bin/sh
# Install the aitos wheel with the server extra and run the API database commands.
# Run it inside a clean Python image. It must never run on the host.
set -eu

fail() {
  echo "server smoke test: $*" >&2
  exit 1
}

set -- /dist/aitos-*.whl
[ "$#" -eq 1 ] && [ -f "$1" ] || fail "expected exactly one wheel in /dist, found: $*"
wheel="$1"
database=/tmp/aitos-serve.db
rm -f "$database"

python --version
pip install --quiet --disable-pip-version-check --root-user-action=ignore "${wheel}[server]"
export DATABASE_URL="sqlite+aiosqlite:///${database}"
export UPLOADS_DIR=/tmp/aitos-uploads

check_status=0
check_output="$(aitos db check 2>&1)" || check_status=$?
[ "$check_status" -eq 1 ] || fail "aitos db check exited $check_status for a missing database"
case "$check_output" in
  *"does not exist"*"aitos db upgrade"*) ;;
  *) fail "aitos db check did not report a missing database: $check_output" ;;
esac
[ ! -e "$database" ] || fail "aitos db check created $database"

aitos db upgrade
aitos db check

python - <<PY
import sqlite3
from importlib.resources import files

connection = sqlite3.connect("${database}")
revision = connection.execute("select version_num from alembic_version").fetchone()
tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")}
assert revision == ("0001_initial",), revision
assert {"resumes", "job_descriptions", "reports"} <= tables
contract = (files("aitos") / "contracts" / "openapi.yaml").read_text(encoding="utf-8")
assert contract.startswith("openapi:"), contract.splitlines()[0]
print("schema and packaged contract OK")
PY

aitos serve --host 127.0.0.1 --port 8765 >/tmp/aitos-serve.log 2>&1 &
serve_pid=$!
trap 'kill "$serve_pid" 2>/dev/null || true' EXIT

python - <<'PY'
import json
import time
import urllib.request

deadline = time.time() + 20
last_error = "serve did not answer"
while time.time() < deadline:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=1) as response:
            health = json.load(response)
        with urllib.request.urlopen("http://127.0.0.1:8765/api/openapi.yaml", timeout=1) as response:
            spec = response.read().decode("utf-8")
        break
    except Exception as exc:
        last_error = str(exc)
        time.sleep(0.2)
else:
    raise SystemExit(last_error)
assert health["database"] is True, health
assert spec.startswith("openapi:"), spec.splitlines()[0]
print("serve health and spec OK")
PY

echo "server smoke test passed"
