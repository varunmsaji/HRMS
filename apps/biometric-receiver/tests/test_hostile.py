"""Attempts to get biometric or arbitrary content stored, trust raised, or a lost punch confirmed.

The first group repeats, one by one, the probes that got through an earlier version."""

import base64
import gzip
import json
import random
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import PUNCH, SECRET, device, frame

from biometric_receiver.config import AckMode, AuthMode

RNG = random.Random(20)
TEMPLATE = RNG.randbytes(498)
TEXT = base64.b64encode(TEMPLATE).decode()
CHUNKS = [TEXT[i : i + 64] for i in range(0, len(TEXT), 64)]
JPEG = b"\xff\xd8\xff\xe0\0\x10JFIF" + RNG.randbytes(3000)
HEARTBEAT = {"fk_name": "M60", "fk_time": "20261224093000", "fk_info": {"firmware": "M60 v3.16"}}


def windows(content: bytes, size: int = 12):
    return {content[i : i + size] for i in range(0, len(content) - size + 1, 4)}


def assert_nothing_leaked(receiver, *secrets: bytes):
    disk = receiver.disk()
    for secret in secrets:
        for form in (secret, base64.b64encode(secret), secret.hex().encode()):
            assert not any(part in disk for part in windows(form))


def assert_refused(receiver, reply):
    assert reply.status_code == 422 and reply.content == b""
    assert not {"response_code", "cmd_resp", "trans_id"} & set(reply.headers)
    assert receiver.rows("SELECT * FROM event") == []
    assert receiver.rows("SELECT DISTINCT fields_json FROM request") == [{"fields_json": "{}"}]


@pytest.mark.parametrize(
    ("body", "code", "headers"),
    [
        pytest.param(PUNCH | {"verify_mode": CHUNKS}, "realtime_glog", {}, id="verify_mode-list"),
        pytest.param(PUNCH | {"user_id": CHUNKS[0]}, "realtime_glog", {}, id="user_id"),
        pytest.param(PUNCH | dict.fromkeys(CHUNKS, 1), "realtime_glog", {}, id="field-names"),
        pytest.param(PUNCH, "realtime_glog", {"blk_no": TEXT[:100]}, id="blk_no-header"),
    ],
)
def test_earlier_bypasses_are_closed(receiver, body, code, headers):
    assert_refused(receiver, receiver.post(body, code, **headers))
    assert_nothing_leaked(receiver, TEMPLATE, TEXT.encode())


@pytest.mark.parametrize(
    "info",
    [{"supported_enroll_data": CHUNKS}, {"firmware": CHUNKS[0]}, {"fk_bin_data_lib": CHUNKS[1]}],
)
def test_earlier_heartbeat_bypass_is_closed(receiver, info):
    """Free text in a heartbeat is allowed, so that a real one is understood, but never stored."""
    body = HEARTBEAT | {"fk_name": CHUNKS[2], "fk_info": info}
    assert receiver.post(body, "receive_cmd").status_code == 200
    [request] = receiver.rows("SELECT * FROM request")
    assert json.loads(request["fields_json"]) == {"fk_time": "20261224093000"}
    assert json.loads(request["named_fields_json"]) == ["fk_info", "fk_name"]
    assert_nothing_leaked(receiver, TEMPLATE, TEXT.encode())


@pytest.mark.parametrize(
    "header",
    ["request_code", "cmd_id", "trans_id", "total_blk", "cmd_return_code", "content-type"]
    + ["user-agent", "x-anything", "x-real-ip", "x-bio-nonce", CHUNKS[3][:40].replace("/", "a")],
)
@pytest.mark.parametrize("dev", ["PLAIN", TEXT[:60]])
def test_no_header_value_or_name_is_stored_unless_known(receiver, header, dev):
    receiver.post(PUNCH, dev=dev, **{header: TEXT[100:180]})
    assert_nothing_leaked(
        receiver, TEXT.encode(), header.encode() if len(header) > 20 else b"-" * 20
    )


