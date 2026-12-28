"""`FaceppFaceVerificationProvider` against canned Face++ (faceplusplus.com) response shapes.
Uses `httpx.MockTransport`; nothing here contacts Face++."""

import json
from collections.abc import Callable
from decimal import Decimal
from urllib.parse import parse_qs

import httpx
import pytest
from pydantic import ValidationError
from structlog.testing import capture_logs

from hrms.core.config.settings import Settings
from hrms.modules.attendance.azure_face_provider import AzureFaceVerificationProvider
from hrms.modules.attendance.compreface_face_provider import CompreFaceVerificationProvider
from hrms.modules.attendance.exceptions import FaceEnrollmentAngleMismatchError
from hrms.modules.attendance.face_service import FaceEnrollmentService
from hrms.modules.attendance.face_verification import (
    FaceMatchResult,
    FaceppFaceVerificationProvider,
    FaceProviderError,
    FaceProviderMultipleFacesError,
    FaceProviderNoFaceError,
    get_face_verification_provider,
)
from hrms.modules.attendance.opensource_face.engine import OpenSourceFaceVerificationProvider
from hrms.modules.attendance.schemas import FACE_ENROLLMENT_ANGLES

_API_KEY = "s3cr3t-facepp-key-marker-zzz"
_API_SECRET = "s3cr3t-facepp-secret-marker-zzz"
_PERSON = "fs_37aab195bd3a11f186d30242ac120002"
_FACE_TOKEN = "ft_e1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6"
_IMG = b"\xff\xd8fake-jpeg"


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "environment": "development",
        "face_verification_provider": "facepp",
        "facepp_api_key": _API_KEY,
        "facepp_api_secret": _API_SECRET,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def _provider(
    handler: Callable[[httpx.Request], httpx.Response], **overrides: object
) -> FaceppFaceVerificationProvider:
    return FaceppFaceVerificationProvider(
        _settings(**overrides), transport=httpx.MockTransport(handler)
    )


def _respond(body: object, status: int = 200) -> Callable[[httpx.Request], httpx.Response]:
    return lambda _request: httpx.Response(status, json=body)


def _detect(faces: list[dict[str, object]]) -> dict[str, object]:
    return {"faces": faces, "image_id": "img-1", "request_id": "req-1", "time_used": 100}


def _face(token: str = _FACE_TOKEN) -> dict[str, object]:
    return {"face_token": token, "face_rectangle": {"top": 1, "left": 1, "width": 1, "height": 1}}


# --- settings / factory --------------------------------------------------------------------------


def test_disabled_by_default() -> None:
    settings = Settings(environment="development", face_verification_provider="disabled")
    assert get_face_verification_provider(settings) is None


def test_facepp_selected_when_configured() -> None:
    assert isinstance(get_face_verification_provider(_settings()), FaceppFaceVerificationProvider)


def test_only_facepp_leaves_the_side_photos_unsaved() -> None:
    assert FaceppFaceVerificationProvider.stores_side_photos is False
    for other in (
        AzureFaceVerificationProvider,
        CompreFaceVerificationProvider,
        OpenSourceFaceVerificationProvider,
    ):
        assert other.stores_side_photos is True


def test_facepp_without_credentials_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(facepp_api_key="")
    with pytest.raises(ValidationError):
        _settings(facepp_api_secret="")


def test_threshold_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(face_match_min_similarity=1.5)


# --- enroll -----------------------------------------------------------------------------------


async def test_enroll_detects_then_creates_faceset() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/facepp/v3/detect":
            return httpx.Response(200, json=_detect([_face()]))
        return httpx.Response(
            200,
            json={
                "faceset_token": _PERSON,
                "face_added": 1,
                "face_count": 1,
                "face_tokens": [_FACE_TOKEN],
                "request_id": "req-2",
                "time_used": 50,
            },
        )

    person_id = await _provider(handler).enroll(
        label="emp-1", image=_IMG, content_type="image/jpeg"
    )

    assert person_id == _PERSON
    assert [r.url.path for r in seen] == ["/facepp/v3/detect", "/facepp/v3/faceset/create"]
    create_body = seen[1].content
    assert _API_KEY.encode() in create_body
    assert _API_SECRET.encode() in create_body
    assert _FACE_TOKEN.encode() in create_body


