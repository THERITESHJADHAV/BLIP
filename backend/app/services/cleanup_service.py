"""Background cleanup service for temporary in-memory sessions."""

import asyncio
import logging

from ..config import get_settings
from .session_service import session_service

logger = logging.getLogger("blip.cleanup")


async def run_cleanup_loop(stop_event: asyncio.Event) -> None:
    """Periodically purge expired and stopped sessions from memory."""
    settings = get_settings()
    while not stop_event.is_set():
        try:
            removed = session_service.cleanup_expired_and_stopped()
            if removed:
                logger.info("Cleaned up %d expired/stopped session(s).", removed)
        except Exception as exc:
            logger.warning("Cleanup loop error: %s", type(exc).__name__)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=settings.cleanup_interval_seconds)
        except asyncio.TimeoutError:
            continue
