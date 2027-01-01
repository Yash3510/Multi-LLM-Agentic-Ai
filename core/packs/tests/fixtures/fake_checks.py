"""Stand-ins for the signature verifier, which signing brings (WP-PK-03), and for the test
runners, which the rule engine and later work bring. Each records what it was asked."""

from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs import PackNotSigned, StoredPack, Verified


class FakeVerifier:
    """Answers with its own key ids, or refuses with `refusal`."""

    def __init__(self, refusal: str = "") -> None:
        self.refusal = refusal
        # Each call's session, whether it was in a transaction then, and the pack.
        self.asked: list[tuple[AsyncSession, bool, StoredPack]] = []

    async def verify(self, session: AsyncSession, pack: StoredPack) -> Verified:
        self.asked.append((session, session.in_transaction(), pack))
        if self.refusal:
            raise PackNotSigned(self.refusal)
        return Verified("ed25519:verified-author", "ed25519:verified-approver")
