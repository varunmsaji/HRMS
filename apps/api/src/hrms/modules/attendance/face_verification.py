"""Face-verification provider port for face attendance, mirroring `onboarding/email_sender.py`:
a `Protocol`, one real implementation over `httpx` (no vendor SDK, stays async), and a factory
keyed off `Settings.face_verification_provider`.

Face++ (faceplusplus.com) behaviour this adapter relies on:
- Every request authenticates with `api_key` AND `api_secret` as plain form fields — there is no
  header-based token like Luxand's.
- `/facepp/v3/detect` finding no face is a *success* response with `faces: []`, not an error — so
  "no face" is read from an empty list, never from a failure status.
- A face is identified by a `face_token`, valid for 72 hours unless added to a FaceSet, where it
  persists indefinitely. One FaceSet per employee stands in for Luxand's "person": its
  `faceset_token` is what this adapter returns as `person_id` and stores in
  `employee_face_profile.provider_person_id`.
- `/facepp/v3/compare` accepts the photo itself against a stored `face_token`, so no separate
  `detect` call is needed: it lists every face it found in `faces1` (`[]` for none), compares the
  biggest one and returns `confidence` on a 0..100 scale (not 0..1) — normalised here before
  comparing against `Settings.face_match_min_similarity`.
- `/facepp/v3/faceset/addface` saves nothing on the production key (checked 2026-12-27): it answers
  200 without an `error_message`, but with `face_added: 0`. So only the front photo, given to
  `faceset/create`, is saved (`stores_side_photos`), and `face_added` is checked on every save.
- `/facepp/v3/search` is NOT used. On the production key (checked 2026-12-27) and on trial keys it
  answers 200 with `results: []` for a FaceSet that holds the very face searched, and leaves out
  its documented `faces` list.
- Errors come back as a JSON body with an `error_message` field (success bodies never have one),
  regardless of HTTP status — so outcomes are read from that field, not the status code.
- There is no confirmed single-photo liveness/anti-spoofing endpoint: Face++ markets liveness as
  part of a separate "FaceID" product built on active, multi-frame challenges (blink, turn head)
  via a client SDK, not a plain REST call on one still image. This adapter therefore does
  identity only; liveness is decided on our own server by `attendance/liveness.py`. (The former
  `check_liveness` here reported LIVE for any detected face; it was removed so nothing can treat
  face detection as anti-spoofing again.)"""

import asyncio
import contextlib
import re
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal, Protocol

import httpx

from hrms.core.config.settings import Settings
from hrms.core.observability.logging import get_logger
from hrms.core.observability.metrics import (
    DEPENDENCY_CALLS,
    DEPENDENCY_DURATION,
    DEPENDENCY_ERRORS,
    safe_count,
    safe_observe,
)

if TYPE_CHECKING:
    from hrms.modules.attendance.opensource_face.embedding_service import SFaceEmbeddingService

PROVIDER_FACEPP = "FACEPP"

#: Reference faces compared per verification (an enrollment saves one, the front photo).
_MAX_COMPARE_REFERENCES = 8
#: Employees whose reference face tokens are remembered per process.
_MAX_REMEMBERED_PERSONS = 5000

MatchDecision = Literal["MATCHED", "NO_MATCH", "NO_FACE", "MULTIPLE_FACES"]


@dataclass(frozen=True)
class FaceMatchResult:
    """The only part of a Face++ answer that leaves this adapter. Deliberately minimal: the raw
    body carries face tokens, rectangles and landmarks that nothing downstream needs, so it is
    neither returned nor stored. `provider_request_id` is Face++'s own correlation id (for a
    support ticket); it identifies a request, not a face."""

    decision: MatchDecision
    similarity: Decimal | None
    provider_request_id: str | None = None
    #: The provider's own strictest pass mark for this answer (0..1), when it sends one. `decision`
    #: does not use it; only `face_punch_policy.py` does.
    provider_threshold: Decimal | None = None


