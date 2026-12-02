"""Route qua HTTP: luồng mẫu, đăng nhập, dán luật, F15, CSRF, giới hạn IP, báo cáo
(F1.4, F5.5, F15.4, N9.3, S7, X1; architecture 8)."""

import json
import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from markupsafe import escape

from rulegap.web import texts
from rulegap.web.application import create_app
from tests.fakes.ai_server import Reply

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ruleset_50m.json"
CSRF = re.compile(r'name="csrf_token" value="([^"]+)"')


def shown(message: str) -> str:
    """Chuỗi như trong HTML đã thoát ký tự."""
    return str(escape(message))


@pytest.fixture
def client(make_ctx):
    app = create_app(make_ctx(cookie_secure=False))
    with TestClient(app, follow_redirects=False) as c:
        yield c


def csrf(client: TestClient, path: str = "/") -> str:
    match = CSRF.search(client.get(path).text)
    assert match, path
    return match.group(1)


def post(client: TestClient, path: str, data: dict | None = None, page: str = "/", **kw):
    return client.post(path, data={"csrf_token": csrf(client, page), **(data or {})}, **kw)


def wait_done(client: TestClient, run_path: str) -> str:
    run_id = run_path.rsplit("/", 1)[-1]
    for _ in range(200):
        if client.get(f"/runs/{run_id}/status").headers.get("HX-Redirect"):
            return client.get(run_path).text
        time.sleep(0.05)
    raise AssertionError("lần chạy không xong")


def register(client: TestClient, name: str) -> None:
    data = {"username": name, "password": f"matkhau-{name}"}
    response = post(client, "/register", data, page="/register")
    assert response.status_code == 303


def login(client: TestClient, name: str, password: str):
    return post(client, "/login", {"username": name, "password": password}, page="/login")


def sample_link(client: TestClient) -> str:
    match = re.search(r'href="(/versions/\d+)"', client.get("/").text)
    assert match
    return match.group(1)


# --- Luồng 1: giám khảo chạy mẫu không đăng nhập (DoD1) ---------------------------------


def test_s7_notice_on_every_page(client):
    for path in ("/", "/login", "/register", sample_link(client)):
        assert shown(texts.S7) in client.get(path).text


def test_flow_1_sample_report_without_login(client):
    version_page = client.get(sample_link(client)).text
    assert "AI đề xuất" in version_page  # S6
    action = re.search(r'action="(/samples/\d+/run)"', version_page).group(1)
    response = post(
        client, action, {"capability": ["D5.1", "D5.2", "D5.3", "D5.4"]}, page=sample_link(client)
    )
    assert response.status_code == 303
    report = wait_done(client, response.headers["location"])
    sections = [
        "Cấu hình dò", "Năng lực đang bật", "Lỗ hổng", "Mức mất nền",
        "Chặn nhầm khách thật", "Bản vá", "Trước và sau vá", "Phần chưa kiểm",
    ]  # fmt: skip
    positions = [report.index(s) for s in sections]
    assert positions == sorted(positions)  # F10.1: đúng thứ tự phần
    assert "50.000.000 đ" in report  # F10.4
    assert "an toàn" not in report.lower()  # X1


def test_x1_and_f5_5_no_gap_report_never_says_safe(client):
    register(client, "doi")
    draft = post(
        client, "/admin/rulesets/import", {"ruleset": FIXTURE.read_text(encoding="utf-8")},
        page="/admin/rulesets/import",
    )  # fmt: skip
    draft_path = draft.headers["location"]
    for code in ("R1", "R2", "R3"):
        post(client, f"{draft_path}/rules/{code}/status", {"status": "confirmed"}, page=draft_path)
    version_path = post(client, f"{draft_path}/confirm", page=draft_path).headers["location"]
    page = client.get(version_path).text
    first_choice = {}
    for name, value in re.findall(r'name="(point-\d+)" value="([^"]+)"', page):
        first_choice.setdefault(name, value)
    post(client, f"{version_path}/selections", first_choice, page=version_path)
    run = post(client, f"{version_path}/runs", {"capability": ["D5.1"]}, page=version_path)
    report = wait_done(client, run.headers["location"])
    assert shown(texts.F5_5) in report
    assert "an toàn" not in report.lower()


