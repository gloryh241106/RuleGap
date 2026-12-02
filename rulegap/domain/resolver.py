"""T5.5: bộ luật + tổ hợp → bộ luật cụ thể cho máy dò. Người giữ: Hoàng."""

from rulegap.domain.schema import Combo, RuleDoc
from rulegap.engine.types import ConcreteRuleSet


def resolve(rules: tuple[RuleDoc, ...], combo: Combo) -> ConcreteRuleSet:
    raise NotImplementedError
