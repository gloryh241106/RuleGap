"""Mọi phụ thuộc của use case gom một chỗ; tạo một lần lúc khởi động (app/bootstrap.py).

Hai chỗ có vào/ra bên ngoài được truyền vào để test dùng đồ giả (CONVENTION 2.2, chữ D):
nhà cung cấp AI (trong gateway) và đồng hồ (`now`, `monotonic`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from rulegap.access.ip_limit import IpRateLimiter
from rulegap.ai.gateway import AiGateway
from rulegap.app.engine_port import EnginePort
from rulegap.app.runner import Runner
from rulegap.engine.config import DEFAULT_D6, ScanConfig
from rulegap.settings import EngineMode, Settings
from rulegap.storage.db import Database


@dataclass(frozen=True)
class AppContext:
    settings: Settings
    db: Database
    engine: EnginePort
    gateway: AiGateway
    runner: Runner
    ip_limiter: IpRateLimiter
    now: Callable[[], datetime]
    monotonic: Callable[[], float]

    @property
    def engine_version(self) -> str:
        """Phần của khóa lần chạy. Đồ giả có phiên bản riêng: kết quả giả không bao giờ được
        dùng lại như kết quả thật (X6, N2.3)."""
        version = self.settings.engine_version
        return version if self.engine.mode == EngineMode.REAL else f"fake:{version}"

    @property
    def default_config(self) -> ScanConfig:
        """D6 mặc định; số người nhận tối đa có thể hạ về 5 theo D6 (spec 3.6)."""
        return replace(DEFAULT_D6, max_recipients=self.settings.d6_max_recipients)