# --- Tài khoản, quyền, F15 -------------------------------------------------------------


def test_f1_4_paste_page_requires_login(client):
    response = client.get("/rulesets/new")
    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=/rulesets/new"


def test_register_login_logout(client):
    register(client, "alice")
    assert "alice" in client.get("/").text
    post(client, "/logout")  # trang đầu có form đăng xuất khi đã đăng nhập
    assert "Đăng nhập" in client.get("/").text
    assert login(client, "alice", "sai-mat-khau").status_code == 400
    assert login(client, "alice", "matkhau-alice").status_code == 303


def test_csrf_token_is_required(client):
    response = client.post("/register", data={"username": "x", "password": "y" * 10})
    assert response.status_code == 403


@pytest.mark.parametrize("who", [None, "alice", "giamkhao"])
def test_f15_4_import_is_404_for_everyone_but_team(client, who):
    if who == "alice":
        register(client, "alice")
    if who == "giamkhao":
        assert login(client, "giamkhao", "matkhau-chung").status_code == 303
    assert client.get("/admin/rulesets/import").status_code == 404
    assert "Nạp bộ luật" not in client.get("/").text
    response = post(client, "/admin/rulesets/import", {"ruleset": "{}"}, page="/login")
    assert response.status_code == 404


def test_f15_2_invalid_import_shows_rule_and_field(client):
    register(client, "doi")
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data["rules"][0]["amount"] = -5
    response = post(
        client, "/admin/rulesets/import", {"ruleset": json.dumps(data)},
        page="/admin/rulesets/import",
    )  # fmt: skip
    assert response.status_code == 400
    assert "R1 · amount" in response.text


# --- Dán luật (F1, F2) ------------------------------------------------------------------


def test_f1_2_empty_text_message(client):
    register(client, "alice")
    response = post(client, "/rulesets/preview", {"text": "  "}, page="/rulesets/new")
    assert shown(texts.F1_2) in response.text


def test_paste_preview_masks_then_extract_opens_draft(client, fake_ai):
    register(client, "alice")
    text = "Chuyển tối đa 10 triệu mỗi ngày. Gọi 0912 345 678."
    preview = post(client, "/rulesets/preview", {"text": text}, page="/rulesets/new")
    assert "[đã che]" in preview.text and "0912" not in preview.text
    assert shown(texts.S1_1) in preview.text and shown(texts.S2) in preview.text
    masked = re.search(r'name="text" value="([^"]+)"', preview.text).group(1)
    fake_ai.push(Reply.json({"rules": [], "unrepresentable": [], "not_rule": []}))
    response = post(client, "/rulesets", {"text": masked}, page="/rulesets/new")
    assert response.status_code == 303
    draft = client.get(response.headers["location"]).text
    assert shown(texts.F2_3) in draft
    sent = fake_ai.requests[0]["body"]["messages"][1]["content"]
    assert "0912" not in sent  # B8: che trước khi gửi AI


def test_f2_5_timeout_message(client, fake_ai):
    register(client, "alice")
    fake_ai.push(Reply.json({"rules": []}, delay=1.5))
    response = post(client, "/rulesets", {"text": "Tối đa 10 triệu."}, page="/rulesets/new")
    assert shown(texts.F2_5) in response.text


# --- Giới hạn IP (N9.3) -----------------------------------------------------------------


def test_n9_3_twenty_first_limited_action_is_refused_views_are_not(client):
    for _ in range(20):
        assert login(client, "nobody", "matkhau-sai").status_code == 400
    refused = login(client, "nobody", "matkhau-sai")
    assert refused.status_code == 429
    assert shown(texts.N9_3) in refused.text
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 200


def test_ip_comes_from_forwarded_header(client):
    for _ in range(20):
        login(client, "nobody", "matkhau-sai")
    other = client.post(
        "/login",
        data={"csrf_token": csrf(client, "/login"), "username": "x", "password": "y"},
        headers={"X-Forwarded-For": "203.0.113.9"},
    )
    assert other.status_code == 400


def test_health(client):
    response = client.get("/health")
    assert (response.status_code, response.text) == (200, "ok")


def test_unknown_run_is_404(client):
    assert client.get("/runs/999").status_code == 404
