"""Synthetic messages only. Passing here does not show that an N-WL20 is compatible."""

import json
import secrets
import sqlite3
import struct
import time
from hashlib import sha256
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from biometric_receiver.app import create_app, sign
from biometric_receiver.config import AckMode, AuthMode, Device, Settings

COMPANY = "11111111-1111-1111-1111-111111111111"
SECRET = "s" * 32
TEMPLATE = b"\xff\xd8SECRET-TEMPLATE" * 20
PUNCH = {"user_id": "00000007", "io_time": "20261224093000", "io_mode": 16777216}


def device(device_id="SIGNED", auth=AuthMode.HMAC, ack=AckMode.RESPONSE_CODE_HEADER):
    return Device(device_id, COMPANY, auth, ack, SECRET.encode())


class Receiver:
    def __init__(self, path: Path, **settings):
        self.path = path
        devices = settings.pop("devices", [device(), device("PLAIN", AuthMode.DEVICE_ID_ONLY)])
        config = Settings(path, {d.device_id: d for d in devices}, **settings)
        self.client = TestClient(create_app(config))

    def rows(self, sql):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in db.execute(sql)]
        finally:
            db.close()

    def disk(self) -> bytes:
        return b"".join(f.read_bytes() for f in self.path.parent.iterdir() if f.is_file())

    def post(self, body, code="realtime_glog", dev="PLAIN", **headers):
        content = frame(body) if isinstance(body, dict) else body
        base = {"dev_id": dev, "x-forwarded-proto": "https", "trans_id": "42"}
        if code:
            base["request_code"] = code
        return self.client.post("/hdata.aspx", content=content, headers=base | headers)

    def signed(
        self,
        body,
        *,
        at=None,
        nonce=None,
        secret=SECRET,
        code="realtime_glog",
        dev="SIGNED",
        **extra,
    ):
        content = frame(body) if isinstance(body, dict) else body
        stamp, nonce = str(int(at or time.time())), nonce or secrets.token_hex(16)
        covered = {"dev_id": dev, "trans_id": "42", "request_code": code}
        signature = sign(secret.encode(), stamp, nonce, covered, sha256(content).hexdigest())
        auth = {"x-bio-timestamp": stamp, "x-bio-nonce": nonce, "x-bio-signature": signature}
        return self.post(content, code, dev, **(auth | extra))


def frame(value) -> bytes:
    text = json.dumps(value).encode()
    return struct.pack("<I", len(text)) + text + b"\0"


@pytest.fixture
def make(tmp_path):
    opened = []

    def build(**settings):
        receiver = Receiver(tmp_path / "receiver.db", **settings)
        receiver.client.__enter__()
        opened.append(receiver)
        return receiver

    yield build
    for receiver in opened:
        receiver.client.__exit__(None, None, None)


@pytest.fixture
def receiver(make):
    return make()
