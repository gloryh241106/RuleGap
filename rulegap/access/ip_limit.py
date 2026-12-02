"""Giới hạn theo địa chỉ IP: cửa sổ trượt trong bộ nhớ tiến trình web (N9.3, architecture 8.3).

Giờ truyền vào (`now`, giây đơn điệu) để test không phải vá đồng hồ (CONVENTION 2.2, chữ D).
"""

from __future__ import annotations

from collections import deque


class RateLimited(Exception):
    pass


class IpRateLimiter:
    def __init__(self, limit: int, window_seconds: float):
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}

    def check(self, ip: str, now: float) -> None:
        """Tính một thao tác; thao tác thứ limit + 1 trong cửa sổ bị từ chối và không tính."""
        hits = self._hits.setdefault(ip, deque())
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            raise RateLimited(ip)
        hits.append(now)
        self._prune(now)

    def _prune(self, now: float) -> None:
        # Giữ bộ nhớ có hạn khi có nhiều IP: bỏ IP không còn thao tác nào trong cửa sổ.
        if len(self._hits) < 1024:
            return
        stale = [ip for ip, hits in self._hits.items() if not hits or hits[-1] <= now - self.window]
        for ip in stale:
            del self._hits[ip]
