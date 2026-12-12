EMAIL = {
    "backend": "SMTP",
    "host": "server.chessdevil.be",
    "port": "1025",
    "sender": "ruben.decrop@frbe-kbsb-ksb.be",
}

FILESTORE = {
    "manager": "google",
    "bucket": "website-kbsb-prod.appspot.com",
}

JWT_FROM_SECRET_MANAGER = False

SECRETS = {
    "mongodb": {
        "name": "kbsb-mongodb-prod",
        "manager": "filejson",
    },
    "gmail": {
        "name": "kbsb-gmail",
        "manager": "filejson",
    },
    "odoo": {
        "name": "kbsb-odoo",
        "manager": "filejson",
    },
    "salt": {
        "name": "kbsb-salt",
        "manager": "googlejson",
    },
    "superuser": {
        "name": "superuser",
        "manager": "filejson",
    },
    "eloserver": {
        "name": "hetzner-api-master",
        "manager": "googletext",
    },
    "mailrelay": {
        "name": "mail-relay-key",
        "manager": "googletext",
    },
    "incoming-server": {
        "name": "incoming-server",
        "manager": "googlejson",
    },
}


LOG_CONFIG = {
    "version": 1,
    "formatters": {
        "simple": {
            "format": "%(levelname)s: %(asctime)s - %(name)s - %(message)s",
        },
        "color": {
            "format": "%(log_color)s%(levelname)s%(reset)s: %(asctime)s %(bold)s%(name)s%(reset)s %(message)s",
            "()": "reddevil.core.colorlogfactory.c_factory",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "DEBUG",
            "formatter": "color",
            "stream": "ext://sys.stderr",
        }
    },
    "loggers": {
        "kbsb": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "reddevil": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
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

TEMPLATES_PATH = "./src/kbsb/templates"

TOKEN = {
    "timeout": 180,  # timeout in minutes
    "secret": "Pakjezakjemaggoan,jangtvierkantmeklootnuut",
    "algorithm": "HS256",
    "nocheck": False,
}
