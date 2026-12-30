"""The fixed Krewoxa layout around an onboarding invitation.

HR edits the message; everything here is server-built and cannot be edited: the logo, who sent the
email and on whose behalf, the joining details and the employer's details. All of it comes from the
tenant's own records, is escaped, and is shown as text (never as a link), so the only links in the
email stay the ones the message renderers build.

Markup is tables with inline styles because Outlook on Windows ignores most modern CSS. The
`<style>` block only improves clients that support it; the email must read well without it.
"""

import hashlib
import html
import re
from collections.abc import Iterable
from typing import TYPE_CHECKING
from uuid import UUID

from hrms.modules.onboarding.invitation_compose import (
    BRAND_NAME,
    CompanyLogo,
    InvitationDetails,
    InvitationValues,
    RenderedInvitation,
    _clean_value,
)

if TYPE_CHECKING:
    from hrms.modules.organisation.schemas import (
        BranchRead,
        CompanyProfileRead,
        LegalEntityRead,
    )

JOINING_HEADING = "Your joining details"
EMPLOYER_HEADING = "Your employer"

#: Around the message HR approved, so it can be told apart from the server-built layout.
MESSAGE_START = "<!--message-->"
MESSAGE_END = "<!--/message-->"

#: Fits beside the Krewoxa logo on a narrow phone.
_LOGO_MAX_WIDTH = 160
_LOGO_MAX_HEIGHT = 56
_FONT = "font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
_CSS = (
    "body{margin:0;padding:0}"
    ".msg p,.msg ul,.msg ol{margin:0 0 16px}"
    ".msg ul,.msg ol{padding-left:22px}"
    ".msg li{margin:0 0 6px}"
    "@media only screen and (max-width:600px){"
    ".outer{padding:0!important}"
    ".card{border-radius:0!important;border-left:0!important;border-right:0!important}"
    ".pad{padding-left:20px!important;padding-right:20px!important}}"
)


def _join(parts: Iterable[str | None]) -> str:
    """Stored address parts on one line; blank parts leave no stray comma."""
    cleaned = (_clean_value(p).strip(" ,") for p in parts if p)
    return ", ".join(p for p in cleaned if p)


def _rows(*rows: tuple[str, str | None]) -> tuple[tuple[str, str], ...]:
    cleaned = ((label, _clean_value(value or "")) for label, value in rows)
    return tuple((label, value) for label, value in cleaned if value)


def build_details(
    *,
    company: "CompanyProfileRead",
    legal_entity: "LegalEntityRead | None",
    branch: "BranchRead | None",
    designation: str | None,
    department: str | None,
    joining_date: str,
    link_expiry: str,
) -> InvitationDetails:
    """Only what is stored; blanks get no row. Tax and statutory numbers (PAN, TAN, GSTIN, PF, ESI)
    are deliberately left out: a candidate doesn't need them. The legal entity on the case is the
    actual employer, so its name and registration win over the company profile's."""
    if legal_entity is not None:
        legal_name: str | None = legal_entity.name
        registration = ("CIN", legal_entity.cin)
    else:
        legal_name = company.legal_name
        registration = ("Registration number", company.registration_number)
    if legal_name and _clean_value(legal_name).casefold() == _clean_value(company.name).casefold():
        legal_name = None  # already shown as the company name

    registered = _join(
        re.split(r"[\r\n]+", legal_entity.registered_address or "") if legal_entity else ()
    )
    if registered:
        address = ("Registered address", registered)
    else:
        a = company.address
        address = ("Address", _join((a.line1, a.line2, a.city, a.state, a.postal_code)))

    location = None
    if branch is not None:
        location = _join(
            (branch.name, branch.address_line1, branch.address_line2, branch.city, branch.pincode)
        )
    contact = company.contact
    return InvitationDetails(
        joining=_rows(
            ("Position", designation),
            ("Department", department),
            ("Work location", location),
            ("Proposed joining date", joining_date),
            ("Link valid until", link_expiry),
        ),
        employer=_rows(
            ("Company", company.name),
            ("Legal name", legal_name),
            registration,
            address,
            ("Email", str(contact.email) if contact.email else None),
            ("Phone", contact.phone),
            ("Website", contact.website),
        ),
    )


def build_company_logo(
    logo: str | None, *, company_id: UUID, web_app_base_url: str
) -> CompanyLogo | None:
    """An uploaded logo at its public address on the web app (`app/company-logo/[id]/route.ts`):
    mail apps strip images embedded in the message. A logo saved as a web address is left out,
    because nothing is known about its size or whether it still loads."""
    from hrms.modules.organisation.schemas import decode_uploaded_logo

    decoded = decode_uploaded_logo(logo)
    if decoded is None:
        return None
    content_type, data = decoded
    # Changes with the image, so a mail app or proxy never shows a replaced logo from its cache.
    version = hashlib.sha256(data).hexdigest()[:12]
    url = f"{web_app_base_url}/company-logo/{company_id}?v={version}"
    # Outlook ignores max-width, so the size is worked out here from the PNG header.
    if content_type == "image/png" and len(data) >= 24:
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if width and height:
            scale = min(1, _LOGO_MAX_WIDTH / width, _LOGO_MAX_HEIGHT / height)
            return CompanyLogo(url, max(1, round(width * scale)), max(1, round(height * scale)))
    return CompanyLogo(url, None, _LOGO_MAX_HEIGHT)


