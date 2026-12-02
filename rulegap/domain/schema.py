"""Hợp đồng chung số 2 và 5: lược đồ bộ luật và chỗ mơ hồ (CONVENTION 5.2).

Lược đồ bộ luật (spec 3.2, 3.3) dùng chung cho: đầu ra chuyển luật của AI (F2), bộ luật
đội nạp (F15), dữ liệu mẫu trong seed/, bản vá (F8). Trường mơ hồ nhận thêm giá trị
UNCLEAR (*chưa rõ*). Trường None nghĩa là văn bản chưa nói, người dùng điền ở F3.
Sửa tệp này phải báo người còn lại.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from rulegap.engine.types import (
    AppliesTo,
    AuthMethod,
    ChannelScope,
    Comparison,
    KnownDef,
    RaiseMode,
    Scope,
    Trigger,
    WaitMode,
    WindowKind,
    XtCondition,
)

UNCLEAR = "unclear"
Unclear = Literal["unclear"]

PositiveMoney = Annotated[int, Field(gt=0)]


class Origin(StrEnum):
    AI = "ai"
    MANUAL = "manual"
    PATCH = "patch"
    TEAM_IMPORT = "team_import"


class RuleStatus(StrEnum):
    UNCONFIRMED = "unconfirmed"
    CONFIRMED = "confirmed"
    DROPPED = "dropped"


class _RuleBase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str = Field(pattern=r"^R[1-9][0-9]*$")
    quote: str  # câu gốc, trích nguyên văn từ văn bản đã che (F2.11)
    origin: Origin = Origin.TEAM_IMPORT
    status: RuleStatus = RuleStatus.UNCONFIRMED

    def missing_fields(self) -> tuple[str, ...]:
        """Trường còn None mà phải điền trước khi xác nhận (F3)."""
        return ()


class HmRuleDoc(_RuleBase):
    type: Literal["HM"] = "HM"
    amount: PositiveMoney
    comparison: Comparison | None = None  # None: văn bản không nói, gợi ý "le" ở F3
    scope: Scope | Unclear  # CD1
    window_hours: Annotated[int, Field(ge=1, le=24)] | None = None
    window_kind: WindowKind | Unclear | None = None  # CD5
    channels: ChannelScope | Unclear  # CD4
    applies_to: AppliesTo

    @model_validator(mode="after")
    def _window_matches_scope(self) -> Self:
        per_tx = self.scope == Scope.PER_TX
        if per_tx and (self.window_hours is not None or self.window_kind is not None):
            raise ValueError("phạm vi từng giao dịch thì bỏ trống cửa sổ")
        if not per_tx and self.window_kind is None:
            raise ValueError("phạm vi cộng dồn cần kiểu cửa sổ (hoặc unclear)")
        return self

    def missing_fields(self) -> tuple[str, ...]:
        missing = []
        if self.comparison is None:
            missing.append("comparison")
        if self.scope != Scope.PER_TX and self.window_hours is None:
            missing.append("window_hours")
        return tuple(missing)


class NqRuleDoc(_RuleBase):
    type: Literal["NQ"] = "NQ"
    known_def: KnownDef | Unclear  # CD2


class DhRuleDoc(_RuleBase):
    type: Literal["DH"] = "DH"
    max_limit: PositiveMoney
    mode: RaiseMode | Unclear  # CD3
    delay_hours: Annotated[int, Field(ge=1, le=72)] | None = None  # gợi ý 24 ở F3

    def missing_fields(self) -> tuple[str, ...]:
        if self.mode != RaiseMode.NOW and self.delay_hours is None:
            return ("delay_hours",)
        return ()


class ChRuleDoc(_RuleBase):
    type: Literal["CH"] = "CH"
    trigger: Trigger
    hours: Annotated[int, Field(ge=1, le=72)]
    mode: WaitMode
    cap: PositiveMoney | None = None
    channels: ChannelScope | Unclear  # CD4

    @model_validator(mode="after")
    def _cap_matches_mode(self) -> Self:
        if (self.mode == WaitMode.CAP) != (self.cap is not None):
            raise ValueError("cap chỉ có và bắt buộc khi mode là cap")
        return self


class XtRuleDoc(_RuleBase):
    type: Literal["XT"] = "XT"
    condition: XtCondition
    threshold: PositiveMoney | None = None
    methods: frozenset[AuthMethod] = Field(min_length=1)

    @model_validator(mode="after")
    def _threshold_matches_condition(self) -> Self:
        if (self.condition == XtCondition.THRESHOLD) != (self.threshold is not None):
            raise ValueError("threshold chỉ có và bắt buộc khi condition là threshold")
        return self


RuleDoc = Annotated[
    HmRuleDoc | NqRuleDoc | DhRuleDoc | ChRuleDoc | XtRuleDoc, Field(discriminator="type")
]


class RuleSetDoc(BaseModel):
    """Một bộ luật theo lược đồ: định dạng JSON của F15, seed/ và fixture."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_text: str | None = None  # văn bản gốc đã che, nếu có
    rules: tuple[RuleDoc, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _codes_unique(self) -> Self:
        codes = [r.code for r in self.rules]
        if len(codes) != len(set(codes)):
            raise ValueError("mã luật bị trùng")
        return self


# ---------------------------------------------------------------------------
# Điểm mơ hồ (spec 3.4) và chỗ mơ hồ (F4).
# ---------------------------------------------------------------------------


class Dimension(StrEnum):
    CD1 = "CD1"
    CD2 = "CD2"
    CD3 = "CD3"
    CD4 = "CD4"
    CD5 = "CD5"


# Điểm mơ hồ → (loại luật áp được, tên trường, các cách hiểu theo thứ tự spec 3.4).
# Thứ tự cách hiểu quyết định thứ tự tổ hợp khi cắt 64 (F5.2).
DIMENSIONS: dict[Dimension, tuple[frozenset[str], str, tuple[str, ...]]] = {
    Dimension.CD1: (frozenset({"HM"}), "scope", tuple(Scope)),
    Dimension.CD2: (frozenset({"NQ"}), "known_def", tuple(KnownDef)),
    Dimension.CD3: (frozenset({"DH"}), "mode", tuple(RaiseMode)),
    Dimension.CD4: (frozenset({"HM", "CH"}), "channels", tuple(ChannelScope)),
    Dimension.CD5: (frozenset({"HM"}), "window_kind", tuple(WindowKind)),
}


class AmbiguitySource(StrEnum):
    CATALOG = "catalog"
    AI = "ai"


class AmbiguityPoint(BaseModel):
    """Một chỗ mơ hồ: một điểm mơ hồ xuất hiện ở một luật. Danh mục và AI trả cùng kiểu này."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_code: str
    dimension: Dimension
    interpretations: tuple[str, ...] = Field(min_length=1)  # giá trị cách hiểu, theo DIMENSIONS
    selected: tuple[str, ...] = Field(min_length=1)  # F4.5: mặc định chọn hết
    quote: str  # câu hoặc cụm chữ trong văn bản gốc (F4.2)
    sources: frozenset[AmbiguitySource] = Field(min_length=1)

    @property
    def field(self) -> str:
        return DIMENSIONS[self.dimension][1]

    @model_validator(mode="after")
    def _readings_valid(self) -> Self:
        allowed = DIMENSIONS[self.dimension][2]
        if not set(self.interpretations) <= set(allowed):
            raise ValueError(f"cách hiểu không thuộc {self.dimension}: {self.interpretations}")
        if not set(self.selected) <= set(self.interpretations):
            raise ValueError("cách hiểu đã chọn phải nằm trong các cách hiểu")
        return self


# Một tổ hợp: mỗi phần tử (mã luật, tên trường, cách hiểu), sắp theo (mã luật, điểm mơ hồ).
ComboItem = tuple[str, str, str]
Combo = tuple[ComboItem, ...]
