"""
The staff login hands out a superuser token, so mostly: who does not get one.
"""

import time

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from jose import jwk, jwt

from kbsb.core.tokens import get_salt
from kbsb.main import app
from kbsb.member import stafflogin
from kbsb.settings import JWT, STAFF_LOGIN

URL = "/api/v1/member/login/staff"
ACCOUNT = next(iter(STAFF_LOGIN["superusers"]))


def new_key():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


KEY = new_key()
OTHER_KEY = new_key()


def public_jwk(pem, kid):
    public = jwk.construct(pem, "RS256").public_key().to_dict()
    return {k: v.decode() if isinstance(v, bytes) else v for k, v in public.items()} | {
        "kid": kid,
        "use": "sig",
    }


@pytest.fixture(autouse=True)
def issuer(monkeypatch):
    """id.kbsb.cloud with one key; counts how often its keys are asked."""
    state = {"asked": 0, "keys": [public_jwk(KEY, "k1")]}

    async def fetch():
        state["asked"] += 1
        if state["keys"] is None:
            raise RuntimeError("down")
        return {"keys": state["keys"]}

    monkeypatch.setattr(stafflogin, "_fetch_jwks", fetch)
    monkeypatch.setattr(stafflogin, "_keys", {"by_kid": {}, "fetched": None})
    return state


def id_token(key=KEY, kid="k1", alg="RS256", drop=(), **changes):
    """An ID token as Hydra makes them: aud is a list, and it has an at_hash."""
    now = int(time.time())
    claims = {
        "iss": STAFF_LOGIN["issuer"],
        "aud": [STAFF_LOGIN["audience"]],
        "sub": ACCOUNT,
        "iat": now,
        "exp": now + 3600,
        "auth_time": now - 7200,
        "at_hash": "MTIzNDU2Nzg5MDEyMzQ1Ng",
        "roles": ["staff"],
        "email": "someone@example.test",
    } | changes
    for claim in drop:
        del claims[claim]
    return jwt.encode(claims, key, algorithm=alg, headers={"kid": kid})


def post(token):
    return TestClient(app).post(URL, json={"id_token": token})


def test_listed_staff_get_the_superuser_token():
    response = post(id_token())
    assert response.status_code == 200
    claims = jwt.decode(
        response.json()["jwttoken"], JWT["secret"] + get_salt(), algorithms=["HS256"]
    )
    assert claims["sub"] == "SU__jorian"
    assert claims["exp"] > time.time()


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(lambda: id_token(aud=["kbsb-tools"]), id="for another site"),
        pytest.param(lambda: id_token(aud=[]), id="for nobody"),
        pytest.param(lambda: id_token(drop=["aud"]), id="no audience"),
        pytest.param(lambda: id_token(iss="https://evil.example"), id="other issuer"),
        pytest.param(lambda: id_token(drop=["iss"]), id="no issuer"),
        pytest.param(lambda: id_token(exp=int(time.time()) - 10), id="expired"),
        pytest.param(lambda: id_token(drop=["exp"]), id="no expiry"),
        pytest.param(lambda: id_token(iat=int(time.time()) - 400), id="too old"),
        pytest.param(lambda: id_token(iat=int(time.time()) + 400), id="from later"),
        pytest.param(lambda: id_token(drop=["iat"]), id="no issue time"),
        pytest.param(lambda: id_token(drop=["sub"]), id="no account"),
        pytest.param(lambda: id_token(key=OTHER_KEY), id="signed by another key"),
        pytest.param(lambda: id_token(kid="k9"), id="unknown key"),
        pytest.param(lambda: id_token(key="secret", alg="HS256"), id="HS256"),
        pytest.param(lambda: id_token()[:-8] + "AAAAAAAA", id="broken signature"),
        pytest.param(lambda: "not a token", id="not a token"),
        pytest.param(lambda: "", id="empty"),
    ],
)
def test_a_token_that_does_not_verify_is_refused(token):
    response = post(token())
    assert response.status_code == 401
    assert "jwttoken" not in response.json()


@pytest.mark.parametrize("roles", [[], ["member"], "staff", None])
def test_without_the_staff_role_nothing(roles):
    response = post(id_token(roles=roles))
    assert (response.status_code, response.json()["detail"]) == (403, "NotStaff")


def test_a_token_without_roles_gives_nothing():
    assert post(id_token(drop=["roles"])).status_code == 403


def test_staff_without_a_superuser_are_told_so():
    response = post(id_token(sub="fce8b825-0000-0000-0000-000000000000"))
    assert response.status_code == 403
    assert response.json()["detail"] == "NoSuperuserAccount"


def test_the_keys_are_kept_and_an_unknown_key_does_not_hammer_the_issuer(issuer):
    for _ in range(3):
        assert post(id_token()).status_code == 200
        assert post(id_token(kid="k9")).status_code == 401
    assert issuer["asked"] == 1


def test_a_new_key_is_picked_up(issuer):
    assert post(id_token()).status_code == 200
    issuer["keys"] = [public_jwk(OTHER_KEY, "k2")]
    stafflogin._keys["fetched"] -= stafflogin.REFETCH_SECONDS + 1
    assert post(id_token(key=OTHER_KEY, kid="k2")).status_code == 200
    # and the withdrawn one is no longer accepted
    assert post(id_token()).status_code == 401


def test_when_the_issuer_does_not_answer_nobody_gets_in(issuer):
    issuer["keys"] = None
    assert post(id_token()).status_code == 503
