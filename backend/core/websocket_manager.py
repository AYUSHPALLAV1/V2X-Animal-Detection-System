"""
WebSocket Connection Manager — handles real-time alert broadcasting.
"""
import asyncio
import json
import logging
from typing import Dict, Set
from datetime import datetime, timezone

from fastapi import WebSocket

logger = logging.getLogger("v2x.websocket")


class ConnectionManager:
    """Manages WebSocket connections and broadcasts alert messages."""

    def __init__(self):
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._stats = {
            "total_connections": 0,
            "total_messages_sent": 0,
            "total_broadcasts": 0,
        }

    @property
    def active_count(self) -> int:
        return len(self._connections)

    @property
    def stats(self) -> dict:
        return {**self._stats, "active_connections": self.active_count}

    async def connect(self, websocket: WebSocket):
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
            self._stats["total_connections"] += 1
        logger.info(f"WebSocket connected. Active: {self.active_count}")

    async def disconnect(self, websocket: WebSocket):
        """Unregister a WebSocket connection."""
        async with self._lock:
            self._connections.discard(websocket)
        logger.info(f"WebSocket disconnected. Active: {self.active_count}")

    async def broadcast(self, message: dict):
        """Broadcast a JSON message to ALL connected clients."""
        if not self._connections:
            return

        payload = json.dumps(message, default=str)
        self._stats["total_broadcasts"] += 1
        stale: list[WebSocket] = []

        async with self._lock:
            targets = list(self._connections)

        for ws in targets:
            try:
                await ws.send_text(payload)
                self._stats["total_messages_sent"] += 1
            except Exception:
                stale.append(ws)

        # Clean up stale connections
        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)
            logger.info(f"Removed {len(stale)} stale connection(s).")

    async def send_personal(self, websocket: WebSocket, message: dict):
        """Send a message to a specific client."""
        try:
            await websocket.send_json(message)
        except Exception:
            await self.disconnect(websocket)

    async def heartbeat(self):
        """Send periodic pings to detect dead connections."""
        while True:
            await asyncio.sleep(30)
            stale: list[WebSocket] = []
            async with self._lock:
                targets = list(self._connections)

            for ws in targets:
                try:
                    await ws.send_json({
                        "type": "HEARTBEAT",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "active_connections": self.active_count,
                    })
                except Exception:
                    stale.append(ws)

            if stale:
                async with self._lock:
                    for ws in stale:
                        self._connections.discard(ws)


# Singleton instance
ws_manager = ConnectionManager()