class FaceProviderError(Exception):
    """Transport failure, auth failure, or a response this adapter does not recognise. The
    message never contains the API key/secret or the provider's response body.

    `outage` is True only when the provider's *service* failed (unreachable, timed out, over its
    call limit, account refused). It stays False for anything the submitted picture could have
    caused, because an outage lets an enrolled employee check in once without a face check: a
    picture crafted to be rejected must never earn that."""

    def __init__(self, message: str = "", *, outage: bool = False) -> None:
        super().__init__(message)
        self.outage = outage


class FaceProviderNoFaceError(FaceProviderError):
    """The enrollment/reference photo has no detectable face — user-correctable, unlike other
    `FaceProviderError`s."""


class FaceProviderMultipleFacesError(FaceProviderError):
    """The photo has more than one detectable face. Which one is the employee is a guess the
    adapter refuses to make (it used to take the first), so this is ambiguity, not a match."""


class FaceVerificationProvider(Protocol):
    provider_name: str
    #: Whether an enrollment also saves the four turned photos. When False they are still checked
    #: against the front one, and only the front one is saved.
    stores_side_photos: bool

    async def enroll(self, *, label: str, image: bytes, content_type: str) -> str: ...

    async def add_reference_photo(
        self, *, person_id: str, image: bytes, content_type: str
    ) -> None: ...

    async def verify(
        self, *, person_id: str, image: bytes, content_type: str
    ) -> FaceMatchResult: ...

    async def delete_person(self, *, person_id: str) -> None: ...

    async def aclose(self) -> None: ...


def _similarity(confidence: object) -> Decimal | None:
    """Face++ `confidence` is 0..100; everything downstream of this adapter (settings
    thresholds, stored `similarity` column) is 0..1, matching Luxand's original scale."""
    if not isinstance(confidence, int | float) or isinstance(confidence, bool):
        return None
    return Decimal(str(round(min(max(float(confidence) / 100.0, 0.0), 1.0), 4)))


def _strictest_threshold(body: dict[str, Any]) -> Decimal | None:
    """Face++'s "1e-5" threshold (one wrong match in 100,000), 0..1. It can change between
    answers, so it is read from each one and never stored for later use. None when absent or not a
    sensible number: zero must not become a pass mark."""
    thresholds = body.get("thresholds")
    value = thresholds.get("1e-5") if isinstance(thresholds, dict) else None
    if not isinstance(value, int | float) or isinstance(value, bool) or not 0 < value <= 100:
        return None
    return _similarity(value)


_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")
_ERROR_CODE_PATTERN = re.compile(r"^[A-Z0-9_]{1,64}")


def _request_id(body: dict[str, Any]) -> str | None:
    """Face++'s `request_id`, only when it is a short plain token — it is stored on attempt rows
    and logged, so provider-controlled text must not reach either unvalidated."""
    value = body.get("request_id")
    return value if isinstance(value, str) and _REQUEST_ID_PATTERN.fullmatch(value) else None


def _error_code(error_message: str) -> str:
    """The leading UPPER_SNAKE code of a Face++ `error_message` (e.g. `INVALID_FACESET_TOKEN`
    from `INVALID_FACESET_TOKEN:fs_...`). Everything after the code can echo a token or an
    argument, so it is dropped before logging; anything unrecognisable becomes `UNKNOWN`."""
    match = _ERROR_CODE_PATTERN.match(error_message.strip())
    return match.group(0) if match else "UNKNOWN"


#: Face++ error codes that mean its service or our account failed, never the picture we sent.
_OUTAGE_ERROR_CODES = frozenset(
    {
        "AUTHENTICATION_ERROR",
        "AUTHORIZATION_ERROR",
        "CONCURRENCY_LIMIT_EXCEEDED",
        "INTERNAL_ERROR",
    }
)
#: Used-up call allowances: the vendor does not publish one fixed code for these.
_OUTAGE_ERROR_WORDS = ("QUOTA", "BALANCE", "LIMIT_EXCEEDED")


def _is_outage_code(code: str) -> bool:
    if code.startswith(("IMAGE_", "INVALID_")):
        return False
    return code in _OUTAGE_ERROR_CODES or any(word in code for word in _OUTAGE_ERROR_WORDS)


def _is_missing_faceset(error_message: str) -> bool:
    upper = error_message.upper()
    return "FACESET_NOT_FOUND" in upper or "INVALID_FACESET_TOKEN" in upper


