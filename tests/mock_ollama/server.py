"""Stdlib stand-in for Ollama, used by the test Compose stack."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 11434

ANALYSIS = {
    "parsing_clarity_score": 85,
    "keyword_match_score": 80,
    "formatting_safety_score": 90,
    "overall_score": 85,
    "weighted_overall_score": 84,
    "top_missing_keywords": ["Kubernetes", "GraphQL"],
    "technical_questions": ["Explain React lifecycles.", "Node.js event loop?"],
    "cultural_questions": ["Team conflict resolution?"],
    "summary": "This is a mock analysis for testing purposes.",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/api/tags":
            self._send(
                200,
                {
                    "models": [
                        {"name": "gemma3:latest", "model": "gemma3:latest"},
                        {"name": "qwen3:latest", "model": "qwen3:latest"},
                        {"name": "gemma3:cloud", "model": "gemma3:cloud", "remote_host": "ollama.com"},
                    ]
                },
            )
            return
        self._send(404, {"error": "Not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        if self.path == "/api/generate":
            narrative = "- Parsing clarity: the resume is readable."
            self._send(200, {"response": json.dumps(ANALYSIS) + "\n" + narrative, "done": True})
            return
        if self.path == "/api/pull":
            body = b'{"status":"pulling"}\n{"status":"success"}\n'
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._send(404, {"error": "Not found"})

    def do_DELETE(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        if self.path == "/api/delete":
            self._send(200, {"status": "success"})
            return
        self._send(404, {"error": "Not found"})

    def log_message(self, format: str, *args) -> None:
        print(f"Mock Ollama: {self.address_string()} {format % args}")

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Mock Ollama running on port {PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
