"""Settings and the device registry, read once at start-up. Bad input stops the service."""

import json
import os
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from uuid import UUID


class AckMode(StrEnum):
    """What a device is told once its message is stored. The right one for the N-WL20 is unknown:
    public write-ups of this protocol family disagree, so exactly one is chosen per device."""

    OBSERVE = "observe"  # store, then refuse to confirm (503)
    RESULT_OK_BODY = "result_ok_body"
    RESPONSE_CODE_HEADER = "response_code_header"
    CMD_RESP_HEADER = "cmd_resp_header"


class AuthMode(StrEnum):
    HMAC = "hmac"
    # A device ID is not a secret. Events accepted this way are stored as unauthenticated, until a
    # signed copy arrives (for example from a gateway holding this device's secret).
    DEVICE_ID_ONLY = "device_id_only"


@dataclass(frozen=True)
class Device:
    device_id: str
    company_id: str
    auth: AuthMode
    ack_mode: AckMode
    secret: bytes = field(default=b"", repr=False)


@dataclass(frozen=True)
class Settings:
    database_path: Path
    devices: dict[str, Device]
    require_https: bool = True
    max_body_bytes: int = 64 * 1024
    max_database_bytes: int = 1024 * 1024 * 1024
    # Newest rows held for each kind of request that is not a punch.
    keep_other_rows: int = 5000
    signature_tolerance_seconds: int = 300


def _flag(name: str, default: bool) -> bool:
    value = os.environ.get(name, str(default)).strip().lower()
    if value not in {"true", "false"}:
        raise ValueError(f"{name} must be true or false")
    return value == "true"


def load_devices(path: Path, *, allow_device_id_only: bool) -> dict[str, Device]:
    devices: dict[str, Device] = {}
    for entry in json.loads(path.read_text(encoding="utf-8"))["devices"]:
        device = Device(
            device_id=entry["device_id"],
            company_id=str(UUID(entry["company_id"])),
            auth=AuthMode(entry["auth"]),
            ack_mode=AckMode(entry.get("ack_mode", AckMode.OBSERVE)),
            secret=entry.get("secret", "").encode(),
        )
        if not device.device_id or device.device_id in devices:
            raise ValueError("every device needs its own, non-empty device_id")
        if (device.secret or device.auth is AuthMode.HMAC) and len(device.secret) < 32:
            raise ValueError("a secret needs at least 32 characters, and an hmac device needs one")
        if device.auth is AuthMode.DEVICE_ID_ONLY and not allow_device_id_only:
            raise ValueError("device_id_only needs BIOMETRIC_ALLOW_DEVICE_ID_ONLY=true")
        devices[device.device_id] = device
    return devices


def load_settings() -> Settings:
    return Settings(
        database_path=Path(os.environ.get("BIOMETRIC_DATABASE_PATH", "/data/receiver.db")),
        devices=load_devices(
            Path(os.environ.get("BIOMETRIC_DEVICES_FILE", "/config/devices.json")),
            allow_device_id_only=_flag("BIOMETRIC_ALLOW_DEVICE_ID_ONLY", False),
        ),
        require_https=_flag("BIOMETRIC_REQUIRE_HTTPS", True),
    )
