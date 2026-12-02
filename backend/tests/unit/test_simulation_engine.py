"""
Regression tests for all 13 original gates from index 1.html.

For each gate applied to |0⟩ (or a known intermediate state), verify that the
resulting Bloch vector matches the theoretical prediction.

These tests are the mathematical source of truth — they ensure that
the Qiskit-based simulation engine produces the same results that
the original visualization implied.
"""

import math
import pytest
from app.core.simulation.engine import simulate_single_qubit
from app.core.simulation.results import SingleQubitSimRequest, BlochVector


def _req(gate: str, params=None, initial: BlochVector | None = None) -> SingleQubitSimRequest:
    return SingleQubitSimRequest(
        gate_type=gate,
        parameters=params or {},
        initial_bloch_vector=initial,
    )


def _approx(val: float, tol: float = 0.001) -> bool:
    return abs(val) < tol


class TestGatesFromZeroState:
    """Apply each gate to |0⟩ and verify resulting Bloch vector."""

    def test_X_flips_to_one(self):
        """X|0⟩ = |1⟩  →  Bloch: (0, 0, −1)"""
        r = simulate_single_qubit(_req("X"))
        assert math.isclose(r.bloch_vector.z, -1, rel_tol=0.001)
        assert _approx(r.bloch_vector.x)
        assert _approx(r.bloch_vector.y)

    def test_Y_flips_to_one(self):
        """Y|0⟩ = i|1⟩  →  Bloch: (0, 0, −1) (global phase doesn't affect Bloch vector)"""
        r = simulate_single_qubit(_req("Y"))
        assert math.isclose(r.bloch_vector.z, -1, rel_tol=0.001)

    def test_Z_leaves_zero(self):
        """Z|0⟩ = |0⟩  →  Bloch: (0, 0, 1)"""
        r = simulate_single_qubit(_req("Z"))
        assert math.isclose(r.bloch_vector.z, 1, rel_tol=0.001)
        assert _approx(r.bloch_vector.x)
        assert _approx(r.bloch_vector.y)

    def test_H_creates_plus_state(self):
        """H|0⟩ = |+⟩  →  Bloch: (1, 0, 0)"""
        r = simulate_single_qubit(_req("H"))
        assert math.isclose(r.bloch_vector.x, 1, rel_tol=0.001)
        assert _approx(r.bloch_vector.y)
        assert _approx(r.bloch_vector.z)

    def test_S_phase_gate(self):
        """S|0⟩ = |0⟩ (phase only matters in superposition) → Bloch: (0, 0, 1)"""
        r = simulate_single_qubit(_req("S"))
        assert math.isclose(r.bloch_vector.z, 1, rel_tol=0.001)

    def test_T_gate(self):
        """T|0⟩ = |0⟩ → Bloch: (0, 0, 1)"""
        r = simulate_single_qubit(_req("T"))
        assert math.isclose(r.bloch_vector.z, 1, rel_tol=0.001)

    def test_SX_sqrt_x(self):
        """√X|0⟩ should not equal |1⟩ — should be an intermediate state."""
        r = simulate_single_qubit(_req("SX"))
        # Bloch z should be 0 (midpoint between |0⟩ and |1⟩ on X rotation)
        assert math.isclose(r.bloch_vector.z, 0, abs_tol=0.01)


class TestGatesFromPlusState:
    """Apply gates to |+⟩ = H|0⟩ to test phase gate effects on superposition."""

    def _plus_state(self) -> BlochVector:
        return simulate_single_qubit(_req("H")).bloch_vector

    def test_S_on_plus_rotates_to_plus_i(self):
        """S|+⟩ = |+i⟩  →  Bloch: (0, 1, 0)"""
        plus = self._plus_state()
        r = simulate_single_qubit(_req("S", initial=plus))
        assert math.isclose(r.bloch_vector.y, 1, rel_tol=0.001)
        assert _approx(r.bloch_vector.x)
        assert _approx(r.bloch_vector.z)

    def test_Sdg_on_plus_rotates_to_minus_i(self):
        """S†|+⟩ = |-i⟩  →  Bloch: (0, −1, 0)"""
        plus = self._plus_state()
        r = simulate_single_qubit(_req("Sdg", initial=plus))
        assert math.isclose(r.bloch_vector.y, -1, rel_tol=0.001)

    def test_T_on_plus(self):
        """T|+⟩ = intermediate state at φ = 45°  →  Bloch: (√2/2, √2/2, 0)"""
        plus = self._plus_state()
        r = simulate_single_qubit(_req("T", initial=plus))
        expected = math.sqrt(2) / 2
        assert math.isclose(r.bloch_vector.x, expected, rel_tol=0.001)
        assert math.isclose(r.bloch_vector.y, expected, rel_tol=0.001)

    def test_Tdg_on_plus(self):
        """T†|+⟩  →  Bloch: (√2/2, −√2/2, 0)"""
        plus = self._plus_state()
        r = simulate_single_qubit(_req("Tdg", initial=plus))
        expected = math.sqrt(2) / 2
        assert math.isclose(r.bloch_vector.x, expected, rel_tol=0.001)
        assert math.isclose(r.bloch_vector.y, -expected, rel_tol=0.001)


class TestCustomRotationGates:
    def test_RZ_90_on_plus_gives_plus_i(self):
        """Rz(π/2)|+⟩ = |+i⟩  →  Bloch: (0, 1, 0)"""
        plus_bv = simulate_single_qubit(_req("H")).bloch_vector
        r = simulate_single_qubit(_req("RZ", {"theta": math.pi / 2}, initial=plus_bv))
        assert math.isclose(r.bloch_vector.y, 1, rel_tol=0.001)
        assert _approx(r.bloch_vector.x)

    def test_RX_180_flips_zero_to_one(self):
        """Rx(π)|0⟩ = −i|1⟩  →  Bloch: (0, 0, −1)"""
        r = simulate_single_qubit(_req("RX", {"theta": math.pi}))
        assert math.isclose(r.bloch_vector.z, -1, rel_tol=0.001)

    def test_RY_180_flips_zero_to_one(self):
        """Ry(π)|0⟩ = |1⟩  →  Bloch: (0, 0, −1)"""
        r = simulate_single_qubit(_req("RY", {"theta": math.pi}))
        assert math.isclose(r.bloch_vector.z, -1, rel_tol=0.001)

    def test_RZ_zero_leaves_state_unchanged(self):
        """Rz(0)|0⟩ = |0⟩  →  Bloch: (0, 0, 1)"""
        r = simulate_single_qubit(_req("RZ", {"theta": 0.0}))
        assert math.isclose(r.bloch_vector.z, 1, rel_tol=0.001)
