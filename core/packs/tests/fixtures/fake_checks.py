"""Stand-ins for the signature verifier, which signing brings (WP-PK-03), and for the test
runners, which the rule engine and later work bring. Each records what it was asked."""

from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs import PackNotSigned, StoredPack, TestOutcome, Verified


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


class FakeRunner:
    """Gives each rule pack's tests as run, and one result for another kind. The numbers in
    `failing` fail; with `silent` it gives no result at all."""

    def __init__(self, kind: str, failing: tuple[int, ...] = (), silent: bool = False) -> None:
        self.kind = kind
        self.failing = failing
        self.silent = silent
        self.asked: list[StoredPack] = []

    def run(self, pack: StoredPack) -> list[TestOutcome]:
        self.asked.append(pack)
        if self.silent:
            return []
        if self.kind != "rules":
            return [TestOutcome(f"{self.kind} test 1", 1 not in self.failing)]
        return [
            TestOutcome(f"{str(rules['pack']).partition('/')[2]} test {n}", n not in self.failing)
            for rules in pack.rule_packs
            for n in range(1, len(cast("list[object]", rules["tests"])) + 1)
        ]