class FaceppFaceVerificationProvider:
    provider_name = PROVIDER_FACEPP
    stores_side_photos = False

    def __init__(
        self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._base_url = settings.facepp_api_base_url.rstrip("/")
        self._api_key = settings.facepp_api_key
        self._api_secret = settings.facepp_api_secret
        self._timeout = settings.face_provider_timeout_seconds
        self._connect_timeout = settings.face_provider_connect_timeout_seconds
        self._max_concurrency = settings.face_provider_max_concurrency
        self._min_similarity = Decimal(str(settings.face_match_min_similarity))
        self._transport = transport
        # One pooled client (keep-alive connections reused across calls) and one concurrency
        # gate per event loop. Both are created lazily on first use, because an `httpx` client
        # and an `asyncio.Semaphore` belong to the loop they first run on; a different running
        # loop (Celery's `asyncio.run`, a test) gets fresh ones instead of sharing state across
        # loops. The client holds only the connection pool: every request builds its own form
        # payload, so no mutable request state is shared between concurrent calls.
        self._loop: asyncio.AbstractEventLoop | None = None
        self._client: httpx.AsyncClient | None = None
        self._gate: asyncio.Semaphore | None = None
        # FaceSet -> its reference face tokens, the one that last matched first, so a verification
        # usually needs one `compare` and no `getdetail`. Memory only. Safe to remember: a FaceSet
        # changes only through the methods below, during its one enrollment, and whether an
        # employee may punch is decided by their profile, never by what is remembered here.
        self._references: dict[str, list[str]] = {}

    def _remember(self, person_id: str, references: list[str]) -> None:
        self._references.pop(person_id, None)
        if len(self._references) >= _MAX_REMEMBERED_PERSONS:
            self._references.pop(next(iter(self._references)))
        self._references[person_id] = references

    def _pooled(self) -> tuple[httpx.AsyncClient, asyncio.Semaphore]:
        loop = asyncio.get_running_loop()
        if self._client is None or self._gate is None or self._loop is not loop:
            # A client left over from another (finished) loop cannot be closed from this one;
            # it is dropped and garbage-collected with its loop.
            self._loop = loop
            self._gate = asyncio.Semaphore(self._max_concurrency)
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                timeout=httpx.Timeout(
                    self._timeout, connect=min(self._connect_timeout, self._timeout)
                ),
                limits=httpx.Limits(
                    max_connections=self._max_concurrency,
                    max_keepalive_connections=self._max_concurrency,
                ),
                transport=self._transport,
            )
        return self._client, self._gate

    async def aclose(self) -> None:
        """Closes the pool (application shutdown, or the end of a one-off task). Safe to call
        repeatedly and when no call was ever made."""
        client, self._client, self._gate, self._loop = self._client, None, None, None
        if client is not None:
            try:
                await client.aclose()
            except RuntimeError:
                # The client's loop is already closed; there is nothing left to release.
                pass

    async def _request(
        self,
        path: str,
        *,
        operation: str,
        data: dict[str, str] | None = None,
        files: dict[str, tuple[str, bytes, str]] | None = None,
        _attempt: int = 0,
    ) -> dict[str, Any]:
        payload = {"api_key": self._api_key, "api_secret": self._api_secret, **(data or {})}
        client, gate = self._pooled()
        started = time.perf_counter()
        response: httpx.Response | None = None
        try:
            async with gate:
                response = await client.post(path, data=payload, files=files)
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            safe_count(DEPENDENCY_CALLS, "face_provider", "failure")
            safe_observe(DEPENDENCY_DURATION, time.perf_counter() - started, "face_provider")
            status_code = (
                exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            )
            safe_count(
                DEPENDENCY_ERRORS,
                "face_provider",
                "timeout" if isinstance(exc, httpx.TimeoutException) else "transport",
            )
            get_logger(__name__).error(
                "face_provider_request_failed",
                provider=PROVIDER_FACEPP,
                operation=operation,
                error_type=type(exc).__name__,
                status_code=status_code,
            )
            # No answer at all, or a server-side failure page. A 4xx page is not an outage: the
            # upload itself (e.g. its size) could have caused it.
            raise FaceProviderError(
                f"Face provider {operation} request failed.",
                outage=response is None or response.status_code >= 500,
            ) from exc
        safe_observe(DEPENDENCY_DURATION, time.perf_counter() - started, "face_provider")
        safe_count(DEPENDENCY_CALLS, "face_provider", "success")
        if not isinstance(body, dict):
            raise FaceProviderError(f"Face provider {operation} returned an unexpected payload.")
        error_message = body.get("error_message")
        if error_message:
            # Face++ trial/free keys allow very few simultaneous requests and answer the surplus
            # with CONCURRENCY_LIMIT_EXCEEDED. That is momentary, so back off and try again
            # rather than failing the whole enrollment or punch.
            if _error_code(str(error_message)) == "CONCURRENCY_LIMIT_EXCEEDED" and _attempt < 4:
                await asyncio.sleep(0.8 * (_attempt + 1))
                return await self._request(
                    path, operation=operation, data=data, files=files, _attempt=_attempt + 1
                )
            return {**body, "_error_message": str(error_message)}
        return body

    def _unrecognised(self, operation: str, body: dict[str, Any]) -> FaceProviderError:
        safe_count(DEPENDENCY_ERRORS, "face_provider", "unrecognised_response")
        get_logger(__name__).error(
            "face_provider_unrecognised_response",
            provider=PROVIDER_FACEPP,
            operation=operation,
        )
        return FaceProviderError(f"Face provider {operation} returned an unrecognised response.")

    def _error(self, operation: str, body: dict[str, Any]) -> FaceProviderError:
        safe_count(DEPENDENCY_ERRORS, "face_provider", "provider_rejected")
        get_logger(__name__).error(
            "face_provider_request_rejected",
            provider=PROVIDER_FACEPP,
            operation=operation,
            error_code=_error_code(body["_error_message"]),
        )
        return FaceProviderError(
            f"Face provider {operation} request failed.",
            outage=_is_outage_code(_error_code(body["_error_message"])),
        )

    def _require_face_saved(self, operation: str, body: dict[str, Any]) -> None:
        """Face++ reports a face it did not save inside a success answer, never as an error. Only
        the reason's code is logged: the entry also holds a face token."""
        failures = body.get("failure_detail")
        if body.get("face_added") == 1 and not failures:
            return
        first = failures[0] if isinstance(failures, list) and failures else None
        reason = first.get("reason") if isinstance(first, dict) else None
        safe_count(DEPENDENCY_ERRORS, "face_provider", "face_not_saved")
        get_logger(__name__).error(
            "face_provider_face_not_saved",
            provider=PROVIDER_FACEPP,
            operation=operation,
            error_code=_error_code(str(reason or "")),
        )
        raise FaceProviderError(f"Face provider {operation} did not save the face.")

    async def _detect_face_token(
        self, image: bytes, content_type: str, *, operation: str
    ) -> str | None:
        body = await self._request(
            "/facepp/v3/detect",
            operation=operation,
            files={"image_file": ("face", image, content_type)},
        )
        if "_error_message" in body:
            raise self._error(operation, body)
        return self._single_face_token(body.get("faces"), operation, body)

    def _single_face_token(self, faces: object, operation: str, body: dict[str, Any]) -> str | None:
        if not isinstance(faces, list):
            raise self._unrecognised(operation, body)
        if not faces:
            return None
        if len(faces) > 1:
            raise FaceProviderMultipleFacesError("More than one face was detected in the photo.")
        token = faces[0].get("face_token") if isinstance(faces[0], dict) else None
        if not isinstance(token, str) or not token:
            raise self._unrecognised(operation, body)
        return token

    async def enroll(self, *, label: str, image: bytes, content_type: str) -> str:
        token = await self._detect_face_token(image, content_type, operation="enroll")
        if token is None:
            raise FaceProviderNoFaceError("No face detected in the enrollment photo.")
        body = await self._request(
            "/facepp/v3/faceset/create",
            operation="enroll",
            data={"face_tokens": token},
        )
        if "_error_message" in body:
            raise self._error("enroll", body)
        faceset_token = body.get("faceset_token")
        if not isinstance(faceset_token, str) or not faceset_token:
            raise self._unrecognised("enroll", body)
        try:
            self._require_face_saved("enroll", body)
        except FaceProviderError:
            # The caller never learns this FaceSet's id, so nobody else can remove it.
            with contextlib.suppress(FaceProviderError):
                await self.delete_person(person_id=faceset_token)
            raise
        self._remember(faceset_token, [token])
        return faceset_token

    async def add_reference_photo(self, *, person_id: str, image: bytes, content_type: str) -> None:
        self._references.pop(person_id, None)
        token = await self._detect_face_token(image, content_type, operation="add_reference_photo")
        if token is None:
            raise FaceProviderNoFaceError("No face detected in the reference photo.")
        body = await self._request(
            "/facepp/v3/faceset/addface",
            operation="add_reference_photo",
            data={"faceset_token": person_id, "face_tokens": token},
        )
        if "_error_message" in body:
            raise self._error("add_reference_photo", body)
        self._require_face_saved("add_reference_photo", body)

    async def verify(self, *, person_id: str, image: bytes, content_type: str) -> FaceMatchResult:
        """Compares the face in `image` with this one employee's own reference faces (`person_id`
        is their FaceSet), never with anyone else in the tenant. The best confidence decides, so it
        stops at the first reference that reaches the threshold: the rest could not change a match.
        A photo that does not match is compared with every reference."""
        references = await self._reference_tokens(person_id)
        if not references:
            return FaceMatchResult("NO_MATCH", None)
        try:
            return await self._compare(person_id, references, image, content_type)
        except FaceProviderError:
            # Whatever went wrong, the next attempt reads the FaceSet again.
            self._references.pop(person_id, None)
            raise

    async def _reference_tokens(self, person_id: str) -> list[str]:
        known = self._references.get(person_id)
        if known:
            return known
        detail = await self._request(
            "/facepp/v3/faceset/getdetail",
            operation="verify",
            data={"faceset_token": person_id},
        )
        if "_error_message" in detail:
            raise self._error("verify", detail)
        stored = detail.get("face_tokens")
        if not isinstance(stored, list):
            raise self._unrecognised("verify", detail)
        references = [t for t in stored if isinstance(t, str) and t][:_MAX_COMPARE_REFERENCES]
        if references:
            self._remember(person_id, references)
        return references

    async def _compare(
        self, person_id: str, references: list[str], image: bytes, content_type: str
    ) -> FaceMatchResult:
        token: str | None = None
        similarities: list[Decimal] = []
        thresholds: list[Decimal | None] = []
        request_id: str | None = None
        decision: MatchDecision = "NO_MATCH"
        for reference in references:
            if token is None:
                body = await self._request(
                    "/facepp/v3/compare",
                    operation="verify",
                    data={"face_token2": reference},
                    files={"image_file1": ("face", image, content_type)},
                )
            else:
                body = await self._request(
                    "/facepp/v3/compare",
                    operation="verify",
                    data={"face_token1": token, "face_token2": reference},
                )
            if "_error_message" in body:
                raise self._error("verify", body)
            if token is None:
                # Read before the confidence: Face++ silently compares the biggest of several
                # faces, and which one is the employee is a guess this adapter refuses to make.
                try:
                    token = await self._only_face(body, image, content_type)
                except FaceProviderMultipleFacesError:
                    return FaceMatchResult("MULTIPLE_FACES", None)
                if token is None:
                    return FaceMatchResult("NO_FACE", None)
            similarity = _similarity(body.get("confidence"))
            if similarity is None:
                raise self._unrecognised("verify", body)
            similarities.append(similarity)
            thresholds.append(_strictest_threshold(body))
            request_id = _request_id(body) or request_id
            if similarity >= self._min_similarity:
                decision = "MATCHED"
                if reference != references[0]:
                    self._remember(
                        person_id, [reference, *(r for r in references if r != reference)]
                    )
                break
        # The highest of the answers' thresholds; unknown if any answer lacked one.
        known = [t for t in thresholds if t is not None]
        threshold = max(known) if len(known) == len(thresholds) else None
        return FaceMatchResult(decision, max(similarities), request_id, threshold)

    async def _only_face(self, body: dict[str, Any], image: bytes, content_type: str) -> str | None:
        """The one face `compare` found in the photo; None when it found none. A key that leaves the
        list out (as `search` does) costs one `detect` call: without it nobody can tell how many
        people are in the photo."""
        if "faces1" not in body:
            return await self._detect_face_token(image, content_type, operation="verify")
        return self._single_face_token(body["faces1"], "verify", body)

    async def delete_person(self, *, person_id: str) -> None:
        self._references.pop(person_id, None)
        body = await self._request(
            "/facepp/v3/faceset/delete",
            operation="delete_person",
            data={"faceset_token": person_id, "check_empty": "0"},
        )
        if "_error_message" not in body or _is_missing_faceset(body["_error_message"]):
            return
        raise self._error("delete_person", body)


