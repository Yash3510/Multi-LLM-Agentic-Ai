"""What activation asks of work that isn't built yet: a signature verifier (WP-PK-03) and a
test runner for each content kind (the rule engine, WP-RL-01, and later work). Both fail
closed: the verifier shipped here refuses every pack, and no runner is shipped."""

import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs.errors import PackNotSigned
from fource.packs.reading import PackFile

# The kinds besides rules that the master plan names tests for. They have no test format yet,
# so any file of one needs a runner.
_FILE_TESTED_KINDS = ("calculators", "documents", "workflows")


def kinds_to_test(
    contents: Mapping[str, str], has_rule_packs: bool, paths: Iterable[str]
) -> list[str]:
    """The kinds a version needs a runner for: rules when it has a rule pack, and another
    tested kind when a file sits in the folder `contents` names for it."""
    found = list(paths)
    needed = ["rules"] if has_rule_packs else []
    return needed + [
        kind
        for kind in _FILE_TESTED_KINDS
        if kind in contents and any(path.startswith(contents[kind]) for path in found)
    ]


@dataclass(frozen=True)
class StoredPack:
    """One installed version as its stored files say it. `manifest` and `rule_packs` are
    parsed from `files`, never copied from the row's columns: signatures cover the files, and
    the server may update a column."""

    id: uuid.UUID  # the version row's
    pack_id: str
    version: str
    sha256: str
    signatures: Mapping[str, object]  # from their column, where later copies add theirs
    files: tuple[PackFile, ...]  # in path order
    manifest: dict[str, object]  # without `signatures`
    rule_packs: tuple[dict[str, object], ...]  # in path order


@dataclass(frozen=True)
class Verified:
    """The key ids whose signatures were checked, which the activation's entry names."""

    author_key: str
    approver_key: str


class SignatureVerifier(Protocol):
    async def verify(self, session: AsyncSession, pack: StoredPack) -> Verified:
        """Checks `pack`'s signatures, or raises `PackNotSigned` with a whole sentence.

        It is given the activation's own session, inside its transaction and after the
        organisation's lock, so that a key revoked before then is seen when the trusted keys
        are read from the database. It only reads: it never commits or opens a session."""
        ...


class NoVerifier:
    """Refuses every pack, since nothing can check a signature yet."""

    async def verify(self, session: AsyncSession, pack: StoredPack) -> Verified:
        raise PackNotSigned("Pack signatures can't be checked until signing is built (WP-PK-03).")


@dataclass(frozen=True)
class TestOutcome:
    name: str
    passed: bool
    detail: str = ""


class TestRunner(Protocol):
    """Runs the tests of one content kind of a version."""

    kind: str

    def run(self, pack: StoredPack) -> Sequence[TestOutcome]: ...


@dataclass(frozen=True)
class PackChecks:
    """What activation checks a version with; `runners` are by content kind."""

    verifier: SignatureVerifier = NoVerifier()
    runners: Mapping[str, TestRunner] = field(
        default_factory=lambda: MappingProxyType[str, TestRunner]({})
    )
