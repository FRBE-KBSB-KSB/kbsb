import logging
from typing import Any

import httpx
from reddevil.core import (
    RdException,
    RdNotAuthorized,
    RdNotFound,
    get_secret,
    get_setting,
)

logger = logging.getLogger(__name__)

_odoo_params = get_setting("ODOO_CONNECTION_PARAMETERS")
_odoo_url = _odoo_params["url"]
_odoo_db = _odoo_params["db"]
_odoo_timeout = _odoo_params["timeout"]
_odoo_keepalive = _odoo_params["max_keepalive"]
_odoo_conns = _odoo_params["max_connections"]
_odoo_secrets = get_secret("odoo")
_odoo_apikey = _odoo_secrets["password"]


def _get_extra_asyncclient() -> httpx.AsyncClient:
    """
    we need a separate httpx session to communicate with Odoo
    so we don't interfere with the cookies in the login httpx session
    we make it a singleton by caching it in the functional attribute session
    """
    if not hasattr(_get_extra_asyncclient, "session"):
        _get_extra_asyncclient.session = httpx.AsyncClient(  # type: ignore[attr-defined]
            base_url=_odoo_url,
            timeout=httpx.Timeout(_odoo_timeout),
            limits=httpx.Limits(
                max_keepalive_connections=_odoo_keepalive,
                max_connections=_odoo_conns,
            ),
        )
    return _get_extra_asyncclient.session  # type: ignore[attr-defined]


async def odoo_club_id_of_partner(parent: Any) -> int:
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
        "X-Odoo-Database": _odoo_db,
        "Authorization": f"Bearer {_odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{_odoo_url}/json/2/res.partner/search_read",
            json={
                "domain": [["id", "=", parent_id]],
                "fields": ["x_studio_contact_clubid"],
            },
            headers=headers,
            timeout=5.0,
        )
        clubs = response.json()
    except httpx.RequestError:
        logger.error("odoo_club_id_of_partner: failed to fetch data from Odoo")
        raise RdException()
    if not isinstance(clubs, list) or not clubs:
        return 0
    return clubs[0].get("x_studio_contact_clubid") or 0


async def odoo_getmember(idmember: int) -> dict[str, Any]:
    """
    get the member info from odoo for a given idmember
    """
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
        "X-Odoo-Database": _odoo_db,
        "Authorization": f"Bearer {_odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{_odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,  # 5-second timeout (default is 5.0)
        )
        members = response.json()
    except httpx.RequestError:
        logger.error("odoo_getmember: failed to fetch data from Odoo")
        raise RdException()
    if not members:
        logger.info(f"odoo_getmember: idmember {idmember} not found")
        raise RdNotFound(description="MemberNotFound")
    return members[0]


async def odoo_getclubmembers(
    idclub: int, affiliation_year: int
) -> list[dict[str, Any]]:
    """
    get all members currently affiliated to a club represented by idclub
    """
    payload = {
        "domain": [
            ["parent_id.x_studio_contact_clubid", "=", idclub],
            ["x_studio_contact_affiliationyear", "=", affiliation_year],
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
        "X-Odoo-Database": _odoo_db,
        "Authorization": f"Bearer {_odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{_odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,  # 5-second timeout (default is 5.0)
        )
        members = response.json()
    except httpx.RequestError:
        logger.error("odoo_getclubmembers: failed to fetch data from Odoo")
        raise RdException()
    return members or []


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
        "X-Odoo-Database": _odoo_db,
        "Authorization": f"Bearer {_odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{_odoo_url}/json/2/res.partner/search_read",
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
        logger.error("odoo_email2idbel: failed to fetch data from Odoo")
        raise RdException()


async def odoo_interclubadmin(idmember: int, idclub: int) -> bool:
    """
    check if the member has interclub Admin rights in the club
    """
    # fetch the info from the member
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
        "X-Odoo-Database": _odoo_db,
        "Authorization": f"Bearer {_odoo_apikey}",
        "Content-Type": "application/json",
    }
    client = _get_extra_asyncclient()
    try:
        response = await client.post(
            url=f"{_odoo_url}/json/2/res.partner/search_read",
            json=payload,
            headers=headers,
            timeout=5.0,  # 5-second timeout (default is 5.0)
        )
        members = response.json()
    except httpx.RequestError:
        logger.error("odoo_interclubadmin: failed to fetch data from Odoo")
        raise RdException()
    member = members[0] if members else {}
    # loop over all accessrights of the member checking if it is Interclub Admin
    for ar in member.get("x_studio_contact_accessrights_ids", []):
        logger.info(f"fetching right {ar}")
        payload = {
            "fields": [
                "id",
                "x_name",
                "x_studio_pr_accessgroup_ids",
                "x_studio_pr_club_id",
                "x_studio_pr_role_id",
            ],
            "domain": [
                ["id", "=", ar],
            ],
        }
        headers = {
            "X-Odoo-Database": _odoo_db,
            "Authorization": f"Bearer {_odoo_apikey}",
            "Content-Type": "application/json",
        }
        try:
            response = await client.post(
                url=f"{_odoo_url}/json/2/x_partner_roles/search_read",
                json=payload,
                headers=headers,
                timeout=5.0,  # 5-second timeout (default is 5.0)
            )
            rights = response.json()
        except httpx.RequestError:
            logger.error("odoo_interclubadmin: failed to fetch data from Odoo")
            return False
        rights = rights[0] if rights else {}
        role = rights.get("x_studio_pr_role_id", [0, ""])
        club = rights.get("x_studio_pr_club_id", [0, ""])
        logger.info(f"role {role}, club {club}")
        ln = len(club[1])
        try:
            clubcalc = int(club[1][ln - 4 : ln - 1])
        except ValueError:
            logging.error(f"failed clubcalc {club}")
            return False
        if role[1] == "Interclub Admin" and clubcalc == idclub:
            return True
    return False
