"""Run the real ``aitos`` binary for the subprocess suite.

Two runtimes share one test API:

* ``compose`` (the default when ``aitos`` is not on ``PATH``) executes
  ``scripts/container.sh run`` on the ``cli`` service (profile ``tools``).
  A generated override sets ``AITOS_HOME`` to ``/data/home`` inside the
  ``AITOS_CLI_DATA`` mount. Service tests use the mock Ollama, mock OpenAI,
  and Tika services from ``docker-compose.test.yml``.
* ``binary`` (the default when ``aitos`` is already on ``PATH``, and the
  mode ``tests-wheel.yml`` forces) executes that install through
  ``tests._helpers.cli.run_subprocess``. Use this for the wheel.

Set ``AITOS_CLI_SUBPROCESS`` to ``compose`` or ``binary`` to force a mode.
``auto`` picks ``binary`` when ``aitos`` is on ``PATH``.

Coverage of those child processes is off unless ``AITOS_CLI_COVERAGE=1``.
That setting writes a coverage config with ``parallel = true`` (the same
switch as ``coverage run --parallel-mode``) and points ``COVERAGE_PROCESS_START``
at it. Data files are copied to ``artifacts/cli-coverage/``. Combine them
with the parent run, without changing the unit-test ``fail_under``::

    AITOS_CLI_COVERAGE=1 coverage run --parallel-mode -m pytest \\
        tests/cli_subprocess -m cli_subprocess
    coverage combine --data-file=.coverage artifacts/cli-coverage
    coverage report

The child processes need the ``coverage`` package installed. Leave the
variable unset for the ordinary suite.
"""

from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from tests._helpers.cli import run_subprocess
from tests._helpers.health import wait_for_health

ROOT = Path(__file__).resolve().parents[2]
CONTAINER = ROOT / "scripts" / "container.sh"
ARTIFACTS = ROOT / "artifacts" / "cli-coverage"
SECRET_NAME = "sk-test-DO_NOT_LEAK_7f3a9c"
_TEST_COMPOSE = (
    "docker-compose.yml",
    "docker-compose.dev.yml",
    "docker-compose.test.yml",
)
_DEV_COMPOSE = (
    "docker-compose.yml",
    "docker-compose.dev.yml",
)


class CliUnavailable(RuntimeError):
    """The selected subprocess runtime cannot start ``aitos``."""


@dataclass(frozen=True)
class CliResult:
    """Captured ``aitos`` process output."""

    returncode: int
    stdout: str
    stderr: str

    @property
    def output(self) -> str:
        """Return stdout and stderr joined for assertions."""
        return f"{self.stdout}\n{self.stderr}"


@dataclass(frozen=True)
class ServiceStatus:
    """Whether the mock stack can answer, and the URLs ``aitos`` should use."""

    ready: bool
    reason: str
    ollama_url: str
    tika_url: str
    openai_url: str


@dataclass
class Workspace:
    """Per-test home and data directory shared with the ``aitos`` process.

    ``root`` is ``AITOS_CLI_DATA``. ``home`` is ``AITOS_HOME`` and lives
    under ``root`` so the compose mount exposes it at ``/data/home``.
    """

    root: Path
    home: Path
    key: str
    key_file: Path
    mode: str

    @classmethod
    def create(cls, root: Path) -> Workspace:
        """Create an isolated home, data dir, and mode-600 provider key."""
        mode = resolve_mode()
        home = root / "home"
        key_file = home / "config" / "secrets" / "openai_compat_api_key"
        key_file.parent.mkdir(parents=True, exist_ok=True)
        (home / "data" / "uploads").mkdir(parents=True, exist_ok=True)
        (root / "inputs").mkdir()
        (root / "out").mkdir()
        descriptor = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(SECRET_NAME)
        workspace = cls(root=root, home=home, key=SECRET_NAME, key_file=key_file, mode=mode)
        os.chmod(key_file, 0o600)
        return workspace

    def seen(self, path: Path) -> str:
        """Return ``path`` as the ``aitos`` process will see it."""
        resolved = path.resolve()
        if self.mode != "compose":
            return str(resolved)
        relative = resolved.relative_to(self.root.resolve())
        return str(Path("/data") / relative)

    def database_url(self) -> str:
        """Return the SQLite URL of this workspace's database."""
        return f"sqlite+aiosqlite:///{self.seen(self.home / 'data' / 'aitos.db')}"

    def base_env(self, **extra: str) -> dict[str, str]:
        """Return the environment ``analyze`` and ``db`` share.

        The provider key is not placed in the environment. Callers pass
        ``OPENAI_COMPAT_API_KEY_FILE`` when the command should read the file.
        """
        env = {
            "HOME": self.seen(self.root),
            "AITOS_HOME": self.seen(self.home),
            "DATABASE_URL": self.database_url(),
            "UPLOADS_DIR": self.seen(self.home / "data" / "uploads"),
            "LLM_TIMEOUT_S": "30",
            "TIKA_TIMEOUT_MS": "5000",
        }
        env.update(extra)
        return env

    def write_user_env(self, values: Mapping[str, str]) -> None:
        """Write ``aitos.env`` with container-visible paths already resolved."""
        path = self.home / "config" / "aitos.env"
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"{name}={value}" for name, value in values.items()]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def run(
        self,
        args: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        timeout: float = 120,
        profile: str = "test",
        entrypoint: Sequence[str] | None = None,
    ) -> CliResult:
        """Run ``aitos`` and fail if the provider key leaked."""
        merged = self.base_env()
        if env:
            merged.update(env)
        result = run_cli(
            args,
            workspace=self,
            env=merged,
            timeout=timeout,
            profile=profile,
            entrypoint=entrypoint,
        )
        assert_key_hidden(result, self)
        return result


