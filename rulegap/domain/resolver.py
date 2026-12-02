"""T5.5: bộ luật + tổ hợp → bộ luật cụ thể cho máy dò. Người giữ: Hoàng."""

from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from rulegap.domain.schema import (
    UNCLEAR,
    ChRuleDoc,
    Combo,
    DhRuleDoc,
    HmRuleDoc,
    NqRuleDoc,
    RuleDoc,
    XtRuleDoc,
)
from rulegap.engine.rules import rule_code_key
from rulegap.engine.types import (
    ChRule,
    ConcreteRule,
    ConcreteRuleSet,
    DhRule,
    HmRule,
    NqRule,
    Scope,
    XtRule,
)

# DhRule.delay_hours là int bắt buộc nhưng chỉ có nghĩa khi mode là DELAYED; khi NOW dùng
# giá trị nhỏ nhất hợp lệ (1–72). Máy dò bỏ qua delay_hours khi mode là NOW.
DH_NOW_DELAY_HOURS = 1


class UnresolvedRuleError(ValueError):
    """Luật còn trường *chưa rõ* hoặc còn thiếu sau khi thay cách hiểu (HLD B5)."""


def _hm(d: HmRuleDoc) -> HmRule:
    return HmRule(
        code=d.code,
        amount=d.amount,
        comparison=d.comparison,
        scope=d.scope,
        window_hours=d.window_hours,
        window_kind=d.window_kind,
        channels=d.channels,
        applies_to=d.applies_to,
    )


def _dh(d: DhRuleDoc) -> DhRule:
    delay = d.delay_hours if d.delay_hours is not None else DH_NOW_DELAY_HOURS
    return DhRule(code=d.code, max_limit=d.max_limit, mode=d.mode, delay_hours=delay)


_CONVERTERS: dict[type, Callable[[Any], ConcreteRule]] = {
    HmRuleDoc: _hm,
    NqRuleDoc: lambda d: NqRule(code=d.code, known_def=d.known_def),
    DhRuleDoc: _dh,
    ChRuleDoc: lambda d: ChRule(
        code=d.code,
        trigger=d.trigger,
        hours=d.hours,
        mode=d.mode,
        cap=d.cap,
        channels=d.channels,
    ),
    XtRuleDoc: lambda d: XtRule(
        code=d.code, condition=d.condition, threshold=d.threshold, methods=d.methods
    ),
}


def _apply(rule: RuleDoc, combo: Combo) -> RuleDoc:
    # Ghi đè cả trường đã cụ thể: điểm mơ hồ của AI có thể mở lại trường đó (HLD 5.3).
    update = {field: reading for code, field, reading in combo if code == rule.code}
    unknown = [f for f in update if f not in type(rule).model_fields]
    if unknown:
        raise UnresolvedRuleError(f"{rule.code}: loại {rule.type} không có trường {unknown}")
    if isinstance(rule, HmRuleDoc) and update.get("scope", rule.scope) == Scope.PER_TX:
        update |= {"window_hours": None, "window_kind": None}  # từng giao dịch thì bỏ cửa sổ
    try:
        # Dựng lại qua validator để cách hiểu sai giá trị hoặc sai ràng buộc bị chặn ở đây.
        return type(rule).model_validate(rule.model_dump() | update)
    except ValidationError as err:
        raise UnresolvedRuleError(f"{rule.code}: combo làm luật không hợp lệ: {err}") from err


def _check_resolved(rule: RuleDoc) -> None:
    unclear = [name for name in type(rule).model_fields if getattr(rule, name) == UNCLEAR]
    missing = rule.missing_fields()
    if unclear or missing:
        raise UnresolvedRuleError(f"{rule.code}: chưa rõ {unclear}, còn thiếu {list(missing)}")


def resolve(rules: tuple[RuleDoc, ...], combo: Combo) -> ConcreteRuleSet:
    """Thay trường theo combo rồi đổi sang luật cụ thể, sắp theo mã luật (Q24.12).

    Không lọc theo status: người gọi chọn luật đã xác nhận trước.
    """
    known = {r.code for r in rules}
    stray = sorted({code for code, _, _ in combo} - known)
    if stray:
        raise UnresolvedRuleError(f"combo nhắc tới luật không có trong bộ luật: {stray}")
    resolved = []
    for rule in rules:
        applied = _apply(rule, combo)
        _check_resolved(applied)
        resolved.append(_CONVERTERS[type(applied)](applied))
    return tuple(sorted(resolved, key=lambda r: rule_code_key(r.code)))
