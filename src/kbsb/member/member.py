import logging
from datetime import date, datetime

import httpx
from reddevil.core import (  # type: ignore[import-untyped]
    RdBadRequest,
    RdException,
    RdNotAuthorized,
    RdNotFound,
    get_setting,
)

from kbsb.core.eloserver import get_fideelo, get_fideelos
from kbsb.core.odoo import (
    odoo_club_id_of_partner,
    odoo_email2idbel,
    odoo_getclubmembers,
    odoo_getmember,
    odoo_session_partner_id,
)

from . import AnonMember, Member

logger = logging.getLogger(__name__)

token_settings = get_setting("TOKEN")
tzone = get_setting("TZ_BRUSSELS")


def _current_affiliation_year() -> int:
    today = datetime.now(tz=tzone).date()
    year = today.year
    if today.month >= 9:
        year += 1
    return year


async def mgmt_getmember(idmember: int | str) -> Member:
    """
    use the session linked to the APIkey to get the member from the idbel
    the optional myapp is used when the method is called outside of an http request
    """
    try:
        idmember = int(idmember)
    except ValueError:
        logger.info(f"odoo_mgmt_getmember: invalid idmember {idmember}")
        raise RdBadRequest(description="InvalidMemberID")
    member = await odoo_getmember(idmember)
    return Member(
        birthdate=member["x_studio_contact_birthday_date"],
        date_affiliation=date(_current_affiliation_year(), 1, 1),
        deceased=0,
        email=member["email_normalized"] or "",
        fiderating=await get_fideelo(idmember),
        fidetitle=member["x_studio_contact_fidetitle"] or "",
        first_name=member["x_studio_contact_firstname"],
        gender=member["x_studio_contact_gender"],
        idclub=await odoo_club_id_of_partner(member.get("parent_id")),
        idfide=member["x_studio_contact_fideid_int"],
        idnumber=idmember,
        last_name=member["x_studio_contact_name"],
        licence_g=False,
        locked=0,
        mobile=member["phone_sanitized"] or "",
        nationalitybel=(member.get("x_studio_contact_nationality_id") or [0, ""])[1][
            0:3
        ],
        nationalityfide=member["x_studio_contact_fidenat_id"][1][0:3],
        year_affiliation=member["x_studio_contact_affiliationyear"],
    )


async def anon_getmember(idmember: int) -> AnonMember:
    member = await mgmt_getmember(idmember)
    return AnonMember(
        birthyear=member.birthdate.year if member.birthdate else 0,
        fiderating=member.fiderating or 0,
        fidetitle=member.fidetitle or "",
        first_name=member.first_name or "",
        gender=member.gender or "",
        idclub=member.idclub or 0,
        idfide=member.idfide or 0,
        idnumber=member.idnumber or 0,
        last_name=member.last_name or "",
        nationalityfide=member.nationalityfide or "",
        year_affiliation=member.year_affiliation or 0,
    )


async def anon_getclubmembers(idclub: int) -> list[AnonMember]:
    """
    get all members currently affiliated to a club represented by idclub
    fetch per member the fiderating
    """
    members = await odoo_getclubmembers(idclub, _current_affiliation_year())
    ratings = await get_fideelos(m["x_studio_contact_nationalid_int"] for m in members)
    return [
        AnonMember(
            birthyear=date.fromisoformat(member["x_studio_contact_birthday_date"]).year
            if member.get("x_studio_contact_birthday_date")
            else 0,
            fiderating=rating,
            fidetitle=member["x_studio_contact_fidetitle"] or "",
            first_name=member["x_studio_contact_firstname"] or "",
            gender=member["x_studio_contact_gender"] or "",
            idclub=idclub,
            idfide=member.get("x_studio_contact_fideid_int") or 0,
            idnumber=member.get("x_studio_contact_nationalid_int") or 0,
            last_name=member.get("x_studio_contact_name") or "",
            nationalityfide=member["x_studio_contact_fidenat_id"][1][0:3]
            if member.get("x_studio_contact_fidenat_id")
            else "",
            year_affiliation=member.get("x_studio_contact_affiliationyear") or 0,
        )
        for member, rating in zip(members, ratings)  # type: ignore
    ]


async def mgmt_getclubmembers(idclub: int):
    """
    identical to anon_getclunmbers but for the mgmt
    """
    members = await odoo_getclubmembers(idclub, _current_affiliation_year())
    ratings = await get_fideelos(m["x_studio_contact_nationalid_int"] for m in members)
    return [
        Member(  # type: ignore
            birthdate=date.fromisoformat(member["x_studio_contact_birthday_date"]),
            date_affiliation=date(_current_affiliation_year(), 1, 1),
            deceased=0,
            email=member["email_normalized"] or "",
            fiderating=rating,
            fidetitle=member["x_studio_contact_fidetitle"] or "",
            first_name=member["x_studio_contact_firstname"],
            gender=member["x_studio_contact_gender"],
            idclub=idclub,
            idfide=member["x_studio_contact_fideid_int"],
            idnumber=member["x_studio_contact_nationalid_int"],
            last_name=member["x_studio_contact_name"],
            licence_g=False,
            locked=0,
            mobile=member["phone_sanitized"] or "",
            nationalitybel="",
            nationalityfide=member["x_studio_contact_fidenat_id"][1][0:3],
            year_affiliation=member["x_studio_contact_affiliationyear"],
        )
        for member, rating in zip(members, ratings)  # type: ignore
    ]

async def member_number(
    email: str, odoo_client: httpx.AsyncClient, session_id: str
) -> int:
    """
    The member number of the account that has just logged in to Odoo.

    The partner of the authenticated session is used when Odoo names it, and
    then only that partner: when it has no member number the answer is a
    refusal, not an email search. Family members often share one address, so
    the email would hand a parent without a membership the child's.

    Only when Odoo does not name the partner is the email searched, and then
    only a single match is accepted: with none or several there is no telling
    who logged in. Every miss is a refusal, not a server error.
    """
    partner_id = await odoo_session_partner_id(odoo_client, session_id)
    try:
        if partner_id is not None:
            idbel = await odoo_email2idbel(email, partner_id=partner_id)
        else:
            idbel = await odoo_email2idbel(email)
    except RuntimeError:
        raise RdNotAuthorized(description="MemberNotFoundForThisLogin")
    if not idbel:
        if partner_id is not None:
            logger.info("session partner has no member number, login refused")
        raise RdNotAuthorized(description="MemberNotFoundForThisLogin")
    return idbel