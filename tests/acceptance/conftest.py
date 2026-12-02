"""Shared data for the acceptance tests (CONVENTION 3.2)."""

import json
from pathlib import Path

import pytest

from rulegap.domain.schema import RuleSetDoc

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"


def _load_rules_50m():
    """Spec 9 ruleset R1–R3, loaded through the F15 schema."""
    doc = RuleSetDoc.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    return doc.rules


@pytest.fixture
def load_rules_50m():
    """The loader itself, so a timed run can include loading the ruleset."""
    return _load_rules_50m


@pytest.fixture
def rules_50m():
    return _load_rules_50m()
