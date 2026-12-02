"""tim_kiem (HLD 4.3, 4.4). Người giữ: Hoàng."""

from rulegap.engine.config import ScanConfig
from rulegap.engine.types import Capability, ConcreteRuleSet, SearchResult


def search(
    rules: ConcreteRuleSet, capabilities: frozenset[Capability], config: ScanConfig
) -> SearchResult:
    raise NotImplementedError
