"""Luồng dán luật, vá, nạp bộ luật đội (HLD 8.2, 8.3, 8.5; F1–F4, F8, F9, F15; N9.4)."""

import json
from pathlib import Path

import pytest

from rulegap.access import accounts, usage
from rulegap.app import detail, drafts, extract, importing, patches, report, runs, versions
from rulegap.app.errors import (
    EmptySelection,
    EmptyText,
    ImportInvalid,
    IncompleteRule,
    NoGaps,
    NotFound,
    TextTooLong,
    UnconfirmedRules,
)
from rulegap.domain.schema import RuleStatus
from rulegap.storage.repos import ai as ai_repo
from rulegap.storage.repos import rulesets
from tests.app.conftest import run_app
from tests.conftest import NOW
from tests.fakes.ai_server import Reply

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"
TEXT = (
    "Giao dịch tới người nhận mới phải dưới 10 triệu đồng trong 24 giờ. "
    "Khách có thể nâng hạn mức. Ví không cho giao dịch từ nước ngoài. Gọi 0912 345 678."
)
NULLS = dict.fromkeys(
    [
        "amount_text", "comparison", "comparison_quote", "scope", "scope_quote",
        "window_hours", "window_kind", "window_kind_quote", "channels", "channels_quote",
        "applies_to", "known_def", "known_def_quote", "mode", "mode_quote", "delay_hours",
        "trigger", "hours", "condition", "methods",
    ]
)  # fmt: skip
EXTRACTION = {
    "rules": [
        NULLS
        | {
            "type": "HM",
            "quote": "Giao dịch tới người nhận mới phải dưới 10 triệu đồng trong 24 giờ.",
            "amount_text": "10 triệu đồng",
            "comparison": "lt",
            "comparison_quote": "dưới",
            "scope": "unclear",
            "window_hours": 24,
            "window_kind": "unclear",
            "channels": "unclear",
            "applies_to": "new_recipients",
        },
        NULLS | {"type": "DH", "quote": "Khách có thể nâng hạn mức.", "mode": "unclear"},
    ],
    "unrepresentable": [{"quote": "Ví không cho giao dịch từ nước ngoài.", "reason": "vị trí"}],
    "not_rule": ["Gọi [đã che]."],
}


def user(ctx, name="alice"):
    return accounts.register(ctx.db, ctx.settings, name, f"matkhau-{name}", NOW)


def import_fixture(ctx, team=None) -> int:
    """Nạp bộ luật ví dụ 50 triệu bằng F15 rồi xác nhận mọi luật; trả id phiên bản."""
    team = team or user(ctx, "doi")
    draft_id = importing.import_ruleset(ctx, team, FIXTURE.read_text(encoding="utf-8"))
    for rule in drafts.view_draft(ctx, team, draft_id).rules:
        drafts.set_rule_status(ctx, team, draft_id, rule.code, RuleStatus.CONFIRMED)
    return drafts.confirm_rules(ctx, team, draft_id)


# --- F1, F2 -----------------------------------------------------------------------------


def test_f1_2_and_f1_3_text_is_checked_before_any_ai_call(ctx, fake_ai):
    with pytest.raises(EmptyText):
        extract.preview(ctx, "   \n ")
    with pytest.raises(TextTooLong):
        extract.preview(ctx, "a" * 5001)
    assert fake_ai.requests == []


def test_f2_11_preview_masks_without_saving(ctx):
    assert extract.preview(ctx, TEXT).endswith("Gọi [đã che].")


