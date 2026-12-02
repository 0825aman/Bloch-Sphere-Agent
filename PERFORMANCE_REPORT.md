# QubitLab Performance Report

**Environment Tested:** Windows 11 (Python 3.14.5, Qiskit 2.6.2, Qiskit Aer 0.18.4, Node.js / Vite 5.4.21).

---

## 1. Key Performance Optimizations Delivered in Phase 6

### A. Quantum Simulation Partial Trace Optimization ($O(4^N) \to O(2^N)$)
During Phase 6 benchmarking of 12-qubit circuits, `partial_trace_qubit()` in [`backend/app/core/simulation/bloch.py`](backend/app/core/simulation/bloch.py) was found to iterate over all $(2^N)^2$ index pairs in nested pure-Python loops for each qubit (`~402 million` Python iterations across `qubit_bloch_from_statevector` + `_compute_entanglement_info` for 12 qubits), causing timeouts on circuits >= 11 qubits.

**Resolution:**
1. Replaced the nested Python loop with exact $O(2^N)$ NumPy tensor reshape + matrix multiplication (`mat @ mat.conj().T` using C/BLAS).
2. Reused `per_qubit` purities in `_compute_entanglement_info()` inside [`backend/app/core/simulation/engine.py`](backend/app/core/simulation/engine.py), eliminating redundant partial-trace passes.
3. Replaced exponential arbitrary-state synthesis (`init_qc.initialize(...)`) inside `measure_circuit()` with exact $O(N)$ product-state preparation (`x`/`h` gates for `|0>`, `|1>`, `|+>`, `|->`).

### B. Frontend Code Splitting & Vite Chunk Isolation
Previously, `vite build` emitted a single `1,042.73 kB` main JavaScript bundle triggering >500 kB chunk warnings. Adding `manualChunks` in [`frontend/vite.config.ts`](frontend/vite.config.ts) plus `React.lazy` + `Suspense` for platform views (`HomeView`, `WorkloadsView`, `LearnDocsView`) and secondary bottom drawer tabs (`AgentChat`, `AgentActivityPanel`, `SourceTracePanel`, `CircuitHistoryPanel`, `ExportPanel`) reduced initial JS by **90.6%**.

---

## 2. Measured Quantum Simulation Benchmarks (GHZ State, 1..12 Qubits)

Measured directly via `simulate_circuit()` & `measure_circuit()` (including full `SimulationResult` serialization, reduced Bloch vectors, entanglement detection, and concurrency guard overhead):

| Qubits | Gates | Statevector Amplitudes | Statevector Est. Size | Engine Compute (`ms`) | Avg Wall Time (`ms`, 3 runs) | Process RSS (`MB`) |
|---|---|---|---|---|---|---|
| **1** | 1 | 2 | 0.000031 MB | 0.96 ms | **2.35 ms** | 93.27 MB |
| **2** | 2 | 4 | 0.000061 MB | 1.12 ms | **1.75 ms** | 93.41 MB |
| **4** | 4 | 16 | 0.000244 MB | 1.22 ms | **2.52 ms** | 93.45 MB |
| **6** | 6 | 64 | 0.000977 MB | 2.79 ms | **3.41 ms** | 93.55 MB |
| **8** | 8 | 256 | 0.003906 MB | 1.82 ms | **5.91 ms** | 93.84 MB |
| **10** | 10 | 1,024 | 0.015625 MB | 2.29 ms | **11.06 ms** | 94.97 MB |
| **12** | 12 | 4,096 | 0.062500 MB | 3.92 ms | **35.16 ms** | 100.23 MB |

- **Target NFR (< 2,000 ms up to 10 qubits):** Achieved **11.06 ms** for 10 qubits (**~180x headroom**).
- **Maximum Width (12 qubits):** Achieved **35.16 ms** at **100.23 MB RSS** (comfortably fits within a 512 MB Render Free/Starter container).
- **13-Qubit Rejection Check:** Verified rejected cleanly with `SimulationResourceError(code="QUBIT_LIMIT_EXCEEDED")` prior to Qiskit execution.

### Sampled Measurement & Concurrent Execution
| Benchmark | Measured Elapsed Time | Notes |
|---|---|---|
| `measure_circuit` (2 qubits, 1024 shots) | **335.62 ms** | Includes initial Qiskit `AerSimulator` warm-up; 2 distinct GHZ outcomes |
| `measure_circuit` (6 qubits, 1024 shots) | **182.97 ms** | 2 distinct GHZ outcomes |
| `measure_circuit` (10 qubits, 1024 shots) | **185.54 ms** | $O(N)$ product-state preparation avoids transpile explosion |
| 4 concurrent 8-qubit simulations (`ThreadPoolExecutor`) | **36.56 ms total** | Bounded by `MAX_CONCURRENT_SIMULATIONS=4` semaphore |

---

## 3. Frontend Production Bundle Metrics (`tsc && vite build`)

| Asset Chunk | Pre-Phase 6 | Phase 6 Size | Phase 6 Gzip Size |
|---|---|---|---|
| **Entry JS (`index-*.js`)** | 1,042.73 kB | **98.24 kB** (**-90.6%**) | **27.54 kB** |
| **`vendor-react` (`react`, `react-dom`, `zustand`)** | bundled in `index` | **145.45 kB** | **46.90 kB** |
| **`vendor-xyflow` (`@xyflow/react`)** | bundled in `index` | **252.61 kB** | **87.18 kB** |
| **`vendor-three` (`three`)** | bundled in `index` | **493.81 kB** | **123.78 kB** |
| **CSS (`index` + `vendor-xyflow`)** | 54.02 kB | **54.02 kB** (`38.92` + `15.10`) | **10.04 kB** |
| **Lazy Chunks** (`HomeView`, `AgentChat`, `CircuitHistoryPanel`, etc.) | bundled in `index` | **1.19 – 9.65 kB** each | **0.66 – 3.14 kB** |
| **Rollup >500 kB / Circular Chunk Warnings** | Present (1,042 kB) | **Zero warnings** | — |
