"""Helpers for system tests: serve lifecycle and HTTP against a live server.

Parity tests start ``aitos serve`` against a shared temp ``AITOS_HOME``, drive
the HTTP API, and optionally compare with ``aitos analyze``. Production smoke
talks to a base URL supplied by ``scripts/run-tests.sh``.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from tests._helpers.health import wait_for_health
from tests.cli_subprocess.support import Workspace, assert_key_hidden, resolve_mode


@dataclass
class ServingApi:
    """A running ``aitos serve`` process bound to ``base_url``."""

    base_url: str
    process: subprocess.Popen[str]
    log_path: Path
    workspace: Workspace

    def close(self) -> None:
        """Stop the server with SIGTERM, then SIGKILL if needed."""
        if self.process.poll() is not None:
            return
        _signal_group(self.process.pid, signal.SIGTERM)
        try:
            self.process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            _signal_group(self.process.pid, signal.SIGKILL)
            self.process.wait(timeout=5)


def start_serve(
    workspace: Workspace,
    *,
    env: Mapping[str, str],
    timeout_s: float = 40,
) -> ServingApi:
    """Create the DB, start ``aitos serve`` on a free port, and wait for health.

    Binary mode only. Compose mode cannot keep a long-lived serve for HTTP
    follow-up from the test process, so callers should skip there.
    """
    if resolve_mode() != "binary":
        raise RuntimeError("system serve helpers require binary mode (aitos on PATH)")

    created = workspace.run(("db", "create", "--yes"), env=env, timeout=timeout_s)
    if created.returncode != 0:
        raise RuntimeError(f"aitos db create failed: {created.output}")

    port = _free_port()
    log_path = workspace.home / "system-serve.log"
    child_env = os.environ.copy()
    child_env.update(workspace.base_env(**dict(env)))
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
    base_url = f"http://127.0.0.1:{port}"
    try:
        wait_for_health(f"{base_url}/health", timeout_s=timeout_s)
    except Exception:
        ServingApi(base_url, process, log_path, workspace).close()
        log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
        raise RuntimeError(f"aitos serve did not become healthy: {log_text}") from None
    return ServingApi(base_url, process, log_path, workspace)


def http_json(
    base_url: str,
    method: str,
    path: str,
    *,
    body: Mapping[str, Any] | None = None,
    files: Mapping[str, tuple[str, bytes, str]] | None = None,
    timeout_s: float = 60,
) -> tuple[int, Any, str]:
    """Call ``base_url`` + ``path`` and return status, parsed JSON (or None), and raw text."""
    url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    if files is not None:
        status, text = _multipart(url, files, timeout_s=timeout_s)
    else:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        status, text = _urlopen(request, timeout_s=timeout_s)
    payload: Any = None
    if text:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
    return status, payload, text


def http_text(base_url: str, path: str, *, timeout_s: float = 30) -> tuple[int, str]:
    """GET ``path`` and return status and response body text."""
    url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    request = urllib.request.Request(url, method="GET")
    return _urlopen(request, timeout_s=timeout_s)


def provider_env(workspace: Workspace, services: Mapping[str, str]) -> dict[str, str]:
    """Return env vars that point ``aitos`` at the mock stack and the key file."""
    return {
        "OLLAMA_URL": services["ollama_url"],
        "TIKA_URL": services["tika_url"],
        "OPENAI_COMPAT_URL": services["openai_url"],
        "OPENAI_COMPAT_LABEL": "OpenAI-compatible",
        "OPENAI_COMPAT_REMOTE": "true",
        "OPENAI_COMPAT_API_KEY_FILE": workspace.seen(workspace.key_file),
        "LLM_TIMEOUT_S": "30",
        "TIKA_TIMEOUT_MS": "10000",
    }


def finish_serve(api: ServingApi) -> None:
    """Stop serve and assert the provider key did not leak into the log."""
    api.close()
    from tests.cli_subprocess.support import CliResult

    log_text = api.log_path.read_text(encoding="utf-8", errors="replace") if api.log_path.is_file() else ""
    assert_key_hidden(CliResult(0, "", log_text), api.workspace)


def _urlopen(request: urllib.request.Request, *, timeout_s: float) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            return int(response.status), response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return int(exc.code), body


def _multipart(
    url: str,
    files: Mapping[str, tuple[str, bytes, str]],
    *,
    timeout_s: float,
) -> tuple[int, str]:
    boundary = f"----aitos-system-{int(time.time() * 1000)}"
    chunks: list[bytes] = []
    for field, (filename, content, content_type) in files.items():
        chunks.append(f"--{boundary}\r\n".encode())
        chunks.append(
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'.encode()
        )
        chunks.append(f"Content-Type: {content_type}\r\n\r\n".encode())
        chunks.append(content)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    body = b"".join(chunks)
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        method="POST",
    )
    return _urlopen(request, timeout_s=timeout_s)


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
