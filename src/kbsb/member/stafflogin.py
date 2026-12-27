"""
Superuser login for KBSB staff, with the staff's own Google account.

Staff sign in at id.kbsb.cloud (Ory). OpenInterclubs receives an ID token from
it and hands that over here; the reply is the same superuser token a password
login gives. The password of the superuser is not involved.

A superuser token passes every member and club check, so everything about the
ID token is verified: the signature against the published keys of
id.kbsb.cloud, who issued it, that it was made for OpenInterclubs and for no
other site, that it is a few minutes old at most, and that it carries the
staff role. On top of that the account has to be listed in STAFF_LOGIN.
"""

import logging
import time
from datetime import UTC, datetime, timedelta

import httpx
from jose import ExpiredSignatureError, JWTError, jwt
from reddevil.core import (  # type: ignore[import-untyped]
    RdException,
    RdNotAuthorized,
    get_setting,
)

from kbsb.core import RdForbidden

from .login import superuser_token
from .md_member import LoginReply

logger = logging.getLogger(__name__)

# the only algorithm accepted: never one the token itself picks
ALGORITHM = "RS256"

# how old an ID token may be; it is handed over right after the sign-in
MAX_AGE = timedelta(minutes=5)
CLOCK_SKEW = timedelta(minutes=1)

# the keys are fetched again when a token names an unknown one (the issuer
# rotated them), but not more often than this
REFETCH_SECONDS = 60

_keys: dict = {"by_kid": {}, "fetched": None}


async def _fetch_jwks() -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(get_setting("STAFF_LOGIN")["jwks_url"])
        response.raise_for_status()
        return response.json()


async def _key(kid: str) -> dict:
    if kid not in _keys["by_kid"]:
        fetched = _keys["fetched"]
        if fetched is not None and time.monotonic() - fetched < REFETCH_SECONDS:
            raise RdNotAuthorized(description="BadToken")
        try:
            jwks = await _fetch_jwks()
            by_kid = {k["kid"]: k for k in jwks["keys"] if k.get("use") == "sig"}
        except Exception:
            logger.exception("cannot read the keys of the staff login")
            raise RdException(status_code=503, description="StaffLoginUnavailable")
        _keys.update(by_kid=by_kid, fetched=time.monotonic())
    key = _keys["by_kid"].get(kid)
    if key is None:
        logger.info("staff login refused: unknown key")
        raise RdNotAuthorized(description="BadToken")
    return key


async def _verified_claims(id_token: str) -> dict:
    settings = get_setting("STAFF_LOGIN")
    try:
        header = jwt.get_unverified_header(id_token)
    except JWTError:
        raise RdNotAuthorized(description="BadToken")
    kid = header.get("kid")
    if header.get("alg") != ALGORITHM or not isinstance(kid, str):
        raise RdNotAuthorized(description="BadToken")
    key = await _key(kid)
    try:
        claims = jwt.decode(
            id_token,
            key,
            algorithms=[ALGORITHM],
            audience=settings["audience"],
            issuer=settings["issuer"],
            options={
                # without these a token that lacks the claim would pass
                "require_aud": True,
                "require_iss": True,
                "require_exp": True,
                "require_iat": True,
                "require_sub": True,
                # needs the access token, which is not sent along
                "verify_at_hash": False,
            },
        )
    except ExpiredSignatureError:
        raise RdNotAuthorized(description="TokenExpired")
    except JWTError:
        logger.info("staff login refused: the ID token does not verify")
        raise RdNotAuthorized(description="BadToken")

    age = datetime.now(tz=UTC) - datetime.fromtimestamp(int(claims["iat"]), tz=UTC)
    if not -CLOCK_SKEW <= age <= MAX_AGE:
        raise RdNotAuthorized(description="TokenExpired")
    return claims


async def staff_login(id_token: str) -> LoginReply:
    """
    The superuser token of the staff member an ID token was issued for.
    """
    claims = await _verified_claims(id_token)
    roles = claims.get("roles")
    if not isinstance(roles, list) or "staff" not in roles:
        logger.info("staff login refused: no staff role")
        raise RdForbidden(description="NotStaff")
    superid = get_setting("STAFF_LOGIN")["superusers"].get(claims["sub"])
    if not superid:
        logger.info("staff login refused: no superuser for this account")
        raise RdForbidden(description="NoSuperuserAccount")
    logger.info(f"{superid} logged in with a staff account")
    return LoginReply(id=0, jwttoken=superuser_token(superid))