def test_content_type_is_recorded_only_from_a_fixed_list(receiver):
    receiver.post(PUNCH, **{"content-type": "text/plain"})
    receiver.post(PUNCH, **{"content-type": "image/" + CHUNKS[0]})
    kept = [json.loads(r["headers_json"]) for r in receiver.rows("SELECT * FROM request")]
    assert [headers["content-type"] for headers in kept] == ["text/plain", "(other)"]


@pytest.mark.parametrize("claimed", ["application/json", "application/octet-stream", "text/plain"])
@pytest.mark.parametrize(
    "body", [TEMPLATE, JPEG, TEXT.encode(), frame(PUNCH) + JPEG, JPEG + frame(PUNCH)]
)
@pytest.mark.parametrize("code", ["realtime_glog", "receive_cmd", None])
def test_a_harmless_content_type_does_not_vouch_for_the_body(receiver, claimed, body, code):
    assert_refused(receiver, receiver.post(body, code, **{"content-type": claimed}))
    assert_nothing_leaked(receiver, TEMPLATE, JPEG, TEXT.encode())


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(TEMPLATE[:4] + json.dumps(PUNCH).encode(), id="binary-in-prefix"),
        pytest.param(TEMPLATE[:16] + json.dumps(PUNCH).encode(), id="long-prefix"),
        pytest.param(frame(PUNCH) + b"\0" * 8, id="padding"),
        pytest.param(json.dumps(PUNCH)[:-1].encode() + b',"\xff\xfe":1}', id="not-utf8"),
        pytest.param(gzip.compress(frame(PUNCH)), id="gzip"),
        pytest.param(json.dumps(PUNCH).encode("utf-16"), id="utf-16"),
        pytest.param(json.dumps([PUNCH]).encode(), id="array"),
        pytest.param(
            b'{"user_id":' + b"9" * 5000 + b',"io_time":"20261224093000"}', id="big-number"
        ),
        pytest.param(b'{"a":' * 9000, id="deep-nesting"),
    ],
)
def test_bodies_with_anything_extra_are_refused(receiver, body):
    assert_refused(receiver, receiver.post(body))


def test_text_hidden_in_a_valid_body_is_not_carried_over(receiver):
    """White space and escapes can hold bits. Only the rebuilt values are stored."""
    body = json.dumps(PUNCH, indent=8).replace("00000007", "\\u0030000000\\u0037").encode()
    assert receiver.post(body).status_code == 200
    [event] = receiver.rows("SELECT * FROM event")
    assert event["fields_json"] == json.dumps(PUNCH, separators=(",", ":"))
    assert b"u0030" not in receiver.disk() and b"        " not in receiver.disk()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("user_id", "7" * 17),
        ("user_id", "\u0667"),  # a digit, but not an ASCII one
        ("user_id", "7\n"),
        ("user_id", "7\0"),
        ("user_id", True),
        ("user_id", 7.0),
        ("user_id", -7),
        ("user_id", None),
        ("user_id", ["7"]),
        ("io_time", "20261224093000\n"),
        ("io_time", 20261224093000),
        ("io_mode", 2**32),
        ("io_mode", "16777216"),
        ("io_mode", [1]),
        ("verify_mode", []),
        ("verify_mode", ["FP", "FP"]),
        ("verify_mode", ["FP", "AAAA"]),
        ("verify_mode", [["FP"]]),
        ("verify_mode", {"FP": 1}),
        ("fk_time", "x" * 14),
        ("fk_name", "x" * 65),
        ("fk_name", {"x": 1}),
    ],
)
def test_values_outside_the_documented_format_are_refused(receiver, field, value):
    reply = receiver.post(PUNCH | {field: value})
    assert_refused(receiver, reply)
    [request] = receiver.rows("SELECT * FROM request")
    assert request["reason"] == "unexpected_format"
    assert json.loads(request["named_fields_json"]) == [field]


