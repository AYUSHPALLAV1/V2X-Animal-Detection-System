"""
Async Event Bus — decouples detection → alert → broadcast → log pipeline.
"""
import asyncio
import logging
from typing import Callable, Dict, List

logger = logging.getLogger("v2x.eventbus")

# Event types
DETECTION_NEW = "DETECTION_NEW"
ALERT_CREATED = "ALERT_CREATED"
ZONE_STATUS_CHANGE = "ZONE_STATUS_CHANGE"
VIDEO_SOURCE_CHANGED = "VIDEO_SOURCE_CHANGED"
SYSTEM_STATUS = "SYSTEM_STATUS"


class EventBus:
    """Simple async publish-subscribe event bus."""

    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = {}

    def subscribe(self, event_type: str, callback: Callable):
        """Register a callback for an event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)
        logger.debug(f"Subscribed to {event_type}: {callback.__name__}")

    def unsubscribe(self, event_type: str, callback: Callable):
        """Remove a callback."""
        if event_type in self._subscribers:
            self._subscribers[event_type] = [
                cb for cb in self._subscribers[event_type] if cb != callback
            ]

    async def publish(self, event_type: str, data: dict = None):
        """Publish an event to all subscribers."""
        callbacks = self._subscribers.get(event_type, [])
        if not callbacks:
            return

        for callback in callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(data or {})
                else:
                    callback(data or {})
            except Exception as e:
                logger.error(f"Event handler error [{event_type}]: {e}")


# Singleton
event_bus = EventBus()