async def test_enroll_no_face_is_user_correctable() -> None:
    provider = _provider(_respond(_detect([])))
    with pytest.raises(FaceProviderNoFaceError):
        await provider.enroll(label="emp-1", image=_IMG, content_type="image/jpeg")


_REFUSED_FACE = {"face_token": "f00dfeed", "reason": "QUOTA_EXCEEDED"}
_NOT_SAVED = [
    {"face_added": 0, "failure_detail": [_REFUSED_FACE]},
    {"face_added": 0, "failure_detail": []},
    {"face_added": 1, "failure_detail": [_REFUSED_FACE]},
    {},
]


@pytest.mark.parametrize("answer", _NOT_SAVED)
async def test_enroll_fails_when_facepp_did_not_save_the_front_photo(
    answer: dict[str, object],
) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        operation = request.url.path.removeprefix("/facepp/v3/")
        calls.append(operation)
        if operation == "detect":
            return httpx.Response(200, json=_detect([_face()]))
        return httpx.Response(200, json={"faceset_token": _PERSON, **answer})

    provider = _provider(handler)
    with pytest.raises(FaceProviderError) as exc_info:
        await provider.enroll(label="e", image=_IMG, content_type="image/jpeg")

    assert exc_info.value.outage is False
    # The caller never gets the FaceSet's id, so the adapter removes it, and must not remember it.
    assert calls == ["detect", "faceset/create", "faceset/delete"]
    assert provider._references == {}


async def test_enroll_reports_the_unsaved_photo_even_when_the_cleanup_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/detect"):
            return httpx.Response(200, json=_detect([_face()]))
        if request.url.path.endswith("/delete"):
            return httpx.Response(200, json={"error_message": "INTERNAL_ERROR"})
        return httpx.Response(200, json={"faceset_token": _PERSON, **_NOT_SAVED[0]})

    with pytest.raises(FaceProviderError, match="did not save"):
        await _provider(handler).enroll(label="e", image=_IMG, content_type="image/jpeg")


# --- add_reference_photo ------------------------------------------------------------------------


