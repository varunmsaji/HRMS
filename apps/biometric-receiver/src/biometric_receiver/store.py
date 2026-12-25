"""Storage in one SQLite file. It has no connection to the HRMS database.

`request` has one row for each delivery. All those of a punch are kept, repeats included; of the
other kinds, only the newest. `event` has one row for each distinct punch. Nothing here creates
attendance.
"""

import hashlib
import json
import shutil
import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from biometric_receiver.protocol import Kind, device_time_is_valid

SCHEMA = """
CREATE TABLE IF NOT EXISTS event (
    id INTEGER PRIMARY KEY,
    event_key TEXT NOT NULL UNIQUE,
    device_id TEXT NOT NULL,
    company_id TEXT NOT NULL,
    fields_json TEXT NOT NULL,
    io_time_valid INTEGER NOT NULL,
    first_received_at TEXT NOT NULL,
    authenticated_at TEXT,
    delivery_count INTEGER NOT NULL DEFAULT 1
) STRICT;
CREATE TABLE IF NOT EXISTS request (
    id INTEGER PRIMARY KEY,
    received_at TEXT NOT NULL,
    device_id TEXT,
    company_id TEXT,
    client_ip TEXT,
    kind TEXT NOT NULL,
    reason TEXT,
    authenticated INTEGER NOT NULL,
    headers_json TEXT NOT NULL,
    other_headers INTEGER NOT NULL,
    fields_json TEXT NOT NULL,
    named_fields_json TEXT NOT NULL,
    unknown_fields INTEGER NOT NULL,
    body_size INTEGER,
    body_sha256 TEXT,
    event_id INTEGER REFERENCES event (id),
    duplicate INTEGER NOT NULL DEFAULT 0,
    response_status INTEGER NOT NULL,
    response_form TEXT NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS request_kind ON request (kind, id);
CREATE TABLE IF NOT EXISTS nonce (
    device_id TEXT NOT NULL,
    nonce TEXT NOT NULL,
    seen_at REAL NOT NULL,
    PRIMARY KEY (device_id, nonce)
) STRICT, WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS readiness (id INTEGER PRIMARY KEY CHECK (id = 1), checks INTEGER) STRICT;
INSERT OR IGNORE INTO readiness VALUES (1, 0);
"""

# Room that must remain, both below the database's own limit and on the disk. Many times what one
# message needs, so "ready" turns false before messages start being refused.
RESERVE_BYTES = 1024 * 1024


class ReplayedNonceError(Exception):
    pass


