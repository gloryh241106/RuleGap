"""Lần chạy, báo cáo, phát lại, bản vá (F5–F10)."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from rulegap.app import detail, patches, report, runs
from rulegap.app.errors import InvalidFieldValue, NoGaps, NoValidPatch
from rulegap.web import formatting, texts
from rulegap.web.deps import call, ctx_of, limit, principal_of, read_form, require_login
from rulegap.web.render import render
from rulegap.web.routes_public import see_other
from rulegap.web.routes_rules import AI_ERRORS, ai_error_code, ai_message

router = APIRouter()


@router.get("/runs/{run_id}", response_class=HTMLResponse)
async def run_page(request: Request, run_id: int) -> Response:
    ctx, principal = ctx_of(request), principal_of(request)
    status = await call(runs.run_status, ctx, principal, run_id)
    if status.status != "done":
        # Lần chạy lỗi không bao giờ hiện như một kết quả (N2.4).
        return render(request, "run_wait.html", status=status)
    view = await call(report.view_report, ctx, principal, run_id)
    params = request.query_params
    return render(
        request, "report.html", view=view, patch_note=params.get("patch"),
        rejected=params.get("rejected"),
        patch_error=ai_message(params.get("patch_error"), params.get("n")),
    )  # fmt: skip


@router.get("/runs/{run_id}/status", response_class=HTMLResponse)
async def run_status(request: Request, run_id: int) -> Response:
    """HTMX hỏi mỗi 2 giây; xong thì bảo trình duyệt tải lại trang báo cáo."""
    status = await call(runs.run_status, ctx_of(request), principal_of(request), run_id)
    response = render(request, "run_status.html", status=status)
    if status.status in ("done", "failed"):
        response.headers["HX-Redirect"] = f"/runs/{run_id}"
    return response


@router.get("/runs/{run_id}/combos/{combo_index}", response_class=HTMLResponse)
async def combo_detail(request: Request, run_id: int, combo_index: int) -> Response:
    view = await call(
        detail.view_detail, ctx_of(request), principal_of(request), run_id, combo_index
    )
    return render(request, "detail.html", view=view)


@router.post("/versions/{version_id}/patches")
async def propose(request: Request, version_id: int) -> Response:
    """F8.1. Lỗ hổng lấy từ lần chạy người dùng đang xem (run_id trong form)."""
    principal = require_login(request)
    form = await read_form(request)
    limit(request)
    run_id = int(str(form.get("run_id", "0")) or 0)
    try:
        outcome = await patches.propose_patches(ctx_of(request), principal, run_id)
    except NoGaps:
        return see_other(f"/runs/{run_id}")
    except NoValidPatch:
        return see_other(f"/runs/{run_id}?patch_error=none#patches")
    except AI_ERRORS as err:
        code = ai_error_code(err)
        n = f"&n={err.limit}" if code == "quota" else ""
        return see_other(f"/runs/{run_id}?patch_error={code}{n}#patches")
    return see_other(f"/runs/{run_id}?patch=ok&rejected={outcome.rejected}#patches")


@router.post("/patches/{patch_id}/confirm")
async def confirm_patch(request: Request, patch_id: int) -> Response:
    """F8.4, F8.5: số tiền sửa được; xác nhận tạo phiên bản mới và chạy lại."""
    principal = require_login(request)
    form = await read_form(request)
    limit(request)
    source_run = int(str(form.get("run_id", "0")) or 0)
    overrides = {}
    for key in form:
        index, _, field = key.partition(".")
        if index.startswith("c") and index[1:].isdigit() and field:
            overrides[(int(index[1:]), field)] = str(form.get(key, ""))
    try:
        new_run = await call(
            patches.confirm_patch, ctx_of(request), principal, patch_id, source_run, overrides
        )
    except InvalidFieldValue as err:
        spec = err.spec
        message = texts.F3_3.format(
            field=formatting.field_label(spec.name),
            allowed=formatting.allowed(spec.kind.value, spec.low, spec.high),
        )
        view = await call(report.view_report, ctx_of(request), principal, source_run)
        return render(request, "report.html", 400, view=view, confirm_error=message)
    return see_other(f"/runs/{new_run}")
