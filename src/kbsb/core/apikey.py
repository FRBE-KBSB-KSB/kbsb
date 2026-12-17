import hmac

from fastapi.security import APIKeyHeader
from reddevil.core import RdNotAuthorized, get_secret

header_schema = APIKeyHeader(name="X-API-Key")


def validate_header_incoming(apikey: str, domain: str):
    "validates the incoming api key for the given domain, using the incoming-server secret"
    keys = get_secret("incoming-server")
    if not keys or not isinstance(keys, dict):
        raise RdNotAuthorized(description="InvalidIncomingServerKey")
    key = keys.get(domain, "").strip()
    if (
        not key
        or not isinstance(apikey, str)
        or not hmac.compare_digest(key.encode(), apikey.encode())
    ):
        raise RdNotAuthorized(description="InvalidIncomingServerKey")