_shared_providers: dict[tuple[object, ...], FaceVerificationProvider] = {}


def get_face_verification_provider(settings: Settings) -> FaceVerificationProvider | None:
    """The process-wide provider for the API: one instance (so one connection pool) per
    configuration, closed by `close_face_verification_providers` at shutdown. One-off callers
    (Celery tasks, each on its own event loop) build `FaceppFaceVerificationProvider` directly
    and `aclose()` it themselves."""
    return _provider_by_selection(settings, settings.face_verification_provider)


def get_shadow_face_verification_provider(settings: Settings) -> FaceVerificationProvider | None:
    """The comparison-only provider, or None unless shadow comparison is enabled and configured
    (settings validation already guarantees it differs from the primary and is runnable). Shares
    the primary's per-configuration instances, so no second model load or connection pool."""
    if not settings.face_provider_comparison_enabled:
        return None
    return _provider_by_selection(settings, settings.face_verification_shadow_provider)


#: Engines run by another company. The others run on our own servers.
_OUTSIDE_COMPANIES = {"facepp": "Face++", "azure": "Microsoft Azure"}


def photo_recipients(settings: Settings) -> list[str]:
    """The outside companies that face photos can be sent to, for the employee to read before
    agreeing. Includes the comparison engine: it may see punch photos too."""
    selected = [settings.face_verification_provider]
    if settings.face_provider_comparison_enabled:
        selected.append(settings.face_verification_shadow_provider)
    return [_OUTSIDE_COMPANIES[name] for name in selected if name in _OUTSIDE_COMPANIES]