@pytest.mark.parametrize("answer", _NOT_SAVED)
async def test_add_reference_photo_fails_when_facepp_did_not_save_it(
    answer: dict[str, object],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/detect"):
            return httpx.Response(200, json=_detect([_face()]))
        return httpx.Response(200, json={"faceset_token": _PERSON, **answer})

    with capture_logs() as logs, pytest.raises(FaceProviderError):
        await _provider(handler).add_reference_photo(
            person_id=_PERSON, image=_IMG, content_type="image/jpeg"
        )
    (entry,) = [e for e in logs if e["event"] == "face_provider_face_not_saved"]
    assert entry["error_code"] == ("QUOTA_EXCEEDED" if answer.get("failure_detail") else "UNKNOWN")
    assert "f00dfeed" not in json.dumps(logs, default=str)


async def test_add_reference_photo_adds_face_to_existing_faceset() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/facepp/v3/detect":
            return httpx.Response(200, json=_detect([_face()]))
        return httpx.Response(
            200,
            json={"faceset_token": _PERSON, "face_added": 1, "face_count": 2, "failure_detail": []},
        )

    await _provider(handler).add_reference_photo(
        person_id=_PERSON, image=_IMG, content_type="image/jpeg"
    )
    assert seen[1].url.path == "/facepp/v3/faceset/addface"
    assert _PERSON.encode() in seen[1].content


async def test_add_reference_photo_no_face_is_user_correctable() -> None:
    provider = _provider(_respond(_detect([])))
    with pytest.raises(FaceProviderNoFaceError):
        await provider.add_reference_photo(person_id=_PERSON, image=_IMG, content_type="image/jpeg")


# --- verify -----------------------------------------------------------------------------------


def _facepp(
    scores: dict[str, object] | None = None,
    *,
    calls: list[httpx.Request] | None = None,
    faces: object = "one",
    thresholds: dict[str, object] | None = None,
) -> Callable[[httpx.Request], httpx.Response]:
    """Face++ as the production key behaves: `compare` takes the photo itself. `scores` maps each
    stored reference to the confidence it gives; `faces=None` leaves `faces1` out."""
    marks = {"ft_a": 97.0} if scores is None else scores

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        content = request.content.decode("latin-1")
        operation = request.url.path.removeprefix("/facepp/v3/")
        if operation == "faceset/getdetail":
            return httpx.Response(200, json={"face_tokens": list(marks)})
        if operation == "detect":
            return httpx.Response(200, json=_detect([_face()]))
        assert operation == "compare", operation
        reference = next(r for r in marks if r in content)
        body: dict[str, object] = {"confidence": marks[reference], "request_id": "req-c"}
        if thresholds is not None:
            body["thresholds"] = thresholds.get(reference, thresholds)
        if "image_file1" in content and faces is not None:
            body["faces1"] = [_face()] if faces == "one" else faces
        return httpx.Response(200, json=body)

    return handler


def _operations(calls: list[httpx.Request]) -> list[str]:
    return [c.url.path.removeprefix("/facepp/v3/") for c in calls]


async def _verify(provider: FaceppFaceVerificationProvider) -> FaceMatchResult:
    return await provider.verify(person_id=_PERSON, image=_IMG, content_type="image/jpeg")


async def test_verify_match_above_threshold() -> None:
    result = await _verify(_provider(_facepp({"ft_a": 97.123})))
    assert (result.decision, result.similarity) == ("MATCHED", Decimal("0.9712"))


async def test_verify_below_our_threshold_is_no_match() -> None:
    result = await _verify(_provider(_facepp({"ft_a": 89.99})))
    assert (result.decision, result.similarity) == ("NO_MATCH", Decimal("0.8999"))


async def test_a_three_photo_punch_needs_one_call_per_photo_once_the_person_is_known() -> None:
    calls: list[httpx.Request] = []
    provider = _provider(_facepp({"ft_a": 95.0, "ft_b": 99.0}, calls=calls))

    for _ in range(3):
        assert (await _verify(provider)).decision == "MATCHED"
    assert _operations(calls) == ["faceset/getdetail", "compare", "compare", "compare"]
    assert all(_IMG in c.content for c in calls[1:])

    calls.clear()  # the next day
    for _ in range(3):
        assert (await _verify(provider)).decision == "MATCHED"
    assert _operations(calls) == ["compare"] * 3


async def test_the_reference_that_matched_is_tried_first_next_time() -> None:
    calls: list[httpx.Request] = []
    provider = _provider(_facepp({"ft_a": 60.0, "ft_b": 70.0, "ft_c": 95.0}, calls=calls))

    first = await _verify(provider)
    assert (first.decision, first.similarity) == ("MATCHED", Decimal("0.95"))
    assert _operations(calls) == ["faceset/getdetail"] + ["compare"] * 3
    # The photo is uploaded once; the other comparisons use the face Face++ already read.
    assert [_IMG in c.content for c in calls[1:]] == [True, False, False]
    assert all(_FACE_TOKEN.encode() in c.content for c in calls[2:])

    calls.clear()
    assert (await _verify(provider)).decision == "MATCHED"
    assert _operations(calls) == ["compare"]
    assert b"ft_c" in calls[0].content


async def test_a_different_person_is_compared_with_every_reference_and_refused() -> None:
    """Being remembered from an earlier match never helps the next photo."""
    scores: dict[str, object] = {"ft_a": 95.0, "ft_b": 90.0}
    calls: list[httpx.Request] = []
    provider = _provider(_facepp(scores, calls=calls))
    assert (await _verify(provider)).decision == "MATCHED"

    scores.update(ft_a=33.0, ft_b=41.0)
    calls.clear()
    result = await _verify(provider)

    assert (result.decision, result.similarity) == ("NO_MATCH", Decimal("0.41"))
    assert _operations(calls) == ["compare", "compare"]


async def test_each_employee_is_compared_only_with_their_own_references() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        content = request.content.decode("latin-1")
        if request.url.path.endswith("getdetail"):
            person = parse_qs(content)["faceset_token"][0]
            return httpx.Response(200, json={"face_tokens": [f"ref-of-{person}"]})
        seen.append("fs-1" if "ref-of-fs-1" in content else "fs-2")
        return httpx.Response(200, json={"faces1": [_face()], "confidence": 95.0})

    provider = _provider(handler)
    for person in ("fs-1", "fs-2", "fs-1"):
        await provider.verify(person_id=person, image=_IMG, content_type="image/jpeg")
    assert seen == ["fs-1", "fs-2", "fs-1"]


@pytest.mark.parametrize(
    ("thresholds", "expected"),
    [
        ({"1e-3": 62.0, "1e-4": 69.9, "1e-5": 73.8}, Decimal("0.738")),
        ({"1e-3": 62.0}, None),
        ({"1e-5": "73.8"}, None),
        ({"1e-5": 0}, None),
        ({"1e-5": 173.8}, None),
        ({"1e-5": True}, None),
        (None, None),
    ],
)
async def test_verify_reports_facepps_own_strictest_threshold(
    thresholds: dict[str, object] | None, expected: Decimal | None
) -> None:
    result = await _verify(_provider(_facepp({"ft_a": 84.0}, thresholds=thresholds)))
    assert result.provider_threshold == expected
    # It never changes the adapter's own verdict, which enrollment and the original rules use.
    assert result.decision == "NO_MATCH"


@pytest.mark.parametrize(
    ("marks", "expected"),
    [([73.8, 76.5], Decimal("0.765")), ([73.8, None], None), ([None, None], None)],
)
async def test_several_comparisons_report_the_strictest_threshold(
    marks: list[float | None], expected: Decimal | None
) -> None:
    """One answer without a threshold makes it unknown, which keeps the original pass mark."""
    thresholds: dict[str, object] = {
        ref: {} if mark is None else {"1e-5": mark}
        for ref, mark in zip(("ft_a", "ft_b"), marks, strict=True)
    }
    result = await _verify(_provider(_facepp({"ft_a": 84.0, "ft_b": 80.0}, thresholds=thresholds)))
    assert (result.decision, result.similarity) == ("NO_MATCH", Decimal("0.84"))
    assert result.provider_threshold == expected


async def test_verify_with_no_stored_faces_is_no_match() -> None:
    calls: list[httpx.Request] = []
    result = await _verify(_provider(_facepp({}, calls=calls)))
    assert (result.decision, result.similarity) == ("NO_MATCH", None)
    assert _operations(calls) == ["faceset/getdetail"]


async def test_verify_no_face() -> None:
    calls: list[httpx.Request] = []
    # Face++ leaves the confidence out when it found no face.
    result = await _verify(_provider(_facepp({"ft_a": None}, faces=[], calls=calls)))
    assert (result.decision, result.similarity) == ("NO_FACE", None)
    assert _operations(calls) == ["faceset/getdetail", "compare"]


async def test_verify_with_several_faces_is_ambiguous_not_a_guess() -> None:
    """Face++ still answers with the biggest face's confidence; it must not be used."""
    faces = [_face("ft_1"), _face("ft_2")]
    result = await _verify(_provider(_facepp({"ft_a": 99.0}, faces=faces)))
    assert (result.decision, result.similarity) == ("MULTIPLE_FACES", None)


@pytest.mark.parametrize(
    ("found", "decision"), [(1, "MATCHED"), (0, "NO_FACE"), (2, "MULTIPLE_FACES")]
)
async def test_an_answer_without_the_face_list_is_settled_by_detect(
    found: int, decision: str
) -> None:
    """The production key's `search` leaves its documented face list out, so `compare` is not
    trusted to always send one."""
    base = _facepp(faces=None)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/facepp/v3/detect":
            return httpx.Response(200, json=_detect([_face(f"ft_{i}") for i in range(found)]))
        return base(request)

    assert (await _verify(_provider(handler))).decision == decision


@pytest.mark.parametrize("faces", ["x", 1, [{}], ["x"], [{"face_token": ""}]])
async def test_a_malformed_face_list_fails_closed(faces: object) -> None:
    with pytest.raises(FaceProviderError):
        await _verify(_provider(_facepp(faces=faces)))


@pytest.mark.parametrize("confidence", [None, "97", True, [97]])
async def test_a_malformed_confidence_fails_closed(confidence: object) -> None:
    with pytest.raises(FaceProviderError):
        await _verify(_provider(_facepp({"ft_a": confidence})))


async def test_verify_unknown_error_is_error_not_silent_reject() -> None:
    provider = _provider(_respond({"error_message": "SOMETHING_ELSE"}, status=400))
    with pytest.raises(FaceProviderError):
        await _verify(provider)


async def test_after_a_failure_the_faceset_is_read_again() -> None:
    calls: list[httpx.Request] = []
    base = _facepp(calls=calls)
    broken = False

    def handler(request: httpx.Request) -> httpx.Response:
        if broken:
            return httpx.Response(400, json={"error_message": "INVALID_FACE_TOKEN: ft_a"})
        return base(request)

    provider = _provider(handler)
    await _verify(provider)
    broken = True
    with pytest.raises(FaceProviderError):
        await _verify(provider)
    broken = False
    calls.clear()
    await _verify(provider)
    assert _operations(calls) == ["faceset/getdetail", "compare"]


# --- no liveness here ---------------------------------------------------------------------------


def test_adapter_offers_no_liveness_check() -> None:
    """Face++ detection is not anti-spoofing. The former presence-only `check_liveness` (LIVE for
    any detected face) is gone so nothing can mistake it for liveness again; liveness is
    `attendance/liveness.py`, on our own server."""
    provider = _provider(_respond({}))
    assert not hasattr(provider, "check_liveness")


# --- delete -----------------------------------------------------------------------------------


async def test_delete_sends_faceset_token() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"faceset_token": _PERSON})

    await _provider(handler).delete_person(person_id=_PERSON)
    assert seen[0].method == "POST"
    assert seen[0].url.path == "/facepp/v3/faceset/delete"
    assert _PERSON.encode() in seen[0].content


