import json
import time

import pytest
from conftest import COMPANY, PUNCH, SECRET, TEMPLATE, device, frame

from biometric_receiver.config import AckMode, AuthMode, load_devices


def test_health_and_nothing_else_is_exposed(receiver):
    assert receiver.client.get("/health/live").json() == {"status": "ok"}
    assert receiver.client.get("/health/ready").json() == {"status": "ready"}
    assert receiver.client.get("/hdata.aspx").status_code == 405
    for path in ("/", "/health", "/docs", "/openapi.json", "/v1/employees"):
        assert receiver.client.get(path).status_code == 404


def test_punch_values_are_stored_as_sent(receiver):
    reply = receiver.post(PUNCH, **{"x-custom": "private value"})
    assert (reply.status_code, reply.headers["response_code"], reply.content) == (200, "OK", b"")
    assert reply.headers["trans_id"] == "42"
    [event] = receiver.rows("SELECT * FROM event")
    assert json.loads(event["fields_json"]) == PUNCH
    assert (event["device_id"], event["company_id"]) == ("PLAIN", COMPANY)
    assert (event["io_time_valid"], event["authenticated_at"]) == (1, None)
    [request] = receiver.rows("SELECT * FROM request")
    assert json.loads(request["fields_json"]) == PUNCH
    assert request["body_size"] == len(frame(PUNCH))
    assert (request["response_status"], request["event_id"]) == (200, event["id"])
    assert b"private value" not in receiver.disk() and b"x-custom" not in receiver.disk()


def test_repeat_is_kept_as_a_delivery_but_not_as_a_second_event(receiver):
    receiver.post(PUNCH)
    assert receiver.post(PUNCH, trans_id="43").status_code == 200
    receiver.post(PUNCH | {"io_mode": 33554432})
    assert [e["delivery_count"] for e in receiver.rows("SELECT * FROM event")] == [2, 1]
    assert [r["duplicate"] for r in receiver.rows("SELECT * FROM request")] == [0, 1, 0]


@pytest.mark.parametrize("io_time", ["20261399999999", "2026-13-99 99:99:99"])
def test_punch_with_an_impossible_date_is_kept_and_marked(receiver, io_time):
    assert receiver.post(PUNCH | {"io_time": io_time}).status_code == 200
    assert receiver.rows("SELECT io_time_valid FROM event") == [{"io_time_valid": 0}]


@pytest.mark.parametrize("io_time", ["yesterday", 5])
def test_punch_with_a_time_of_unknown_format_is_refused(receiver, io_time):
    assert receiver.post(PUNCH | {"io_time": io_time}).status_code == 422
    assert receiver.rows("SELECT * FROM event") == []


def test_length_prefix_that_looks_like_a_brace(receiver):
    padding = 123 - len(json.dumps(PUNCH | {"fk_name": ""}))
    body = frame(PUNCH | {"fk_name": "x" * padding})
    assert body[:1] == b"{"
    assert receiver.post(body).status_code == 200


def test_heartbeat_is_not_an_event(receiver):
    info = {"firmware": "v1", "supported_enroll_data": ["FP", "FACE"]}
    assert receiver.post({"fk_name": "M", "fk_info": info}, "receive_cmd").status_code == 200
    assert receiver.post(b"", "receive_cmd").status_code == 200
    assert {r["kind"] for r in receiver.rows("SELECT kind FROM request")} == {"heartbeat"}
    assert receiver.rows("SELECT * FROM event") == []


