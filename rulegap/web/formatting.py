"""Định dạng hiển thị dùng chung: một hàm định dạng tiền (F10.4, HLD 2.1), giờ, giá trị trường."""

from __future__ import annotations

from typing import Any

from rulegap.web import texts

MONEY_FIELDS = {"amount", "max_limit", "cap", "threshold"}


def money(value: int | None) -> str:
    """50000000 → "50.000.000 đ"."""
    if value is None:
        return "—"
    return f"{value:,}".replace(",", ".") + " đ"


def hour(value: int | None) -> str:
    """Giờ tuyệt đối từ 00:00 ngày 1 (spec 3.2): 33 → "09:00 ngày 2"."""
    if value is None:
        return "—"
    return f"{value % 24:02d}:00 ngày {value // 24 + 1}"


def field_label(name: str, rule_type: str | None = None) -> str:
    return texts.FIELDS_BY_TYPE.get((rule_type or "", name)) or texts.FIELDS.get(name, name)


def value_label(name: str, value: Any) -> str:
    if value is None:
        return "—"
    if name in MONEY_FIELDS and isinstance(value, int):
        return money(value)
    if isinstance(value, list | tuple):
        return ", ".join(value_label(name, v) for v in value)
    if isinstance(value, str):
        return texts.VALUES.get(value, value)
    return str(value)


def sources(values: Any) -> str:
    """F4.4, F10.3: "danh mục", "AI" hoặc "danh mục, AI"."""
    order = ["catalog", "ai"]
    present = [v for v in order if v in set(values)]
    return ", ".join(texts.SOURCES[v] for v in present) or texts.NONE


def allowed(kind: str, low: int | None, high: int | None) -> str:
    return texts.ALLOWED[kind].format(low=low, high=high)


def journey(outcome: Any) -> str:
    kind = outcome.outcome.value if hasattr(outcome.outcome, "value") else outcome.outcome
    if kind == "held":
        return texts.JOURNEY_HELD.format(n=outcome.delay_hours)
    if kind == "blocked":
        return texts.JOURNEY_BLOCKED.format(k=outcome.blocked_step)
    return texts.JOURNEY_PASSED


def step(action: Any) -> str:
    """Một bước của chuỗi, tên tác nhân và kênh trừu tượng (S3)."""
    kind = action.kind.value if hasattr(action.kind, "value") else action.kind
    channel = action.channel.value if getattr(action, "channel", None) else None
    return texts.STEP_TEXT.get(kind, kind).format(
        amount=money(action.amount),
        recipient=action.recipient or "",
        channel=texts.CHANNELS.get(channel or "", channel or ""),
        new_limit=money(action.new_limit),
        until=hour(action.until_hour),
    )


def combo(items: Any) -> str:
    """Tổ hợp → "R1 phạm vi cộng dồn: từng giao dịch; …"."""
    if not items:
        return "(không có chỗ mơ hồ)"
    return "; ".join(f"{code} {field_label(f)}: {value_label(f, r)}" for code, f, r in items)


def ticks(value: Any) -> str:
    if value == "hourly":
        return texts.HOURLY_TICKS
    return ", ".join(hour(t) for t in value)


def max_steps(value: int | None) -> str:
    return texts.UNLIMITED if value is None else str(value)