async def test_delete_already_gone_is_success() -> None:
    provider = _provider(_respond({"error_message": "INVALID_FACESET_TOKEN"}, status=400))
    await provider.delete_person(person_id=_PERSON)


# --- transport failures & log hygiene ----------------------------------------------------------


async def test_error_response_raises_and_never_logs_credentials() -> None:
    provider = _provider(_respond({"error_message": "AUTHENTICATION_ERROR"}, status=403))
    with capture_logs() as logs, pytest.raises(FaceProviderError) as exc_info:
        await provider.delete_person(person_id=_PERSON)

    rendered = json.dumps(logs, default=str) + str(exc_info.value)
    assert _API_KEY not in rendered
    assert _API_SECRET not in rendered


async def test_timeout_raises_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(FaceProviderError):
        await _provider(handler).verify(person_id=_PERSON, image=_IMG, content_type="image/jpeg")


async def test_non_json_response_raises_provider_error() -> None:
    provider = _provider(lambda _r: httpx.Response(200, text="<html>bad gateway</html>"))
    with pytest.raises(FaceProviderError):
        await provider.verify(person_id=_PERSON, image=_IMG, content_type="image/jpeg")


# --- identity-integrity hardening ---------------------------------------------------------------


async def test_enroll_and_reference_photo_with_several_faces_are_refused() -> None:
    provider = _provider(_respond(_detect([_face("ft_a"), _face("ft_b")])))
    with pytest.raises(FaceProviderMultipleFacesError):
        await provider.enroll(label="x", image=_IMG, content_type="image/jpeg")
    with pytest.raises(FaceProviderMultipleFacesError):
        await provider.add_reference_photo(person_id=_PERSON, image=_IMG, content_type="image/jpeg")


