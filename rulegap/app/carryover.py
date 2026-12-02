"""Áp tổ hợp cũ lên phiên bản mới (HLD 3.4) và mang chỗ AI sang phiên bản mới (HLD 3.5).

shortcut: HLD xếp hai việc này vào Lõi miền (combos, merge, phần của Hoàng) nhưng hợp đồng
5.2 chưa có chữ ký cho chúng. Chúng nằm tạm ở đây, thuần và có test; khi Hoàng thêm vào
domain thì chuyển sang EnginePort.
"""

from __future__ import annotations

from collections.abc import Sequence

from rulegap.domain.schema import AmbiguityPoint, AmbiguitySource, Combo, RuleDoc


def _value(rules: dict[str, RuleDoc], code: str, field: str) -> object:
    rule = rules.get(code)
    return getattr(rule, field, None) if rule is not None else None


def _unchanged(old: dict[str, RuleDoc], new: dict[str, RuleDoc], code: str, field: str) -> bool:
    if code not in old or code not in new or old[code].type != new[code].type:
        return False
    return _value(old, code, field) == _value(new, code, field)


def map_combo(combo: Combo, old_rules: Sequence[RuleDoc], new_rules: Sequence[RuleDoc]) -> Combo:
    """Giữ cách hiểu cũ cho trường mà phiên bản mới không đổi giá trị (kể cả *chưa rõ*);
    trường đã đổi thì dùng giá trị mới, tức bỏ phần tử đó khỏi tổ hợp."""
    old = {r.code: r for r in old_rules}
    new = {r.code: r for r in new_rules}
    return tuple(item for item in combo if _unchanged(old, new, item[0], item[1]))


def carry_ai_points(
    points: Sequence[AmbiguityPoint],
    old_rules: Sequence[RuleDoc],
    new_rules: Sequence[RuleDoc],
) -> tuple[AmbiguityPoint, ...]:
    """Chỗ nguồn AI sang phiên bản mới cùng lựa chọn của người dùng khi trường nó trỏ tới
    không đổi giá trị; không gọi lại AI. Chỉ phần nguồn AI được mang; phần danh mục sẽ được
    danh mục tính lại trên phiên bản mới."""
    old = {r.code: r for r in old_rules}
    new = {r.code: r for r in new_rules}
    carried = []
    for point in points:
        if AmbiguitySource.AI not in point.sources:
            continue
        if _unchanged(old, new, point.rule_code, point.field):
            carried.append(point.model_copy(update={"sources": frozenset({AmbiguitySource.AI})}))
    return tuple(carried)
