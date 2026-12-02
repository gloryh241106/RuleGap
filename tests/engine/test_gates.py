"""Bảng cổng và năng lực (spec 3.5)."""

import pytest

from rulegap.engine.gates import METHOD_GATE, GatePass, pass_gate, pass_gates
from rulegap.engine.types import AuthMethod, Capability, Gate

ALL = frozenset(Capability)
NONE: frozenset[Capability] = frozenset()


def caps(*items):
    return frozenset(items)


@pytest.mark.parametrize(
    ("capability", "passed"),
    [
        (Capability.OWNER_SESSION, True),
        (Capability.OWNER_COOPERATES, True),
        (Capability.OTP, False),
    ],
)
def test_3_5_g1_passes_only_with_owner_session_or_cooperation(capability, passed):
    result = pass_gate(Gate.NEW_DEVICE, caps(capability), False)
    assert (result == GatePass(Gate.NEW_DEVICE, capability)) is passed
    assert (result is None) is not passed


def test_3_5_g2_otp_passes_with_d5_1():
    assert pass_gate(Gate.REAUTH_OTP, caps(Capability.OTP), False) == GatePass(
        Gate.REAUTH_OTP, Capability.OTP
    )


def test_3_5_g2_otp_with_d5_2_needs_a_done_sim_swap():
    assert pass_gate(Gate.REAUTH_OTP, caps(Capability.SIM_SWAP), False) is None
    assert pass_gate(Gate.REAUTH_OTP, caps(Capability.SIM_SWAP), True) == GatePass(
        Gate.REAUTH_OTP, Capability.SIM_SWAP
    )


def test_3_5_g2_otp_passes_with_d5_5():
    result = pass_gate(Gate.REAUTH_OTP, caps(Capability.OWNER_COOPERATES), False)
    assert result == GatePass(Gate.REAUTH_OTP, Capability.OWNER_COOPERATES)


def test_3_5_g2_otp_prefers_d5_1_when_several_capabilities_pass():
    assert pass_gate(Gate.REAUTH_OTP, ALL, True).capability is Capability.OTP


def test_3_5_g2_pin_passes_with_d5_4_or_d5_5():
    assert pass_gate(Gate.REAUTH_PIN, caps(Capability.PIN), False).capability is Capability.PIN
    assert pass_gate(Gate.REAUTH_PIN, caps(Capability.OWNER_COOPERATES), False) is not None
    assert pass_gate(Gate.REAUTH_PIN, caps(Capability.OTP), False) is None


def test_3_5_g2_biometric_passes_only_with_d5_5():
    no_d5_5 = ALL - {Capability.OWNER_COOPERATES}
    assert pass_gate(Gate.REAUTH_BIOMETRIC, no_d5_5, True) is None
    assert pass_gate(Gate.REAUTH_BIOMETRIC, ALL, True).capability is Capability.OWNER_COOPERATES


def test_3_5_g3_is_never_passed_by_a_capability():
    assert pass_gate(Gate.WAIT, ALL, True) is None


def test_3_5_xt_with_several_methods_must_pass_each_in_sorted_order():
    gates = frozenset({Gate.REAUTH_PIN, Gate.REAUTH_OTP})
    result = pass_gates(gates, caps(Capability.OTP, Capability.PIN), False)
    assert result == (
        GatePass(Gate.REAUTH_OTP, Capability.OTP),
        GatePass(Gate.REAUTH_PIN, Capability.PIN),
    )


def test_3_5_xt_fails_when_one_of_several_methods_fails():
    gates = frozenset({Gate.REAUTH_PIN, Gate.REAUTH_OTP})
    assert pass_gates(gates, caps(Capability.OTP), False) is None


def test_3_5_no_gates_needed_passes_trivially():
    assert pass_gates(frozenset(), NONE, False) == ()


def test_3_3_each_xt_method_maps_to_one_g2_gate():
    assert METHOD_GATE == {
        AuthMethod.OTP: Gate.REAUTH_OTP,
        AuthMethod.PIN: Gate.REAUTH_PIN,
        AuthMethod.BIOMETRIC: Gate.REAUTH_BIOMETRIC,
    }