@pytest.mark.parametrize(
    ("body", "code", "extra", "reason"),
    [
        (b"", "realtime_glog", {}, "body_not_plain_json"),
        (b"\x00\x01garbage", "realtime_glog", {}, "body_not_plain_json"),
        (b"{" * 60000, "realtime_glog", {}, "body_not_plain_json"),
        (
            b'{"user_id":"1","user_id":"2","io_time":"x"}',
            "realtime_glog",
            {},
            "body_not_plain_json",
        ),
        (b'{"user_id":"\\ud800","io_time":"x"}', "realtime_glog", {}, "unexpected_format"),
        (frame(PUNCH) + TEMPLATE, "realtime_glog", {}, "body_not_plain_json"),
        (PUNCH | {"surprise": "SECRET-TEMPLATE"}, "realtime_glog", {}, "unexpected_fields"),
        (PUNCH | {"verify_mode": "SECRET-TEMPLATE" * 9}, "realtime_glog", {}, "unexpected_format"),
        ({"user_id": "1"}, "realtime_glog", {}, "punch_without_user_or_time"),
        (PUNCH, "send_cmd_result", {}, "unknown_message_type"),
        (PUNCH, None, {}, "no_message_type"),
        (PUNCH, "realtime_glog", {"cmd_id": "receive_cmd"}, "conflicting_message_types"),
        (PUNCH, "realtime_glog", {"blk_no": "2"}, "multi_block"),
    ],
)
def test_anything_not_understood_is_not_confirmed_and_not_kept(receiver, body, code, extra, reason):
    reply = receiver.post(body, code, **extra)
    assert reply.status_code == 422
    assert "response_code" not in reply.headers
    [request] = receiver.rows("SELECT * FROM request")
    assert (request["reason"], request["fields_json"]) == (reason, "{}")
    assert request["body_sha256"]
    assert b"SECRET-TEMPLATE" not in receiver.disk()
    assert receiver.rows("SELECT * FROM event") == []


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (frame({"user_id": "1", "user_name": "A Person"}) + TEMPLATE, "realtime_enroll_data"),
        (TEMPLATE * 100, "RTEnrollDataAction"),
    ],
)
def test_enrolment_is_neither_kept_nor_confirmed(receiver, body, code):
    reply = receiver.post(body, code)
    assert reply.status_code == 422
    assert "response_code" not in reply.headers
    [request] = receiver.rows("SELECT * FROM request")
    assert (request["kind"], request["fields_json"]) == ("enrolment", "{}")
    assert b"SECRET-TEMPLATE" not in receiver.disk() and b"A Person" not in receiver.disk()


@pytest.mark.parametrize(
    ("body", "code", "field"),
    [
        (PUNCH | {"log_image": "SECRET-TEMPLATE"}, "realtime_glog", "log_image"),
        ({"enroll_data_array": ["SECRET-TEMPLATE"]}, "receive_cmd", "enroll_data_array"),
    ],
)
def test_biometric_field_elsewhere_is_neither_kept_nor_confirmed(receiver, body, code, field):
    reply = receiver.post(body, code)
    assert (reply.status_code, reply.content) == (422, b"")
    assert not {"response_code", "cmd_resp"} & set(reply.headers)
    [request] = receiver.rows("SELECT * FROM request")
    assert (request["reason"], request["fields_json"]) == ("unexpected_fields", "{}")
    assert json.loads(request["named_fields_json"]) == [field]
    assert b"SECRET-TEMPLATE" not in receiver.disk()


@pytest.mark.parametrize(
    ("mode", "status", "header", "body"),
    [
        (AckMode.OBSERVE, 503, None, b""),
        (AckMode.RESULT_OK_BODY, 200, None, b"result=OK"),
        (AckMode.RESPONSE_CODE_HEADER, 200, "response_code", b""),
        (AckMode.CMD_RESP_HEADER, 200, "cmd_resp", b""),
    ],
)
def test_each_acknowledgement_is_sent_alone_and_recorded(make, mode, status, header, body):
    receiver = make(devices=[device("PLAIN", AuthMode.DEVICE_ID_ONLY, mode)])
    reply = receiver.post(PUNCH)
    assert (reply.status_code, reply.content) == (status, body)
    assert {"response_code", "cmd_resp"} & set(reply.headers) == ({header} if header else set())
    [request] = receiver.rows("SELECT * FROM request")
    assert request["response_status"] == status
    assert request["response_form"] == (mode if status == 200 else "none")
    assert len(receiver.rows("SELECT * FROM event")) == 1


def test_trans_id_is_only_echoed_when_harmless(receiver):
    assert "trans_id" not in receiver.post(PUNCH, trans_id="a b;c").headers


def test_unknown_device_is_refused_but_visible(receiver):
    assert receiver.post(PUNCH, dev="C2636C37D7192936").status_code == 403
    [request] = receiver.rows("SELECT * FROM request")
    assert (request["kind"], request["reason"]) == ("rejected", "unknown_device")
    assert (request["device_id"], request["company_id"]) == ("C2636C37D7192936", None)
    assert (request["body_size"], request["body_sha256"]) == (None, None)


def test_plain_http_and_repeated_headers_are_refused(receiver):
    assert receiver.post(PUNCH, **{"x-forwarded-proto": "http"}).status_code == 403
    pairs = [("dev_id", "PLAIN"), ("dev_id", "SIGNED"), ("x-forwarded-proto", "https")]
    assert receiver.client.post("/hdata.aspx", headers=pairs).status_code == 400
    assert receiver.rows("SELECT * FROM event") == []


