"""Kiểm quyền theo bộ luật: hàm duy nhất cho mọi route có tham số (architecture 8.4, F11.3)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from rulegap.access.accounts import Principal
from rulegap.storage.db import Session
from rulegap.storage.models import RuleSet
from rulegap.storage.repos import ai, rulesets, runs, versions


class Action(StrEnum):
    READ = "read"
    RUN = "run"  # chạy máy dò: được với mẫu, không cần đăng nhập (S4)
    WRITE = "write"  # sửa, xác nhận, gọi AI: chỉ chủ sở hữu


class Kind(StrEnum):
    RULESET = "ruleset"
    DRAFT = "draft"
    VERSION = "version"
    RUN = "run"
    PATCH = "patch"


class NotFound(Exception):
    """Không có, hoặc không có quyền: cả hai trả 404 để không lộ bộ luật của người khác."""


@dataclass(frozen=True)
class Ref:
    kind: Kind
    id: int


def _ruleset_id(session: Session, ref: Ref) -> int | None:
    match ref.kind:
        case Kind.RULESET:
            return ref.id
        case Kind.DRAFT:
            draft = rulesets.get_draft(session, ref.id)
            return draft.ruleset_id if draft else None
        case Kind.VERSION:
            version = versions.get_version(session, ref.id)
            return version.ruleset_id if version else None
        case Kind.RUN:
            run = runs.get(session, ref.id)
            return _ruleset_id(session, Ref(Kind.VERSION, run.version_id)) if run else None
        case Kind.PATCH:
            patch = ai.get_patch(session, ref.id)
            return _ruleset_id(session, Ref(Kind.VERSION, patch.version_id)) if patch else None
    return None


def authorize(session: Session, principal: Principal | None, ref: Ref, action: Action) -> RuleSet:
    """Trả bộ luật chứa thực thể nếu được phép, ngược lại NotFound.

    Mẫu: mọi người đọc và chạy được, không ai sửa (HLD 6.1). Bộ luật khác: chỉ chủ sở hữu;
    người dùng tài khoản chung là một chủ sở hữu nên thấy bộ luật của nhau (F11.3).
    """
    ruleset_id = _ruleset_id(session, ref)
    ruleset = rulesets.get_ruleset(session, ruleset_id) if ruleset_id is not None else None
    if ruleset is None:
        raise NotFound(ref)
    if ruleset.is_sample:
        if action == Action.WRITE:
            raise NotFound(ref)
        return ruleset
    if principal is None or ruleset.owner_id != principal.account_id:
        raise NotFound(ref)
    return ruleset
