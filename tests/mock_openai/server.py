"""Stdlib stand-in for an OpenAI-compatible chat API, used by the test Compose stack."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8000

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
        if self.path == "/v1/models":
            self._send(200, {"object": "list", "data": [{"id": "mock-compat"}]})
            return
        self._send(404, {"error": "Not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        if self.path == "/v1/chat/completions":
            narrative = "- Parsing clarity: the resume is readable."
            content = json.dumps(ANALYSIS) + "\n" + narrative
            self._send(
                200,
                {
                    "id": "chatcmpl-mock",
                    "object": "chat.completion",
                    "model": "mock-compat",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": content},
                            "finish_reason": "stop",
                        }
                    ],
                },
            )
            return
        self._send(404, {"error": "Not found"})

    def log_message(self, format: str, *args) -> None:
        print(f"Mock OpenAI: {self.address_string()} {format % args}")

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Mock OpenAI running on port {PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