def test_paste_flow_from_text_to_report_and_patch(ctx, fake_ai):
    fake_ai.push(Reply.json(EXTRACTION))

    async def body(ctx):
        alice = user(ctx)
        draft_id = await extract.extract_rules(ctx, alice, TEXT)
        view = drafts.view_draft(ctx, alice, draft_id)
        assert [r.code for r in view.rules] == ["R1", "R2", "R3"]  # R3: NQ ngầm định
        assert view.rules[0].label == "ai_suggested"
        assert view.rules[1].problems == ("max_limit", "delay_hours")
        assert [s.text for s in view.unrepresentable] == ["Ví không cho giao dịch từ nước ngoài."]
        with pytest.raises(IncompleteRule):
            drafts.set_rule_status(ctx, alice, draft_id, "R2", RuleStatus.CONFIRMED)
        drafts.edit_rule(ctx, alice, draft_id, "R2", {"delay_hours": "24", "max_limit": "1 tỷ"})
        assert drafts.view_draft(ctx, alice, draft_id).rules[1].label == "manual_edit"
        with pytest.raises(UnconfirmedRules):
            drafts.confirm_rules(ctx, alice, draft_id)
        for code in ("R1", "R2", "R3"):
            drafts.set_rule_status(ctx, alice, draft_id, code, RuleStatus.CONFIRMED)
        version_id = drafts.confirm_rules(ctx, alice, draft_id)
        page = versions.view_version(ctx, alice, version_id)
        assert page.combo_total == 48  # danh mục chạy ngay khi xác nhận (F4.1)

        points = [
            _point("R1", "CD1", "trong 24 giờ", "n"),
            _point("R1", "other", "Khách có thể nâng hạn mức.", "x"),
        ]
        fake_ai.push(Reply.json({"points": points}))
        outcome = await versions.find_ambiguities(ctx, alice, version_id)
        assert outcome.ai == "ok"
        page = versions.view_version(ctx, alice, version_id)
        cd1 = next(p for p in page.points if p.dimension == "CD1")
        assert cd1.sources == ("ai", "catalog")  # F4.4
        assert page.out_of_model == (("Khách có thể nâng hạn mức.", "x"),)
        selections = {p.id: list(p.selected) for p in page.points}
        selections[cd1.id] = ["per_tx"]
        versions.choose_readings(ctx, alice, version_id, selections)
        assert versions.view_version(ctx, alice, version_id).combo_total == 16

        run_id = runs.start_run(ctx, alice, version_id)
        await ctx.runner.wait_idle()
        before = report.view_report(ctx, alice, run_id)
        assert before.gaps and before.compare is None
        assert before.unchecked.out_of_model == (("Khách có thể nâng hạn mức.", "x"),)
        step = detail.view_detail(ctx, alice, run_id, before.gaps[0].combo_index)
        assert step.steps[-1].balance_after == 50_000_000 - before.gaps[0].loss  # F7.1

        fake_ai.push(Reply.json({"patches": [_patch()]}))
        proposed = await patches.propose_patches(ctx, alice, run_id)
        assert (proposed.created, proposed.rejected) == (1, 0)
        (patch,) = report.view_report(ctx, alice, run_id).patches
        after_id = patches.confirm_patch(ctx, alice, patch.id, run_id, {(0, "delay_hours"): "48"})
        await ctx.runner.wait_idle()
        return (
            before,
            report.view_report(ctx, alice, run_id),
            report.view_report(ctx, alice, after_id),
        )

    before, again, after = run_app(ctx, body)
    assert again.compare is not None and again.compare.after_status == "done"
    assert after.version_origin == "patch" and after.compare is not None
    assert len(after.compare.rows) == before.scanned  # cùng tổ hợp cũ (HLD 3.4)
    assert after.compare.regression is not None  # F9.2
    assert after.patches == ()
    assert again.patches[0].status == "confirmed"


def _point(code: str, dimension: str, quote: str, note: str) -> dict:
    return {"rule_code": code, "dimension": dimension, "quote": quote, "note": note}


def _patch() -> dict:
    rule = dict.fromkeys(
        [
            "amount", "comparison", "scope", "window_hours", "window_kind", "channels",
            "applies_to", "known_def", "max_limit", "mode", "delay_hours", "trigger", "hours",
            "cap", "condition", "threshold", "methods",
        ]
    )  # fmt: skip
    rule |= {"code": "R2", "type": "DH", "max_limit": 1_000_000_000, "mode": "delayed",
             "delay_hours": 24}  # fmt: skip
    return {"sentence_vi": "Hạn mức nâng có hiệu lực sau 24 giờ.", "targets": [0],
            "changes": [{"op": "modify", "rule": rule}]}  # fmt: skip


