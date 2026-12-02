"""HLD: NapBoLuat (T1b, F15). Chỉ tài khoản đội; không qua AI, không dùng lượt."""

from __future__ import annotations

import json

from pydantic import ValidationError

from rulegap.access.accounts import Principal
from rulegap.access.permissions import NotFound
from rulegap.app import codec
from rulegap.app.context import AppContext
from rulegap.app.errors import ImportInvalid
from rulegap.app.extract import sentence_rows, title_of
from rulegap.domain.draft import ensure_nq_rule, from_rule_doc
from rulegap.domain.masking import mask
from rulegap.domain.schema import Origin, RuleSetDoc, RuleStatus
from rulegap.storage.models import RuleSet
from rulegap.storage.repos import rulesets


def require_team(principal: Principal | None) -> Principal:
    """F15.4: tài khoản ngoài đội nhận 404 như route không tồn tại (architecture 8.4)."""
    if principal is None or not principal.is_team:
        raise NotFound("import")
    return principal


def parse_ruleset(raw: str) -> RuleSetDoc:
    """F15.2: sai lược đồ thì chỉ ra luật và trường sai, không tạo luật nào."""
    try:
        data = json.loads(raw)
    except ValueError as err:
        raise ImportInvalid([("—", "JSON", str(err))]) from err
    try:
        return RuleSetDoc.model_validate(data)
    except ValidationError as err:
        raise ImportInvalid(_problems(err, data)) from err


def _problems(err: ValidationError, data: object) -> list[tuple[str, str, str]]:
    rules = data.get("rules") if isinstance(data, dict) else None
    out = []
    for e in err.errors():
        loc = list(e["loc"])
        where = "bộ luật"
        if len(loc) >= 2 and loc[0] == "rules" and isinstance(loc[1], int):
            item = rules[loc[1]] if isinstance(rules, list) and loc[1] < len(rules) else None
            code = item.get("code") if isinstance(item, dict) else None
            where = str(code or f"luật thứ {loc[1] + 1}")
            loc = loc[3:] if len(loc) > 2 else []  # bỏ chỉ số và nhánh loại luật
        field = ".".join(str(p) for p in loc) or "—"
        out.append((where, field, e["msg"]))
    return out


def import_ruleset(ctx: AppContext, principal: Principal | None, raw: str) -> int:
    """HLD: NapBoLuat. Trả id bộ luật nháp; mọi luật chưa xác nhận, nguồn đội nạp (F15.1)."""
    team = require_team(principal)
    doc = parse_ruleset(raw)
    text = mask(doc.source_text) if doc.source_text else None
    rules = tuple(
        from_rule_doc(r, origin=Origin.TEAM_IMPORT).model_copy(
            update={"status": RuleStatus.UNCONFIRMED}
        )
        for r in doc.rules
    )
    rules = ensure_nq_rule(rules, text)
    with ctx.db.session() as session:
        ruleset = RuleSet(
            owner_id=team.account_id,
            origin="team_import",
            title=title_of(text) or "Bộ luật đội nạp",
            source_text_masked=text,
            created_at=ctx.now(),
        )
        ruleset_id = rulesets.add_ruleset(session, ruleset).id
        draft = rulesets.add_draft(
            session, ruleset_id, None, [codec.draft_row(r) for r in rules], ctx.now()
        )
        if text:
            rulesets.replace_sentences(session, ruleset_id, sentence_rows(text, rules, ()))
        return draft.id
