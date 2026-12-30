"""The log reader's scan budget is one total, also when every file is read."""

import json
from pathlib import Path

import pytest

from hrms.core.observability import log_reader
from hrms.core.observability.file_sink import MODULE_CHANNELS
from hrms.core.observability.log_reader import EVERY_CHANNEL, LogQuery, read_entries

CHANNELS = ("errors", *MODULE_CHANNELS, "app")


def _write(path: Path, channel: str, count: int) -> None:
    path.write_text(
        "".join(
            json.dumps({"timestamp": f"2026-12-30T00:{i:02d}:00Z", "event": f"{channel}-{i}"})
            + "\n"
            for i in range(count)
        )
    )


@pytest.fixture
def bytes_read(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    sizes: list[int] = []
    real = log_reader._read_tail

    def counted(path: Path, max_bytes: int) -> tuple[bytes, bool]:
        data, cut = real(path, max_bytes)
        sizes.append(min(max_bytes, path.stat().st_size))
        return data, cut

    monkeypatch.setattr(log_reader, "_read_tail", counted)
    return sizes


def test_all_files_share_one_budget_and_every_file_gives_its_newest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bytes_read: list[int]
) -> None:
    for channel in CHANNELS:
        _write(tmp_path / f"{channel}.log", channel, 50)
    budget = 200 * len(CHANNELS)
    monkeypatch.setattr(log_reader, "MAX_SCAN_BYTES", budget)

    page = read_entries(tmp_path, LogQuery(channel=EVERY_CHANNEL, limit=200))

    assert sum(bytes_read) <= budget
    assert page.truncated
    events = {e["event"] for e in page.entries}
    assert {f"{channel}-49" for channel in CHANNELS} <= events


def test_a_quiet_file_leaves_its_share_to_a_busy_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path / "app.log", "app", 50)
    size = (tmp_path / "app.log").stat().st_size
    monkeypatch.setattr(log_reader, "MAX_SCAN_BYTES", size)
    page = read_entries(tmp_path, LogQuery(channel=EVERY_CHANNEL, limit=200))
    assert len(page.entries) == 50 and not page.truncated


def test_one_channel_stops_at_the_budget_across_its_backups(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bytes_read: list[int]
) -> None:
    _write(tmp_path / "app.log", "new", 10)
    _write(tmp_path / "app.log.1", "old", 10)
    size = (tmp_path / "app.log").stat().st_size
    monkeypatch.setattr(log_reader, "MAX_SCAN_BYTES", size + 150)
    page = read_entries(tmp_path, LogQuery(channel="app", limit=200))
    events = [e["event"] for e in page.entries]
    assert events[:10] == [f"new-{i}" for i in range(9, -1, -1)]
    assert events[10] == "old-9" and "old-0" not in events
    assert page.truncated and sum(bytes_read) <= size + 150