async def test_result_carries_no_raw_provider_body() -> None:
    result = await _verify(_provider(_facepp({"ft_ref": 97.0}, thresholds={"1e-3": 62.0})))

    assert result.provider_request_id == "req-c"
    rendered = repr(result)
    for leaked in (_FACE_TOKEN, "ft_ref", "face_rectangle", "thresholds"):
        assert leaked not in rendered
    assert not hasattr(result, "provider_response")


@pytest.mark.parametrize(
    "request_id", ["has space", "x" * 65, "<script>", "line\nbreak", 12345, None, ""]
)
async def test_untrusted_request_ids_are_dropped(request_id: object) -> None:
    base = _facepp()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={**base(request).json(), "request_id": request_id})

    result = await _verify(_provider(handler))
    assert result.provider_request_id is None
    assert result.decision == "MATCHED"


async def test_provider_error_logs_only_the_error_code_never_echoed_arguments() -> None:
    echoed = f"INVALID_FACESET_TOKEN:{_PERSON} api_key={_API_KEY} face_token={_FACE_TOKEN}"
    provider = _provider(_respond({"error_message": echoed}, status=400))

    with capture_logs() as logs, pytest.raises(FaceProviderError) as exc_info:
        await provider.verify(person_id=_PERSON, image=_IMG, content_type="image/jpeg")

    rendered = json.dumps(logs, default=str) + str(exc_info.value)
    assert "INVALID_FACESET_TOKEN" in rendered
    for leaked in (_PERSON, _API_KEY, _API_SECRET, _FACE_TOKEN):
        assert leaked not in rendered


