# copyright Ruben Decrop 2012 - 2024
# copyright Chessdevil Consulting 2015 - 2026

# settings are uppercase only and ordered alphabetically
# with the exception os.environ.get(), code should be avoided in this file,
# use env_local.py, env_prodtest.py or test/settings.py to overwrite for local settings

import logging.config
import os
import zoneinfo
from pathlib import Path
from typing import Any

API_BASE_URL = "/api"

COLORLOG = False

DEBUG = os.environ.get("DEBUG_KBSB", "")


ELOSERVER_CONNECTION_PARAMETERS = {
    "url": "https://kbsb-api.zerotwo.cloud",
    "path_rating": "/api/v1/public/rating",
    "path_ratings_lookup": "/api/v1/ratings/lookup",
    "path_ratingcsv": "/api/v1/players_national/ratings.csv",
    "timeout": 10.0,
    "max_keepalive": 20,
    "max_connections": 100,
}

# backwards compabitibility
# will be deprecated
ELO_SERVER = f"{ELOSERVER_CONNECTION_PARAMETERS['url']}{ELOSERVER_CONNECTION_PARAMETERS['path_rating']}"
ELO_SERVERCSV = f"{ELOSERVER_CONNECTION_PARAMETERS['url']}{ELOSERVER_CONNECTION_PARAMETERS['path_ratingcsv']}"


EMAIL = {
    "backend": "GMAIL",
    "serviceaccountfile": "kbsb-gmail.json",
    "sender": "ruben.decrop@frbe-kbsb-ksb.be",
    "account": "ruben.decrop@frbe-kbsb-ksb.be",
    "blindcopy": "ruben.kbsb@gmail.com",
}

FILESTORE = {
    "manager": "google",
    "bucket": os.environ.get("FILESTORE_BUCKET", "website-kbsb-prod.appspot.com"),
}

# login details
GOOGLE_CLIENT_ID = os.environ.get(
    "GOOGLE_CLIENT_ID",
    "658290412135-ti3t11ovj5q2g10t4mla66r4m8orc2ev.apps.googleusercontent.com",
)
GOOGLE_LOGIN_DOMAINS = ["frbe-kbsb-ksb.be"]
GOOGLE_PROJECT_ID = os.environ.get("GOOGLE_PROJECT_ID", "website-kbsb-prod")
GOOGLEDRIVE_TRANSLATIONID = "1sLMHvI9nM_EmT3kqqxQRz59b42zGjfbOdlzoFEStbD0"

ICDATA = "cloud"
INTERCLUBS_CC_EMAIL = "interclubs@frbe-kbsb-ksb.be"

JWT = {
    "algorithm": "HS256",
    "secret": "levedetorrevanostende",
}

JWT_FROM_SECRET_MANAGER = True

# backwards compatibility
# will be deprecated, should be gone in the next release of reddevil
JWT_ALGORITHM = JWT["algorithm"]
JWT_SECRET = JWT["secret"]


LOG_CONFIG: dict[str, Any] = {
    "version": 1,
    "formatters": {
        "simple": {
            "format": "%(levelname)s: %(name)s - %(message)s",
        },
        "color": {
            "format": "%(log_color)s%(levelname)s%(reset)s: %(asctime)s %(bold)s%(name)s%(reset)s %(message)s",
            "()": "reddevil.core.colorlogfactory.c_factory",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "INFO",
            "formatter": "simple",
            "stream": "ext://sys.stderr",
        }
    },
    "loggers": {
        "kbsb": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "reddevil": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "fastapi": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "uvicorn": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

KBSB_MODE = os.environ.get("KBSB_MODE", "production")

ODOO_CONNECTION_PARAMETERS = {
    "url": "https://frbe-kbsb.odoo.com",
    "db": "frbe-kbsb",
    "timeout": 10.0,
    "max_keepalive": 20,
    "max_connections": 100,
}

SECRETS = {
    "jwt": {
        "name": "kbsb-jwt",
        "manager": "googlejson",
    },
    "mongodb": {
        "name": "kbsb-mongodb",
        "manager": "googlejson",
    },
    "postgres": {
        "name": "testing-vps-postgres",
        "manager": "googlejson",
    },
    "gmail": {
        "name": "kbsb-gmail",
        "manager": "googlejson",
    },
    "odoo": {
        "name": "kbsb-odoo",
        "manager": "googlejson",
    },
    "salt": {
        "name": "kbsb-salt",
        "manager": "googlejson",
    },
    "superuser": {
        "name": "superuser",
        "manager": "googlejson",
    },
    "eloserver": {
        "name": "hetzner-api-master",
        "manager": "googletext",
    },
    "incoming-server": {
        "name": "incoming-server",
        "manager": "googlejson",
    },
}

SECRETS_PATH = Path(os.environ.get("SECRETS_PATH", ""))

SHARED_PATH = Path(os.environ.get("SHARED_PATH", "./shared"))

# Staff sign in to OpenInterclubs with their Google account, through
# id.kbsb.cloud, and are then the superuser listed here: see
# kbsb/member/stafflogin.py. The keys are account ids of id.kbsb.cloud. An
# account also needs the staff role there; one without a line here gets nothing.
STAFF_LOGIN = {
    "issuer": "https://id.kbsb.cloud",
    "audience": "openic",
    "jwks_url": "https://id.kbsb.cloud/.well-known/jwks.json",
    "superusers": {
        "ca2ef7f8-dd04-442c-b8ba-7dec8e529d5d": "SU__jorian",
        "deab65ac-e95b-448c-b57d-e07f46535c7d": "SU__luc",
    },
}

TEMPLATES_MODULE = "kbsb"  # needed for reddevil to find templates path

TOKEN = {
    "timeout": 180,  # timeout in minutes
    "secret": "Pakjezakjemaggoan,jangtvierkantmeklootnuut",
    "algorithm": "HS256",
    "nocheck": False,
}

TZ_BRUSSELS = zoneinfo.ZoneInfo("Europe/Brussels")

# JWT["secret"] above is in a public repository. In production the real one is
# read at startup from the secret kbsb-jwt ({"secret": "..."}), see main.py,
# and the site does not start without it. Local and test runs keep the value
# above.


if KBSB_MODE == "local":
    from env_local import *


if KBSB_MODE == "prodtest":
    from env_prodtest import *


if KBSB_MODE == "testing":
    from tests.settings import *

if COLORLOG:
    LOG_CONFIG["handlers"]["console"]["formatter"] = "color"

logging.config.dictConfig(LOG_CONFIG)
logger = logging.getLogger(__name__)

settings_message = {
    "local": "env_local settings loaded",
    "prodtest": "env_prodtest settings loaded",
    "localtest": "env_localtest settings loaded",
    "testing": "tests.settings loaded",
}
logger.info(settings_message.get(KBSB_MODE, "no local settings loaded"))
