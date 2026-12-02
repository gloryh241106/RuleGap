"""phat_lai (HLD 4.4, F7, F9). Người giữ: Hoàng."""

from rulegap.engine.config import ScanConfig
from rulegap.engine.types import Capability, ConcreteRuleSet, StepDetail, Steps


def replay(
    rules: ConcreteRuleSet,
    capabilities: frozenset[Capability],
    config: ScanConfig,
    steps: Steps,
) -> tuple[StepDetail, ...]:
    raise NotImplementedError