def _provider_by_selection(settings: Settings, selection: str) -> FaceVerificationProvider | None:
    if selection == "opensource":
        return _shared_opensource_provider(settings)
    if selection == "azure":
        return _shared_azure_provider(settings)
    if selection == "compreface":
        return _shared_compreface_provider(settings)
    if selection != "facepp":
        return None
    key = (
        settings.facepp_api_base_url,
        settings.facepp_api_key,
        settings.facepp_api_secret,
        settings.face_provider_timeout_seconds,
        settings.face_provider_connect_timeout_seconds,
        settings.face_provider_max_concurrency,
        settings.face_match_min_similarity,
    )
    provider = _shared_providers.get(key)
    if provider is None:
        provider = _shared_providers[key] = FaceppFaceVerificationProvider(settings)
    return provider


_shared_azure: dict[tuple[object, ...], FaceVerificationProvider] = {}


def _shared_azure_provider(settings: Settings) -> FaceVerificationProvider:
    from hrms.modules.attendance.azure_face_provider import AzureFaceVerificationProvider

    key = (
        settings.azure_endpoint,
        settings.azure_face_api_key,
        settings.azure_face_person_group_id,
        settings.face_provider_timeout_seconds,
        settings.face_provider_connect_timeout_seconds,
        settings.face_provider_max_concurrency,
        settings.face_match_min_similarity,
    )
    provider = _shared_azure.get(key)
    if provider is None:
        provider = _shared_azure[key] = AzureFaceVerificationProvider(settings)
    return provider


