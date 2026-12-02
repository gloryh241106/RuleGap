"""Dán luật, bộ luật nháp, phiên bản, chỗ mơ hồ, nạp bộ luật của đội (F1–F4, F15)."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from rulegap.app import drafts, extract, importing, runs, versions
from rulegap.app.errors import (
    AiBusy,
    AiFailed,
    AiSchemaError,
    AiTimeout,
    EmptySelection,
    EmptyText,
    ImportInvalid,
    IncompleteRule,
    InvalidFieldValue,
    NothingToRun,
    QuotaExceeded,
    SpendCapReached,
    TextTooLong,
    UnconfirmedRules,
)
from rulegap.web import formatting, texts
from rulegap.web.deps import call, ctx_of, limit, principal_of, read_form, require_login
from rulegap.web.render import render
from rulegap.web.routes_public import capabilities_of, see_other

router = APIRouter()


def ai_error_code(err: Exception) -> str:
    """Lỗi AI và lỗi hạn mức → mã ngắn, đi được qua chuỗi truy vấn khi chuyển hướng."""
    for kind, code in (
        (QuotaExceeded, "quota"),
        (SpendCapReached, "spend"),
        (AiTimeout, "timeout"),
        (AiSchemaError, "schema"),
        (AiBusy, "busy"),
    ):
        if isinstance(err, kind):
            return code
    return "failed"


def ai_message(code: str | None, quota_limit: object = None) -> str | None:
    """Mã → câu thông báo của spec (F2.5, F2.6, F4.6, T4, N9.4)."""
    if code is None or code in ("ok", "skipped"):
        return None
    if code == "quota":
        return texts.N9_4_QUOTA.format(n=quota_limit)
    return {
        "spend": texts.N9_4_SPEND,
        "timeout": texts.F2_5,
        "schema": texts.F2_6,
        "busy": texts.AI_BUSY,
        "none": texts.F8_3_NONE,
    }.get(code, texts.AI_FAILED)


def ai_error(err: Exception) -> str:
    limit_n = err.limit if isinstance(err, QuotaExceeded) else None
    return ai_message(ai_error_code(err), limit_n) or texts.AI_FAILED


AI_ERRORS = (QuotaExceeded, SpendCapReached, AiTimeout, AiSchemaError, AiBusy, AiFailed)


# --- Dán luật (F1, F2) --------------------------------------------------------------------


@router.get("/rulesets/new", response_class=HTMLResponse)
async def paste_page(request: Request) -> Response:
    require_login(request)  # F1.4
    return render(request, "paste.html", text="")


@router.post("/rulesets/preview")
async def preview(request: Request) -> Response:
    require_login(request)
    form = await read_form(request)
    text = str(form.get("text", ""))
    try:
        masked = extract.preview(ctx_of(request), text)
    except (EmptyText, TextTooLong) as err:
        message = texts.F1_2 if isinstance(err, EmptyText) else texts.F1_3
        return render(request, "paste.html", 400, text=text, error=message)
    return render(request, "preview.html", masked=masked)


@router.post("/rulesets")
async def create_ruleset(request: Request) -> Response:
    principal = require_login(request)
    form = await read_form(request)
    limit(request)
    text = str(form.get("text", ""))
    try:
        draft_id = await extract.extract_rules(ctx_of(request), principal, text)
    except (EmptyText, TextTooLong) as err:
        message = texts.F1_2 if isinstance(err, EmptyText) else texts.F1_3
        return render(request, "paste.html", 400, text=text, error=message)
    except AI_ERRORS as err:
        return render(request, "preview.html", 200, masked=text, error=ai_error(err))
    return see_other(f"/drafts/{draft_id}")


@router.get("/rulesets/{ruleset_id}")
async def open_ruleset(request: Request, ruleset_id: int) -> Response:
    entry = await call(versions.ruleset_entry, ctx_of(request), principal_of(request), ruleset_id)
    kind, entity = entry.split(":")
    return see_other(f"/{kind}s/{entity}")


# --- Bộ luật nháp (F2.2–F2.9, F3) ---------------------------------------------------------


async def _draft_page(
    request: Request, draft_id: int, error: tuple[str, str] | None = None, status: int = 200
) -> Response:
    view = await call(drafts.view_draft, ctx_of(request), principal_of(request), draft_id)
    return render(request, "draft.html", status, view=view, error=error)


@router.get("/drafts/{draft_id}", response_class=HTMLResponse)
async def draft_page(request: Request, draft_id: int) -> Response:
    return await _draft_page(request, draft_id)


@router.post("/drafts/{draft_id}/rules/{code}")
async def edit_rule(request: Request, draft_id: int, code: str) -> Response:
    principal = require_login(request)
    form = await read_form(request)
    # Ô bỏ trống nghĩa là không sửa trường đó.
    changes = {
        key: values
        for key in form
        if key != "csrf_token" and (values := [str(v) for v in form.getlist(key) if str(v).strip()])
    }
    try:
        await call(drafts.edit_rule, ctx_of(request), principal, draft_id, code, changes)
    except InvalidFieldValue as err:
        spec = err.spec
        message = texts.F3_3.format(
            field=formatting.field_label(spec.name),
            allowed=formatting.allowed(spec.kind.value, spec.low, spec.high),
        )
        return await _draft_page(request, draft_id, (code, message), 400)
    return see_other(f"/drafts/{draft_id}#{code}")


@router.post("/drafts/{draft_id}/rules/{code}/status")
async def rule_status(request: Request, draft_id: int, code: str) -> Response:
    principal = require_login(request)
    form = await read_form(request)
    status = str(form.get("status", ""))
    if status not in texts.RULE_STATUS:
        return see_other(f"/drafts/{draft_id}")
    try:
        await call(
            drafts.set_rule_status_by_name, ctx_of(request), principal, draft_id, code, status
        )
    except IncompleteRule as err:
        fields = ", ".join(formatting.field_label(f) for f in err.fields)
        return await _draft_page(
            request, draft_id, (code, texts.INCOMPLETE.format(fields=fields)), 400
        )
    return see_other(f"/drafts/{draft_id}#{code}")


@router.post("/drafts/{draft_id}/confirm")
async def confirm_draft(request: Request, draft_id: int) -> Response:
    principal = require_login(request)
    await read_form(request)
    try:
        version_id = await call(drafts.confirm_rules, ctx_of(request), principal, draft_id)
    except UnconfirmedRules as err:
        return await _draft_page(request, draft_id, ("", texts.F3_1.format(n=err.count)), 400)
    except NothingToRun:
        return await _draft_page(request, draft_id, ("", texts.NOTHING_TO_RUN), 400)
    return see_other(f"/versions/{version_id}")


# --- Phiên bản, chỗ mơ hồ, chạy (F4, F5.9, F15.3) ------------------------------------------


@router.get("/versions/{version_id}", response_class=HTMLResponse)
async def version_page(request: Request, version_id: int) -> Response:
    view = await call(versions.view_version, ctx_of(request), principal_of(request), version_id)
    params = request.query_params
    notice = _find_notice(params.get("ai"), params.get("n"))
    error = texts.EMPTY_SELECTION if params.get("error") == "selection" else None
    return render(request, "version.html", view=view, ai_notice=notice, error=error)


def _find_notice(code: str | None, quota_limit: str | None) -> str | None:
    """F4.6: AI lỗi thì vẫn hiện danh mục; N9.4: hết lượt hoặc chạm trần."""
    if code in ("quota", "spend"):
        return ai_message(code, quota_limit)
    if code == "busy":
        return f"{texts.AI_BUSY}. {texts.F4_6}"
    if code == "failed":
        return texts.F4_6
    return None


@router.post("/versions/{version_id}/ambiguities")
async def find(request: Request, version_id: int) -> Response:
    principal = require_login(request)
    await read_form(request)
    limit(request)
    outcome = await versions.find_ambiguities(ctx_of(request), principal, version_id)
    suffix = f"&n={outcome.quota_limit}" if outcome.quota_limit else ""
    return see_other(f"/versions/{version_id}?ai={outcome.ai}{suffix}#points")


@router.post("/versions/{version_id}/selections")
async def choose(request: Request, version_id: int) -> Response:
    principal = require_login(request)
    form = await read_form(request)
    selections: dict[int, list[str]] = {}
    for key in form:
        if key.startswith("point-") and key[6:].isdigit():
            selections[int(key[6:])] = [str(v) for v in form.getlist(key)]
    try:
        await call(versions.choose_readings, ctx_of(request), principal, version_id, selections)
    except EmptySelection:
        return see_other(f"/versions/{version_id}?error=selection#points")
    return see_other(f"/versions/{version_id}#run")


@router.post("/versions/{version_id}/runs")
async def start_run(request: Request, version_id: int) -> Response:
    form = await read_form(request)
    limit(request)
    config = form.get("scan_config")
    run_id = await call(
        runs.start_run, ctx_of(request), principal_of(request), version_id,
        capabilities_of(form), str(config) if config else None,
    )  # fmt: skip
    return see_other(f"/runs/{run_id}")


@router.post("/versions/{version_id}/edit")
async def reopen(request: Request, version_id: int) -> Response:
    principal = require_login(request)
    await read_form(request)
    draft_id = await call(drafts.reopen, ctx_of(request), principal, version_id)
    return see_other(f"/drafts/{draft_id}")


# --- Nạp bộ luật của đội (F15) -------------------------------------------------------------


@router.get("/admin/rulesets/import", response_class=HTMLResponse)
async def import_page(request: Request) -> Response:
    importing.require_team(principal_of(request))  # F15.4: 404 với tài khoản khác
    return render(request, "import.html", raw="")


@router.post("/admin/rulesets/import")
async def import_ruleset(request: Request) -> Response:
    principal = importing.require_team(principal_of(request))
    form = await read_form(request)
    raw = str(form.get("ruleset", ""))
    try:
        draft_id = await call(importing.import_ruleset, ctx_of(request), principal, raw)
    except ImportInvalid as err:
        return render(request, "import.html", 400, raw=raw, problems=err.problems)
    return see_other(f"/drafts/{draft_id}")
