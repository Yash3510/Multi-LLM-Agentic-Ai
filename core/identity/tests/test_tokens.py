import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from fource.common import new_id, set_clock
from fource.identity import NotAuthenticated, issue_token, read_token

SECRET = "s" * 40
USER, ORG = new_id(), new_id()
# A forged token's fields, all good but for what a test changes: the expiry is one a date can
# hold, so it is never the reason for the refusal.
BODY = {"sub": str(USER), "org": str(ORG), "iat": 0, "exp": 2**31, "ver": 0}


def test_a_token_round_trips() -> None:
    issued = issue_token(user_id=USER, org_id=ORG, version=3, secret=SECRET, ttl=timedelta(hours=8))
    payload = read_token(issued.token, SECRET)
    assert (payload.user_id, payload.org_id, payload.version) == (USER, ORG, 3)
    assert payload.token_id == issued.payload.token_id
    assert payload.expires_at == issued.payload.expires_at.replace(microsecond=0)


def test_each_token_has_its_own_id() -> None:
    first = issue_token(user_id=USER, org_id=ORG, version=0, secret=SECRET, ttl=timedelta(hours=1))
    second = issue_token(user_id=USER, org_id=ORG, version=0, secret=SECRET, ttl=timedelta(hours=1))
    assert first.payload.token_id != second.payload.token_id


def test_an_expired_token_is_refused() -> None:
    set_clock(lambda: datetime.now(UTC) - timedelta(hours=9))
    try:
        issued = issue_token(
            user_id=USER, org_id=ORG, version=0, secret=SECRET, ttl=timedelta(hours=8)
        )
    finally:
        set_clock(None)
    with pytest.raises(NotAuthenticated):
        read_token(issued.token, SECRET)


def test_a_token_signed_with_another_key_is_refused() -> None:
    issued = issue_token(
        user_id=USER, org_id=ORG, version=0, secret="o" * 40, ttl=timedelta(hours=1)
    )
    with pytest.raises(NotAuthenticated):
        read_token(issued.token, SECRET)


def test_an_unsigned_token_is_refused() -> None:
    forged = jwt.encode(
        {**BODY, "jti": str(uuid.uuid4())},
        "",  # "none" takes an empty key
        algorithm="none",
    )
    with pytest.raises(NotAuthenticated):
        read_token(forged, SECRET)


def test_a_token_missing_fields_is_refused() -> None:
    thin = jwt.encode({"sub": str(USER), "exp": 2**40}, SECRET, algorithm="HS256")
    with pytest.raises(NotAuthenticated):
        read_token(thin, SECRET)


def test_a_signed_token_with_an_impossible_expiry_is_refused() -> None:
    odd = jwt.encode(
        {**BODY, "jti": str(uuid.uuid4()), "exp": 2**70},
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(NotAuthenticated):
        read_token(odd, SECRET)


@pytest.mark.parametrize("field", ["sub", "org", "jti"])
@pytest.mark.parametrize("wrong", [7, [1, 2], {"id": 1}], ids=["int", "list", "dict"])
def test_a_signed_token_with_an_id_that_is_not_text_is_refused(field: str, wrong: object) -> None:
    body: dict[str, object] = {**BODY, "jti": str(uuid.uuid4())}
    body[field] = wrong
    forged = jwt.encode(body, SECRET, algorithm="HS256")
    with pytest.raises(NotAuthenticated):
        read_token(forged, SECRET)


def test_a_token_without_a_version_is_refused() -> None:
    """A token from before users had one: it can't be told from one a takeover ended."""
    old = {name: value for name, value in BODY.items() if name != "ver"}
    forged = jwt.encode({**old, "jti": str(uuid.uuid4())}, SECRET, algorithm="HS256")
    with pytest.raises(NotAuthenticated):
        read_token(forged, SECRET)


@pytest.mark.parametrize("wrong", ["0", 0.0, False, None], ids=["text", "float", "bool", "null"])
def test_a_signed_token_whose_version_is_not_a_whole_number_is_refused(wrong: object) -> None:
    body = {**BODY, "jti": str(uuid.uuid4()), "ver": wrong}
    with pytest.raises(NotAuthenticated):
        read_token(jwt.encode(body, SECRET, algorithm="HS256"), SECRET)


def test_garbage_is_refused() -> None:
    with pytest.raises(NotAuthenticated):
        read_token("not.a.token", SECRET)