def test_f2_3_zero_rules_still_counts_quota(ctx, fake_ai):
    fake_ai.push(Reply.json({"rules": [], "unrepresentable": [], "not_rule": []}))

    async def body(ctx):
        alice = user(ctx)
        draft_id = await extract.extract_rules(ctx, alice, "Xin chào quý khách.")
        view = drafts.view_draft(ctx, alice, draft_id)
        with ctx.db.session() as s:
            used = ai_repo.quota_row(s, alice.account_id, usage.vn_day(ctx.now())).used
        return view, used

    view, used = run_app(ctx, body)
    assert view.no_rules and not view.can_confirm and used == 1


def test_f2_4_all_unrepresentable_locks_run(ctx, fake_ai):
    fake_ai.push(
        Reply.json(
            {
                "rules": [],
                "unrepresentable": [
                    {"quote": "Ví không cho giao dịch từ nước ngoài.", "reason": "v"}
                ],
                "not_rule": [],
            }
        )
    )

    async def body(ctx):
        alice = user(ctx)
        return drafts.view_draft(ctx, alice, await extract.extract_rules(ctx, alice, TEXT))

    view = run_app(ctx, body)
    assert view.all_unrepresentable and not view.can_confirm


def test_f11_3_other_account_cannot_open_draft(ctx, fake_ai):
    fake_ai.push(Reply.json(EXTRACTION))

    async def body(ctx):
        draft_id = await extract.extract_rules(ctx, user(ctx), TEXT)
        with pytest.raises(NotFound):
            drafts.view_draft(ctx, user(ctx, "bob"), draft_id)
        with pytest.raises(NotFound):
            drafts.view_draft(ctx, None, draft_id)

    run_app(ctx, body)


# --- F4 ---------------------------------------------------------------------------------


def test_f4_6_ai_failure_keeps_catalog_points(ctx, fake_ai):
    async def body(ctx):
        alice = user(ctx)
        fake_ai.push(Reply.json(EXTRACTION))
        draft_id = await extract.extract_rules(ctx, alice, TEXT)
        drafts.edit_rule(ctx, alice, draft_id, "R2", {"delay_hours": "24", "max_limit": "1 tỷ"})
        for code in ("R1", "R2", "R3"):
            drafts.set_rule_status(ctx, alice, draft_id, code, RuleStatus.CONFIRMED)
        version_id = drafts.confirm_rules(ctx, alice, draft_id)
        fake_ai.push(Reply(content="hỏng"), Reply(content="vẫn hỏng"))
        outcome = await versions.find_ambiguities(ctx, alice, version_id)
        return outcome, versions.view_version(ctx, alice, version_id)

    outcome, page = run_app(ctx, body)
    assert outcome.ai == "failed"
    assert {p.sources for p in page.points} == {("catalog",)}
    assert len(page.points) == 5


def test_f4_5_every_point_keeps_at_least_one_reading(ctx):
    async def body(ctx):
        team = user(ctx, "doi")
        version_id = import_fixture(ctx, team)
        page = versions.view_version(ctx, team, version_id)
        with pytest.raises(EmptySelection):
            versions.choose_readings(ctx, team, version_id, {page.points[0].id: []})

    run_app(ctx, body)


def test_n9_4_quota_exhausted_still_shows_catalog(ctx, fake_ai):
    async def body(ctx):
        alice = user(ctx)
        fake_ai.push(Reply.json(EXTRACTION))
        draft_id = await extract.extract_rules(ctx, alice, TEXT)
        drafts.edit_rule(ctx, alice, draft_id, "R2", {"delay_hours": "24", "max_limit": "1 tỷ"})
        for code in ("R1", "R2", "R3"):
            drafts.set_rule_status(ctx, alice, draft_id, code, RuleStatus.CONFIRMED)
        version_id = drafts.confirm_rules(ctx, alice, draft_id)
        with ctx.db.session() as s:
            ai_repo.quota_row(s, alice.account_id, usage.vn_day(ctx.now())).used = 20
        outcome = await versions.find_ambiguities(ctx, alice, version_id)
        return outcome, versions.view_version(ctx, alice, version_id)

    outcome, page = run_app(ctx, body)
    assert (outcome.ai, outcome.quota_limit) == ("quota", 20)
    assert len(page.points) == 5
    assert len(fake_ai.requests) == 1  # chỉ lượt chuyển luật


