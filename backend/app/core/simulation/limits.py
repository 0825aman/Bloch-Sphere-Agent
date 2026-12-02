"""
Quantum Simulation Resource Limits, Concurrency Semaphore & Timeout Guard — Phase 6.

Protects the server process against memory exhaustion (2^N complex128 statevectors),
excessive gate counts / measurement shots, CPU starvation, and runaway simulation tasks.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import threading
from typing import Callable, Optional, TypeVar

from app.config import Settings, settings
from app.core.circuit.models import Circuit

T = TypeVar("T")


class SimulationResourceError(Exception):
    """Raised when a simulation exceeds configured hardware or time bounds."""

    def __init__(self, code: str, message: str, *, http_status: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def estimate_statevector_memory_mb(num_qubits: int) -> float:
    """
    Estimate memory for a single 2^N complex128 statevector array in megabytes.
    """
    if num_qubits <= 0:
        return 0.0
    bytes_needed = (1 << num_qubits) * 16
    return bytes_needed / (1024.0 * 1024.0)


def validate_simulation_resources(
    circuit: Circuit,
    *,
    shots: Optional[int] = None,
    app_settings: Optional[Settings] = None,
) -> None:
    """
    Verify circuit size, estimated memory footprint, and shots against limits
    before invoking Qiskit Aer. Raises `SimulationResourceError` on violations.
    """
    cfg = app_settings or settings

    if circuit.num_qubits > cfg.max_circuit_qubits:
        raise SimulationResourceError(
            "QUBIT_LIMIT_EXCEEDED",
            (
                f"Circuit has {circuit.num_qubits} qubits, which exceeds the configured "
                f"server limit of {cfg.max_circuit_qubits} qubits."
            ),
            http_status=422,
        )

    if len(circuit.gates) > cfg.max_circuit_gates:
        raise SimulationResourceError(
            "GATE_LIMIT_EXCEEDED",
            (
                f"Circuit has {len(circuit.gates)} gates, exceeding the configured "
                f"maximum of {cfg.max_circuit_gates} gates."
            ),
            http_status=422,
        )

    est_mb = estimate_statevector_memory_mb(circuit.num_qubits)
    if est_mb > cfg.max_simulation_memory_mb:
        raise SimulationResourceError(
            "MEMORY_LIMIT_EXCEEDED",
            (
                f"Estimated statevector memory ({est_mb:.2f} MB) exceeds the configured "
                f"cap of {cfg.max_simulation_memory_mb:.2f} MB."
            ),
            http_status=422,
        )

    if shots is not None and shots > cfg.max_simulation_shots:
        raise SimulationResourceError(
            "SHOT_LIMIT_EXCEEDED",
            (
                f"Requested {shots} measurement shots exceeds the maximum of "
                f"{cfg.max_simulation_shots} shots."
            ),
            http_status=422,
        )


_SEMAPHORE_LOCK = threading.Lock()
_SEMAPHORE_CAPACITY = 0
_SEMAPHORE: Optional[threading.BoundedSemaphore] = None


def _get_concurrency_semaphore(max_concurrent: int) -> threading.BoundedSemaphore:
    global _SEMAPHORE_CAPACITY, _SEMAPHORE
    cap = max(1, max_concurrent)
    with _SEMAPHORE_LOCK:
        if _SEMAPHORE is None or _SEMAPHORE_CAPACITY != cap:
            _SEMAPHORE_CAPACITY = cap
            _SEMAPHORE = threading.BoundedSemaphore(cap)
        return _SEMAPHORE


def run_bounded_simulation(
    fn: Callable[[], T],
    *,
    app_settings: Optional[Settings] = None,
) -> T:
    """
    Execute a simulation callable inside a bounded concurrency semaphore and
    wall-clock execution timeout.
    """
    cfg = app_settings or settings
    sem = _get_concurrency_semaphore(cfg.max_concurrent_simulations)
    acquired = sem.acquire(timeout=0.1)
    if not acquired:
        raise SimulationResourceError(
            "CONCURRENCY_LIMIT_EXCEEDED",
            (
                f"All {cfg.max_concurrent_simulations} simulation worker slots are busy. "
                "Please retry shortly."
            ),
            http_status=429,
        )

    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(fn)
        try:
            return future.result(timeout=max(0.05, cfg.simulation_timeout_seconds))
        except FuturesTimeoutError as exc:
            future.cancel()
            raise SimulationResourceError(
                "SIMULATION_TIMEOUT",
                (
                    f"Simulation exceeded the {cfg.simulation_timeout_seconds}s "
                    "execution time limit."
                ),
                http_status=504,
            ) from exc
    finally:
        # Don't block caller if timed-out worker thread is still winding down
        executor.shutdown(wait=False)
        sem.release()
