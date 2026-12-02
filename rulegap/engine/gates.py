"""Bộ đánh giá cổng (spec 3.5, HLD 4.2).

Public API:
- `GatePass(gate, capability)`: one gate passed and the capability used (None for G3).
- `METHOD_GATE`: XT method -> G2 gate.
- `pass_gate(gate, capabilities, sim_swapped) -> GatePass | None`
- `pass_gates(gates, capabilities, sim_swapped) -> tuple[GatePass, ...] | None`: every gate
  must pass (several XT methods); gates are tried in sorted order for determinism.
"""

from __future__ import annotations

from dataclasses import dataclass

from rulegap.engine.types import AuthMethod, Capability, Gate


@dataclass(frozen=True)
class GatePass:
    gate: Gate
    capability: Capability | None


METHOD_GATE: dict[AuthMethod, Gate] = {
    AuthMethod.OTP: Gate.REAUTH_OTP,
    AuthMethod.PIN: Gate.REAUTH_PIN,
    AuthMethod.BIOMETRIC: Gate.REAUTH_BIOMETRIC,
}

# Spec 3.5 table: options in preference order, as (capability, needs a done SIM swap).
_OPTIONS: dict[Gate, tuple[tuple[Capability, bool], ...]] = {
    Gate.NEW_DEVICE: ((Capability.OWNER_SESSION, False), (Capability.OWNER_COOPERATES, False)),
    Gate.REAUTH_OTP: (
        (Capability.OTP, False),
        (Capability.SIM_SWAP, True),
        (Capability.OWNER_COOPERATES, False),
    ),
    Gate.REAUTH_PIN: ((Capability.PIN, False), (Capability.OWNER_COOPERATES, False)),
    Gate.REAUTH_BIOMETRIC: ((Capability.OWNER_COOPERATES, False),),
    Gate.WAIT: (),  # G3: no capability passes; only waiting it out (rules.hold_ends)
}


def pass_gate(
    gate: Gate, capabilities: frozenset[Capability], sim_swapped: bool
) -> GatePass | None:
    for capability, needs_swap in _OPTIONS[gate]:
        if capability in capabilities and (sim_swapped or not needs_swap):
            return GatePass(gate, capability)
    return None


def pass_gates(
    gates: frozenset[Gate], capabilities: frozenset[Capability], sim_swapped: bool
) -> tuple[GatePass, ...] | None:
    passes = []
    for gate in sorted(gates):
        passed = pass_gate(gate, capabilities, sim_swapped)
        if passed is None:
            return None
        passes.append(passed)
    return tuple(passes)
