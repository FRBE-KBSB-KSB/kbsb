import logging
from datetime import date, datetime
from typing import Any

import httpx
from reddevil.core import (  # type: ignore[import-untyped]
    RdBadRequest,
    RdException,
    RdNotAuthorized,
    RdNotFound,
    get_secret,
    get_setting,
)

from kbsb.core.eloserver import get_fideelo, get_fideelos

from . import AnonMember, Member

logger = logging.getLogger(__name__)

token_settings = get_setting("TOKEN")
odoo_params = get_setting("ODOO_CONNECTION_PARAMETERS")
odoo_url = odoo_params["url"]
odoo_db = odoo_params["db"]
odoo_timeout = odoo_params["timeout"]
odoo_keepalive = odoo_params["max_keepalive"]
odoo_conns = odoo_params["max_connections"]
odoo_secrets = get_secret("odoo")
odoo_apikey = odoo_secrets["password"]
tzone = get_setting("TZ_BRUSSELS")


def _get_extra_asyncclient() -> httpx.AsyncClient:
    # we need a separate httpx session so we don't interfere with the cookies
    # in the login httpx session
    # we make it a singleton by caching it in the functional attribute session
    if not hasattr(_get_extra_asyncclient, "session"):
        _get_extra_asyncclient.session = httpx.AsyncClient(  # type: ignore[attr-defined]
            base_url=odoo_url,
            timeout=httpx.Timeout(odoo_timeout),
            limits=httpx.Limits(
                max_keepalive_connections=odoo_keepalive,
                max_connections=odoo_conns,
            ),
        )
    return _get_extra_asyncclient.session  # type: ignore[attr-defined]


def _current_affiliation_year() -> int:
    today = datetime.now(tz=tzone).date()
    year = today.year
    if today.month >= 9:
        year += 1
    return year


