# QubitLab Testing Strategy & Verification Summary

QubitLab separates **deterministic offline verification** (run automatically on every PR and before releases with zero external network dependencies) from **opt-in live LLM evaluation** (run manually when live Groq/watsonx/Ollama endpoints are configured).

---

## 1. Test Pyramid & Executed Suites

| Layer | Suite | Scope | Latest Verified Result |
|---|---|---|---|
| **Backend Unit** | `tests/unit/` | Circuit validator, mutation service, Bloch partial trace, Qiskit statevector & step/measurement engine, semantic diff & OpenQASM/CSV/Markdown exporter, LLM gateway quotas & provider factory, LangGraph 20-tool orchestration, Alembic linear migrations (`<base> -> 0005_phase6_production` + downgrade/re-upgrade), online SQLite backup & restore | Included in **`222 passed`** (`-m "not agent_eval"`) |
| **Backend Integration** | `tests/integration/` | REST circuit CRUD + optimistic version conflicts (`409`), session ownership (`401`/`403`/WS `1008`), simulation `/run`/`/evidence`/`/measure` + WebSocket streaming, scripted agent read/write/approval/rejection/stale-approval flows, Phase 6 security headers/rate limiting/payload cap/session revocation, `/health/ready` `503` degradation, `structlog` JSON request-ID correlation, qubit/gate/shot/memory/concurrency/timeout bounds, and 13-step full E2E lifecycle | Included in **`222 passed`** (`-m "not agent_eval"`) |
| **Backend Live LLM Eval** | `tests/evaluation/test_agent_qa.py` | 10 real-provider Q&A evaluation prompts (`-m agent_eval`) requiring external provider API key & `RUN_AGENT_EVAL=1` | **`10 deselected`** in offline runs (untested without live provider credentials) |
| **Frontend Unit & Component** | `frontend/src/**/*.test.ts*` | Bloch coordinates math (13), `useAutoSimulation` debouncing/guards (1), `AgentChat` + `SettingsPanel` (4), UI-UX views & theme switching (4), Phase 5 Activity/Trace/History/Diff/Export panels (6), Phase 6 `ErrorBoundary` recovery, ARIA `tablist`/`tab` lazy loading, AI-disabled UX, simulation error badge, & URL resolution (4) | **`6 test files / 32 tests passed`** |
| **Frontend Build & Typecheck** | `npx tsc --noEmit && vite build` | Full TypeScript strict check + Rollup production bundle build | **Passed (`5.96s`, zero warnings)** |
| **Database CLI & Static Checks** | `scripts/backup_db.py`, `alembic heads`, `compileall`, `pip check` | Backup -> `PRAGMA integrity_check` -> safety snapshot restore; single Alembic head verified; zero broken Python deps | **All passed** |

---

## 2. Running All Checks Locally

### Backend Offline Test Suite
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -m "not agent_eval" -s -p no:faulthandler   # Windows
# Or on Linux / macOS:
pytest -m "not agent_eval" -v
```
*(Pass `-s -p no:faulthandler` on Windows when Qiskit Aer native DLL initialization conflicts with pytest's stdio fd capture.)*

### Database Migration & Backup Verification
```bash
cd backend
python -m alembic heads
python -m alembic upgrade head
python scripts/backup_db.py backup
```

### Frontend Unit Tests & Production Build
```bash
cd frontend
npx tsc --noEmit
npm test -- --run
npm run build
```

### Opt-In Live LLM Evaluation
```bash
cd backend
RUN_AGENT_EVAL=1 pytest tests/evaluation/test_agent_qa.py -m agent_eval -v
```

---

## 3. Continuous Integration (`.github/workflows/ci.yml`)

GitHub Actions automatically runs three jobs on pushes and pull requests to `main`/`master`:
1. **`backend-test`**: Python 3.12 install, `compileall`, `alembic upgrade head`, offline `pytest -m "not agent_eval"`, and `scripts/backup_db.py backup` + `verify`.
2. **`frontend-test-and-build`**: Node 20 `npm ci`, `npm audit --omit=dev --audit-level=high`, `npx tsc --noEmit`, `npm test -- --run`, and `vite build`.
3. **`docker-build-check`**: Validates [`Dockerfile`](Dockerfile) multi-stage image builds cleanly.

---

## 4. Explicit Verification Scope Boundaries
The following checks were **not** executed against live external infrastructure in this offline workspace:
- **Local Docker image build:** Docker Engine `29.5.2` is reachable and neither `node:20-alpine` nor `python:3.12-slim` is cached locally; pulling metadata from Docker Hub (`https://auth.docker.io/token`) is blocked on this workstation by `tls: failed to verify certificate: x509: certificate signed by unknown authority` (workstation proxy/CA trust boundary), so full container build verification runs in GitHub Actions CI (`docker-build-check` in [`.github/workflows/ci.yml`](.github/workflows/ci.yml)) and Render's hosted Docker build (`render.yaml`, `docker-compose.yml`, and `.github/workflows/ci.yml` were YAML-validated locally).
- **Live Render cloud deploy:** No live paid or free Render service was provisioned in this session.
- **Playwright full browser automation & live Groq/watsonx API calls:** Tested deterministically via `TestClient`, Vitest/jsdom, and scripted `BaseChatModel` fixtures; external provider Q&A (`10` `agent_eval` tests) requires an active network key and `RUN_AGENT_EVAL=1`.
