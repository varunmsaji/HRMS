"""POST /hdata.aspx: check who is calling, store the message, and only then answer."""

import hashlib
import hmac
import ipaddress
import logging
import re
import sqlite3
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.requests import ClientDisconnect

from biometric_receiver.config import AckMode, AuthMode, Device, Settings, load_settings
from biometric_receiver.protocol import Kind, classify, describe_device_id, describe_headers
from biometric_receiver.store import ReplayedNonceError, RequestRecord, Store

logger = logging.getLogger("biometric_receiver")

PROTOCOL_HEADERS = (
    "request_code",
    "cmd_id",
    "dev_id",
    "trans_id",
    "blk_no",
    "total_blk",
    "cmd_return_code",
)
AUTH_HEADERS = ("x-bio-timestamp", "x-bio-nonce", "x-bio-signature")
NONCE = re.compile(r"[A-Za-z0-9_-]{16,64}")
TRANS_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


class RejectedError(Exception):
    def __init__(self, status: int, reason: str) -> None:
        self.status = status
        self.reason = reason


def sign(
    secret: bytes, timestamp: str, nonce: str, headers: Mapping[str, str], body_sha256: str
) -> str:
    """Covers the protocol headers too, because they decide how the body is read."""
    parts = [timestamp, nonce, *(headers.get(name, "") for name in PROTOCOL_HEADERS), body_sha256]
    return hmac.new(secret, "\n".join(parts).encode(), hashlib.sha256).hexdigest()


def reply_to(mode: AckMode, kind: Kind, trans_id: str) -> tuple[int, dict[str, str], str]:
    """Only a punch or a heartbeat that was understood and stored is ever confirmed."""
    if kind not in (Kind.PUNCH, Kind.HEARTBEAT):
        return 422, {}, ""
    match mode:
        case AckMode.OBSERVE:
            return 503, {}, ""
        case AckMode.RESULT_OK_BODY:
            text = "OK" if kind is Kind.HEARTBEAT else "result=OK"
            return 200, {"content-type": "text/plain"}, text
        case AckMode.RESPONSE_CODE_HEADER:
            headers = {"content-type": "application/octet-stream", "response_code": "OK"}
            if TRANS_ID.fullmatch(trans_id):
                headers["trans_id"] = trans_id
            return 200, headers, ""
        case AckMode.CMD_RESP_HEADER:
            return 200, {"content-type": "application/octet-stream", "cmd_resp": "OK"}, ""


async def read_body(request: Request, limit: int) -> bytes:
    """The limit is applied to what arrives, not to what was declared."""
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise RejectedError(413, "body_too_large")
        body += chunk
    return bytes(body)


def check_signature(
    device: Device, headers: Headers, body_sha256: str, now: float, tolerance: int
) -> str | None:
    """The nonce of a valid signature, or None for an unsigned request from a device that may send
    those. A signature that is present but wrong is always refused, never treated as absent."""
    if device.auth is AuthMode.DEVICE_ID_ONLY and not any(name in headers for name in AUTH_HEADERS):
        return None
    timestamp, nonce, signature = (headers.get(name, "") for name in AUTH_HEADERS)
    if not re.fullmatch(r"[0-9]{1,12}", timestamp) or not NONCE.fullmatch(nonce):
        raise RejectedError(401, "signature_missing")
    expected = sign(device.secret, timestamp, nonce, headers, body_sha256)
    if not device.secret or not hmac.compare_digest(expected.encode(), signature.encode()):
        raise RejectedError(401, "signature_invalid")
    if abs(now - int(timestamp)) > tolerance:
        raise RejectedError(401, "signature_expired")
    return nonce


def client_address(headers: Headers) -> str | None:
    try:
        return str(ipaddress.IPv4Address(headers.get("x-real-ip", "")))
    except ValueError:
        return None


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.store = Store(
            config.database_path,
            max_bytes=config.max_database_bytes,
            keep_other_rows=config.keep_other_rows,
        )
        logger.info("started with %d registered device(s)", len(config.devices))
        yield
        app.state.store.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        """The process is running. Says nothing about storage."""
        return {"status": "ok"}

    @app.get("/health/ready")
    async def ready() -> Response:
        """A punch sent now could be stored. The reason for a "no" is in the log only."""
        if await run_in_threadpool(app.state.store.is_ready):
            return Response('{"status":"ready"}', media_type="application/json")
        logger.error("not ready: storage is full or cannot be written")
        return Response('{"status":"not_ready"}', status_code=503, media_type="application/json")

    async def handle(request: Request, now: datetime) -> Response:
        headers = request.headers
        if config.require_https and headers.get("x-forwarded-proto") != "https":
            raise RejectedError(403, "not_https")
        if any(len(headers.getlist(name)) > 1 for name in (*PROTOCOL_HEADERS, *AUTH_HEADERS)):
            raise RejectedError(400, "repeated_header")
        device = config.devices.get(headers.get("dev_id", ""))
        if device is None:
            raise RejectedError(403, "unknown_device")

        body = await read_body(request, config.max_body_bytes)
        body_sha256 = hashlib.sha256(body).hexdigest()
        tolerance = config.signature_tolerance_seconds
        nonce = check_signature(device, headers, body_sha256, now.timestamp(), tolerance)

        message = classify(headers, body)
        status, reply_headers, reply_body = reply_to(
            device.ack_mode, message.kind, headers.get("trans_id", "")
        )
        described = describe_headers(headers)
        record = RequestRecord(
            received_at=now.isoformat(timespec="microseconds"),
            kind=message.kind,
            response_status=status,
            response_form=device.ack_mode if status == 200 else "none",
            headers=described,
            other_headers=len(headers) - len(described),
            device_id=device.device_id,
            company_id=device.company_id,
            client_ip=client_address(headers),
            reason=message.reason,
            authenticated=nonce is not None,
            fields=message.fields,
            named_fields=message.named_fields,
            unknown_fields=message.unknown_fields,
            body_size=len(body),
            body_sha256=body_sha256,
        )
        seen = now.timestamp()
        try:
            duplicate = await run_in_threadpool(
                app.state.store.save,
                record,
                nonce=(nonce, seen, seen - 2 * tolerance) if nonce else None,
            )
        except ReplayedNonceError as error:
            raise RejectedError(409, "replayed_nonce") from error
        logger.info(
            "stored kind=%s reason=%s duplicate=%s", message.kind, message.reason, duplicate
        )
        return Response(reply_body, status_code=status, headers=reply_headers)

    @app.post("/hdata.aspx")
    async def receive(request: Request) -> Response:
        now = datetime.now(UTC)
        try:
            return await handle(request, now)
        except ClientDisconnect:
            return Response(status_code=400)
        except sqlite3.Error as error:
            # Not stored, so never confirmed: the sender keeps the punch and tries again.
            logger.error("not stored: %s", type(error).__name__)
            return Response(status_code=503)
        except RejectedError as rejected:
            logger.warning("rejected: %s", rejected.reason)
            described = describe_headers(request.headers)
            sent_id = request.headers.get("dev_id")
            record = RequestRecord(
                received_at=now.isoformat(timespec="microseconds"),
                kind="rejected",
                response_status=rejected.status,
                headers=described,
                other_headers=len(request.headers) - len(described),
                device_id=sent_id if sent_id in config.devices else describe_device_id(sent_id),
                client_ip=client_address(request.headers),
                reason=rejected.reason,
            )
            try:
                await run_in_threadpool(app.state.store.save, record)
            except sqlite3.Error as error:
                logger.error("rejection not stored: %s", type(error).__name__)
            return Response(status_code=rejected.status)

    return app