def test_signed_request_is_accepted_once(receiver):
    assert receiver.signed(PUNCH, nonce="n" * 16).status_code == 200
    assert receiver.signed(PUNCH, nonce="n" * 16).status_code == 409
    assert receiver.signed(PUNCH).status_code == 200  # an honest retry signs again
    [event] = receiver.rows("SELECT * FROM event")
    assert event["authenticated_at"] and event["delivery_count"] == 2


def test_bad_signatures_are_refused(receiver):
    assert receiver.post(PUNCH, dev="SIGNED").status_code == 401
    assert receiver.signed(PUNCH, secret="x" * 32).status_code == 401
    assert receiver.signed(PUNCH, at=time.time() - 301).status_code == 401
    assert receiver.signed(PUNCH, at=time.time() + 400).status_code == 401
    # Changing a header that decides how the body is read breaks the signature.
    assert receiver.signed(PUNCH, request_code="realtime_enroll_data").status_code == 401
    assert receiver.signed(PUNCH, cmd_id="RTEnrollDataAction").status_code == 401
    assert receiver.rows("SELECT * FROM event") == []


def test_oversized_bodies_are_refused_whatever_length_was_declared(receiver):
    assert receiver.post(b"x" * (64 * 1024 + 1)).status_code == 413
    chunks = (b"x" * 1024 for _ in range(100))
    assert receiver.post(chunks).status_code == 413
    assert receiver.post(b"x" * (64 * 1024 + 1), "realtime_enroll_data").status_code == 413


def test_storage_failure_is_never_confirmed(make):
    receiver = make(max_database_bytes=64 * 1024)
    statuses = [receiver.post(PUNCH | {"user_id": str(n)}).status_code for n in range(200)]
    assert statuses[0] == 200 and statuses[-1] == 503
    assert len(receiver.rows("SELECT * FROM event")) == statuses.count(200)
    assert receiver.post(PUNCH, dev="STRANGER").status_code == 403


def test_only_the_newest_other_requests_are_held(make):
    receiver = make(keep_other_rows=5)
    for _ in range(8):
        receiver.post(PUNCH)
    for _ in range(20):
        receiver.post(PUNCH, dev="ABC")  # rejected
        receiver.post(b"", "receive_cmd")  # heartbeat
        receiver.post(b"junk")  # unrecognised
        receiver.post(b"junk", "realtime_enroll_data")  # enrolment
    counts = receiver.rows("SELECT kind, count(*) AS n FROM request GROUP BY kind")
    kinds = {row["kind"]: row["n"] for row in counts}
    others = dict.fromkeys(("rejected", "heartbeat", "unrecognised", "enrolment"), 5)
    assert kinds == others | {"punch": 8}


def test_restart_keeps_events_and_used_nonces(make):
    first = make()
    first.signed(PUNCH, nonce="n" * 16)
    first.client.__exit__(None, None, None)
    second = make()
    assert second.signed(PUNCH, nonce="n" * 16).status_code == 409
    second.signed(PUNCH)
    assert [e["delivery_count"] for e in second.rows("SELECT * FROM event")] == [2]


def test_logs_hold_no_personal_data(receiver, caplog):
    caplog.set_level("DEBUG", logger="biometric_receiver")
    receiver.post(PUNCH)
    receiver.signed(PUNCH, secret="x" * 32)
    assert "stored kind=punch" in caplog.text
    for private in ("00000007", "20261224093000", SECRET, "SIGNED"):
        assert private not in caplog.text


@pytest.mark.parametrize(
    "change",
    [
        {"secret": "short"},
        {"company_id": "acme"},
        {"ack_mode": "guess"},
        {"auth": "device_id_only"},
        {"device_id": ""},
    ],
)
def test_bad_registry_stops_the_service(tmp_path, change):
    entry = {"device_id": "D", "company_id": COMPANY, "auth": "hmac", "secret": SECRET}
    path = tmp_path / "devices.json"
    path.write_text(json.dumps({"devices": [entry]}))
    assert load_devices(path, allow_device_id_only=False)["D"].ack_mode is AckMode.OBSERVE
    path.write_text(json.dumps({"devices": [entry | change]}))
    with pytest.raises(ValueError):
        load_devices(path, allow_device_id_only=False)
