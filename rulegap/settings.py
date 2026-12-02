"""Cấu hình đọc từ biến môi trường (architecture 2, 8.1; CONVENTION 2.3).

Khóa và bí mật chỉ đọc ở đây (S5). Hằng số cấu hình (trần chi, lượt AI, giới hạn IP)
cũng ở đây; hằng số máy dò ở engine/config.py.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Mapping
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class EngineMode(StrEnum):
    """Máy dò thật hay đồ giả của phía sản phẩm (CONVENTION 5.3).

    Bước ghép chỉ là đặt ENGINE_MODE=real. Mặc định là real để bản triển khai không bao giờ
    âm thầm hiện số giả (X6); máy dev đặt fake trong .env khi máy dò chưa xong.
    """

    REAL = "real"
    FAKE = "fake"


class AiTaskConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    max_tokens: int = Field(gt=0)  # số token đầu ra tối đa, kể cả token suy luận
    reasoning_effort: str


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    # Lưu trữ
    database_path: str = "rulegap.db"
    seed_dir: str = "seed"

    # Phiên đăng nhập (architecture 8.2)
    session_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    cookie_secure: bool = True
    session_max_age_seconds: int = 7 * 24 * 3600

    # Tài khoản
    team_usernames: frozenset[str] = frozenset()
    shared_username: str | None = None
    shared_password: str | None = None

    # AI (architecture 2, T4)
    gemini_api_key: str | None = None
    ai_model: str = "gemini-3.8-flash"
    ai_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    ai_timeout_seconds: float = 60.0  # N1.2
    ai_tasks: dict[str, AiTaskConfig] = {
        "extract_rules": AiTaskConfig(max_tokens=8192, reasoning_effort="low"),
        "find_ambiguities": AiTaskConfig(max_tokens=4096, reasoning_effort="medium"),
        "propose_patches": AiTaskConfig(max_tokens=4096, reasoning_effort="medium"),
    }

    # Lượt và trần chi (N9.2, N9.5). Giá tính theo micro-USD mỗi triệu token để giữ số nguyên:
    # 0,75 và 3,75 micro-USD mỗi token (architecture 2).
    quota_normal: int = 20
    quota_shared: int = 100
    spend_cap_micro_usd: int = 10_000_000
    price_input_per_mtok: int = 750_000
    price_output_per_mtok: int = 3_750_000

    # Giới hạn IP (N9.3, architecture 8.3)
    ip_limit: int = 20
    ip_window_seconds: float = 60.0

    # Đầu vào (F1.3)
    max_text_chars: int = 5000

    # Bộ chạy (architecture 4.3, 7.4)
    engine_mode: EngineMode = EngineMode.REAL
    engine_version: str = "dev"
    # D6: hạ 6 → 5 người nhận khi đo được quá 90 giây (N1.1). Báo cáo hiện giá trị đã dùng.
    d6_max_recipients: int = Field(default=6, ge=5, le=6)
    pool_workers: int = 2
    run_timeout_seconds: float = 120.0

    def is_team(self, username: str) -> bool:
        return username in self.team_usernames

    def is_shared(self, username: str) -> bool:
        return self.shared_username is not None and username == self.shared_username

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        values: dict[str, object] = {}
        plain = {
            "DATABASE_PATH": "database_path",
            "SEED_DIR": "seed_dir",
            "SESSION_SECRET": "session_secret",
            "SHARED_USERNAME": "shared_username",
            "SHARED_PASSWORD": "shared_password",
            "GEMINI_API_KEY": "gemini_api_key",
            "AI_MODEL": "ai_model",
            "AI_BASE_URL": "ai_base_url",
            "ENGINE_MODE": "engine_mode",
            "ENGINE_VERSION": "engine_version",
        }
        for key, name in plain.items():
            if env.get(key):
                values[name] = env[key]
        if "COOKIE_SECURE" in env:
            values["cookie_secure"] = env["COOKIE_SECURE"].strip().lower() in {"1", "true", "yes"}
        if env.get("D6_MAX_RECIPIENTS"):
            values["d6_max_recipients"] = int(env["D6_MAX_RECIPIENTS"])
        if "SPEND_CAP_MICRO_USD" in env:
            values["spend_cap_micro_usd"] = int(env["SPEND_CAP_MICRO_USD"])
        if env.get("TEAM_USERNAMES"):
            names = (n.strip() for n in env["TEAM_USERNAMES"].split(","))
            values["team_usernames"] = frozenset(n for n in names if n)
        return cls.model_validate(values)
