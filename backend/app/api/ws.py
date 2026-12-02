"""
WebSocket connection manager — Phase 3 & Phase 5.

Provides a ConnectionManager that tracks active WebSocket connections per
circuit_id and broadcasts simulation, circuit mutation, agent activity, and
approval events to connected clients.

Supported event types:
  simulation_started   — a simulation run has begun
  simulation_completed — authoritative SimulationResult is ready
  simulation_failed    — an error occurred during simulation
  step_result          — a single step snapshot (used by step simulation)
  measurement_result   — sampled measurement outcome
  circuit_updated      — circuit version changed (manual edit, approval, undo, restore)
  agent_activity       — live AgentActivityEvent persisted during an execution
  approval_requested   — a validated AgentApprovalRequest awaits human decision
  approval_resolved    — an approval request was approved, rejected, or invalidated
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any, Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections grouped by circuit_id.

    Supports both async coroutine broadcasts (from FastAPI routers) and
    thread-safe emission from worker threads (e.g. LangGraph agent execution
    running inside `anyio.to_thread.run_sync`).
    """

    def __init__(self) -> None:
        self._connections: dict[str, list[WebSocket]] = defaultdict(list)
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(self, circuit_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            pass
        self._connections[circuit_id].append(websocket)
        logger.info("WS connected: circuit=%s, total=%d", circuit_id, len(self._connections[circuit_id]))

    def disconnect(self, circuit_id: str, websocket: WebSocket) -> None:
        conns = self._connections.get(circuit_id, [])
        if websocket in conns:
            conns.remove(websocket)
        logger.info("WS disconnected: circuit=%s, remaining=%d", circuit_id, len(conns))

    async def broadcast(self, circuit_id: str, event: dict[str, Any]) -> None:
        """Send a JSON event to all clients subscribed to circuit_id."""
        conns = list(self._connections.get(circuit_id, []))
        if not conns:
            return
        payload = json.dumps(event, default=str)
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(circuit_id, ws)

    def emit_from_thread(self, circuit_id: str, event: dict[str, Any]) -> None:
        """
        Thread-safe fire-and-forget broadcast from a synchronous worker thread.
        No-op if no clients are connected or no event loop is active.
        """
        conns = self._connections.get(circuit_id)
        if not conns or self._loop is None or self._loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(circuit_id, event), self._loop)
        except RuntimeError:
            logger.debug("Skipped thread WS emit; event loop unavailable for circuit=%s", circuit_id)

    def connection_count(self, circuit_id: str) -> int:
        return len(self._connections.get(circuit_id, []))

    def total_connections(self) -> int:
        return sum(len(conns) for conns in self._connections.values())


# Module-level singleton — shared across simulation, circuit, and agent routers
manager = ConnectionManager()
