from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import json
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(slots=True)
class TranscriptEvent:
    seq: int
    event: str
    session_id: str
    timestamp: str
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "event": self.event,
            "session_id": self.session_id,
            "timestamp": self.timestamp,
            "data": self.data,
        }


class TranscriptWriter:
    def __init__(self, transcript_path: Path, session_id: str):
        self.transcript_path = transcript_path
        self.session_id = session_id
        self.transcript_path.parent.mkdir(parents=True, exist_ok=True)
        self._seq = 0

    def append(self, event: str, **data: Any) -> TranscriptEvent:
        self._seq += 1
        entry = TranscriptEvent(
            seq=self._seq,
            event=event,
            session_id=self.session_id,
            timestamp=utc_now_iso(),
            data=data,
        )
        with self.transcript_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry.to_dict(), ensure_ascii=False) + "\n")
        return entry


def load_events(transcript_path: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    if not transcript_path.exists():
        return events
    with transcript_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            events.append(json.loads(stripped))
    return events


def find_last_event(transcript_path: Path, event_name: str) -> dict[str, Any] | None:
    for event in reversed(load_events(transcript_path)):
        if event.get("event") == event_name:
            return event
    return None


def tail_events(transcript_path: Path, limit: int) -> list[dict[str, Any]]:
    if limit <= 0:
        return []
    return load_events(transcript_path)[-limit:]

