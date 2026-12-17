from unittest.mock import AsyncMock, patch

import pytest

from kbsb.member.member import (
    AnonMember,
    Member,
    anon_getclubmembers,
    anon_getmember,
    mgmt_getclubmembers,
    mgmt_getmember,
)

# 2 fixture for Odoo replies


@pytest.fixture
def member1():
    return {
        "id": 1,
        "email_normalized": "a@example.org",
        "phone_sanitized": "",
        "x_studio_contact_affiliationyear": 2027,
        "x_studio_contact_birthday_date": "2001-02-03",
        "x_studio_contact_fideid_int": 5,
        "x_studio_contact_fidenat_id": [1, "BEL Belgium"],
        "x_studio_contact_fidetitle": False,
        "x_studio_contact_firstname": "Ann",
        "x_studio_contact_gender": "F",
        "x_studio_contact_name": "Doe",
        "x_studio_contact_nationalid_int": 12345,
        "x_studio_contact_nationality_id": [21, "BEL Belgium"],
        "parent_id": [472, "Some Club"],
        "x_studio_contact_clubid": 472,
    }


@pytest.fixture
def member2():
    return {
        "id": 2,
        "email_normalized": "b@example.org",
        "phone_sanitized": "",
        "x_studio_contact_affiliationyear": 2027,
        "x_studio_contact_birthday_date": "2001-02-03",
        "x_studio_contact_fideid_int": 6,
        "x_studio_contact_fidenat_id": [1, "BEL Belgium"],
        "x_studio_contact_fidetitle": False,
        "x_studio_contact_firstname": "Joe",
        "x_studio_contact_gender": "M",
        "x_studio_contact_name": "Doe",
        "x_studio_contact_nationalid_int": 23456,
        "x_studio_contact_nationality_id": [21, "BEL Belgium"],
        "parent_id": [472, "Some Club"],
        "x_studio_contact_clubid": 472,
    }


@patch("kbsb.member.member.odoo_club_id_of_partner")
@patch("kbsb.member.member.get_fideelo")
@patch("kbsb.member.member.odoo_getmember")
@pytest.mark.asyncio
async def test_mgmt_getmember(
    odoo_getmember: AsyncMock, get_fideelo: AsyncMock, odoo_club: AsyncMock, member1
):
    odoo_getmember.return_value = member1
    get_fideelo.return_value = 1234
    odoo_club.return_value = 473
    member = await mgmt_getmember(123)
    assert isinstance(member, Member)
    assert member.first_name == "Ann"
    assert member.idclub == 473
    assert member.fiderating == 1234


@patch("kbsb.member.member.odoo_club_id_of_partner")
@patch("kbsb.member.member.get_fideelo")
@patch("kbsb.member.member.odoo_getmember")
@pytest.mark.asyncio
async def test_anon_getmember(
    odoo_getmember: AsyncMock, get_fideelo: AsyncMock, odoo_club: AsyncMock, member1
):
    odoo_getmember.return_value = member1
    get_fideelo.return_value = 1234
    odoo_club.return_value = 473
    member = await anon_getmember(123)
    assert isinstance(member, AnonMember)
    assert member.first_name == "Ann"
    assert member.idclub == 473
    assert member.fiderating == 1234


@patch("kbsb.member.member.get_fideelos")
@patch("kbsb.member.member.odoo_getclubmembers")
@pytest.mark.asyncio
async def test_mgmt_getclubmembers(
    odoo_getclubmembers: AsyncMock,
    get_fideelos: AsyncMock,
    member1,
    member2,
):
    odoo_getclubmembers.return_value = [member1, member2]
    get_fideelos.return_value = [1235, 1345]
    members = await mgmt_getclubmembers(123)
    member = members[0]
    assert len(members) == 2
    assert isinstance(member, Member)
    assert member.first_name == "Ann"
    assert member.idclub == 123
    assert member.fiderating == 1235


@patch("kbsb.member.member.get_fideelos")
@patch("kbsb.member.member.odoo_getclubmembers")
@pytest.mark.asyncio
async def test_anon_getclubmembers(
    odoo_getclubmembers: AsyncMock,
    get_fideelos: AsyncMock,
    member1,
    member2,
):
    odoo_getclubmembers.return_value = [member1, member2]
    get_fideelos.return_value = [1235, 1345]
    members = await anon_getclubmembers(123)
    member = members[0]
    assert len(members) == 2
    assert isinstance(member, AnonMember)
    assert member.first_name == "Ann"
    assert member.idclub == 123
    assert member.fiderating == 1235