@dataclass(frozen=True)
class RequestRecord:
    received_at: str
    kind: str
    response_status: int
    response_form: str = "none"
    headers: dict[str, str] = field(default_factory=dict)
    other_headers: int = 0
    device_id: str | None = None
    company_id: str | None = None
    client_ip: str | None = None
    reason: str | None = None
    authenticated: bool = False
    fields: dict[str, Any] = field(default_factory=dict)
    named_fields: tuple[str, ...] = ()
    unknown_fields: int = 0
    body_size: int | None = None
    body_sha256: str | None = None


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class Store:
    def __init__(self, path: Path, *, max_bytes: int, keep_other_rows: int) -> None:
        self._lock = threading.Lock()
        self._directory = path.parent
        self._keep = keep_other_rows
        self._db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode = WAL")
        # An acknowledged punch must survive a power cut, so each commit reaches the disk.
        self._db.execute("PRAGMA synchronous = FULL")
        self._db.execute("PRAGMA foreign_keys = ON")
        self._page_size = self._number("PRAGMA page_size")
        # Past this, writes fail and the device is not told its punch was stored.
        self._db.execute(f"PRAGMA max_page_count = {max_bytes // self._page_size}")
        self._db.executescript(SCHEMA)

    def _number(self, sql: str) -> int:
        return int(self._db.execute(sql).fetchone()[0])

    def close(self) -> None:
        self._db.close()

    def is_ready(self) -> bool:
        """Whether a punch arriving now could be stored durably. Proved by a real, synced write and
        by checking that room is left: overwriting one row works even in a full database."""
        try:
            with self._lock:
                self._db.execute("UPDATE readiness SET checks = (checks + 1) % 1000000")
                free_pages = (
                    self._number("PRAGMA max_page_count")
                    - self._number("PRAGMA page_count")
                    + self._number("PRAGMA freelist_count")
                )
            return (
                free_pages * self._page_size >= RESERVE_BYTES
                and shutil.disk_usage(self._directory).free >= RESERVE_BYTES
            )
        except (sqlite3.Error, OSError):
            return False

    def save(self, record: RequestRecord, *, nonce: tuple[str, float, float] | None = None) -> bool:
        """Store one delivery, all or nothing. Returns whether its punch was already known.

        `nonce` is (value, seen at, forget those seen before)."""
        with self._lock, self._db:
            self._db.execute("BEGIN IMMEDIATE")
            if nonce is not None:
                value, seen_at, forget_before = nonce
                self._db.execute("DELETE FROM nonce WHERE seen_at < ?", (forget_before,))
                try:
                    self._db.execute(
                        "INSERT INTO nonce VALUES (?, ?, ?)", (record.device_id, value, seen_at)
                    )
                except sqlite3.IntegrityError as error:
                    raise ReplayedNonceError from error
            event_id, duplicate = None, False
            if record.kind == Kind.PUNCH:
                event_id, duplicate = self._save_event(record)
            else:
                # These repeat endlessly, or come from anyone. They must not crowd out punches.
                self._db.execute(
                    "DELETE FROM request WHERE id IN (SELECT id FROM request WHERE kind = ? "
                    "ORDER BY id DESC LIMIT -1 OFFSET ?)",
                    (record.kind, self._keep - 1),
                )
            self._insert_request(record, event_id, duplicate)
            return duplicate

    def _save_event(self, record: RequestRecord) -> tuple[int, bool]:
        identity = [record.fields.get(name) for name in ("user_id", "io_time", "io_mode")]
        key = hashlib.sha256(_dump([record.device_id, *identity]).encode()).hexdigest()
        authenticated_at = record.received_at if record.authenticated else None
        fields = _dump(record.fields)
        known = self._db.execute("SELECT id FROM event WHERE event_key = ?", (key,)).fetchone()
        if known is None:
            cursor = self._db.execute(
                "INSERT INTO event (event_key, device_id, company_id, fields_json, io_time_valid, "
                "first_received_at, authenticated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    key,
                    record.device_id,
                    record.company_id,
                    fields,
                    device_time_is_valid(record.fields["io_time"]),
                    record.received_at,
                    authenticated_at,
                ),
            )
            assert cursor.lastrowid is not None  # noqa: S101 - always set after an INSERT
            return cursor.lastrowid, False
        self._db.execute("UPDATE event SET delivery_count = delivery_count + 1 WHERE id = ?", known)
        if record.authenticated:
            # The first signed copy vouches for the event, and brings its own fields: those of the
            # unsigned copy that are not part of the key were never proved. That copy's request row
            # still shows what it said. Trust is never taken away again.
            self._db.execute(
                "UPDATE event SET authenticated_at = ?, fields_json = ? "
                "WHERE id = ? AND authenticated_at IS NULL",
                (authenticated_at, fields, known[0]),
            )
        return known[0], True

    def _insert_request(self, r: RequestRecord, event_id: int | None, duplicate: bool) -> None:
        self._db.execute(
            "INSERT INTO request (received_at, device_id, company_id, client_ip, kind, reason, "
            "authenticated, headers_json, other_headers, fields_json, named_fields_json, "
            "unknown_fields, body_size, body_sha256, event_id, duplicate, response_status, "
            "response_form) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                r.received_at,
                r.device_id,
                r.company_id,
                r.client_ip,
                r.kind,
                r.reason,
                r.authenticated,
                _dump(r.headers),
                r.other_headers,
                _dump(r.fields),
                _dump(r.named_fields),
                r.unknown_fields,
                r.body_size,
                r.body_sha256,
                event_id,
                duplicate,
                r.response_status,
                r.response_form,
            ),
        )
