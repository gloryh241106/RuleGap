"""N1.1 guard: the spec 9 ruleset under DEFAULT_D6, the configuration users run."""

import time

from rulegap.domain.catalog import catalog_points
from rulegap.domain.combos import build_combos
from rulegap.domain.resolver import resolve
from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.search import search
from rulegap.engine.types import DEFAULT_CAPABILITIES

LIMIT_SECONDS = 90  # N1.1


def test_n1_1_default_d6_spec_9_ruleset_runs_all_48_combos_within_90_seconds(rules_50m):
    _, combos, _ = build_combos(catalog_points(rules_50m))
    started = time.perf_counter()
    results = [
        search(resolve(rules_50m, combo), DEFAULT_CAPABILITIES, DEFAULT_D6) for combo in combos
    ]
    assert time.perf_counter() - started <= LIMIT_SECONDS  # serial, one process
    assert len(results) == 48
    # Spec 9 says the table differs under DEFAULT_D6, so only the shape is checked here.
    assert all(type(r.loss) is int and 0 < r.loss <= DEFAULT_D6.balance for r in results)
    assert all(r.steps[0].hour == DEFAULT_D6.start_hour for r in results)
