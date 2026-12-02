"""mo_phong: sáu hành trình khách thật D7 (spec 3.8, HLD 4.3). Người giữ: Hoàng."""

from rulegap.engine.types import ConcreteRuleSet, JourneyOutcome

JOURNEY_SET_VERSION = "D7-v1"  # đổi khi sửa sáu hành trình; là một phần khóa lần chạy


def simulate(rules: ConcreteRuleSet, journey_no: int) -> JourneyOutcome:
    raise NotImplementedError
