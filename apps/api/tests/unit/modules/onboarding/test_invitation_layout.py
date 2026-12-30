"""The fixed Krewoxa layout around an invitation: employer and joining details (no database)."""

from types import SimpleNamespace
from typing import Any, cast

from hrms.modules.onboarding.invitation_compose import (
    PREVIEW_LINK,
    REDACTED_LINK,
    InvitationDetails,
    InvitationValues,
    RenderedInvitation,
)
from hrms.modules.onboarding.invitation_layout import (
    EMPLOYER_HEADING,
    JOINING_HEADING,
    build_details,
)
from hrms.modules.onboarding.invitation_service import OnboardingInvitationService
from hrms.modules.organisation.schemas import AddressSchema, ContactInfoSchema

BASE = "https://app.example.com/onboarding"
BODY = "Dear {{candidate_name}},\n\n{{onboarding_url}}"


def _company(**over: Any) -> Any:
    base: dict[str, Any] = {
        "name": "Acme",
        "legal_name": "Acme Foods Private Limited",
        "registration_number": "REG-1",
        "address": AddressSchema(line1="12 Park Road", city="Kochi", postal_code="682001"),
        "contact": ContactInfoSchema(
            email="hr@acme.example", phone="+91 484 000 0000", website="acme.example"
        ),
    }
    return SimpleNamespace(**{**base, **over})


def _entity(**over: Any) -> Any:
    base = {
        "name": "Acme Retail LLP",
        "registered_address": "1 Fort Road,\nMumbai 400001",
        "cin": "CIN-9",
        "pan": "AAAAA0000A",
        "tan": "TAN-SECRET",
        "gstin": "GSTIN-SECRET",
    }
    return SimpleNamespace(**{**base, **over})


def _details(**over: Any) -> InvitationDetails:
    args: dict[str, Any] = {
        "company": _company(),
        "legal_entity": None,
        "branch": None,
        "designation": "Analyst",
        "department": "Finance",
        "joining_date": "15 January 2027",
        "link_expiry": "22 January 2027 (UTC)",
    }
    return build_details(**{**args, **over})


def _render(
    details: InvitationDetails, *, company: str = "Acme", link: str = "TOKEN123"
) -> RenderedInvitation:
    settings = SimpleNamespace(web_app_base_url="https://app.example.com")
    return OnboardingInvitationService(cast(Any, None), cast(Any, settings)).render(
        subject="Welcome",
        body=BODY,
        values=_values(details, company),
        onboarding_url=f"{BASE}/{link}",
        mobile_url=None,
    )


def _values(details: InvitationDetails, company: str = "Acme") -> InvitationValues:
    return InvitationValues({"candidate_name": "Asha Rao", "company_name": company}, details)


def test_company_details_are_used_when_the_case_has_no_legal_entity() -> None:
    assert _details().employer == (
        ("Company", "Acme"),
        ("Legal name", "Acme Foods Private Limited"),
        ("Registration number", "REG-1"),
        ("Address", "12 Park Road, Kochi, 682001"),
        ("Email", "hr@acme.example"),
        ("Phone", "+91 484 000 0000"),
        ("Website", "acme.example"),
    )


def test_the_legal_entity_on_the_case_wins_and_tax_numbers_are_never_shown() -> None:
    rows = dict(_details(legal_entity=_entity()).employer)
    assert rows["Legal name"] == "Acme Retail LLP"
    assert rows["Registered address"] == "1 Fort Road, Mumbai 400001"
    assert rows["CIN"] == "CIN-9"
    assert "Address" not in rows and "Registration number" not in rows
    assert not any("SECRET" in v or "AAAAA0000A" in v for v in rows.values())


def test_a_legal_entity_without_an_address_falls_back_to_the_company_address() -> None:
    rows = dict(_details(legal_entity=_entity(registered_address=" ", cin=None)).employer)
    assert rows["Address"] == "12 Park Road, Kochi, 682001"
    assert "Registered address" not in rows and "CIN" not in rows
    assert "Registration number" not in rows  # that number belongs to the company profile


def test_work_location_and_blank_values() -> None:
    branch = SimpleNamespace(
        name="Kochi Office", address_line1="", address_line2=None, city="Kochi", pincode="682001"
    )
    details = _details(branch=branch, designation=None, department="  ")
    assert details.joining == (
        ("Work location", "Kochi Office, Kochi, 682001"),
        ("Proposed joining date", "15 January 2027"),
        ("Link valid until", "22 January 2027 (UTC)"),
    )


def test_only_the_company_name_is_shown_when_nothing_else_is_stored() -> None:
    company = _company(
        legal_name="ACME",  # same as the display name: not repeated
        registration_number="",
        address=AddressSchema(),
        contact=ContactInfoSchema(),
    )
    details = _details(company=company)
    assert details.employer == (("Company", "Acme"),)
    out = _render(details)
    assert "None" not in out.html_body + out.text_body
    assert "Website" not in out.html_body and "Address" not in out.html_body


def test_sections_without_rows_are_left_out() -> None:
    out = _render(InvitationDetails())
    for heading in (EMPLOYER_HEADING, JOINING_HEADING):
        assert heading not in out.html_body and heading not in out.text_body


def test_every_detail_and_the_company_name_are_escaped_and_never_become_links() -> None:
    evil = '<a href="https://evil.example">x</a>\r\n<script>alert(1)</script>'
    company = _company(
        name=evil,
        legal_name=evil + "2",
        registration_number=evil,
        address=AddressSchema(line1=evil, city=evil),
        contact=ContactInfoSchema(phone="<b>1</b>", website="javascript:alert(1)"),
    )
    branch = SimpleNamespace(
        name=evil, address_line1=evil, address_line2=evil, city=evil, pincode=evil
    )
    details = _details(company=company, branch=branch, designation=evil, department=evil)
    out = _render(details, company=evil)
    assert "<script" not in out.html_body and 'evil.example"' not in out.html_body
    assert "<b>1</b>" not in out.html_body and "&lt;script&gt;" in out.html_body
    assert out.html_body.count("<a ") == 1  # the button only
    # a value cannot add lines to the plain-text part
    assert not any(line.startswith("<script") for line in out.text_body.splitlines())


def test_preview_and_send_differ_only_in_the_link_and_both_parts_carry_the_details() -> None:
    preview, sent = _render(_details(), link=PREVIEW_LINK), _render(_details())
    assert preview.html_body.replace(PREVIEW_LINK, "TOKEN123") == sent.html_body
    assert preview.text_body.replace(PREVIEW_LINK, "TOKEN123") == sent.text_body
    assert sent.html_body.count("TOKEN123") == 2  # button and visible address
    for part in (sent.html_body, sent.text_body):
        for text in (JOINING_HEADING, EMPLOYER_HEADING, "Finance", "Acme Foods Private Limited"):
            assert text in part


def test_the_retained_copy_keeps_the_details_but_no_link() -> None:
    settings = SimpleNamespace(web_app_base_url="https://app.example.com")
    kept = OnboardingInvitationService(cast(Any, None), cast(Any, settings)).redacted_text(
        subject="Welcome", body=BODY, values=_values(_details())
    )
    assert REDACTED_LINK in kept and "Acme Foods Private Limited" in kept
    assert "://" not in kept
