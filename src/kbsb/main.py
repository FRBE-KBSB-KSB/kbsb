# copyright Ruben Decrop 2012 - 2026
# copyright Chessdevil Consulting 2015 - 2026

import logging
import logging.config
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from reddevil.core import (  # type: ignore[import-untyped]
    a_close_mongodb,
    a_connect_mongodb,
    get_setting,
    register_app,
)

# do not import the settings file here, use get_setting() or get_settings() where needed
# importing it here leads to buggy behaviour
from . import version

# the production deployment is the default
# so we should never have code like
# if get_setting("KBSB_MODE") == "production":
#     ...


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    The async startup code comes here, it is only called after this file
    is fully loaded, including the settings.
    It is however run before any http request is processed
    """

    # a_connect_mongodb is synchronous, even for the async mongdb driver
    a_connect_mongodb()

    # the Odoo login sessions are made per request, see
    # kbsb.member.api_member.get_odoo_client

    yield

    # closing down
    await a_close_mongodb()


# register app
app = FastAPI(
    title="FRBE-KBSB-KSB",
    description="Website Belgian Chess federation FRBE KBSB KSB",
    version=version,
    lifespan=lifespan,
    # removed the inserted OPENAPI_URL parameter, such changes must be agreed upfront
    # before committed in the code
)
load_dotenv()
register_app(app, "kbsb.settings", "/api")


def _use_jwt_secret_from_secret_manager() -> None:
    """
    Every login token (member, superuser, admin) is signed with JWT["secret"]
    plus a salt. The value in settings.py is public, and an admin token's salt
    is a uuid1 (a timestamp and a node id), so with the public value an admin
    token could be guessed. In production the secret comes from kbsb-jwt;
    without it the site refuses to start rather than fall back to the public
    one. Changing kbsb-jwt logs everybody out once.
    """
    from reddevil.core import get_secret, get_settings  # type: ignore[import-untyped]

    # ??? all settings are uppercase,
    value = get_secret("jwt")
    secret = value.get("secret") if isinstance(value, dict) else None
    if not isinstance(secret, str) or len(secret) < 32:
        raise RuntimeError('secret kbsb-jwt needs a "secret" of at least 32 characters')
    # kbsb.core.tokens keeps a reference to this same dict; reddevil reads
    # JWT_SECRET from the settings object on every call.
    get_setting("JWT")["secret"] = secret
    get_settings().JWT_SECRET = secret


if get_setting("JWT_FROM_SECRET_MANAGER"):
    _use_jwt_secret_from_secret_manager()
logger = logging.getLogger(__name__)
logger.info(f"Starting website KBSB {version} {get_setting('KBSB_MODE')}")
logger.info(f"icdata: loading from {get_setting('ICDATA')}")

# add CORS middleware for non production deployments
if get_setting("KBSB_MODE") != "production":
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:8000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# import api endpoints
# Ruben Decrop: I removed the existing code because it was based
# on tha incorrect assumption that 2 unrelated items ( loading
# the endpoints and signing in  with frbe-kbsb-ksb.be accounts)
# are somewhere interfering with each other.  They are not.

logger.info("loading api_account")
from reddevil.account import api_account  # type: ignore[import-untyped]

# reddevil's own validate_token reads the token without checking its
# signature, so a forged token with any "sub" could list, create, change and
# delete the admin accounts. Its account routes check the token with the
# site's validate_token instead, which verifies the signature (HS256 only)
# against the account's own salt.
from kbsb.core import tokens as _tokens

api_account.validate_token = _tokens.validate_token

# reddevil's /api/v1/accounts/anon/register lets anyone create an account,
# and new accounts are enabled admins by default. Nothing on the site uses
# it (admins sign in with Google or are made by an admin), and it only fails
# today because settings has no ACCOUNT block. Taken off the router here, so
# adding that setting can never bring it back to life.
api_account.router.routes[:] = [
    r
    for r in api_account.router.routes
    if getattr(r, "path", "") != "/api/v1/accounts/anon/register"
]

logger.info("loading api_club")
from kbsb.club import api_club

logger.info("loading api_interclubs")
from kbsb.interclubs import api_interclubs

logger.info("loading api_member")
from kbsb.member import api_member

logger.info("loading api_oldsite")
from kbsb.oldsite import api_oldsite

logger.info("loading api_fide")
from kbsb.fide import api_fide

logger.info("loading api_national_elo_archive")
from kbsb.national_elo_archive import api_national_elo_archive

logger.info("loading api_players_fide")
from kbsb.players_fide import api_players_fide

logger.info("loading api_arbiters")
from kbsb.arbiters import api_arbiters

logger.info("loading api_tournament_registrations")
from kbsb.tournament_registrations import api_tournament_registrations

logger.info("loading api_zerotwocloud_mail")
from zerotwocloud.mail import api as api_zerotwocloud_mail  # type: ignore[import-untyped]  # noqa: I001

app.include_router(api_account.router)
app.include_router(api_club.router)
app.include_router(api_interclubs.router)
app.include_router(api_member.router)
app.include_router(api_oldsite.router)
app.include_router(api_fide.router)
app.include_router(api_national_elo_archive.router)
app.include_router(api_players_fide.router)
app.include_router(api_arbiters.router)
app.include_router(api_tournament_registrations.router)
app.include_router(api_zerotwocloud_mail.router)

logger.info("Api's loaded")

# static files
if get_setting("KBSB_MODE") != "production":
    app.mount("/css", StaticFiles(directory="frontend/public/css"), name="css")
    app.mount("/img", StaticFiles(directory="frontend/public/img"), name="img")
    logger.info("static dirs loaded")

for route in app.routes:
    if isinstance(route, APIRoute):
        route.operation_id = route.name[4:]

# test endpoints should always be loaded, even in production
# this is intended behaviour
# this makes the content of test endpoints relevant for security checking
# but currently this is OK
import kbsb.tst_endpoints  # noqa
