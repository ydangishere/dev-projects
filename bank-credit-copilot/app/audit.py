"""Masked audit trail backed by PostgreSQL, with append-only JSONL fallback."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .database import PostgresStore

_LOCK = threading.Lock()


class AuditLog:
    def __init__(self, path: Path, database: PostgresStore | None = None):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.database = database
        self.database_error: str | None = None

    @property
    def backend(self) -> str:
        return "postgresql-jsonb" if self.database and not self.database_error else "jsonl-file"

    def write(self, event: str, payload: dict) -> str:
        record = {"audit_id": uuid.uuid4().hex[:12],
                  "at": datetime.now(UTC).isoformat(timespec="seconds"),
                  "event": event, **payload}
        if self.database and not self.database_error:
            try:
                self.database.insert_audit(record)
                return record["audit_id"]
            except Exception as exc:  # noqa: BLE001 - preserve audit locally if PostgreSQL is down
                self.database_error = f"{type(exc).__name__}: {str(exc)[:200]}"
        with _LOCK, self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record["audit_id"]

    def tail(self, limit: int = 20) -> list[dict]:
        if self.database and not self.database_error:
            try:
                return self.database.tail_audit(limit)
            except Exception as exc:  # noqa: BLE001 - the API can still expose the local fallback
                self.database_error = f"{type(exc).__name__}: {str(exc)[:200]}"
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(line) for line in reversed(lines) if line.strip()]

    def status(self) -> dict:
        return {"backend": self.backend, "error": self.database_error}