@pytest.mark.parametrize("verify_mode", [268435456, "FP", "FACE", ["FP", "PASSWORD"]])
@pytest.mark.parametrize("user_id", ["7", "00000007", "1234567890123456", 7])
@pytest.mark.parametrize("io_time", ["20261224093000", "2026-12-24 09:30:00"])
def test_documented_punches_are_kept_whole(receiver, verify_mode, user_id, io_time):
    sent = {"user_id": user_id, "io_time": io_time, "io_mode": 33554432, "verify_mode": verify_mode}
    assert receiver.post(sent | {"fk_name": "M60"}).status_code == 200
    [event] = receiver.rows("SELECT * FROM event")
    assert json.loads(event["fields_json"]) == sent


@pytest.mark.parametrize("mode", [m for m in AckMode if m is not AckMode.OBSERVE])
def test_no_reply_form_confirms_a_refused_message(make, mode):
    receiver = make(devices=[device("PLAIN", AuthMode.DEVICE_ID_ONLY, mode)])
    for body, code in [
        (PUNCH | {"log_image": TEXT}, "realtime_glog"),
        (PUNCH | {"user_name": "A"}, "realtime_glog"),
        (PUNCH, "realtime_enroll_data"),
        (PUNCH, "something_new"),
        (JPEG, "realtime_glog"),
    ]:
        assert_refused(receiver, receiver.post(body, code))


# --- Trust -------------------------------------------------------------------------------------


def trust(receiver):
    return [
        (row["authenticated_at"] is not None, row["delivery_count"], json.loads(row["fields_json"]))
        for row in receiver.rows("SELECT * FROM event")
    ]


def test_a_signed_copy_upgrades_an_unsigned_event(receiver):
    forged = PUNCH | {"verify_mode": 1}
    signed = PUNCH | {"verify_mode": 268435456}
    receiver.post(forged)
    assert trust(receiver) == [(False, 1, forged)]
    assert receiver.signed(signed, dev="PLAIN").status_code == 200
    # The upgraded event says what the signed copy said, and history still shows both.
    assert trust(receiver) == [(True, 2, signed)]
    rows = receiver.rows("SELECT * FROM request ORDER BY id")
    assert [(r["authenticated"], r["duplicate"]) for r in rows] == [(0, 0), (1, 1)]
    assert [json.loads(r["fields_json"]) for r in rows] == [forged, signed]


def test_an_unsigned_copy_changes_nothing_once_signed(receiver):
    receiver.signed(PUNCH | {"verify_mode": 268435456}, dev="PLAIN")
    [before] = receiver.rows("SELECT * FROM event")
    receiver.post(PUNCH | {"verify_mode": 1})
    receiver.signed(PUNCH | {"verify_mode": 2}, dev="PLAIN")
    [after] = receiver.rows("SELECT * FROM event")
    assert after == before | {"delivery_count": 3}


def test_a_bad_signature_never_upgrades_and_never_counts_as_unsigned(receiver):
    receiver.post(PUNCH)
    before = trust(receiver)
    assert receiver.signed(PUNCH, dev="PLAIN", secret="x" * 32).status_code == 401
    assert receiver.signed(PUNCH, dev="PLAIN", at=1).status_code == 401
    assert receiver.post(PUNCH, **{"x-bio-signature": "0" * 64}).status_code == 401
    assert receiver.signed(PUNCH, dev="PLAIN", nonce="n" * 16).status_code == 200
    assert receiver.signed(PUNCH, dev="PLAIN", nonce="n" * 16).status_code == 409
    assert trust(receiver) == [(True, before[0][1] + 1, PUNCH)]


