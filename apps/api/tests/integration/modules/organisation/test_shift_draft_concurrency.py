"""SL-01 - a draft's breaks and duty blocks obey the same optimistic concurrency as other fields.

Before the fix a PATCH that sent only `breaks` (or only `duty_blocks`) skipped the `If-Match` check
and did not bump the version, so two administrators saving the same draft silently overwrote each
other, and a publish could freeze breaks that had changed after it read them. A published version
cannot be edited, so that mistake was permanent.

The race tests run real parallel requests (separate sessions and connections).
"""

import asyncio
from typing import Any

import pytest
from httpx import AsyncClient

from .test_registration_flow import _cleanup
from .test_shift import _cleanup_shifts, _create_shift, _register_tenant

pytestmark = pytest.mark.asyncio

FIXED_DAY = {
    "shift_type": "FIXED",
    "effective_from": "2026-01-01",
    "start_time": "09:00",
    "end_time": "18:00",
}
ROUNDS = 6


def _tea(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "break_kind": "FIXED_WINDOW",
        "start_time": "16:00",
        "end_time": "16:15",
    }


def _url(shift: dict[str, Any]) -> str:
    return f"/v1/shifts/{shift['id']}/versions/{shift['draft_version_id']}"


async def _scheduled_draft(
    client: AsyncClient, headers: dict[str, str], name: str
) -> dict[str, Any]:
    """A shift whose draft already has its schedule saved: `version` 2, ready to publish."""
    shift = await _create_shift(client, headers, name=name)
    saved = await client.patch(_url(shift), headers={**headers, "If-Match": "1"}, json=FIXED_DAY)
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["version"] == 2
    return shift


async def _draft(
    client: AsyncClient, headers: dict[str, str], shift: dict[str, Any]
) -> dict[str, Any]:
    response = await client.get(_url(shift), headers=headers)
    assert response.status_code == 200, response.text
    return dict(response.json()["data"])


