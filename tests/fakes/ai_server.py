"""Nhà cung cấp AI giả: máy chủ HTTP thật theo giao thức chat completions (architecture 12).

Cùng đường dẫn và dạng `response_format` như điểm cuối Gemini tương thích OpenAI, nên mã
dưới test đi qua đúng httpx và adapter thật, không vá gì (CONVENTION 3.2).
"""

from __future__ import annotations

import json
import threading
import time
from collections import deque
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

PATH = "/v1beta/openai/chat/completions"


@dataclass
class Reply:
    content: str | None = None  # nội dung message trả về
    status: int = 200
    delay: float = 0.0  # giây; dùng để thử timeout
    prompt_tokens: int = 100
    completion_tokens: int = 50

    @classmethod
    def json(cls, data: Any, **kw: Any) -> Reply:
        return cls(content=json.dumps(data, ensure_ascii=False), **kw)


class FakeAiServer:
    def __init__(self) -> None:
        self.replies: deque[Reply] = deque()
        self.requests: list[dict[str, Any]] = []
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 (tên do http.server đặt)
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length) or b"{}")
                server.requests.append({"path": self.path, "body": body})
                reply = server.replies.popleft() if server.replies else Reply(status=500)
                time.sleep(reply.delay)
                if self.path != PATH:
                    reply = Reply(status=404)
                self._send(reply)

            def _send(self, reply: Reply) -> None:
                payload = {
                    "choices": [{"message": {"role": "assistant", "content": reply.content}}],
                    "usage": {
                        "prompt_tokens": reply.prompt_tokens,
                        "completion_tokens": reply.completion_tokens,
                        "total_tokens": reply.prompt_tokens + reply.completion_tokens,
                    },
                }
                data = json.dumps(payload).encode() if reply.status == 200 else b"{}"
                try:
                    self.send_response(reply.status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # máy khách đã bỏ đi vì timeout

            def log_message(self, *args: Any) -> None:
                pass

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}/v1beta/openai/"

    def push(self, *replies: Reply) -> None:
        self.replies.extend(replies)

    def start(self) -> FakeAiServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