def _header_logos(brand_url: str, company: str, logo: CompanyLogo | None) -> str:
    """Krewoxa's logo alone, or the employer's first with Krewoxa's small beside it."""
    e = html.escape

    def brand(width: int, height: int) -> str:
        return (
            f'<img src="{e(brand_url, quote=True)}" alt="{BRAND_NAME}" width="{width}" '
            f'height="{height}" style="display:block;border:0;{_FONT};font-size:'
            f'{"24px" if width == 180 else "14px"};font-weight:bold;color:#0a1b33">'
        )

    if logo is None:
        return brand(180, 39)
    width = f'width="{logo.width}" ' if logo.width else ""
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
        f'<td valign="middle"><img src="{e(logo.url, quote=True)}" alt="{e(company, quote=True)}" '
        f'{width}height="{logo.height}" style="display:block;border:0;'
        f'max-width:{_LOGO_MAX_WIDTH}px;{_FONT};font-size:20px;font-weight:bold;color:#111827">'
        f'</td><td width="100" valign="middle" align="right">{brand(100, 21)}</td></tr></table>'
    )


def _details_html(heading: str, rows: tuple[tuple[str, str], ...]) -> str:
    if not rows:
        return ""
    cells = "".join(
        f'<tr><td width="38%" valign="top" style="padding:6px 12px 6px 0;{_FONT};font-size:14px;'
        f'line-height:20px;color:#5b6472">{html.escape(label)}</td>'
        f'<td valign="top" style="padding:6px 0;{_FONT};font-size:14px;line-height:20px;'
        f'color:#111827;word-break:break-word">{html.escape(value)}</td></tr>'
        for label, value in rows
    )
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'bgcolor="#f5f8fc" style="background:#f5f8fc;border-radius:8px"><tr>'
        '<td style="padding:16px 20px">'
        f'<div style="{_FONT};font-size:15px;line-height:22px;font-weight:bold;color:#111827;'
        f'padding-bottom:6px">{html.escape(heading)}</div>'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
        f"{cells}</table></td></tr></table>"
    )


def _row(content: str, padding: str) -> str:
    return f'<tr><td class="pad" style="padding:{padding}">{content}</td></tr>' if content else ""


def _details_text(heading: str, rows: tuple[tuple[str, str], ...]) -> str:
    return "\n".join([heading, *(f"{label}: {value}" for label, value in rows)]) if rows else ""


def with_invitation_layout(
    rendered: RenderedInvitation, *, values: InvitationValues, logo_url: str
) -> RenderedInvitation:
    """Wraps an already rendered (and escaped) message. The logo's `alt` text and the sentence
    under it keep the sender clear when images are blocked."""
    company = _clean_value(values.values.get("company_name") or "")
    sent_by = f"Sent by {BRAND_NAME} on behalf of {company}"
    about = (
        f"{BRAND_NAME} is the HR platform {company} uses to manage employee onboarding. "
        f"For questions about your job or joining, please contact {company}."
    )
    e = html.escape
    details = values.details
    html_body = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light">'
        f"<title>{e(rendered.subject)}</title><style>{_CSS}</style></head>"
        '<body style="margin:0;padding:0;background:#eef2f7">'
        # inbox preview line, next to the subject
        '<div style="display:none;max-height:0;overflow:hidden;mso-hide:all">'
        f"{e(sent_by)}. Please complete your onboarding form.</div>"
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'bgcolor="#eef2f7"><tr><td class="outer" align="center" style="padding:24px 12px">'
        '<!--[if mso]><table role="presentation" width="600" cellpadding="0" cellspacing="0" '
        'border="0"><tr><td><![endif]-->'
        '<table role="presentation" class="card" width="100%" cellpadding="0" cellspacing="0" '
        'border="0" bgcolor="#ffffff" style="max-width:600px;background:#ffffff;'
        'border:1px solid #dde3ec;border-radius:12px;text-align:left">'
        + _row(
            _header_logos(logo_url, company, values.company_logo)
            + f'<div style="{_FONT};font-size:14px;line-height:20px;color:#5b6472;'
            f'padding-top:12px">Sent by {BRAND_NAME} on behalf of '
            f'<strong style="color:#111827">{e(company)}</strong></div>',
            "24px 32px 20px",
        )
        + _row('<div style="border-top:1px solid #dde3ec;font-size:0">&nbsp;</div>', "0 32px")
        + _row(_details_html(EMPLOYER_HEADING, details.employer), "20px 32px 8px")
        + '<tr><td class="pad msg" style="padding:16px 32px 8px;'
        f'{_FONT};font-size:15px;line-height:24px;color:#1f2937">'
        f"{MESSAGE_START}{rendered.html_body}{MESSAGE_END}</td></tr>"
        + _row(_details_html(JOINING_HEADING, details.joining), "8px 32px 24px")
        + '<tr><td class="pad" style="padding:16px 32px 24px;border-top:1px solid #dde3ec;'
        f'{_FONT};font-size:12px;line-height:18px;color:#5b6472">{e(about)}</td></tr>'
        "</table><!--[if mso]></td></tr></table><![endif]-->"
        "</td></tr></table></body></html>"
    )
    text_parts = [
        sent_by,
        _details_text(EMPLOYER_HEADING, details.employer),
        rendered.text_body,
        _details_text(JOINING_HEADING, details.joining),
        about,
    ]
    return RenderedInvitation(
        subject=rendered.subject,
        html_body=html_body,
        text_body="\n\n".join(p for p in text_parts if p),
    )
