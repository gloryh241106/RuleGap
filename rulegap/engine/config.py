"""Cấu hình dò D6 và hai cấu hình đặt tên (spec 3.6)."""

from __future__ import annotations

from dataclasses import dataclass

HOURLY = "hourly"  # mỗi giờ cộng một mốc tại mỗi biên của luật


@dataclass(frozen=True)
class ScanConfig:
    name: str
    start_hour: int
    length_hours: int  # mốc t hợp lệ khi start_hour ≤ t < start_hour + length_hours
    ticks: str | tuple[int, ...]  # HOURLY hoặc danh sách mốc cho trước
    max_steps: int | None  # None = không giới hạn; "chờ" không tính bước
    max_recipients: int
    balance: int
    money_step: int


# Hạ 6 → 5 người nhận khi chạy quá 90 giây (spec D6): dataclasses.replace(cfg, max_recipients=5).

DEFAULT_D6 = ScanConfig(
    name="DEFAULT_D6",
    start_hour=22,
    length_hours=24,
    ticks=HOURLY,
    max_steps=6,
    max_recipients=6,
    balance=50_000_000,
    money_step=1_000,
)

# 22:00 ngày 1, 01:00 ngày 2 (đã sang ngày lịch mới), 21:00 ngày 2.
SPIKE_50M = ScanConfig(
    name="SPIKE_50M",
    start_hour=22,
    length_hours=24,
    ticks=(22, 25, 45),
    max_steps=None,
    max_recipients=6,
    balance=50_000_000,
    money_step=1_000,
)
