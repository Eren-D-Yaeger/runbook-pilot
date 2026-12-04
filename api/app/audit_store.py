"""SQLite-backed incident ticket, idempotent execution, approval, and rollback audit store."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class IncidentAuditStore:
    def __init__(self, db_path: str | Path = "runbook_audit.db") -> None:
        self.db_path = str(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    idempotency_key TEXT UNIQUE,
                    created_at TEXT NOT NULL,
                    signal TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'OPEN',
                    approved_by TEXT,
                    approved_at TEXT,
                    rolled_back_by TEXT,
                    rolled_back_at TEXT,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def create_or_get(
        self,
        signal: str,
        severity: str,
        recommended_action: str,
        metadata: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._connect() as conn:
            if idempotency_key:
                existing = conn.execute(
                    "SELECT * FROM incidents WHERE idempotency_key = ?",
                    (idempotency_key,),
                ).fetchone()
                if existing:
                    row = dict(existing)
                    row["deduplicated"] = True
                    return row

            incident_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                INSERT INTO incidents (
                    incident_id, idempotency_key, created_at, signal,
                    severity, recommended_action, status, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, 'OPEN', ?)
                """,
                (
                    incident_id,
                    idempotency_key,
                    now,
                    signal,
                    severity,
                    recommended_action,
                    json.dumps(metadata, ensure_ascii=False),
                ),
            )
            conn.commit()
            created = conn.execute(
                "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
            ).fetchone()
            row = dict(created)
            row["deduplicated"] = False
            return row

    def approve(self, incident_id: str, approver: str) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE incidents
                SET status = 'APPROVED', approved_by = ?, approved_at = ?
                WHERE incident_id = ? AND status = 'OPEN'
                """,
                (approver, now, incident_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def rollback(self, incident_id: str, operator: str) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE incidents
                SET status = 'ROLLED_BACK', rolled_back_by = ?, rolled_back_at = ?
                WHERE incident_id = ? AND status IN ('OPEN', 'APPROVED')
                """,
                (operator, now, incident_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def list_recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM incidents ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
