from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from kbsb.main import app


@patch("kbsb.member.api_member.anon_getmember")
def test_anon_getmember(anon_getmember: AsyncMock, anon_member_factory):
    client = TestClient(app)
    anon_getmember.return_value = anon_member_factory.build()
    resp = client.get("/api/v1/member/anon/member/45608")
    reply = resp.json()
    assert resp.status_code == 200
    assert "birthyear" in reply
    anon_getmember.assert_awaited()


@pytest.mark.skip(reason="API endpoint no longer available")
@patch("kbsb.member.api_member.anon_getfidemember", create=True)
def test_anon_getfidemember(anon_getmember: AsyncMock, anon_member_factory):
    client = TestClient(app)
    anon_getmember.return_value = anon_member_factory.build()
    resp = client.get("/api/v1/member/anon/fidemember/201308")
    reply = resp.json()
    assert resp.status_code == 200
    assert "birthyear" in reply
    anon_getmember.assert_awaited()


def test_the_incoming_member_route_is_gone():
    # Switched off on 2026-12-02: it gave the full member record (email,
    # mobile, full birth date) for any national ID to whoever held a key.
    client = TestClient(app)
    resp = client.get(
        "/api/v1/member/incoming/any-domain/member/45608",
        headers={"X-API-Key": "any-key"},
    )
    assert resp.status_code == 404
