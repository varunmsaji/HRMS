"""An uploaded company logo: what is accepted, and what reaches the audit log."""

import base64

import pytest
from pydantic import ValidationError

from hrms.modules.organisation.schemas import (
    COMPANY_LOGO_MAX_BYTES,
    CompanyProfileUpdate,
    company_to_profile_read,
    profile_to_audit_dict,
)

from .test_service import _company

PNG = b"\x89PNG\r\n\x1a\n"
JPEG = b"\xff\xd8\xff"


def _uri(data: bytes, kind: str = "png") -> str:
    return f"data:image/{kind};base64,{base64.b64encode(data).decode()}"


def _patch(logo: str | None) -> CompanyProfileUpdate:
    return CompanyProfileUpdate.model_validate({"branding": {"logo_url": logo}})


@pytest.mark.parametrize(
    "logo",
    [
        None,
        "https://cdn.example.com/logo.png",
        _uri(PNG + b"x"),
        _uri(JPEG + b"x", "jpeg"),
        _uri(PNG.ljust(COMPANY_LOGO_MAX_BYTES, b"x")),
    ],
)
def test_accepted_logos(logo: str | None) -> None:
    branding = _patch(logo).branding
    assert branding is not None and branding.logo_url == logo


@pytest.mark.parametrize(
    "logo",
    [
        "https://cdn.example.com/" + "a" * 2048,
        _uri(PNG.ljust(COMPANY_LOGO_MAX_BYTES + 3, b"x")),
        _uri(b"<svg onload=alert(1)>", "svg+xml"),
        _uri(b"<svg onload=alert(1)>"),  # claims to be a PNG
        _uri(JPEG + b"x"),
        "data:image/png;base64,not base64!",
        "data:text/html,<script>alert(1)</script>",
        "DATA:text/html,x",
    ],
)
def test_rejected_logos(logo: str) -> None:
    with pytest.raises(ValidationError):
        _patch(logo)


def test_the_audit_log_gets_a_fingerprint_not_the_image() -> None:
    def audited(logo: str) -> str:
        profile = company_to_profile_read(_company(logo_url=logo))
        assert profile.branding.logo_url == logo  # the profile itself keeps the image
        return str(profile_to_audit_dict(profile)["branding"]["logo_url"])

    first, second = audited(_uri(PNG + b"1")), audited(_uri(PNG + b"2"))
    assert first.startswith("uploaded image") and "base64" not in first
    assert first != second
    assert audited("https://cdn.example.com/a.png") == "https://cdn.example.com/a.png"