async def _club_id_of_partner(parent: Any) -> int:
    """
    The club number of the club a member belongs to. A member points to its club
    through parent_id (a [id, name] pair); the number is a field of the club's
    own partner record. Odoo used to carry it on the member as well
    (x_studio_contact_clubid_link), which no longer exists.
    """
    if not parent:
        return 0
    parent_id = parent[0] if isinstance(parent, list | tuple) else parent
    headers = {
        "X-Odoo-Database": odoo_db,
        "Authorization": f"Bearer {odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{odoo_url}/json/2/res.partner/search_read",
            json={
                "domain": [["id", "=", parent_id]],
                "fields": ["x_studio_contact_clubid"],
            },
            headers=headers,
            timeout=5.0,
        )
        clubs = response.json()
    except httpx.RequestError:
        raise RdException()
    if not isinstance(clubs, list) or not clubs:
        return 0
    return clubs[0].get("x_studio_contact_clubid") or 0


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
    payload = {
        "fields": [
            "email_normalized",
            "id",
            "phone_sanitized",
            "x_studio_contact_affiliationyear",
            "x_studio_contact_birthday_date",
            "parent_id",
            "x_studio_contact_fideid_int",
            "x_studio_contact_fidenat_id",
            "x_studio_contact_fidetitle",
            "x_studio_contact_firstname",
            "x_studio_contact_gender",
            "x_studio_contact_name",
            "x_studio_contact_nationalid_int",
            "x_studio_contact_nationality_id",
            "x_studio_contact_nationalfederation",
        ],
        "domain": [
            ["x_studio_contact_nationalid_int", "=", idmember],
        ],
    }
    headers = {
        "X-Odoo-Database": odoo_db,
        "Authorization": f"Bearer {odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,  # 5-second timeout (default is 5.0)
        )
        members = response.json()
    except httpx.RequestError:
        raise RdException()
    if not members:
        logger.info(f"odoo_mgmt_getmember: idmember {idmember} not found")
        raise RdNotFound(description="MemberNotFound")
    member: dict[str, Any] = members[0]  # type: ignore
    return Member(
        birthdate=member["x_studio_contact_birthday_date"],
        date_affiliation=date(_current_affiliation_year(), 1, 1),
        deceased=0,
        email=member["email_normalized"] or "",
        fiderating=await get_fideelo(idmember),
        fidetitle=member["x_studio_contact_fidetitle"] or "",
        first_name=member["x_studio_contact_firstname"],
        gender=member["x_studio_contact_gender"],
        idclub=await _club_id_of_partner(member.get("parent_id")),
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
    payload = {
        "domain": [
            ["parent_id.x_studio_contact_clubid", "=", idclub],
            ["x_studio_contact_affiliationyear", "=", _current_affiliation_year()],
        ],
        "fields": [
            "email_normalized",
            "id",
            "phone_sanitized",
            "x_studio_contact_affiliationyear",
            "x_studio_contact_birthday_date",
            "x_studio_contact_fideid_int",
            "x_studio_contact_fidenat_id",
            "x_studio_contact_fidetitle",
            "x_studio_contact_firstname",
            "x_studio_contact_gender",
            "x_studio_contact_name",
            "x_studio_contact_nationalid_int",
            "x_studio_contact_nationalfederation",
        ],
    }
    headers = {
        "X-Odoo-Database": odoo_db,
        "Authorization": f"Bearer {odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,  # 5-second timeout (default is 5.0)
        )
        members = response.json()
    except httpx.RequestError:
        raise RdException()
    if not members:
        return []
    # get the ratings of all members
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
    payload = {
        "domain": [
            ["parent_id.x_studio_contact_clubid", "=", idclub],
            ["x_studio_contact_affiliationyear", "=", _current_affiliation_year()],
        ],
        "fields": [
            "email_normalized",
            "id",
            "phone_sanitized",
            "x_studio_contact_affiliationyear",
            "x_studio_contact_birthday_date",
            "x_studio_contact_fideid_int",
            "x_studio_contact_fidenat_id",
            "x_studio_contact_fidetitle",
            "x_studio_contact_firstname",
            "x_studio_contact_gender",
            "x_studio_contact_name",
            "x_studio_contact_nationalid_int",
            "x_studio_contact_nationalfederation",
        ],
    }
    headers = {
        "X-Odoo-Database": odoo_db,
        "Authorization": f"Bearer {odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,
        )
        members = response.json()
    except httpx.RequestError:
        raise RdException()

    if not members:
        return []
    # get the ratings of all members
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


async def odoo_session_partner_id(
    odoo_client: httpx.AsyncClient, session_id: str
) -> int | None:
    """
    The Odoo partner the given (just authenticated) web session belongs to, or
    None when Odoo does not say. This is who actually passed the login, which an
    email address cannot tell: members of one family often share one.
    """
    if not session_id:
        return None
    try:
        response = await odoo_client.post(
            "/web/session/get_session_info",
            json={"jsonrpc": "2.0", "method": "call", "params": {}},
            headers={"Cookie": f"session_id={session_id}"},
        )
        result = response.json().get("result") or {}
    except (httpx.RequestError, ValueError):
        return None
    partner_id = result.get("partner_id")
    return partner_id if isinstance(partner_id, int) and partner_id > 0 else None


async def odoo_member_number(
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


async def odoo_email2idbel(email: str, partner_id: int | None = None):
    """
    obtain the idbel from the email using the session linked to the APIkey,
    or from the partner when that is known (then the email is not used)
    """
    payload = {
        "fields": [
            "name",
            "email_normalized",
            "x_studio_contact_nationalid_int",
        ],
        "domain": (
            [["id", "=", partner_id]]
            if partner_id is not None
            else [["email", "=", email]]
        ),
    }
    headers = {
        "X-Odoo-Database": odoo_db,
        "Authorization": f"Bearer {odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,
        )
        results = response.json()
        if len(results) != 1:
            logger.info(f"search_read results={results}")
            raise RuntimeError("Odoo search_read failed")
        else:
            member = results[0]
            logger.debug(f"email2idbel: {member}")
            return member["x_studio_contact_nationalid_int"]
    except httpx.RequestError:
        raise RdException()


async def mgmt_allfields(idmember: int | str) -> dict:
    """
    retrieve all fields for a member in odoo
    """
    PARTNER_ID = 170632
    payload = {
        "ids": [PARTNER_ID],
        # Omitting "fields" requests all readable fields on res.partner
    }
    headers = {
        "X-Odoo-Database": odoo_db,
        "Authorization": f"Bearer {odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{odoo_url}/json/2/res.partner/read",
            json=payload,
            headers=headers,
            timeout=5.0,  # 5-second timeout (default is 5.0)
        )
        members = response.json()
    except httpx.RequestError:
        raise RdException()
    if not members:
        logger.info(f"odoo_mgmt_interclubadmin: idmember {idmember} not found")
        raise RdNotFound(description="MemberNotFound")
    return members


async def mgmt_interclubadmin(idmember: int | str, idclub: int | str) -> bool:
    """
    check if the member has interclub Admin rights in the club
    """
    try:
        idmember = int(idmember)
        idclub = int(idclub)
    except ValueError:
        logger.info(
            f"odoo_mgmt_interclubadmin: invalid idmember {idmember} or idclub {idclub}"
        )
        return False
    payload = {
        "fields": [
            "x_studio_contact_firstname",
            "x_studio_contact_name",
            "id",
            "x_studio_contact_accessrights_ids",
        ],
        "domain": [
            ["x_studio_contact_nationalid_int", "=", idmember],
        ],
    }
    headers = {
        "X-Odoo-Database": odoo_db,
        "Authorization": f"Bearer {odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,  # 5-second timeout (default is 5.0)
        )
        members = response.json()
    except httpx.RequestError:
        logger.info(
            f"odoo_mgmt_interclubadmin: request error for idmember {idmember}, idclub {idclub}"
        )
        raise RdException()
    member = members[0] if members else {}
    # fetch the accessrights of the member
    for ar in member.get("x_studio_contact_accessrights_ids", []):
        logger.info(f"fetching right {ar}")
        payload = {
            "fields": [
                "id",
                "x_name",
                "x_studio_pr_accessgroup_ids",
                "x_studio_pr_accessoverride",
                "x_studio_pr_club_id",
                "x_studio_pr_partner_id",
                "x_studio_pr_role_id",
                "x_studio_pr_validationnote",
            ],
            "domain": [
                ["id", "=", ar],
            ],
        }
        headers = {
            "X-Odoo-Database": odoo_db,
            "Authorization": f"Bearer {odoo_apikey}",
            "Content-Type": "application/json",
        }
        try:
            response = await client.post(
                url=f"{odoo_url}/json/2/x_partner_roles/search_read",
                json=payload,
                headers=headers,
                timeout=5.0,  # 5-second timeout (default is 5.0)
            )
            rights = response.json()
        except httpx.RequestError:
            logger.info(
                f"odoo_mgmt_interclubadmin: request error for idmember {idmember}, idclub {idclub}"
            )
            return False
        rights = rights[0] if rights else {}
        role = rights.get("x_studio_pr_role_id", [0, ""])
        club = rights.get("x_studio_pr_club_id", [0, ""])
        logger.info(f"role {role}, club {club}")
        ln = len(club[1])
        try:
            clubcalc = int(club[1][ln - 4 : ln - 1])
        except ValueError:
            logger.info(
                f"odoo_mgmt_interclubadmin: invalid club number {club} for idmember {idmember}, idclub {idclub}"
            )
        if role[1] == "Interclub Admin" and clubcalc == idclub:
            return True
    return False
