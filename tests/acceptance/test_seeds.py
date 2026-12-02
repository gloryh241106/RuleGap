"""DoD 3: ba bộ dữ liệu mẫu trong seed/ (F5.8, F8.5, F8.6, S1, N1.1)."""

import json
import re
import time
from functools import cache
from pathlib import Path

import pytest

from rulegap.app.samples import read_samples
from rulegap.domain.baseline import find_gaps
from rulegap.domain.catalog import catalog_points
from rulegap.domain.combos import build_combos
from rulegap.domain.scan import ComboOutcome, scan_combo
from rulegap.domain.schema import UNCLEAR, Origin, RuleSetDoc, RuleStatus
from rulegap.engine.config import DEFAULT_D6
from rulegap.engine.types import DEFAULT_CAPABILITIES, JourneyOutcomeKind

SEED_DIR = Path(__file__).parents[2] / "seed"
SEEDS = sorted(SEED_DIR.glob("sample_*.json"))
KEYS = {"key", "title", "description_vi", "source_text", "rules", "patch"}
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


def _ruleset(raw: dict) -> RuleSetDoc:
    return RuleSetDoc.model_validate({"source_text": raw["source_text"], "rules": raw["rules"]})


def _apply_patch(ruleset_doc: RuleSetDoc, patch: dict) -> RuleSetDoc:
    """Mã đã có thì thay luật đó, mã mới thì thêm vào; kiểm lại qua RuleSetDoc."""
    changes = [RuleSetDoc.model_validate({"rules": [c["rule"]]}).rules[0] for c in patch["changes"]]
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
    before = _ruleset(_raw(path))
    return _scan(before), _scan(_apply_patch(before, _raw(path)["patch"]))


def _passed(outcome: ComboOutcome, index: int) -> bool:
    return outcome.journeys[index].outcome == JourneyOutcomeKind.PASSED


def test_dod3_exactly_three_seed_files():
    assert len(SEEDS) == 3


def test_dod3_startup_loader_reads_all_seeds():
    """DoD 3: bộ nạp lúc khởi động (app.samples) đọc được cả ba tệp, kể cả kiểm bản vá."""
    assert sorted(d.key for d in read_samples(str(SEED_DIR))) == sorted(
        _raw(p)["key"] for p in SEEDS
    )


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_dod3_f5_8_seed_file_is_valid(path):
    """F5.8, F5.2: đúng khóa bọc, luật ai/confirmed, trích dẫn nguyên văn, tối đa 64 tổ hợp."""
    raw = _raw(path)
    assert set(raw) == KEYS
    assert set(raw["patch"]) == PATCH_KEYS
    assert raw["key"] == "-".join(path.stem.split("_")[:2])
    doc = _ruleset(raw)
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
    base_codes = {r["code"] for r in raw["rules"]}
    for change in patch["changes"]:
        rule = change["rule"]
        assert change["op"] == ("modify" if rule["code"] in base_codes else "add")
        assert UNCLEAR not in rule.values()
        assert rule["origin"] == "patch"
        assert rule["status"] == "confirmed"
        assert rule["quote"] == patch["sentence_vi"]
    _apply_patch(_ruleset(raw), patch)  # kiểm lại qua RuleSetDoc


def _resolved_items(raw: dict, combo: tuple) -> list:
    """Phần tử (mã luật, trường, cách hiểu) của tổ hợp mà bản vá giải: luật bị vá, trường
    trước vá là 'unclear', và cách hiểu trong tổ hợp khác giá trị cụ thể của bản vá."""
    before = {r["code"]: r for r in raw["rules"]}
    patched = {c["rule"]["code"]: c["rule"] for c in raw["patch"]["changes"]}
    return [
        (code, field, reading)
        for code, field, reading in combo
        if code in patched
        and before[code].get(field) == UNCLEAR
        and reading != patched[code].get(field)
    ]


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_f8_1_patch_targets_are_gaps(path):
    """F8.1: mỗi đích của bản vá là chỉ số tổ hợp (cùng thứ tự với lần chạy mặc định của
    ứng dụng) của một lỗ hổng trước khi vá, và tổ hợp đó có một cách hiểu mà bản vá giải."""
    raw = _raw(path)
    (before, _), _ = _scans(path)
    targets = raw["patch"]["targets"]
    assert targets
    gaps = {gap.combo_index for gap in find_gaps(before)}
    _, combos, _ = build_combos(catalog_points(_ruleset(raw).rules))
    for index in targets:
        assert index in gaps, f"đích {index} không phải lỗ hổng trước vá"
        assert _resolved_items(raw, combos[index]), f"bản vá không giải gì ở tổ hợp {index}"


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
    text = " ".join([raw["source_text"], raw["title"], raw["description_vi"]]).lower()
    assert [b for b in BRANDS if re.search(rf"\b{re.escape(b)}\b", text)] == []


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_n1_1_each_seed_scan_within_90_seconds(path):
    """N1.1: quét một ca mẫu, trước vá và sau vá, mỗi lần không quá 90 giây."""
    (_, before_s), (_, after_s) = _scans(path)
    assert before_s <= LIMIT_SECONDS
    assert after_s <= LIMIT_SECONDS