_shared_compreface: dict[tuple[object, ...], FaceVerificationProvider] = {}


def _shared_compreface_provider(settings: Settings) -> FaceVerificationProvider:
    from hrms.modules.attendance.compreface_face_provider import CompreFaceVerificationProvider

    key = (
        settings.compreface_base_url,
        settings.compreface_api_key,
        settings.compreface_det_prob_threshold,
        settings.compreface_match_min_similarity,
        settings.compreface_enrollment_angle_min_similarity,
        settings.face_provider_timeout_seconds,
        settings.face_provider_connect_timeout_seconds,
        settings.face_provider_max_concurrency,
    )
    provider = _shared_compreface.get(key)
    if provider is None:
        provider = _shared_compreface[key] = CompreFaceVerificationProvider(settings)
    return provider


_shared_opensource: dict[tuple[object, ...], FaceVerificationProvider] = {}


def _shared_opensource_provider(settings: Settings) -> FaceVerificationProvider:
    """The open-source engine (`opensource_face/`), one per configuration so its models load once
    per process. Imported here because the engine itself imports this module's port types."""
    from hrms.modules.attendance.opensource_face.engine import OpenSourceFaceVerificationProvider

    key = (
        settings.face_os_model_dir,
        settings.face_os_match_threshold,
        settings.face_os_enrollment_angle_threshold,
        settings.face_os_detector_score_threshold,
        settings.face_os_min_face_px,
        settings.face_os_max_concurrency,
        settings.face_os_inference_timeout_seconds,
        settings.face_os_max_samples_per_person,
    )
    provider = _shared_opensource.get(key)
    if provider is None:
        provider = _shared_opensource[key] = OpenSourceFaceVerificationProvider(settings)
    return provider