async def test_unrecognisable_error_message_is_logged_as_unknown() -> None:
    provider = _provider(_respond({"error_message": "secret stuff: " + _API_KEY}, status=400))
    with capture_logs() as logs, pytest.raises(FaceProviderError):
        await provider.delete_person(person_id=_PERSON)
    rendered = json.dumps(logs, default=str)
    assert '"error_code": "UNKNOWN"' in rendered
    assert _API_KEY not in rendered


# --- retention / limit settings -----------------------------------------------------------------


def test_retention_is_unset_and_cleanup_is_report_only_by_default() -> None:
    settings = Settings(environment="development")
    assert settings.face_liveness_session_retention_days is None
    assert settings.face_attempt_detail_retention_days is None
    assert settings.face_enrollment_attempt_retention_days is None
    assert settings.face_cleanup_dry_run is True
    assert settings.face_cleanup_hold_company_id_set == frozenset()
    assert settings.face_enrollment_max_failed_attempts == 5


def test_hold_list_is_parsed_and_a_typo_refuses_to_boot() -> None:
    a, b = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
    ok = Settings(environment="development", face_cleanup_hold_company_ids=f"{a}, {b} ,")
    assert {str(u) for u in ok.face_cleanup_hold_company_id_set} == {a, b}
    with pytest.raises(ValidationError):
        Settings(environment="development", face_cleanup_hold_company_ids=f"{a},not-a-uuid")


@pytest.mark.parametrize(
    "name",
    [
        "face_liveness_session_retention_days",
        "face_attempt_detail_retention_days",
        "face_enrollment_attempt_retention_days",
        "face_enrollment_max_failed_attempts",
    ],
)
def test_zero_or_negative_periods_and_limits_are_rejected(name: str) -> None:
    with pytest.raises(ValidationError):
        Settings(environment="development", **{name: 0})  # type: ignore[arg-type]


# --- calls per enrollment -----------------------------------------------------------------------


def _enrollment(
    calls: list[str], confidence: float = 95.0
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        operation = request.url.path.removeprefix("/facepp/v3/")
        calls.append(operation)
        token = f"ft_{len(calls)}"
        body: dict[str, object] = {
            "detect": _detect([_face(token)]),
            "faceset/create": {"faceset_token": _PERSON, "face_added": 1, "failure_detail": []},
            "compare": {"faces1": [_face(token)], "confidence": confidence},
        }[operation]
        return httpx.Response(200, json=body)

    return handler


async def _enroll_all_angles(provider: FaceppFaceVerificationProvider) -> int:
    service = FaceEnrollmentService(None, provider, _settings(), None)  # type: ignore[arg-type]
    images = dict.fromkeys(FACE_ENROLLMENT_ANGLES, _IMG)
    types = dict.fromkeys(FACE_ENROLLMENT_ANGLES, "image/jpeg")
    person = await provider.enroll(label="e", image=_IMG, content_type="image/jpeg")
    return await service._verify_and_add_angles(provider, person, images, types)


async def test_enrolling_three_photos_takes_four_calls_and_saves_the_front_one() -> None:
    calls: list[str] = []
    provider = _provider(_enrollment(calls))
    assert await _enroll_all_angles(provider) == 1
    assert calls == ["detect", "faceset/create", *["compare"] * 2]
    # What is remembered for the first punch is exactly what the FaceSet holds.
    assert provider._references == {_PERSON: ["ft_1"]}


async def test_a_mismatched_angle_adds_nothing() -> None:
    calls: list[str] = []
    with pytest.raises(FaceEnrollmentAngleMismatchError):
        await _enroll_all_angles(_provider(_enrollment(calls, confidence=79.0)))
    assert calls == ["detect", "faceset/create", "compare"]


async def test_a_deleted_person_is_forgotten() -> None:
    provider = _provider(_enrollment([]))
    await provider.enroll(label="e", image=_IMG, content_type="image/jpeg")
    assert _PERSON in provider._references
    provider._transport = None
    provider._client = httpx.AsyncClient(
        base_url="https://x.test", transport=httpx.MockTransport(_respond({}))
    )
    await provider.delete_person(person_id=_PERSON)
    assert provider._references == {}
