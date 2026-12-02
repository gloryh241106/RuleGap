"""Bộ luật nháp: luật sửa được trước khi thành phiên bản (HLD 2.1, 3.1, 3.6). Người giữ: Hùng.

Ba nguồn vào nháp: đầu ra chuyển luật của AI (F2), bộ luật đội nạp (F15) và bản vá (F8).
Luật nháp giữ giá trị trường dạng JSON (chuỗi, số, danh sách) để lưu thẳng vào draft_rule;
`to_rule_doc` kiểm lại toàn bộ bằng lược đồ chung trước khi xác nhận.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from rulegap.domain.money_parser import parse_money
from rulegap.domain.quote_check import normalize, quote_in_text
from rulegap.domain.schema import (
    DIMENSIONS,
    UNCLEAR,
    Origin,
    RuleDoc,
    RuleStatus,
)
from rulegap.engine.types import (
    AppliesTo,
    AuthMethod,
    ChannelScope,
    Comparison,
    KnownDef,
    RaiseMode,
    RuleType,
    Scope,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
)

RULE_ADAPTER: TypeAdapter[RuleDoc] = TypeAdapter(RuleDoc)
NO_DEFINITION_QUOTE = "(không có câu định nghĩa)"  # spec 3.3
_COMMON = ("code", "type", "quote", "origin", "status")

# ---------------------------------------------------------------------------
# Bảng trường: một chỗ cho kiểm F3.2/F3.3, form sửa và đọc đầu ra AI (CONVENTION 2.2, chữ O).
# ---------------------------------------------------------------------------


class FieldKind(StrEnum):
    MONEY = "money"
    HOURS = "hours"
    CHOICE = "choice"
    MULTI = "multi"


@dataclass(frozen=True)
class FieldSpec:
    name: str
    kind: FieldKind
    options: tuple[str, ...] = ()
    low: int | None = None
    high: int | None = None


def _choice(name: str, values: Iterable[str], unclear: bool = False) -> FieldSpec:
    options = tuple(values) + ((UNCLEAR,) if unclear else ())
    return FieldSpec(name, FieldKind.CHOICE, options)


FIELD_SPECS: dict[RuleType, tuple[FieldSpec, ...]] = {
    RuleType.HM: (
        FieldSpec("amount", FieldKind.MONEY, low=1),
        _choice("comparison", Comparison),
        _choice("scope", Scope, unclear=True),
        FieldSpec("window_hours", FieldKind.HOURS, low=1, high=24),
        _choice("window_kind", WindowKind, unclear=True),
        _choice("channels", ChannelScope, unclear=True),
        _choice("applies_to", AppliesTo),
    ),
    RuleType.NQ: (_choice("known_def", KnownDef, unclear=True),),
    RuleType.DH: (
        FieldSpec("max_limit", FieldKind.MONEY, low=1),
        _choice("mode", RaiseMode, unclear=True),
        FieldSpec("delay_hours", FieldKind.HOURS, low=1, high=72),
    ),
    RuleType.CH: (
        _choice("trigger", Trigger),
        FieldSpec("hours", FieldKind.HOURS, low=1, high=72),
        _choice("mode", WaitMode),
        FieldSpec("cap", FieldKind.MONEY, low=1),
        _choice("channels", ChannelScope, unclear=True),
    ),
    RuleType.XT: (
        _choice("condition", XtCondition),
        FieldSpec("threshold", FieldKind.MONEY, low=1),
        FieldSpec("methods", FieldKind.MULTI, tuple(AuthMethod)),
    ),
}

# Trường tiền duy nhất của mỗi loại; AI chỉ ra đoạn chữ của nó (HLD 5.2).
MONEY_FIELD: dict[RuleType, str] = {
    RuleType.HM: "amount",
    RuleType.DH: "max_limit",
    RuleType.CH: "cap",
    RuleType.XT: "threshold",
}

# Trường điểm mơ hồ theo loại luật, suy từ DIMENSIONS để không khai báo hai lần.
DIMENSION_FIELDS: dict[RuleType, tuple[str, ...]] = {
    t: tuple(field for types, field, _ in DIMENSIONS.values() if t in types) for t in RuleType
}


def field_spec(rule_type: RuleType, name: str) -> FieldSpec:
    for spec in FIELD_SPECS[rule_type]:
        if spec.name == name:
            return spec
    raise KeyError(name)


# ---------------------------------------------------------------------------
# Luật nháp.
# ---------------------------------------------------------------------------


class Label(StrEnum):
    """Nhãn hiển thị (S6). Kết quả máy dò không mang nhãn."""

    AI_SUGGESTED = "ai_suggested"  # "AI đề xuất"
    MANUAL_EDIT = "manual_edit"  # "đã sửa tay"


def label_for(origin: Origin) -> Label | None:
    if origin in (Origin.AI, Origin.PATCH):
        return Label.AI_SUGGESTED
    if origin == Origin.MANUAL:
        return Label.MANUAL_EDIT
    return None  # đội nạp: không có nhãn "AI đề xuất" (F15.1)


class IncompleteRule(Exception):
    """Luật còn trường phải nhập (F2.8, F2.12, F3)."""

    def __init__(self, code: str, fields: tuple[str, ...]):
        super().__init__(f"{code}: {', '.join(fields)}")
        self.code = code
        self.fields = fields


class DraftRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    type: RuleType
    quote: str
    origin: Origin
    status: RuleStatus = RuleStatus.UNCONFIRMED
    values: dict[str, Any]
    ai_values: dict[str, Any] | None = None  # giá trị AI đề xuất ban đầu, để đếm sửa tay (E3)
    evidence: dict[str, str] = {}  # trường → đoạn chữ quyết định (F2.7, F2.12, HLD 5.2)
    needs_input: tuple[str, ...] = ()  # trường *cần nhập lại* (F2.8)

    @property
    def label(self) -> Label | None:
        return label_for(self.origin)

    def problems(self) -> tuple[str, ...]:
        """Các trường còn chặn việc xác nhận luật này, theo thứ tự bảng trường."""
        filled = {f: _placeholder(self.type, f) for f in self.needs_input}
        try:
            doc = _validate(self, {**self.values, **filled})
        except ValidationError as err:
            bad = {str(e["loc"][1]) for e in err.errors() if len(e["loc"]) > 1}
            return _in_spec_order(self.type, set(self.needs_input) | (bad or {"*"}))
        return _in_spec_order(self.type, set(self.needs_input) | set(doc.missing_fields()))

    def to_rule_doc(self) -> RuleDoc:
        problems = self.problems()
        if problems:
            raise IncompleteRule(self.code, problems)
        return _validate(self, self.values)


def _validate(rule: DraftRule, values: Mapping[str, Any]) -> RuleDoc:
    data = {
        **values,
        "code": rule.code,
        "type": rule.type.value,
        "quote": rule.quote,
        "origin": rule.origin.value,
        "status": rule.status.value,
    }
    return RULE_ADAPTER.validate_python(data)


def _placeholder(rule_type: RuleType, name: str) -> Any:
    spec = field_spec(rule_type, name)
    return spec.low if spec.kind in (FieldKind.MONEY, FieldKind.HOURS) else spec.options[0]


def _in_spec_order(rule_type: RuleType, names: set[str]) -> tuple[str, ...]:
    order = [s.name for s in FIELD_SPECS[rule_type]]
    return tuple(sorted(names, key=lambda n: order.index(n) if n in order else len(order)))


def from_rule_doc(doc: RuleDoc, origin: Origin | None = None) -> DraftRule:
    """Luật theo lược đồ (F15, seed, bản vá, phiên bản cũ) → luật nháp."""
    values = doc.model_dump(mode="json", exclude=set(_COMMON))
    if "methods" in values:
        values["methods"] = sorted(values["methods"])
    return DraftRule(
        code=doc.code,
        type=RuleType(doc.type),
        quote=doc.quote,
        origin=origin or doc.origin,
        status=doc.status,
        values=values,
    )


def code_number(code: str) -> int:
    return int(code[1:])


def next_code(codes: Iterable[str]) -> str:
    """Mã kế tiếp dạng R1, R2, … (architecture 6.2)."""
    return f"R{max((code_number(c) for c in codes), default=0) + 1}"


# ---------------------------------------------------------------------------
# Đầu ra chuyển luật của AI (T1). Lược đồ phẳng: mọi trường đều có mặt, có thể null, để
# đầu ra có cấu trúc của nhà cung cấp dễ tuân theo. Kiểm kỹ ở `from_extraction`.
# ---------------------------------------------------------------------------


class ExtractedRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    type: Literal["HM", "NQ", "DH", "CH", "XT"]
    quote: str
    amount_text: str | None = None  # đoạn chữ chứa số tiền của luật (HLD 5.2)
    comparison: Comparison | None = None
    comparison_quote: str | None = None
    scope: Scope | Literal["unclear"] | None = None
    scope_quote: str | None = None
    window_hours: int | None = None
    window_kind: WindowKind | Literal["unclear"] | None = None
    window_kind_quote: str | None = None
    channels: ChannelScope | Literal["unclear"] | None = None
    channels_quote: str | None = None
    applies_to: AppliesTo | None = None
    known_def: KnownDef | Literal["unclear"] | None = None
    known_def_quote: str | None = None
    mode: str | None = None  # DH: now/delayed/unclear (CD3); CH: block/cap
    mode_quote: str | None = None
    delay_hours: int | None = None
    trigger: Trigger | None = None
    hours: int | None = None
    condition: XtCondition | None = None
    methods: list[AuthMethod] | None = None


class Unrepresentable(BaseModel):
    """Câu không biểu diễn được (F2.2) hoặc luật AI trả sai lược đồ (F2.6)."""

    model_config = ConfigDict(frozen=True)

    quote: str
    reason: str


SCHEMA_ERROR_REASON = "AI trả về sai lược đồ"  # F2.6


def from_extraction(item: ExtractedRule, code: str, text: str) -> DraftRule | Unrepresentable:
    """Một luật AI → luật nháp, hoặc câu không biểu diễn được nếu sai lược đồ (F2.6).

    - Câu gốc phải nằm nguyên văn trong văn bản đã che (HLD 5.1).
    - Số tiền đọc từ đoạn chữ AI chỉ ra; không đọc được thì *cần nhập lại* (F2.8).
    - Trường so sánh cần đoạn trích riêng, không có thì để trống (F2.12).
    - Trường điểm mơ hồ mang giá trị cụ thể cần đoạn trích riêng, không có thì *chưa rõ*.
    """
    rule_type = RuleType(item.type)
    if not quote_in_text(item.quote, text):
        return Unrepresentable(quote=item.quote, reason=SCHEMA_ERROR_REASON)
    raw = item.model_dump(mode="json")
    values, evidence = _extracted_values(rule_type, raw, text)
    needs_input = _read_money(rule_type, item.amount_text, text, values, evidence)
    rule = DraftRule(
        code=code,
        type=rule_type,
        quote=normalize(item.quote),
        origin=Origin.AI,
        values=_normalize_values(rule_type, values),
        evidence=evidence,
        needs_input=needs_input,
    )
    try:
        # Trường cần nhập lại thay tạm bằng giá trị hợp lệ: chỉ kiểm phần còn lại của lược đồ.
        filled = {f: _placeholder(rule_type, f) for f in needs_input}
        _validate(rule, {**rule.values, **filled})
    except ValidationError:
        return Unrepresentable(quote=item.quote, reason=SCHEMA_ERROR_REASON)
    return rule.model_copy(update={"ai_values": dict(rule.values)})


def _extracted_values(
    rule_type: RuleType, raw: Mapping[str, Any], text: str
) -> tuple[dict[str, Any], dict[str, str]]:
    values: dict[str, Any] = {}
    evidence: dict[str, str] = {}
    money = MONEY_FIELD.get(rule_type)
    for spec in FIELD_SPECS[rule_type]:
        if spec.name == money:
            continue
        value = raw.get(spec.name)
        quote = raw.get(f"{spec.name}_quote")
        needs_quote = spec.name in DIMENSION_FIELDS[rule_type] or spec.name == "comparison"
        if needs_quote and value not in (None, UNCLEAR):
            if not (quote and quote_in_text(quote, text)):
                value = None
            else:
                evidence[spec.name] = normalize(quote)
        if spec.name in DIMENSION_FIELDS[rule_type] and value is None:
            value = UNCLEAR
        values[spec.name] = value
    return values, evidence


def _read_money(
    rule_type: RuleType,
    amount_text: str | None,
    text: str,
    values: dict[str, Any],
    evidence: dict[str, str],
) -> tuple[str, ...]:
    money = MONEY_FIELD.get(rule_type)
    if money is None:
        return ()
    if amount_text is None and not _money_required(rule_type, values):
        values[money] = None
        return ()
    amount = parse_money(amount_text) if amount_text and quote_in_text(amount_text, text) else None
    values[money] = amount
    if amount_text:
        evidence[money] = normalize(amount_text)
    return () if amount is not None else (money,)


def _money_required(rule_type: RuleType, values: Mapping[str, Any]) -> bool:
    if rule_type == RuleType.CH:
        return values.get("mode") == WaitMode.CAP
    if rule_type == RuleType.XT:
        return values.get("condition") == XtCondition.THRESHOLD
    return True


def _normalize_values(rule_type: RuleType, values: Mapping[str, Any]) -> dict[str, Any]:
    """Giữ các trường phụ thuộc nhau nhất quán với lược đồ (bỏ trống khi không áp dụng)."""
    values = dict(values)
    if rule_type == RuleType.HM:
        if values.get("scope") == Scope.PER_TX:
            values["window_hours"] = None
            values["window_kind"] = None
        elif values.get("window_kind") is None:
            values["window_kind"] = UNCLEAR
    if rule_type == RuleType.CH and values.get("mode") != WaitMode.CAP:
        values["cap"] = None
    if rule_type == RuleType.XT:
        if values.get("condition") != XtCondition.THRESHOLD:
            values["threshold"] = None
        values["methods"] = sorted(values.get("methods") or [])
    return values


# ---------------------------------------------------------------------------
# Sửa luật (F3.2, F3.3) và bỏ luật (F3.4).
# ---------------------------------------------------------------------------


class InvalidFieldValue(Exception):
    """F3.3: giá trị không hợp lệ cho một trường; tầng web dựng câu thông báo từ spec."""

    def __init__(self, spec: FieldSpec):
        super().__init__(spec.name)
        self.spec = spec


class NotEditable(Exception):
    """Chỉ sửa được luật chưa xác nhận (F3.2)."""


def parse_field(spec: FieldSpec, raw: str | Sequence[str]) -> Any:
    """Chuỗi từ form → giá trị JSON của trường, hoặc InvalidFieldValue."""
    if spec.kind == FieldKind.MULTI:
        chosen = [raw] if isinstance(raw, str) else list(raw)
        if not chosen or not set(chosen) <= set(spec.options):
            raise InvalidFieldValue(spec)
        return sorted(set(chosen))
    text = raw if isinstance(raw, str) else (raw[0] if raw else "")
    text = text.strip()
    if spec.kind == FieldKind.CHOICE:
        if text not in spec.options:
            raise InvalidFieldValue(spec)
        return text
    value = _parse_number_input(spec, text)
    if value is None or (spec.low is not None and value < spec.low):
        raise InvalidFieldValue(spec)
    if spec.high is not None and value > spec.high:
        raise InvalidFieldValue(spec)
    return value


def _parse_number_input(spec: FieldSpec, text: str) -> int | None:
    if "-" in text:
        return None
    if spec.kind == FieldKind.HOURS:
        return int(text) if text.isdigit() else None
    return parse_money(text)


def edit_rule(rule: DraftRule, changes: Mapping[str, str | Sequence[str]]) -> DraftRule:
    """Sửa trường số và trường liệt kê của luật chưa xác nhận (F3.2). Không đổi loại luật.

    Giá trị đổi thật thì nguồn thành "người sửa" và nhãn thành "đã sửa tay".
    """
    if rule.status != RuleStatus.UNCONFIRMED:
        raise NotEditable(rule.code)
    values = dict(rule.values)
    needs_input = set(rule.needs_input)
    changed = False
    for name, raw in changes.items():
        spec = field_spec(rule.type, name)
        value = parse_field(spec, raw)
        if values.get(name) != value or name in needs_input:
            changed = True
        values[name] = value
        needs_input.discard(name)
    if not changed:
        return rule
    return rule.model_copy(
        update={
            "values": _normalize_values(rule.type, values),
            "needs_input": tuple(n for n in rule.needs_input if n in needs_input),
            "origin": Origin.MANUAL,
        }
    )


def set_status(rule: DraftRule, status: RuleStatus) -> DraftRule:
    """Xác nhận cần đủ trường (F3); bỏ thì luật không vào máy dò (F3.4)."""
    if status == RuleStatus.CONFIRMED:
        rule.to_rule_doc()  # IncompleteRule nếu còn thiếu
    return rule.model_copy(update={"status": status})


# ---------------------------------------------------------------------------
# Hai luật nói khác nhau (F2.9) và luật NQ ngầm định (spec 3.3).
# ---------------------------------------------------------------------------

_CONFLICT_KEYS: dict[RuleType, tuple[str, ...]] = {
    RuleType.HM: ("scope", "window_hours", "window_kind", "channels", "applies_to"),
    RuleType.DH: (),
    RuleType.CH: ("trigger", "channels"),
    RuleType.XT: ("condition",),
}


def find_conflicts(rules: Sequence[DraftRule]) -> tuple[tuple[str, str], ...]:
    """Cặp luật cùng loại, cùng phạm vi, cùng kênh nhưng khác số tiền."""
    live = [r for r in rules if r.status != RuleStatus.DROPPED and r.type in _CONFLICT_KEYS]
    pairs = []
    for i, a in enumerate(live):
        for b in live[i + 1 :]:
            if a.type != b.type:
                continue
            keys = _CONFLICT_KEYS[a.type]
            money = MONEY_FIELD[a.type]
            same = all(a.values.get(k) == b.values.get(k) for k in keys)
            if same and a.values.get(money) != b.values.get(money):
                pairs.append((a.code, b.code))
    return tuple(pairs)


_RECIPIENT_TERMS = ("người nhận mới", "người nhận quen")


def ensure_nq_rule(rules: Sequence[DraftRule], text: str | None) -> tuple[DraftRule, ...]:
    """Bộ luật nhắc người nhận mới hoặc quen mà không có luật NQ: thêm NQ *chưa rõ*."""
    rules = tuple(rules)
    if any(r.type == RuleType.NQ for r in rules):
        return rules
    mentions = text is not None and any(t in text.casefold() for t in _RECIPIENT_TERMS)
    uses_new = any(
        r.type == RuleType.HM and r.values.get("applies_to") == AppliesTo.NEW_RECIPIENTS
        for r in rules
    )
    if not (mentions or uses_new):
        return rules
    origin = rules[0].origin if rules else Origin.AI
    nq = DraftRule(
        code=next_code(r.code for r in rules),
        type=RuleType.NQ,
        quote=NO_DEFINITION_QUOTE,
        origin=origin,
        values={"known_def": UNCLEAR},
    )
    return (*rules, nq)


# ---------------------------------------------------------------------------
# Bản vá (F8, HLD 5.4).
# ---------------------------------------------------------------------------


class PatchChange(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    op: Literal["add", "modify"]
    rule: RuleDoc


def has_unclear(doc: RuleDoc) -> bool:
    return any(v == UNCLEAR for v in doc.model_dump(mode="json").values())


def patch_errors(changes: Sequence[PatchChange], base_codes: Iterable[str]) -> tuple[str, ...]:
    """HLD 5.4: mã luật được sửa phải tồn tại; mã thêm mới không trùng; không *chưa rõ*."""
    codes = set(base_codes)
    errors = []
    if not changes:
        errors.append("empty")
    for change in changes:
        if change.op == "modify" and change.rule.code not in codes:
            errors.append(f"{change.rule.code}: không tồn tại")
        if change.op == "add" and change.rule.code in codes:
            errors.append(f"{change.rule.code}: trùng mã")
        if has_unclear(change.rule):
            errors.append(f"{change.rule.code}: còn giá trị chưa rõ")
        if change.op == "modify" and change.rule.code in codes:
            codes.discard(change.rule.code)
    return tuple(errors)


def apply_patch(base: Sequence[DraftRule], changes: Sequence[PatchChange]) -> tuple[DraftRule, ...]:
    """Luật của phiên bản cũ cộng bản vá → luật nháp đã xác nhận, sắp theo mã.

    Luật thêm hoặc sửa có nguồn "bản vá" và câu gốc là câu tiếng Việt của bản vá (spec 3.2).
    Người xác nhận bản vá ở T11, nên mọi luật ở trạng thái đã xác nhận.
    """
    by_code = {r.code: r for r in base}
    for change in changes:
        doc = change.rule.model_copy(update={"status": RuleStatus.CONFIRMED})
        by_code[doc.code] = from_rule_doc(doc, origin=Origin.PATCH)
    rules = [r.model_copy(update={"status": RuleStatus.CONFIRMED}) for r in by_code.values()]
    return tuple(sorted(rules, key=lambda r: code_number(r.code)))
