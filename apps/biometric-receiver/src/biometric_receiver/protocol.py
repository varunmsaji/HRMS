"""Reads FK-style messages without trusting them.

UNVERIFIED for the N-WL20. Names and formats come from unofficial write-ups of other devices.

Nothing a sender writes is stored as it came. A value is kept only if it has the exact, short
format of an attendance field, and what is stored is rebuilt from those values. Anything else could
be part of a fingerprint template or a photo, so it is described only in this module's own words: a
reason, a size, a count, or a name from a fixed list.
"""

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any

PUNCH_CODES = {"realtime_glog", "RTLogSendAction"}
HEARTBEAT_CODES = {"receive_cmd"}
ENROLMENT_CODES = {"realtime_enroll_data", "RTEnrollDataAction"}
KNOWN_CODES = PUNCH_CODES | HEARTBEAT_CODES | ENROLMENT_CODES | {"send_cmd_result"}
CONTENT_TYPES = {"application/octet-stream", "application/json", "text/plain"}

VERIFY_NAMES = {"FP", "FINGER", "FACE", "PASSWORD", "IDCARD", "CARD"}

# Names worth recognising in a refused message. They are reported, never accepted.
PUBLISHED_FIELDS = {
    "user_name",
    "backup_number",
    "enroll_data",
    "enroll_data_array",
    "log_array",
    "log_count",
    "log_image",
    "one_log_size",
    "user_id_array",
    "user_id_count",
    "verify_type",
    "verifyType",
    "auth_type",
}

MAX_TEXT = 64


class Kind(StrEnum):
    PUNCH = "punch"
    HEARTBEAT = "heartbeat"
    ENROLMENT = "enrolment"
    UNRECOGNISED = "unrecognised"


@dataclass(frozen=True)
class Message:
    kind: Kind
    reason: str | None = None
    # Rebuilt from validated values. Set for a punch or a heartbeat only.
    fields: dict[str, Any] = field(default_factory=dict)
    # Names from the fixed lists above, and how many others there were.
    named_fields: tuple[str, ...] = ()
    unknown_fields: int = 0


def _matches(pattern: str) -> Callable[[Any], bool]:
    compiled = re.compile(pattern)
    return lambda value: isinstance(value, str) and compiled.fullmatch(value) is not None


def _whole_number(limit: int) -> Callable[[Any], bool]:
    return lambda value: type(value) is int and 0 <= value < limit


_digits_id = _matches("[0-9]{1,16}")
_small_id = _whole_number(10**16)
_mask = _whole_number(2**32)
_time = _matches("[0-9]{14}|[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}")


def _verify_mode(value: Any) -> bool:
    if isinstance(value, list):
        return (
            0 < len(value) <= len(VERIFY_NAMES)
            and all(isinstance(name, str) and name in VERIFY_NAMES for name in value)
            and len(set(value)) == len(value)
        )
    return _mask(value) or (isinstance(value, str) and value in VERIFY_NAMES)


