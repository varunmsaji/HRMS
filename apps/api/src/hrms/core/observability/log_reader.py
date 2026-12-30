"""Read-only access to the local log files for the platform console.

Safety properties:

* the channel is chosen from a fixed allow-list (`ALL_CHANNELS`, or all of them) and mapped to a
  file name by this module — no part of a request ever becomes a path;
* the lines were redacted before they were written (`redact_event`); nothing is added or unmasked
  here, and free-text search is a plain substring match on the stored line;
* every call is bounded: at most `MAX_FILES` files (live + rotated backups), `MAX_SCAN_BYTES`
  bytes read in total (one budget, also when every channel is read), and `MAX_LIMIT` entries
  returned;
* reading never takes the writers' locks and never modifies a file; a torn or unparsable line is
  skipped.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hrms.core.observability.file_sink import (
    ALL_CHANNELS,
    MODULE_CHANNELS,
)

#: Not a file: every file, merged. `app` is read last because it is the shortest-lived copy.
EVERY_CHANNEL = "all"

MAX_LIMIT = 200
MAX_FILES = 6
MAX_SCAN_BYTES = 64 * 1024 * 1024
LEVELS = ("debug", "info", "warning", "error", "critical")


@dataclass(frozen=True)
class LogFileInfo:
    channel: str
    size_bytes: int
    modified_at: datetime | None
    backups: int


@dataclass(frozen=True)
class LogQuery:
    channel: str
    levels: frozenset[str] | None = None
    text: str | None = None
    request_id: str | None = None
    event: str | None = None
    before: str | None = None  # ISO timestamp; only strictly older entries
    limit: int = 100


@dataclass(frozen=True)
class LogPage:
    entries: list[dict[str, Any]]
    next_before: str | None
    truncated: bool  # scan budget or file cap hit before the limit was reached


def _files_newest_first(directory: Path, channel: str) -> list[Path]:
    pattern = re.compile(rf"{re.escape(channel)}\.log\.(\d+)")
    numbered: list[tuple[int, Path]] = []
    for p in directory.iterdir():
        m = pattern.fullmatch(p.name)
        if m:
            numbered.append((int(m.group(1)), p))
    ordered = [directory / f"{channel}.log", *(p for _n, p in sorted(numbered))]
    return [p for p in ordered if p.is_file()][:MAX_FILES]


def list_log_files(directory: Path) -> list[LogFileInfo]:
    result: list[LogFileInfo] = []
    for channel in ALL_CHANNELS:
        files = _files_newest_first(directory, channel)
        if not files:
            result.append(LogFileInfo(channel, 0, None, 0))
            continue
        live = files[0] if files[0].name == f"{channel}.log" else None
        stat = live.stat() if live else None
        result.append(
            LogFileInfo(
                channel=channel,
                size_bytes=sum(p.stat().st_size for p in files),
                modified_at=datetime.fromtimestamp(stat.st_mtime, UTC) if stat else None,
                backups=len(files) - (1 if live else 0),
            )
        )
    return result


def _read_tail(path: Path, max_bytes: int) -> tuple[bytes, bool]:
    """The newest `max_bytes` of a file, starting on a whole line, and whether any was left out."""
    with path.open("rb") as f:
        size = f.seek(0, 2)
        start = max(0, size - max_bytes)
        f.seek(start)
        data = f.read(max_bytes)
    if start:
        data = data.partition(b"\n")[2]
    return data, start > 0


def _share_budget(sizes: dict[str, int], total: int) -> dict[str, int]:
    """Splits `total` bytes evenly; what a small channel does not need goes to the larger ones.
    Anything still left is spread out, since a file may grow before it is read."""
    shares: dict[str, int] = {}
    for done, channel in enumerate(sorted(sizes, key=lambda c: sizes[c])):
        shares[channel] = min(sizes[channel], total // (len(sizes) - done))
        total -= shares[channel]
    return {channel: share + total // len(sizes) for channel, share in shares.items()}


def _channel_size(directory: Path, channel: str) -> int:
    size = 0
    for path in _files_newest_first(directory, channel):
        try:
            size += path.stat().st_size
        except OSError:  # rotated away meanwhile
            continue
    return size


def _read_every_channel(directory: Path, query: LogQuery) -> LogPage:
    """One record is in several files; the first copy found is kept, and `errors` comes first
    because only its copy has the traceback."""
    limit = max(1, min(query.limit, MAX_LIMIT))
    merged: dict[str, dict[str, Any]] = {}
    truncated = more = False
    channels = ("errors", *MODULE_CHANNELS, "app")
    sizes = {channel: _channel_size(directory, channel) for channel in channels}
    shares = _share_budget(sizes, MAX_SCAN_BYTES)
    for channel in channels:
        page = _read_channel(directory, replace(query, channel=channel), shares[channel])
        truncated = truncated or page.truncated
        more = more or page.next_before is not None
        for entry in page.entries:
            same = {k: v for k, v in entry.items() if k != "exception"}
            merged.setdefault(json.dumps(same, sort_keys=True), entry)
    entries = sorted(merged.values(), key=lambda e: str(e.get("timestamp", "")), reverse=True)
    more = more or len(entries) > limit
    entries = entries[:limit]
    oldest = str(entries[-1].get("timestamp", "")) if entries else ""
    return LogPage(entries, (oldest or None) if more else None, truncated)


def read_entries(directory: Path, query: LogQuery) -> LogPage:
    if query.channel == EVERY_CHANNEL:
        return _read_every_channel(directory, query)
    if query.channel not in ALL_CHANNELS:
        raise ValueError("unknown channel")
    return _read_channel(directory, query, MAX_SCAN_BYTES)


def _read_channel(directory: Path, query: LogQuery, budget: int) -> LogPage:
    limit = max(1, min(query.limit, MAX_LIMIT))
    needle = query.text.lower() if query.text else None
    entries: list[dict[str, Any]] = []
    truncated = False

    for path in _files_newest_first(directory, query.channel):
        if truncated:
            break
        try:
            data, truncated = _read_tail(path, budget)
        except OSError:
            continue
        budget -= len(data)
        lines = data.decode("utf-8", errors="replace").splitlines()
        for raw in reversed(lines):
            if needle and needle not in raw.lower():
                continue
            if query.request_id and query.request_id not in raw:
                continue
            try:
                entry = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(entry, dict):
                continue
            if query.levels and str(entry.get("level", "")).lower() not in query.levels:
                continue
            if query.event and query.event not in str(entry.get("event", "")):
                continue
            stamp = str(entry.get("timestamp", ""))
            if query.before and stamp >= query.before:
                continue
            entries.append(entry)
            if len(entries) >= limit:
                return LogPage(entries, stamp or None, truncated)
    return LogPage(entries, None, truncated)
