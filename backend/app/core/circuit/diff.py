"""
Semantic circuit diff engine — Phase 5.

Computes structural differences between two canonical Circuit snapshots
(added/removed/modified gates, parameter changes, control-target wiring changes,
and qubit configuration changes) without falling back to raw JSON string diffs.
"""

from __future__ import annotations

from typing import Any, Optional

from app.core.circuit.models import Circuit, Gate


def _coerce_circuit(value: Circuit | dict[str, Any]) -> Circuit:
    if isinstance(value, Circuit):
        return value
    return Circuit.model_validate(value)


def _gate_summary(gate: Gate) -> dict[str, Any]:
    params: dict[str, float] = {}
    if gate.parameters.theta is not None:
        params["theta"] = gate.parameters.theta
    if gate.parameters.phi is not None:
        params["phi"] = gate.parameters.phi
    if gate.parameters.lam is not None:
        params["lam"] = gate.parameters.lam
    return {
        "gate_id": gate.id,
        "type": gate.type.value,
        "step": gate.step,
        "targets": list(gate.targets),
        "controls": list(gate.controls),
        "parameters": params,
    }


def _describe_gate(g: Gate) -> str:
    ctrl_part = f" (ctrl {','.join(g.controls)})" if g.controls else ""
    param_part = f" (theta={g.parameters.theta:.4f})" if g.parameters.theta is not None else ""
    return f"{g.type.value}{ctrl_part} on {','.join(g.targets)} at step {g.step}{param_part}"


def compute_circuit_diff(
    before_raw: Circuit | dict[str, Any],
    after_raw: Circuit | dict[str, Any],
) -> dict[str, Any]:
    """
    Compare two circuit states and return a semantic structural diff dictionary.
    """
    before = _coerce_circuit(before_raw)
    after = _coerce_circuit(after_raw)

    name_changed = (
        {"before": before.name, "after": after.name}
        if before.name != after.name
        else None
    )

    # ── Qubit configuration changes ──────────────────────────────────────────
    before_qubits = {q.id: q for q in before.qubits}
    after_qubits = {q.id: q for q in after.qubits}

    added_qubits = [
        {"qubit_id": q.id, "index": q.index, "label": q.label, "initial_state": q.initial_state.value}
        for qid, q in after_qubits.items()
        if qid not in before_qubits
    ]
    removed_qubits = [
        {"qubit_id": q.id, "index": q.index, "label": q.label, "initial_state": q.initial_state.value}
        for qid, q in before_qubits.items()
        if qid not in after_qubits
    ]
    reconfigured_qubits: list[dict[str, Any]] = []
    for qid in sorted(set(before_qubits) & set(after_qubits)):
        qb = before_qubits[qid]
        qa = after_qubits[qid]
        changes: list[str] = []
        if qb.label != qa.label:
            changes.append(f"label '{qb.label}' -> '{qa.label}'")
        if qb.initial_state != qa.initial_state:
            changes.append(f"initial_state {qb.initial_state.value} -> {qa.initial_state.value}")
        if qb.index != qa.index:
            changes.append(f"index {qb.index} -> {qa.index}")
        if changes:
            reconfigured_qubits.append(
                {
                    "qubit_id": qid,
                    "before": {"label": qb.label, "initial_state": qb.initial_state.value, "index": qb.index},
                    "after": {"label": qa.label, "initial_state": qa.initial_state.value, "index": qa.index},
                    "changes": changes,
                }
            )

    # ── Gate-level semantic diff ─────────────────────────────────────────────
    before_gates = {g.id: g for g in before.gates}
    after_gates = {g.id: g for g in after.gates}

    added_gates = [
        {**_gate_summary(after_gates[gid]), "description": f"Added {_describe_gate(after_gates[gid])}"}
        for gid in sorted(set(after_gates) - set(before_gates), key=lambda k: (after_gates[k].step, k))
    ]
    removed_gates = [
        {**_gate_summary(before_gates[gid]), "description": f"Removed {_describe_gate(before_gates[gid])}"}
        for gid in sorted(set(before_gates) - set(after_gates), key=lambda k: (before_gates[k].step, k))
    ]

    modified_gates: list[dict[str, Any]] = []
    for gid in sorted(set(before_gates) & set(after_gates), key=lambda k: (after_gates[k].step, k)):
        gb = before_gates[gid]
        ga = after_gates[gid]
        mod_details: list[str] = []
        param_changes: list[dict[str, Any]] = []
        wiring_changed = False

        if gb.type != ga.type:
            mod_details.append(f"type {gb.type.value} -> {ga.type.value}")
        if gb.step != ga.step:
            mod_details.append(f"step {gb.step} -> {ga.step}")
        if gb.targets != ga.targets:
            mod_details.append(f"targets {gb.targets} -> {ga.targets}")
            wiring_changed = True
        if gb.controls != ga.controls:
            mod_details.append(f"controls {gb.controls} -> {ga.controls}")
            wiring_changed = True

        for pname in ("theta", "phi", "lam"):
            vb = getattr(gb.parameters, pname)
            va = getattr(ga.parameters, pname)
            if vb != va:
                delta: Optional[float] = (
                    round(va - vb, 6) if (vb is not None and va is not None) else None
                )
                param_changes.append({"parameter": pname, "before": vb, "after": va, "delta": delta})
                mod_details.append(f"{pname} {vb} -> {va}")

        if mod_details:
            modified_gates.append(
                {
                    "gate_id": gid,
                    "before": _gate_summary(gb),
                    "after": _gate_summary(ga),
                    "wiring_changed": wiring_changed,
                    "parameter_changes": param_changes,
                    "changes": mod_details,
                    "description": f"Modified gate {gb.type.value} ({'; '.join(mod_details)})",
                }
            )

    summary_parts: list[str] = []
    if added_gates:
        summary_parts.append(f"+{len(added_gates)} gate(s)")
    if removed_gates:
        summary_parts.append(f"-{len(removed_gates)} gate(s)")
    if modified_gates:
        summary_parts.append(f"~{len(modified_gates)} gate(s) modified")
    if added_qubits or removed_qubits or reconfigured_qubits:
        summary_parts.append(
            f"{len(added_qubits) + len(removed_qubits) + len(reconfigured_qubits)} qubit change(s)"
        )
    if name_changed:
        summary_parts.append(f"renamed to '{after.name}'")
    summary = ", ".join(summary_parts) if summary_parts else "No structural changes"

    total_changes = (
        len(added_gates)
        + len(removed_gates)
        + len(modified_gates)
        + len(added_qubits)
        + len(removed_qubits)
        + len(reconfigured_qubits)
        + (1 if name_changed else 0)
    )

    return {
        "from_version": before.version,
        "to_version": after.version,
        "summary": summary,
        "name_changed": name_changed,
        "qubit_changes": {
            "added": added_qubits,
            "removed": removed_qubits,
            "reconfigured": reconfigured_qubits,
        },
        "added_gates": added_gates,
        "removed_gates": removed_gates,
        "modified_gates": modified_gates,
        "stats": {
            "total_changes": total_changes,
            "added_count": len(added_gates),
            "removed_count": len(removed_gates),
            "modified_count": len(modified_gates),
            "qubit_change_count": len(added_qubits) + len(removed_qubits) + len(reconfigured_qubits),
            "gate_count_before": len(before.gates),
            "gate_count_after": len(after.gates),
            "qubit_count_before": before.num_qubits,
            "qubit_count_after": after.num_qubits,
        },
    }
