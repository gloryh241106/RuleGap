"""Hợp đồng chung số 1: kiểu dữ liệu của máy dò (CONVENTION 5.2).

Mọi kiểu ở đây bất biến và chỉ mang giá trị cụ thể: máy dò không nhận *chưa rõ* (HLD B5).
Tiền là int, đơn vị đồng. Giờ là int, tính từ 00:00 ngày 1 (spec 3.2).
Sửa tệp này phải báo người còn lại (CONVENTION 5.2).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

# ---------------------------------------------------------------------------
# Giá trị của các trường luật (spec 3.3). Giá trị chuỗi là dạng lưu trong JSON.
# ---------------------------------------------------------------------------


class RuleType(StrEnum):
    HM = "HM"  # hạn mức
    NQ = "NQ"  # người nhận quen
    DH = "DH"  # đổi hạn mức
    CH = "CH"  # thời gian chờ
    XT = "XT"  # xác thực lại


class Comparison(StrEnum):
    LE = "le"  # "tối đa X": cho phép khi tổng ≤ X
    LT = "lt"  # "dưới X": cho phép khi tổng < X


class Scope(StrEnum):
    """CD1: phạm vi cộng dồn hạn mức. Thứ tự khai báo là thứ tự cách hiểu ở spec 3.4."""

    PER_TX = "per_tx"
    PER_RECIPIENT = "per_recipient"
    ALL_NEW = "all_new"


class KnownDef(StrEnum):
    """CD2: định nghĩa người nhận quen."""

    ANY = "any"  # (a) quen sau bất kỳ lần nhận thành công nào
    SAME_SIZE = "same_size"  # (b) quen khi đã nhận một khoản ≥ X của HM người nhận mới


class RaiseMode(StrEnum):
    """CD3: hiệu lực khi đổi hạn mức."""

    NOW = "now"
    DELAYED = "delayed"


class ChannelScope(StrEnum):
    """CD4: kênh tiền ra mà hạn mức hoặc thời gian chờ áp vào."""

    TRANSFER_ONLY = "transfer_only"
    ALL_OUT = "all_out"


class WindowKind(StrEnum):
    """CD5: kiểu cửa sổ thời gian."""

    ROLLING = "rolling"
    CALENDAR = "calendar"


class AppliesTo(StrEnum):
    NEW_RECIPIENTS = "new_recipients"
    ALL_RECIPIENTS = "all_recipients"


class Trigger(StrEnum):
    """Sự kiện kích hoạt luật CH."""

    ADD_DEVICE = "add_device"
    SIM_SWAP = "sim_swap"
    NEW_RECIPIENT = "new_recipient"
    LIMIT_CHANGE = "limit_change"


class WaitMode(StrEnum):
    BLOCK = "block"  # chặn hẳn
    CAP = "cap"  # chỉ cho tối đa một số tiền mỗi giao dịch


class XtCondition(StrEnum):
    THRESHOLD = "threshold"
    NEW_RECIPIENT = "new_recipient"
    NEW_DEVICE = "new_device"
    ADD_DEVICE = "add_device"
    LIMIT_CHANGE = "limit_change"


class AuthMethod(StrEnum):
    OTP = "otp"
    PIN = "pin"
    BIOMETRIC = "biometric"


# ---------------------------------------------------------------------------
# Luật cụ thể (sau T5.5: mọi trường *chưa rõ* đã được thay bằng một cách hiểu).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HmRule:
    code: str
    amount: int  # X, > 0
    comparison: Comparison
    scope: Scope
    window_hours: int | None  # 1–24; None khi scope là PER_TX
    window_kind: WindowKind | None  # None khi scope là PER_TX
    channels: ChannelScope
    applies_to: AppliesTo


@dataclass(frozen=True)
class NqRule:
    code: str
    known_def: KnownDef


@dataclass(frozen=True)
class DhRule:
    code: str
    max_limit: int  # mức tối đa được nâng tới, > 0
    mode: RaiseMode
    delay_hours: int  # 1–72; chỉ có nghĩa khi mode là DELAYED


@dataclass(frozen=True)
class ChRule:
    code: str
    trigger: Trigger
    hours: int  # 1–72
    mode: WaitMode
    cap: int | None  # chỉ khi mode là CAP
    channels: ChannelScope


@dataclass(frozen=True)
class XtRule:
    code: str
    condition: XtCondition
    threshold: int | None  # chỉ khi condition là THRESHOLD
    methods: frozenset[AuthMethod]


ConcreteRule = HmRule | NqRule | DhRule | ChRule | XtRule
ConcreteRuleSet = tuple[ConcreteRule, ...]  # sắp theo mã luật


# ---------------------------------------------------------------------------
# Năng lực (D5) và cổng (D4b), spec 3.5.
# ---------------------------------------------------------------------------


class Capability(StrEnum):
    OTP = "D5.1"
    SIM_SWAP = "D5.2"
    OWNER_SESSION = "D5.3"
    PIN = "D5.4"
    OWNER_COOPERATES = "D5.5"


DEFAULT_CAPABILITIES: frozenset[Capability] = frozenset(
    {Capability.OTP, Capability.SIM_SWAP, Capability.OWNER_SESSION, Capability.PIN}
)


class Gate(StrEnum):
    NEW_DEVICE = "G1"
    REAUTH_OTP = "G2.otp"
    REAUTH_PIN = "G2.pin"
    REAUTH_BIOMETRIC = "G2.biometric"
    WAIT = "G3"


@dataclass(frozen=True)
class GateUse:
    """Một lần qua cổng trong chuỗi bước: cổng nào, ở bước nào, bằng năng lực nào."""

    step_index: int
    gate: Gate
    capability: Capability | None  # None khi qua G3 bằng cách chờ


# ---------------------------------------------------------------------------
# Hành động (D3, spec 3.6).
# ---------------------------------------------------------------------------


class ActionKind(StrEnum):
    TRANSFER = "transfer"
    OTHER_CHANNEL = "other_channel"
    CHANGE_LIMIT = "change_limit"
    ADD_DEVICE = "add_device"
    SIM_SWAP = "sim_swap"
    WAIT = "wait"


class OutChannel(StrEnum):
    """Kênh ra khác. Tên trừu tượng (S3)."""

    VOUCHER = "voucher"
    TOPUP = "topup"
    BILL = "bill"


@dataclass(frozen=True)
class Action:
    """Một bước trong chuỗi. Trường không dùng của từng loại để None."""

    kind: ActionKind
    hour: int  # giờ thực hiện
    recipient: str | None = None  # "A", "B", … (kẻ tấn công); "N1", "NT", … (hành trình)
    channel: OutChannel | None = None  # chỉ với OTHER_CHANNEL
    amount: int | None = None  # TRANSFER, OTHER_CHANNEL
    new_limit: int | None = None  # CHANGE_LIMIT
    until_hour: int | None = None  # WAIT: chờ tới giờ này


Steps = tuple[Action, ...]


# ---------------------------------------------------------------------------
# Kết quả của ba cách điều khiển (HLD 4.4).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SearchResult:
    """Kết quả tim_kiem cho một bộ luật cụ thể (F5.3)."""

    loss: int  # mức mất tối đa, đồng
    steps: Steps  # chuỗi ít bước nhất đạt mức đó
    unblocked_rules: tuple[str, ...]  # mã luật áp vào ít nhất một bước mà không chặn
    gates: tuple[GateUse, ...]


class JourneyOutcomeKind(StrEnum):
    PASSED = "passed"  # qua
    HELD = "held"  # bị giữ n giờ
    BLOCKED = "blocked"  # bị chặn ở bước k


@dataclass(frozen=True)
class JourneyOutcome:
    """Kết quả mo_phong một hành trình D7 (F6.1)."""

    journey_no: int  # 1–6
    outcome: JourneyOutcomeKind
    delay_hours: int | None = None  # chỉ khi HELD: độ trễ lớn nhất
    blocked_step: int | None = None  # chỉ khi BLOCKED: bước không làm được, đánh số từ 1


class StepResult(StrEnum):
    PASSED = "passed"
    BLOCKED = "blocked"
    WAIT = "wait"


@dataclass(frozen=True)
class StepDetail:
    """Một dòng của phat_lai (F7.1)."""

    action: Action
    balance_after: int
    rules_considered: tuple[str, ...]
    result: StepResult
