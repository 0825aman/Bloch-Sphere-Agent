"""
Structured logging configuration — Phase 6.

Uses structlog with contextvars so every API request, circuit mutation,
simulation, agent turn, and error log automatically carries `request_id`
without exposing API keys or secrets.
"""

from __future__ import annotations

import logging
import sys

import structlog

from app.config import Settings, settings

_CONFIGURED = False


def configure_logging(app_settings: Settings | None = None) -> None:
    """Configure stdlib + structlog formatters idempotently."""
    global _CONFIGURED
    cfg = app_settings or settings
    level = getattr(logging, cfg.log_level.upper(), logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
        force=True,
    )

    renderer = (
        structlog.processors.JSONRenderer()
        if (cfg.log_json or cfg.is_production)
        else structlog.dev.ConsoleRenderer(colors=False)
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )
    _CONFIGURED = True


def ensure_logging_configured() -> None:
    if not _CONFIGURED:
        configure_logging()
