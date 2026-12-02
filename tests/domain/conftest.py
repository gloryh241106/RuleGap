"""Dữ liệu dùng chung cho test domain (CONVENTION 3.2)."""

import json
from pathlib import Path

import pytest

from rulegap.domain.schema import RuleSetDoc

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"


@pytest.fixture
def rules_50m():
    doc = RuleSetDoc.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    return doc.rules
