"""DoD 3: ba bộ dữ liệu mẫu trong seed/ (F5.8, F8.5, F8.6, S1, N1.1)."""

import json
import re
import time
from functools import cache
from pathlib import Path

import pytest

from rulegap.domain.baseline import find_gaps
from rulegap.domain.catalog import catalog_points
from rulegap.domain.combos import build_combos
from rulegap.domain.scan import ComboOutcome, scan_combo
from rulegap.domain.schema import DIMENSIONS, UNCLEAR, Origin, RuleSetDoc, RuleStatus
from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.types import DEFAULT_CAPABILITIES, JourneyOutcomeKind

SEED_DIR = Path(__file__).parents[2] / "seed"
SEEDS = sorted(SEED_DIR.glob("sample_*.json"))
KEYS = {"id", "name_vi", "description_vi", "ruleset", "patch"}
PATCH_KEYS = {"sentence_vi", "changes", "targets"}
BRANDS = (
    "vietcombank",
    "vcb",
    "techcombank",
    "bidv",
    "agribank",
    "vietinbank",
    "mb bank",
    "mbbank",
    "acb",
    "vpbank",
    "tpbank",
    "sacombank",
    "momo",
    "zalopay",
    "viettelpay",
    "vnpay",
    "shopeepay",
    "phương nam",
    "hdbank",
    "ocb",
    "vib",
    "shb",
    "seabank",
    "lienvietpostbank",
    "lpbank",
    "nam a bank",
    "eximbank",
)
LIMIT_SECONDS = 90  # N1.1


def _raw(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _apply_patch(ruleset_doc: RuleSetDoc, patch: dict) -> RuleSetDoc:
    """Mã đã có thì thay luật đó, mã mới thì thêm vào; kiểm lại qua RuleSetDoc."""
    changes = [RuleSetDoc.model_validate({"rules": [c]}).rules[0] for c in patch["changes"]]
    by_code = {c.code: c for c in changes}
    kept = [by_code.pop(r.code, r) for r in ruleset_doc.rules]
    merged = [*kept, *by_code.values()]
    return RuleSetDoc.model_validate({"source_text": ruleset_doc.source_text, "rules": merged})


def _scan(doc: RuleSetDoc) -> tuple[tuple[ComboOutcome, ...], float]:
    """Quét đủ mọi tổ hợp; trả kết quả và số giây đã dùng."""
    started = time.perf_counter()
    _, combos, _ = build_combos(catalog_points(doc.rules))
    outcomes = tuple(
        scan_combo(doc.rules, combo, DEFAULT_CAPABILITIES, DEFAULT_D6) for combo in combos
    )
    return outcomes, time.perf_counter() - started


@cache
def _scans(path):
    before = RuleSetDoc.model_validate(_raw(path)["ruleset"])
    return _scan(before), _scan(_apply_patch(before, _raw(path)["patch"]))


def _passed(outcome: ComboOutcome, index: int) -> bool:
    return outcome.journeys[index].outcome == JourneyOutcomeKind.PASSED


def test_dod3_exactly_three_seed_files():
    assert len(SEEDS) == 3


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_dod3_f5_8_seed_file_is_valid(path):
    """F5.8, F5.2: đúng khóa bọc, luật ai/confirmed, trích dẫn nguyên văn, tối đa 64 tổ hợp."""
    raw = _raw(path)
    assert set(raw) == KEYS
    assert set(raw["patch"]) == PATCH_KEYS
    assert raw["id"] == "_".join(path.stem.split("_")[:2])
    doc = RuleSetDoc.model_validate(raw["ruleset"])
    assert doc.source_text
    for rule in doc.rules:
        assert (rule.origin, rule.status) == (Origin.AI, RuleStatus.CONFIRMED)
        assert rule.quote in doc.source_text
    total, _, _ = build_combos(catalog_points(doc.rules))
    assert total <= 64


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_dod3_each_seed_has_a_gap(path):
    """DoD 3: trước khi vá có ít nhất một lỗ hổng."""
    (before, _), _ = _scans(path)
    assert find_gaps(before)


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_f8_5_patch_valid(path):
    """F8.5: bản vá hợp lệ, không còn 'unclear', quote là câu vá, đích trỏ tới luật có thật."""
    raw = _raw(path)
    patch = raw["patch"]
    assert patch["sentence_vi"]
    for change in patch["changes"]:
        assert UNCLEAR not in change.values()
        assert change["origin"] == "patch"
        assert change["status"] == "confirmed"
        assert change["quote"] == patch["sentence_vi"]
    patched = _apply_patch(RuleSetDoc.model_validate(raw["ruleset"]), patch)
    codes = {r.code for r in patched.rules}
    for target in patch["targets"]:
        assert target["rule_code"] in codes
        assert target["reading"] in DIMENSIONS[target["dimension"]][2]


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_f8_1_patch_targets_are_gap_culprits(path):
    """F8.1: mỗi đích của bản vá là thủ phạm (mã luật, điểm mơ hồ, cách hiểu) của một lỗ hổng."""
    (before, _), _ = _scans(path)
    culprits = {c for gap in find_gaps(before) for c in gap.culprits}
    for t in _raw(path)["patch"]["targets"]:
        assert (t["rule_code"], t["dimension"], t["reading"]) in culprits


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_dod3_f8_6_patch_has_tradeoff(path):
    """F8.6: sau vá mức mất tối đa giảm hẳn và có hành trình từ qua thành bị giữ hoặc chặn.

    Tổ hợp sau vá khớp tổ hợp trước vá khi các phần tử còn lại của nó (mã luật, trường,
    cách hiểu) đều có trong tổ hợp trước; so từng cặp khớp, hành trình 1 đến 6.
    """
    (before, _), (after, _) = _scans(path)
    assert max(o.search.loss for o in after) < max(o.search.loss for o in before)
    worse = any(
        _passed(old, i) and not _passed(new, i)
        for new in after
        for old in before
        if set(new.combo) <= set(old.combo)
        for i in range(6)
    )
    assert worse


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_s1_no_real_bank_names(path):
    """S1: văn bản, tên, mô tả không có tên ngân hàng hay ví thật."""
    raw = _raw(path)
    text = " ".join(
        [raw["ruleset"].get("source_text") or "", raw["name_vi"], raw["description_vi"]]
    ).lower()
    assert [b for b in BRANDS if re.search(rf"\b{re.escape(b)}\b", text)] == []


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_n1_1_each_seed_scan_within_90_seconds(path):
    """N1.1: quét một ca mẫu, trước vá và sau vá, mỗi lần không quá 90 giây."""
    (_, before_s), (_, after_s) = _scans(path)
    assert before_s <= LIMIT_SECONDS
    assert after_s <= LIMIT_SECONDS
