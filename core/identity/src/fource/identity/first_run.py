import hmac
import uuid

from fource.identity.service import keyed_digest

# Crockford's base32: digits and capitals without I, L, O and U, so no two look alike.
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_ALIASES = str.maketrans({"O": "0", "I": "1", "L": "1"})
_SETUP_CODE_CONTEXT = b"4ce-setup-code-v1"


def setup_code(secret: str, org_id: uuid.UUID) -> str:
    """The organisation's setup code: the first 80 bits of HMAC-SHA256 over its id, keyed from
    FOURCE_SECRET_KEY for this one purpose, as four groups of four Crockford characters
    (`7KQ2-M9XD-…`). Every process of an installation derives the same code and nothing is
    stored; rotating the secret changes it."""
    number = int(keyed_digest(str(org_id), secret, _SETUP_CODE_CONTEXT)[:20], 16)
    chars = "".join(_ALPHABET[(number >> (75 - 5 * place)) & 31] for place in range(16))
    return "-".join(chars[start : start + 4] for start in range(0, 16, 4))


def setup_code_matches(entered: str, secret: str, org_id: uuid.UUID) -> bool:
    """Whether `entered` is the setup code once it is normalised as a code copied by hand
    would need: every space and dash dropped, upper-cased, O read as 0 and I and L as 1. The
    comparison takes the same time wherever the two differ, and no text makes it raise."""
    kept = "".join(char for char in entered if not char.isspace() and char != "-")
    normalised = kept.upper().translate(_ALIASES)
    expected = setup_code(secret, org_id).replace("-", "")
    return hmac.compare_digest(normalised.encode("utf-8", "surrogatepass"), expected.encode())