def resolve_mode() -> str:
    """Return ``binary`` or ``compose`` for this process."""
    forced = os.environ.get("AITOS_CLI_SUBPROCESS", "auto").strip() or "auto"
    if forced not in {"auto", "binary", "compose"}:
        raise CliUnavailable("AITOS_CLI_SUBPROCESS must be auto, binary, or compose")
    if forced == "compose":
        if not _compose_runtime():
            raise CliUnavailable("AITOS_CLI_SUBPROCESS=compose but scripts/container.sh has no runtime")
        return "compose"
    if shutil.which("aitos"):
        return "binary"
    if forced == "binary":
        raise CliUnavailable("AITOS_CLI_SUBPROCESS=binary but aitos is not on PATH")
    if not _compose_runtime():
        raise CliUnavailable("scripts/container.sh has no docker compose or opossum runtime; aitos is not on PATH")
    return "compose"


def test_project_name() -> str:
    """Return the Compose project ``scripts/run-tests.sh`` uses for this checkout."""
    worktree = _worktree_value("AITOS_WORKTREE")
    if worktree:
        return f"aitos-test-{worktree}"
    return "aitos-test"


def dev_project_name() -> str:
    """Return the dev Compose project for this checkout."""
    return _worktree_value("COMPOSE_PROJECT_NAME") or "aitos"