def _text(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= MAX_TEXT


def _device_info(value: Any) -> bool:
    if not isinstance(value, dict) or value.keys() - {
        "firmware",
        "fk_bin_data_lib",
        "supported_enroll_data",
    }:
        return False
    methods = value.get("supported_enroll_data", [])
    return (
        all(_text(v) for name, v in value.items() if name != "supported_enroll_data")
        and isinstance(methods, list)
        and len(methods) <= 16
        and all(_text(method) for method in methods)
    )


# Kept, because the format leaves no room for anything but the value itself.
STORED: dict[str, Callable[[Any], bool]] = {
    "user_id": lambda value: _digits_id(value) or _small_id(value),
    "io_time": _time,
    "io_mode": _mask,
    "verify_mode": _verify_mode,
    "fk_time": _time,
}
# Accepted, but free text: only the name is recorded, never the value.
NOT_STORED: dict[str, Callable[[Any], bool]] = {
    "fk_name": _text,
    "fk_bin_data_lib": _text,
    "fk_info": _device_info,
}
PUNCH_FIELDS = STORED.keys() | {"fk_name", "fk_bin_data_lib"}
HEARTBEAT_FIELDS = {"fk_time", "fk_name", "fk_info"}


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("repeated field")
    return result


_decoder = json.JSONDecoder(object_pairs_hook=_unique)


def parse_body(body: bytes) -> dict[str, Any] | None:
    """The body's JSON object, or None if there is a single byte that does not belong.

    Two forms are read: JSON alone, and JSON after a 4-byte little-endian length. The length may or
    may not count one closing NUL, because the sources disagree."""
    for prefix in (0, 4):
        text = body[prefix:].removesuffix(b"\0")
        if not text.startswith(b"{"):
            continue
        if prefix and int.from_bytes(body[:4], "little") not in (len(text), len(text) + 1):
            continue
        try:
            value = _decoder.decode(text.decode("utf-8"))
        except (ValueError, RecursionError):
            continue
        return value if isinstance(value, dict) else None
    return None


def _refuse(reason: str, fields: Mapping[str, Any], names: set[str] | None = None) -> Message:
    known = STORED.keys() | NOT_STORED.keys() | PUBLISHED_FIELDS
    suspects = fields.keys() if names is None else names
    return Message(
        Kind.UNRECOGNISED,
        reason,
        named_fields=tuple(sorted(suspects & known)),
        unknown_fields=len(suspects - known),
    )


def _read(kind: Kind, fields: dict[str, Any], allowed: set[str]) -> Message:
    if extra := fields.keys() - allowed:
        return _refuse("unexpected_fields", fields, extra)
    checks = STORED | NOT_STORED
    if bad := {name for name, value in fields.items() if not checks[name](value)}:
        return _refuse("unexpected_format", fields, bad)
    return Message(
        kind,
        fields={name: fields[name] for name in STORED if name in fields},
        named_fields=tuple(sorted(fields.keys() & NOT_STORED.keys())),
    )


def classify(headers: Mapping[str, str], body: bytes) -> Message:
    """Decided by the message type and by the body's own structure. The content type is a claim, so
    it is never a reason to accept anything."""
    codes = {headers[name] for name in ("request_code", "cmd_id") if headers.get(name)}
    if codes & ENROLMENT_CODES:
        return Message(Kind.ENROLMENT, "enrolment")
    if len(codes) > 1:
        return Message(Kind.UNRECOGNISED, "conflicting_message_types")
    if headers.get("blk_no", "0") != "0" or headers.get("total_blk", "1") not in {"0", "1"}:
        return Message(Kind.UNRECOGNISED, "multi_block")

    code = next(iter(codes), None)
    if code in HEARTBEAT_CODES and not body:
        return Message(Kind.HEARTBEAT)
    fields = parse_body(body)
    if fields is None:
        return Message(Kind.UNRECOGNISED, "body_not_plain_json")
    if code in PUNCH_CODES:
        if not {"user_id", "io_time"} <= fields.keys():
            return _refuse("punch_without_user_or_time", fields)
        return _read(Kind.PUNCH, fields, PUNCH_FIELDS)
    if code in HEARTBEAT_CODES:
        return _read(Kind.HEARTBEAT, fields, HEARTBEAT_FIELDS)
    return _refuse("unknown_message_type" if code else "no_message_type", fields)


_TOKENS: dict[str, Callable[[str], bool]] = {
    "request_code": KNOWN_CODES.__contains__,
    "cmd_id": KNOWN_CODES.__contains__,
    "content-type": CONTENT_TYPES.__contains__,
    "content-length": _matches("[0-9]{1,10}"),
    "trans_id": _matches("[0-9]{1,10}"),
    "blk_no": _matches("[0-9]{1,4}"),
    "total_blk": _matches("[0-9]{1,4}"),
}
OTHER = "(other)"


def describe_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Known headers with a known value. Any other value is recorded as "(other)"."""
    return {
        name: headers[name] if allowed(headers[name]) else OTHER
        for name, allowed in _TOKENS.items()
        if name in headers
    }


# Published device IDs are 15 digits or 16 hex characters.
_looks_like_device_id = _matches("[0-9A-F]{1,20}")


def describe_device_id(value: str | None) -> str | None:
    """For a device that is not registered, so that its owner can find the ID to register."""
    if not value:
        return None
    return value if _looks_like_device_id(value) else OTHER


def device_time_is_valid(value: str) -> bool:
    """Whether a well-formed `io_time` is a real date. If not, the punch is still kept: it happened,
    and only its time needs a person to look at it."""
    try:
        datetime.strptime(value, "%Y%m%d%H%M%S" if len(value) == 14 else "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return False
    return True