def get_face_embedder_for(settings: Settings) -> "SFaceEmbeddingService | None":
    """Our own face model for the adaptive punch rules, or None when they are off. It is the shared
    open-source engine's instance, so the models load once per process."""
    if not settings.face_punch_adaptive_enabled:
        return None
    from hrms.modules.attendance.opensource_face.engine import OpenSourceFaceVerificationProvider

    provider = _shared_opensource_provider(settings)
    assert isinstance(provider, OpenSourceFaceVerificationProvider)
    return provider.embedding_service()


def provider_for_stored_name(
    name: str | None, settings: Settings
) -> FaceVerificationProvider | None:
    """A provider able to *delete* what the profile/outbox row named `name` created, independent
    of which engine is currently selected for new punches (switching engines must not strand the
    other engine's data). Embedding deletion needs no model or network, so OPENSOURCE is always
    available. None when that engine cannot run here (no Face++ credentials, or face attendance
    disabled)."""
    if name == "OPENSOURCE":
        from hrms.modules.attendance.opensource_face.engine import (
            OpenSourceFaceVerificationProvider,
        )

        return OpenSourceFaceVerificationProvider(settings)
    if (
        name == "AZURE"
        and settings.face_verification_provider != "disabled"
        and settings.azure_endpoint
        and settings.azure_face_api_key
    ):
        from hrms.modules.attendance.azure_face_provider import AzureFaceVerificationProvider

        return AzureFaceVerificationProvider(settings)
    if (
        name == "COMPREFACE"
        and settings.face_verification_provider != "disabled"
        and settings.compreface_base_url
        and settings.compreface_api_key
    ):
        from hrms.modules.attendance.compreface_face_provider import (
            CompreFaceVerificationProvider,
        )

        return CompreFaceVerificationProvider(settings)
    if (
        name == PROVIDER_FACEPP
        and settings.face_verification_provider != "disabled"
        and settings.facepp_api_key
        and settings.facepp_api_secret
    ):
        # With face attendance switched off the Face++ deletions stay queued (deferred), exactly
        # as before; with either engine selected they are carried out by Face++.
        return FaceppFaceVerificationProvider(settings)
    return None


async def close_face_verification_providers() -> None:
    providers = [
        *_shared_providers.values(),
        *_shared_opensource.values(),
        *_shared_azure.values(),
        *_shared_compreface.values(),
    ]
    _shared_azure.clear()
    _shared_compreface.clear()
    _shared_providers.clear()
    _shared_opensource.clear()
    for provider in providers:
        await provider.aclose()