# --- F8.2 -------------------------------------------------------------------------------


def test_f8_2_no_gaps_means_no_patch_proposal(ctx, fake_ai):
    async def body(ctx):
        team = user(ctx, "doi")
        version_id = import_fixture(ctx, team)
        page = versions.view_version(ctx, team, version_id)
        versions.choose_readings(
            ctx, team, version_id, {p.id: [p.interpretations[0]] for p in page.points}
        )
        run_id = runs.start_run(ctx, team, version_id)
        await ctx.runner.wait_idle()
        view = report.view_report(ctx, team, run_id)
        with pytest.raises(NoGaps):
            await patches.propose_patches(ctx, team, run_id)
        return view

    view = run_app(ctx, body)
    assert view.no_gaps and view.total_combos == 1
    assert fake_ai.requests == []


# --- F15 --------------------------------------------------------------------------------


def test_f15_1_team_import_creates_unlabelled_unconfirmed_draft(ctx, fake_ai):
    async def body(ctx):
        team = user(ctx, "doi")
        draft_id = importing.import_ruleset(ctx, team, FIXTURE.read_text(encoding="utf-8"))
        return drafts.view_draft(ctx, team, draft_id)

    view = run_app(ctx, body)
    assert [r.status for r in view.rules] == ["unconfirmed"] * 3
    assert {r.label for r in view.rules} == {None}
    assert fake_ai.requests == []


def test_f15_3_team_can_scan_with_spike_50m_others_cannot(ctx):
    async def body(ctx):
        team = user(ctx, "doi")
        version_id = import_fixture(ctx, team)
        run_id = runs.start_run(ctx, team, version_id, config_name="SPIKE_50M")
        await ctx.runner.wait_idle()
        return report.view_report(ctx, team, run_id).config

    config = run_app(ctx, body)
    assert (config.name, config.ticks, config.max_steps) == ("SPIKE_50M", (22, 25, 45), None)


def test_f15_4_normal_and_shared_accounts_cannot_import(ctx):
    async def body(ctx):
        raw = FIXTURE.read_text(encoding="utf-8")
        with pytest.raises(NotFound):
            importing.import_ruleset(ctx, user(ctx), raw)
        judge = accounts.authenticate(ctx.db, ctx.settings, "giamkhao", "matkhau-chung")
        with pytest.raises(NotFound):
            importing.import_ruleset(ctx, judge, raw)
        with pytest.raises(NotFound):
            importing.import_ruleset(ctx, None, raw)

    run_app(ctx, body)


def test_f15_2_invalid_import_names_rule_and_field_and_creates_nothing(ctx):
    async def body(ctx):
        team = user(ctx, "doi")
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        data["rules"][1]["max_limit"] = 0
        with pytest.raises(ImportInvalid) as err:
            importing.import_ruleset(ctx, team, json.dumps(data))
        with ctx.db.session() as s:
            assert rulesets.owned_by(s, team.account_id) == []
        return err.value.problems

    problems = run_app(ctx, body)
    assert problems[0][:2] == ("R2", "max_limit")


def test_n9_5_pending_ai_call_is_settled_at_startup(make_ctx):
    ctx = make_ctx()

    async def body(ctx):
        alice = user(ctx)
        request = usage.CallRequest(alice.account_id, None, "extract_rules", "m", 500, 20)
        usage.reserve_call(ctx.db, ctx.settings, request, ctx.now())

    run_app(ctx, body)

    async def check(ctx):
        with ctx.db.session() as s:
            return ai_repo.pending_calls(s), ai_repo.ledger(s).reserved

    assert run_app(make_ctx(), check) == ([], 0)
