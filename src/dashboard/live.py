"""Live execution events for the dashboard (Phase 8 M2).

Events are *observations* emitted at stage boundaries (scoring, simulation,
persona started/finished, convergence, persisted). Emitting an event can
never influence the outcome: the channel is a sink-only callback list, and
`AssessmentExecutor` only appends events around the unchanged synchronous
pipeline. The audit record written with streaming on must be
byte-identical to the same run with streaming off (falsified in tests).
"""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Iterator

__all__ = [
    "EventChannel",
    "LiveRunRegistry",
    "get_live_registry",
]


class EventChannel:
    """Thread-safe append-only event log for one live run (bounded replay)."""

    def __init__(self, run_id: str, max_events: int = 512) -> None:
        self.run_id = run_id
        self._events: list[dict[str, object]] = []
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._done = False
        self._max_events = max_events

    def emit(self, event_type: str, **fields: object) -> None:
        with self._lock:
            if len(self._events) >= self._max_events:
                return
            self._events.append({"type": event_type, **fields})
            self._wake.set()

    def finish(self) -> None:
        with self._lock:
            self._done = True
            self._wake.set()

    def events_since(self, offset: int) -> list[dict[str, object]]:
        with self._lock:
            return list(self._events[offset:])

    def is_done(self) -> bool:
        with self._lock:
            return self._done

    def stream(
        self, offset: int = 0, *, timeout_s: float = 120.0
    ) -> Iterator[dict[str, object]]:
        """Yield events from `offset`; blocks briefly when caught up."""
        import time

        deadline = time.monotonic() + timeout_s
        cursor = offset
        while True:
            batch = self.events_since(cursor)
            if batch:
                yield from batch
                cursor += len(batch)
                continue
            if self.is_done():
                return
            if time.monotonic() >= deadline:
                return
            self._wake.wait(timeout=0.25)
            self._wake.clear()


class LiveRunRegistry:
    """Process-local registry of in-flight live runs keyed by channel id.

    Channels are keyed by a streaming token minted at submission; the
    persisted `run_id` is announced in the `persisted` event, after which
    the UI swaps to the stored report (audit record remains truth).
    """

    def __init__(self) -> None:
        self._channels: dict[str, EventChannel] = {}
        self._lock = threading.Lock()

    def create(self) -> EventChannel:
        channel = EventChannel(uuid.uuid4().hex)
        with self._lock:
            self._channels[channel.run_id] = channel
        return channel

    def get(self, channel_id: str) -> EventChannel | None:
        with self._lock:
            return self._channels.get(channel_id)

    def drop(self, channel_id: str) -> None:
        with self._lock:
            self._channels.pop(channel_id, None)


_REGISTRY = LiveRunRegistry()


def get_live_registry() -> LiveRunRegistry:
    return _REGISTRY


def format_sse(event: dict[str, object]) -> bytes:
    """Serialize one event as an SSE `data:` frame (JSON payload)."""
    return f"data: {json.dumps(event, sort_keys=True)}\n\n".encode()