async def test_a_breaks_only_save_checks_the_token_and_bumps_the_version(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _scheduled_draft(client, headers, "Day")

        stale = await client.patch(
            _url(shift), headers={**headers, "If-Match": "999"}, json={"breaks": [_tea("Tea")]}
        )
        assert stale.status_code == 409, stale.text
        assert stale.json()["error"]["code"] == "STALE_RESOURCE"
        assert (await _draft(client, headers, shift))["breaks"] == []  # nothing was written

        saved = await client.patch(
            _url(shift), headers={**headers, "If-Match": "2"}, json={"breaks": [_tea("Tea")]}
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["data"]["version"] == 3  # was left at 2 before SL-01

        # The token that was current before that save is now stale.
        again = await client.patch(
            _url(shift), headers={**headers, "If-Match": "2"}, json={"breaks": [_tea("Other")]}
        )
        assert again.status_code == 409, again.text
        assert [b["name"] for b in (await _draft(client, headers, shift))["breaks"]] == ["Tea"]
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_a_duty_blocks_only_save_checks_the_token_and_bumps_the_version(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _scheduled_draft(client, headers, "Day")
        blocks = {"duty_blocks": [{"sequence": 1, "start_time": "09:00", "end_time": "13:00"}]}

        stale = await client.patch(_url(shift), headers={**headers, "If-Match": "999"}, json=blocks)
        assert stale.status_code == 409, stale.text
        assert stale.json()["error"]["code"] == "STALE_RESOURCE"
        assert (await _draft(client, headers, shift))["duty_blocks"] == []

        saved = await client.patch(_url(shift), headers={**headers, "If-Match": "2"}, json=blocks)
        assert saved.status_code == 200, saved.text
        assert saved.json()["data"]["version"] == 3
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_a_patch_that_changes_nothing_stays_a_no_op(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _scheduled_draft(client, headers, "Day")
        empty = await client.patch(_url(shift), headers={**headers, "If-Match": "2"}, json={})
        assert empty.status_code == 200, empty.text
        assert empty.json()["data"]["version"] == 2
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_two_parallel_breaks_only_edits_cannot_both_succeed(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        for round_no in range(ROUNDS):
            shift = await _scheduled_draft(client, headers, f"Day {round_no}")
            results = await asyncio.gather(
                *(
                    client.patch(
                        _url(shift),
                        headers={**headers, "If-Match": "2"},
                        json={"breaks": [_tea(f"Admin {who}")]},
                    )
                    for who in ("A", "B")
                )
            )
            codes = sorted(r.status_code for r in results)
            assert codes == [200, 409], [r.text for r in results]
            winner = next(r for r in results if r.status_code == 200)
            loser = next(r for r in results if r.status_code == 409)
            assert loser.json()["error"]["code"] == "STALE_RESOURCE"
            stored = await _draft(client, headers, shift)
            assert stored["version"] == 3
            # Exactly the winner's breaks survive; the loser's did not overwrite them.
            assert [b["name"] for b in stored["breaks"]] == [
                b["name"] for b in winner.json()["data"]["breaks"]
            ]
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_a_publish_racing_a_breaks_edit_never_publishes_unseen_breaks(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    """Both requests hold the token of the saved schedule (version 2). Whichever the database
    orders first wins and the other gets a 409; the two can never both succeed, so a published
    version only ever contains the breaks that existed when its publisher's token was current."""
    headers, company_id, user_id = await _register_tenant(client)
    outcomes: set[str] = set()
    try:
        for round_no in range(ROUNDS * 2):
            shift = await _scheduled_draft(client, headers, f"Race {round_no}")
            publish, edit = await asyncio.gather(
                client.post(
                    f"{_url(shift)}/publish", headers={**headers, "If-Match": "2"}, json={}
                ),
                client.patch(
                    _url(shift),
                    headers={**headers, "If-Match": "2"},
                    json={"breaks": [_tea("Late tea")]},
                ),
            )
            assert sorted((publish.status_code, edit.status_code)) in (
                [200, 409],
                [409, 409],
            ), (publish.text, edit.text)
            assert not (publish.status_code == 200 and edit.status_code == 200)
            if publish.status_code == 200:
                outcomes.add("publish-first")
                # The published version carries no break: the edit's break never reached it.
                assert publish.json()["data"]["breaks"] == []
                stored = await _draft(client, headers, shift)
                assert stored["status"] == "PUBLISHED" and stored["breaks"] == []
                assert edit.status_code == 409
            else:
                outcomes.add("edit-first")
                assert edit.status_code == 200
                assert publish.json()["error"]["code"] == "STALE_RESOURCE"
                stored = await _draft(client, headers, shift)
                assert stored["status"] == "DRAFT"
                assert [b["name"] for b in stored["breaks"]] == ["Late tea"]
        assert outcomes  # at least one ordering was exercised
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_a_publish_with_a_stale_token_is_refused_after_a_breaks_edit(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    """The sequential form of the race: the publisher read the draft, someone then saved breaks,
    and the publisher's old token no longer matches."""
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _scheduled_draft(client, headers, "Day")
        edited = await client.patch(
            _url(shift), headers={**headers, "If-Match": "2"}, json={"breaks": [_tea("Tea")]}
        )
        assert edited.status_code == 200, edited.text
        stale = await client.post(
            f"{_url(shift)}/publish", headers={**headers, "If-Match": "2"}, json={}
        )
        assert stale.status_code == 409, stale.text
        assert stale.json()["error"]["code"] == "STALE_RESOURCE"
        assert (await _draft(client, headers, shift))["status"] == "DRAFT"

        fresh = await client.post(
            f"{_url(shift)}/publish", headers={**headers, "If-Match": "3"}, json={}
        )
        assert fresh.status_code == 200, fresh.text
        assert [b["name"] for b in fresh.json()["data"]["breaks"]] == ["Tea"]
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)