def service_status() -> ServiceStatus:
    """Probe mock Ollama, mock OpenAI, and Tika. Never start them."""
    if resolve_mode() == "binary":
        ollama = os.environ.get("OLLAMA_URL", "").rstrip("/")
        tika = os.environ.get("TIKA_URL", "").rstrip("/")
        openai = os.environ.get("OPENAI_COMPAT_URL", "").rstrip("/")
        urls = (ollama, tika, openai)
        if not all(urls):
            return ServiceStatus(
                False,
                "OLLAMA_URL, TIKA_URL, and OPENAI_COMPAT_URL are not all set; the mock stack is not attached",
                ollama,
                tika,
                openai,
            )
        checks = (
            _http_ok(f"{ollama}/api/tags"),
            _http_ok(f"{tika}/version"),
            _http_ok(f"{openai}/v1/models"),
        )
        if not all(checks):
            return ServiceStatus(False, "mock ollama, mock openai, or tika did not answer", ollama, tika, openai)
        return ServiceStatus(True, "", ollama, tika, openai)

    ollama = "http://ollama:11434"
    tika = "http://tika:9998"
    openai = "http://mock-openai:8000"
    probes = (
        ("ollama", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=2)"),
        ("tika", "wget", "-q", "-O", "/dev/null", "--timeout=2", "--tries=1", "http://127.0.0.1:9998/version"),
        ("mock-openai", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/models', timeout=2)"),
    )
    for service, *command in probes:
        if not _exec_ok(service, command):
            return ServiceStatus(
                False,
                f"{service} is not running in project {test_project_name()}. Start tika, ollama, and mock-openai with the test compose file, or skip these cases.",
                ollama,
                tika,
                openai,
            )
    return ServiceStatus(True, "", ollama, tika, openai)


def run_cli(
    args: Sequence[str],
    *,
    workspace: Workspace,
    env: Mapping[str, str],
    timeout: float,
    profile: str = "test",
    entrypoint: Sequence[str] | None = None,
) -> CliResult:
    """Run ``args`` as ``aitos`` and return the captured result."""
    child_env = dict(env)
    _enable_coverage(workspace, child_env)
    translated = _translate_args(workspace, args)
    if workspace.mode == "binary":
        result = _run_binary(translated, workspace=workspace, env=child_env, timeout=timeout, entrypoint=entrypoint)
    else:
        result = _run_compose(translated, workspace=workspace, env=child_env, timeout=timeout, profile=profile, entrypoint=entrypoint)
    _collect_coverage(workspace)
    return result


def run_serve(workspace: Workspace, *, env: Mapping[str, str], timeout: float = 40) -> CliResult:
    """Start ``aitos serve``, poll ``/health``, and send SIGTERM.

    Binary mode signals the process from the test. Compose mode runs a
    script in the ``cli`` container that polls from inside the network
    namespace and then signals the server. The provider key stays in the
    file named by ``OPENAI_COMPAT_API_KEY_FILE``.
    """
    if workspace.mode == "compose":
        script = _serve_script(workspace)
        return workspace.run((), env=env, timeout=timeout, entrypoint=("sh", workspace.seen(script)))
    created = workspace.run(("db", "create", "--yes"), env=env, timeout=timeout)
    if created.returncode != 0:
        return created
    port = _free_port()
    log_path = workspace.home / "serve.log"
    child_env = os.environ.copy()
    child_env.update(workspace.base_env(**dict(env)))
    _enable_coverage(workspace, child_env)
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            ["aitos", "serve", "--host", "127.0.0.1", "--port", str(port)],
            cwd=workspace.root,
            env=child_env,
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        health = ""
        error = ""
        try:
            url = f"http://127.0.0.1:{port}/health"
            wait_for_health(url, timeout_s=timeout)
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                pass
            import urllib.request

            with urllib.request.urlopen(url, timeout=2) as response:
                health = response.read().decode("utf-8")
        except Exception as exc:
            error = str(exc)
        finally:
            _signal_group(process.pid, signal.SIGTERM)
            try:
                returncode = process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                _signal_group(process.pid, signal.SIGKILL)
                returncode = process.wait(timeout=5)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    stdout = f"{health}\nsignaled SIGTERM\n"
    stderr = log_text if not error else f"{log_text}\n{error}"
    result = CliResult(returncode if not error else 1, stdout, stderr)
    _collect_coverage(workspace)
    assert_key_hidden(result, workspace)
    return result


def assert_key_hidden(result: CliResult, workspace: Workspace) -> None:
    """Raise when the provider key appears outside its file."""
    blob = result.output
    for path in workspace.home.rglob("*"):
        if not path.is_file() or path.resolve() == workspace.key_file.resolve():
            continue
        if path.suffix == ".log" or path.name.startswith("serve"):
            blob += "\n" + path.read_text(encoding="utf-8", errors="replace")
    if workspace.key and workspace.key in blob:
        raise AssertionError("provider key appeared in stdout, stderr, or logs")


def _run_binary(
    args: Sequence[str],
    *,
    workspace: Workspace,
    env: Mapping[str, str],
    timeout: float,
    entrypoint: Sequence[str] | None,
) -> CliResult:
    if entrypoint is not None:
        raise CliUnavailable("binary mode runs aitos directly; the serve helper handles that command")
    try:
        completed = run_subprocess(
            args,
            home=workspace.home,
            data=workspace.root,
            env=env,
            cwd=workspace.root,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return CliResult(124, _text(exc.stdout), f"{_text(exc.stderr)}\ncommand timed out after {timeout}s")
    return CliResult(completed.returncode, completed.stdout, completed.stderr)


def _run_compose(
    args: Sequence[str],
    *,
    workspace: Workspace,
    env: Mapping[str, str],
    timeout: float,
    profile: str,
    entrypoint: Sequence[str] | None,
) -> CliResult:
    override = workspace.root / "compose.override.yml"
    override.write_text(_override_yaml(env, entrypoint), encoding="utf-8")
    files = _DEV_COMPOSE if profile == "dev" else _TEST_COMPOSE
    compose_file = ":".join((*files, str(override)))
    project = dev_project_name() if profile == "dev" else test_project_name()
    command = [str(CONTAINER), "run", "--rm", "--no-deps", _tty_flag(), "cli", *args]
    child = _compose_env(compose_file, project, workspace.root)
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            cwd=ROOT,
            env=child,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return CliResult(124, _text(exc.stdout), f"{_text(exc.stderr)}\ncommand timed out after {timeout}s")
    return CliResult(completed.returncode, completed.stdout, completed.stderr)


def _override_yaml(env: Mapping[str, str], entrypoint: Sequence[str] | None) -> str:
    lines = ["services:", "  cli:", "    environment:"]
    for name, value in env.items():
        lines.append(f"      {name}: {_yaml_quote(value)}")
    if entrypoint is not None:
        rendered = ", ".join(_yaml_quote(part) for part in entrypoint)
        lines.append(f"    entrypoint: [{rendered}]")
    return "\n".join(lines) + "\n"


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _compose_env(compose_file: str, project: str, data: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["COMPOSE_FILE"] = compose_file
    env["COMPOSE_PROJECT_NAME"] = project
    env["COMPOSE_PROFILES"] = "tools"
    env["AITOS_CLI_DATA"] = str(data)
    env.pop("AITOS_OLLAMA_URL", None)
    return env


def _serve_script(workspace: Workspace) -> Path:
    path = workspace.home / "serve.sh"
    path.write_text(
        """#!/bin/sh
set -eu
aitos db create --yes
aitos serve --host 127.0.0.1 --port 3000 >/data/home/serve.log 2>&1 &
pid=$!
python -c 'import time, urllib.request
deadline = time.time() + 30
last = "no response"
while time.time() < deadline:
    try:
        with urllib.request.urlopen("http://127.0.0.1:3000/health", timeout=2) as response:
            print(response.read().decode())
            break
    except Exception as exc:
        last = str(exc)
        time.sleep(0.25)
else:
    raise SystemExit(last)
'
echo signaled SIGTERM
kill -TERM "$pid"
wait "$pid" || true
""",
        encoding="utf-8",
    )
    return path


def _enable_coverage(workspace: Workspace, env: dict[str, str]) -> None:
    if os.environ.get("AITOS_CLI_COVERAGE") != "1":
        env.pop("COVERAGE_PROCESS_START", None)
        return
    data_file = workspace.seen(workspace.home / ".coverage")
    config = workspace.home / "coverage.rc"
    config.write_text(
        "\n".join(
            [
                "[run]",
                "branch = true",
                "parallel = true",
                "source = aitos",
                "omit = aitos/api/schemas/generated.py",
                f"data_file = {data_file}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    env["COVERAGE_PROCESS_START"] = workspace.seen(config)


def _collect_coverage(workspace: Workspace) -> None:
    if os.environ.get("AITOS_CLI_COVERAGE") != "1":
        return
    files = list(workspace.home.glob(".coverage*"))
    if not files:
        return
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    for path in files:
        if path.suffix == ".rc" or path.name == "coverage.rc":
            continue
        target = ARTIFACTS / f"{path.name}.{uuid.uuid4().hex}"
        shutil.copy2(path, target)


def _compose_runtime() -> str:
    if not CONTAINER.is_file():
        return ""
    try:
        completed = subprocess.run(
            [str(CONTAINER), "runtime"],
            check=False,
            capture_output=True,
            text=True,
            cwd=ROOT,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if completed.returncode != 0:
        return ""
    runtime = completed.stdout.strip()
    if runtime in {"docker", "opossum"}:
        return runtime
    return ""


def _tty_flag() -> str:
    if _compose_runtime() == "opossum":
        return "--no-tty"
    return "-T"


def _translate_args(workspace: Workspace, args: Sequence[str]) -> list[str]:
    """Rewrite absolute paths under the data mount to the path ``aitos`` sees."""
    translated: list[str] = []
    root = workspace.root.resolve()
    for arg in args:
        path = Path(arg)
        if path.is_absolute():
            try:
                path.resolve().relative_to(root)
            except ValueError:
                translated.append(arg)
            else:
                translated.append(workspace.seen(path))
        else:
            translated.append(arg)
    return translated


def _text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _exec_ok(service: str, command: Sequence[str]) -> bool:
    env = _compose_env(":".join(_TEST_COMPOSE), test_project_name(), ROOT)
    try:
        completed = subprocess.run(
            [str(CONTAINER), "exec", service, *command],
            check=False,
            capture_output=True,
            text=True,
            cwd=ROOT,
            env=env,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0


def _http_ok(url: str) -> bool:
    import urllib.error
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def _signal_group(pid: int, sig: signal.Signals) -> None:
    try:
        os.killpg(pid, sig)
    except ProcessLookupError:
        return
    except PermissionError:
        os.kill(pid, sig)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _worktree_value(key: str) -> str:
    path = ROOT / ".env.worktree"
    if not path.is_file():
        return ""
    prefix = f"{key}="
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
    return ""
