"""In-memory conversation context (SRS FR-25). Bounded and expiring; nothing here is persisted.

A session remembers the employee ID the user gave (demo identifiers, not credentials, SR-009), the
workflow that is waiting for missing details, and the last few turns.
"""
from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

MAX_SESSIONS = 500
TTL_SECONDS = 30 * 60
MAX_TURNS = 6


@dataclass
class Session:
    session_id: str
    employee_id: Optional[str] = None
    pending_intent: Optional[str] = None
    last_intent: Optional[str] = None
    pending_slots: Dict[str, Any] = field(default_factory=dict)
    turns: List[Dict[str, str]] = field(default_factory=list)
    touched: float = field(default_factory=time.monotonic)

    def remember(self, user: str, assistant: str) -> None:
        self.turns.append({"user": user[:500], "assistant": assistant[:500]})
        del self.turns[:-MAX_TURNS]


class SessionStore:
    def __init__(self, ttl: float = TTL_SECONDS, max_sessions: int = MAX_SESSIONS, clock=time.monotonic):
        self._ttl, self._max, self._clock = ttl, max_sessions, clock
        self._items: "OrderedDict[str, Session]" = OrderedDict()
        self._lock = threading.Lock()

    def get_or_create(self, session_id: Optional[str]) -> Session:
        now = self._clock()
        with self._lock:
            for sid in [k for k, v in self._items.items() if now - v.touched > self._ttl]:
                del self._items[sid]
            if session_id and session_id in self._items:
                s = self._items[session_id]
                s.touched = now
                self._items.move_to_end(session_id)
                return s
            s = Session(session_id=session_id or uuid.uuid4().hex[:16], touched=now)
            self._items[s.session_id] = s
            while len(self._items) > self._max:
                self._items.popitem(last=False)
            return s

    def __len__(self) -> int:
        return len(self._items)