def test_a_device_without_a_secret_cannot_be_signed_for(make):
    plain = device("PLAIN", AuthMode.DEVICE_ID_ONLY)
    receiver = make(
        devices=[type(plain)(plain.device_id, plain.company_id, plain.auth, plain.ack_mode)]
    )
    assert receiver.signed(PUNCH, dev="PLAIN", secret="").status_code == 401
    assert receiver.rows("SELECT * FROM event") == []


def test_signed_and_unsigned_copies_arriving_together(receiver):
    """30 punches, each sent 4 times unsigned, twice signed and twice badly signed, all at once."""
    jobs = []
    for user in range(30):
        punch = PUNCH | {"user_id": str(user)}
        jobs += [lambda p=punch: receiver.post(p).status_code] * 4
        jobs += [lambda p=punch: receiver.signed(p, dev="PLAIN").status_code] * 2
        jobs += [lambda p=punch: receiver.signed(p, dev="PLAIN", secret="x" * 32).status_code] * 2
    only_forged = PUNCH | {"user_id": "999"}
    jobs += [lambda: receiver.post(only_forged).status_code] * 4
    jobs += [lambda: receiver.signed(only_forged, dev="PLAIN", secret="x" * 32).status_code] * 4
    RNG.shuffle(jobs)
    with ThreadPoolExecutor(16) as pool:
        codes = list(pool.map(lambda job: job(), jobs))
    assert {code: codes.count(code) for code in set(codes)} == {200: 184, 401: 64}
    events = {fields["user_id"]: (signed, n) for signed, n, fields in trust(receiver)}
    assert events == {str(user): (True, 6) for user in range(30)} | {"999": (False, 4)}


# --- Readiness -----------------------------------------------------------------------------------


def test_readiness_turns_false_before_a_full_store_refuses_punches(make):
    receiver = make(max_database_bytes=2 * 1024 * 1024)
    ready_while_refusing, codes, ready = 0, [], []
    for batch in range(200):
        ready.append(receiver.client.get("/health/ready").status_code)
        for n in range(50):
            codes.append(receiver.post(PUNCH | {"user_id": str(batch * 100 + n)}).status_code)
        ready_while_refusing += ready[-1] == 200 and codes[-1] == 503
        if codes[-1] == 503:
            break
    assert ready[0] == 200 and codes[-1] == 503 and ready_while_refusing == 0
    reply = receiver.client.get("/health/ready")
    assert (reply.status_code, reply.json()) == (503, {"status": "not_ready"})
    assert receiver.client.get("/health/live").status_code == 200
    # Every confirmed punch is there, and no refused one was.
    assert len(receiver.rows("SELECT * FROM event")) == codes.count(200)


def test_readiness_is_false_when_the_disk_is_nearly_full(receiver, monkeypatch):
    usage = type("Usage", (), {"free": 1000})
    monkeypatch.setattr("biometric_receiver.store.shutil.disk_usage", lambda _: usage)
    assert receiver.client.get("/health/ready").status_code == 503


def test_readiness_is_false_when_storage_cannot_be_written(receiver):
    blocker = sqlite3.connect(receiver.path, isolation_level=None)
    receiver.client.app.state.store._db.execute("PRAGMA busy_timeout = 50")
    blocker.execute("BEGIN IMMEDIATE")
    assert receiver.client.get("/health/ready").status_code == 503
    assert receiver.post(PUNCH).status_code == 503
    assert receiver.client.get("/health/live").status_code == 200
    blocker.execute("ROLLBACK")
    blocker.close()
    assert receiver.client.get("/health/ready").status_code == 200
    assert receiver.post(PUNCH).status_code == 200


def test_health_replies_and_logs_say_nothing_private(receiver, caplog):
    receiver.post(PUNCH, dev=TEXT[:60])
    receiver.signed(PUNCH, dev="PLAIN")
    for path in ("/health/live", "/health/ready"):
        assert set(receiver.client.get(path).json()) == {"status"}
    for private in (SECRET, "00000007", "PLAIN", TEXT[:20], str(receiver.path)):
        assert private not in caplog.text
