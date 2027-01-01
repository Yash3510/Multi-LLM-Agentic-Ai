"""Turning an installed version on and off: who may, which version, what is checked and what is
written."""

import importlib.util
import json
import shutil
import uuid
from pathlib import Path

import pytest
from sqlalchemy import Executable, event, select, update

from fource.common import new_id
from fource.db import Database
from fource.identity import Forbidden, Role, User
from fource.ledger import Entry, read_entries, user_actor
from fource.packs import (
    Changed,
    LoadedPack,
    PackAltered,
    PackChecks,
    PackNeededBy,
    PackNeeds,
    PackNotFound,
    PackNotSigned,
    PackRulesNotApproved,
    PackTestsCannotRun,
    PackTestsFailed,
    PackVersion,
    PackVersionActive,
    PackVersionFile,
    PackVersionNotFound,
    activate_pack,
    active_packs,
    install_pack,
    load_pack,
    retire_pack,
)

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
FIXTURES = Path(__file__).parent / "fixtures"
_SPEC = importlib.util.spec_from_file_location("fake_checks", FIXTURES / "fake_checks.py")
assert _SPEC is not None and _SPEC.loader is not None
fakes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fakes)
DEPARTMENT, SECTOR = "example-department", "example-sector"
AUTHOR_ONLY = ("  approver:", "  # ")
RULES = "rules/example-rules.yaml"


def load(
    tmp_path: Path, name: str = DEPARTMENT, *changes: tuple[str, str], file: str = "pack.yaml"
) -> LoadedPack:
    """A copy of an example pack, with text changed in `file`."""
    root = Path(shutil.copytree(FIXTURES / "packs" / name, tmp_path / str(new_id()) / name))
    changed = root / file
    text = changed.read_bytes().decode()
    for old, new in changes:
        assert old in text
        text = text.replace(old, new)
    changed.write_bytes(text.encode())
    return load_pack(root)


async def install(database: Database, org_id: uuid.UUID, *packs: LoadedPack) -> None:
    for pack in packs:
        async with database.org_session(org_id) as session:
            await install_pack(session, pack, by=None)


async def person(database: Database, org_id: uuid.UUID, *roles: Role) -> uuid.UUID:
    async with database.org_session(org_id) as session:
        user = User(email=f"{new_id()}@example.com", password_hash="unused", roles=list(roles))
        session.add(user)
    return user.id


async def activate(
    database: Database,
    org_id: uuid.UUID,
    by: uuid.UUID,
    pack_id: str = DEPARTMENT,
    *,
    checks: PackChecks | None = None,
    version: str | None = None,
) -> Changed:
    checks = checks or PackChecks(verifier=fakes.FakeVerifier())
    async with database.org_session(org_id) as session:
        return await activate_pack(session, pack_id, version=version, by=by, checks=checks)


async def active(database: Database, org_id: uuid.UUID) -> list[tuple[str, str]]:
    async with database.org_session(org_id) as session:
        rows = await session.scalars(select(PackVersion).where(PackVersion.active))
        return sorted((row.pack_id, row.version) for row in rows)


async def entries(database: Database, org_id: uuid.UUID) -> list[Entry]:
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_activating_writes_the_flag_and_its_entry(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    pack = load(tmp_path)
    await install(database, first, pack)
    admin = await person(database, first, Role.ADMIN)
    changed = await activate(database, first, admin)
    [_, entry] = await entries(database, first)
    row = changed.version
    assert (row.version, row.active, row.activated_by) == ("0.3.0", True, admin)
    assert row.activated_at is not None and changed.ledger == entry.seq
    assert await active(database, first) == [(DEPARTMENT, "0.3.0")]
    assert (entry.type, entry.actor) == ("pack.activate", user_actor(admin))
    # The key ids are what the verifier checked, not what the manifest says.
    assert entry.refs == {
        "pack": DEPARTMENT,
        "pack_version": "0.3.0",
        "pack_sha256": pack.sha256,
        "author_key": "ed25519:verified-author",
        "approver_key": "ed25519:verified-approver",
        "tests": "0",
    }


async def test_the_default_verifier_refuses_every_pack(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    with pytest.raises(PackNotSigned, match="WP-PK-03") as caught:
        await activate(database, first, admin, checks=PackChecks())
    assert (caught.value.code, caught.value.status) == ("pack_not_signed", 409)
    assert await active(database, first) == []
    assert len(await entries(database, first)) == 1


async def test_a_pack_without_an_approver_signature_is_refused(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path, DEPARTMENT, AUTHOR_ONLY))
    admin = await person(database, first, Role.ADMIN)
    verifier = fakes.FakeVerifier()
    with pytest.raises(PackNotSigned, match="signed by its author and an approver"):
        await activate(database, first, admin, checks=PackChecks(verifier=verifier))
    assert verifier.asked == []
    assert await active(database, first) == []


async def test_the_verifier_is_awaited_with_the_activation_session(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    verifier = fakes.FakeVerifier()
    async with database.org_session(first) as session:
        await activate_pack(
            session, DEPARTMENT, version=None, by=admin, checks=PackChecks(verifier=verifier)
        )
        [(given, in_transaction, stored)] = verifier.asked
        assert given is session and in_transaction
    assert (stored.pack_id, stored.version, stored.signatures.keys()) == (
        DEPARTMENT,
        "0.3.0",
        {"author", "approver"},
    )
    assert "signatures" not in stored.manifest and stored.manifest["title"] == "Example Department"
    assert [file.path for file in stored.files] == ["README.md", "pack.yaml"]


@pytest.mark.parametrize("role", [Role.ADMIN, Role.PACK_APPROVER])
async def test_an_admin_or_a_pack_approver_activates(
    orgs: Orgs, tmp_path: Path, role: Role
) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    assert (await activate(database, first, await person(database, first, role))).ledger == 2


async def test_the_actor_is_read_again_and_must_hold_the_role(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path))
    demoted = await person(database, first, Role.ADMIN)
    gone = await person(database, first, Role.ADMIN)
    async with database.org_session(first) as session:
        users = {user.id: user for user in await session.scalars(select(User))}
        users[demoted].roles = [Role.VIEWER]
        users[gone].is_active = False
    viewer = await person(database, first, Role.VIEWER)
    elsewhere = await person(database, second, Role.ADMIN)
    verifier = fakes.FakeVerifier()
    for who in (viewer, demoted, gone, elsewhere):
        with pytest.raises(Forbidden, match="Admin or Pack Approver role") as caught:
            await activate(database, first, who, checks=PackChecks(verifier=verifier))
        assert caught.value.role == "Admin, Pack Approver"
    assert verifier.asked == [] and await active(database, first) == []


async def test_a_pack_or_version_not_installed_is_not_found(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    with pytest.raises(PackNotFound, match="That pack is not installed"):
        await activate(database, first, admin, SECTOR)
    with pytest.raises(PackNotFound):
        await activate(database, second, await person(database, second, Role.ADMIN))
    with pytest.raises(PackVersionNotFound, match="0.4.0 is not installed") as caught:
        await activate(database, first, admin, version="0.4.0")
    assert (caught.value.code, caught.value.status) == ("pack_version_not_found", 404)


async def test_the_newest_version_is_activated_by_default(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.10.0"))
    older = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.9.0"))
    await install(database, first, newer, older)
    await activate(database, first, await person(database, first, Role.ADMIN))
    assert await active(database, first) == [(DEPARTMENT, "0.10.0")]


async def test_activating_the_active_version_writes_nothing(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    # Even with nothing to check signatures: there is nothing to turn on.
    again = await activate(database, first, admin, checks=PackChecks())
    assert (again.ledger, again.version.version) == (None, "0.3.0")
    assert len(await entries(database, first)) == 2


async def test_another_version_while_one_is_active_is_refused(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.4.0"))
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    await install(database, first, newer)
    refusal = "0.3.0 is active. Retire it first, then activate 0.4.0."
    with pytest.raises(PackVersionActive, match=refusal) as caught:
        await activate(database, first, admin)
    assert (caught.value.code, caught.value.status) == ("pack_version_active", 409)
    assert await active(database, first) == [(DEPARTMENT, "0.3.0")]
    assert len(await entries(database, first)) == 3


async def run_sql(database: Database, org_id: uuid.UUID, statement: Executable) -> None:
    async with database.org_session(org_id) as session:
        await session.execute(statement)


async def refused_as_altered(database: Database, org_id: uuid.UUID, pack_id: str = SECTOR) -> None:
    """Neither the verifier nor a runner hears of the version, and nothing is written."""
    verifier, runner = fakes.FakeVerifier(), fakes.FakeRunner("rules")
    checks = PackChecks(verifier=verifier, runners={"rules": runner})
    admin = await person(database, org_id, Role.ADMIN)
    with pytest.raises(PackAltered, match="has changed since it was installed") as caught:
        await activate(database, org_id, admin, pack_id, checks=checks)
    assert (caught.value.code, caught.value.status) == ("pack_altered", 409)
    assert verifier.asked == [] and runner.asked == []
    assert await active(database, org_id) == []
    assert [entry.type for entry in await entries(database, org_id)] == ["pack.install"]


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("README.md", b"Changed.\n"),
        ("pack.yaml", b"id: ["),
        ("pack.yaml", b"- a list\n"),
        ("pack.yaml", b"contents: 5\n"),
        (RULES, b"- a list\n"),
        (RULES, b"id: ["),
    ],
)
async def test_altered_stored_files_are_refused(
    orgs: Orgs, tmp_path: Path, path: str, content: bytes
) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path, SECTOR))
    statement = update(PackVersionFile).where(PackVersionFile.path == path)
    await run_sql(database, first, statement.values(content=content))
    await refused_as_altered(database, first)


@pytest.mark.parametrize(
    "column", ["depends", "approved_by", "else", "pack_id", "version", "no number", "risk_tier"]
)
async def test_columns_that_differ_from_the_stored_files_are_refused(
    orgs: Orgs, tmp_path: Path, column: str
) -> None:
    database, first, _ = orgs
    unapproved = ("approved_by: approver@site", "")
    changes = [unapproved] if column == "approved_by" else []
    pack = load(tmp_path, SECTOR, *changes, file=RULES)
    await install(database, first, pack)
    [rules] = pack.rule_packs
    manifest = {k: v for k, v in pack.manifest.items() if k != "signatures"}
    # What the server's role could write into a column while the files stay as signed.
    values: dict[str, dict[str, object]] = {
        "depends": {"manifest": {k: v for k, v in manifest.items() if k != "depends"}},
        "approved_by": {"rule_packs": [{**rules, "approved_by": "someone@site"}]},
        # `1 == True` to Python, but not in the file.
        "else": {
            "rule_packs": json.loads(json.dumps([rules]).replace('"else": true', '"else": 1'))
        },
        "pack_id": {"pack_id": "example-other"},
        "version": {"version": "1.5.0"},
        "no number": {"version": "tampered"},
        "risk_tier": {"risk_tier": 1},
    }
    await run_sql(database, first, update(PackVersion).values(values[column]))
    await refused_as_altered(database, first, "example-other" if column == "pack_id" else SECTOR)


async def test_a_dependency_whose_version_is_no_number_is_refused(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    other = load(tmp_path, DEPARTMENT, ("id: example-department", "id: example-other"))
    await install(database, first, load(tmp_path), load(tmp_path, SECTOR), other)
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    statement = update(PackVersion).where(PackVersion.pack_id == DEPARTMENT)
    await run_sql(database, first, statement.values(version="tampered"))
    # A pack that doesn't need it isn't held up by it.
    assert (await activate(database, first, admin, "example-other")).ledger is not None
    written = len(await entries(database, first))
    with pytest.raises(PackAltered, match="example-department tampered has changed") as caught:
        await activate(database, first, admin, SECTOR, checks=checking("rules"))
    assert (caught.value.code, caught.value.status) == ("pack_altered", 409)
    assert SECTOR not in dict(await active(database, first))
    assert len(await entries(database, first)) == written


async def test_an_added_signature_is_not_an_alteration(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    # The stored pack.yaml keeps the author's block alone; the column gains the approver's.
    await install(database, first, load(tmp_path, DEPARTMENT, AUTHOR_ONLY), load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    assert (await activate(database, first, admin)).ledger is not None


def checking(*kinds: str) -> PackChecks:
    """A verifier that accepts, and a runner that passes for each of `kinds`."""
    runners = {kind: fakes.FakeRunner(kind) for kind in kinds}
    return PackChecks(verifier=fakes.FakeVerifier(), runners=runners)


async def test_two_packs_with_clashing_ids_activate_side_by_side(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    department, sector = load(tmp_path), load(tmp_path, SECTOR)
    # Both declare a `record` and a `preparer`.
    assert [subject["id"] for subject in department.subjects] == [f"{DEPARTMENT}/record"]
    assert [subject["id"] for subject in sector.subjects] == [f"{SECTOR}/record"]
    await install(database, first, department, sector)
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    await activate(database, first, admin, SECTOR, checks=checking("rules"))
    assert await active(database, first) == [(DEPARTMENT, "0.3.0"), (SECTOR, "0.3.0")]
    written = [e for e in await entries(database, first) if e.type == "pack.activate"]
    assert [(e.refs["pack"], e.refs["tests"]) for e in written] == [
        (DEPARTMENT, "0"),
        (SECTOR, "2"),
    ]


async def refused(database: Database, org_id: uuid.UUID) -> None:
    """Nothing was turned on and nothing written beyond the installs."""
    assert await active(database, org_id) == []
    assert {entry.type for entry in await entries(database, org_id)} == {"pack.install"}


async def test_a_rule_pack_without_an_approver_is_refused(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    unapproved = ("approved_by: approver@site", "")
    await install(database, first, load(tmp_path, SECTOR, unapproved, file=RULES))
    admin = await person(database, first, Role.ADMIN)
    verifier, runner = fakes.FakeVerifier(), fakes.FakeRunner("rules")
    checks = PackChecks(verifier=verifier, runners={"rules": runner})
    with pytest.raises(PackRulesNotApproved, match="Rule pack example-rules has no approver") as e:
        await activate(database, first, admin, SECTOR, checks=checks)
    assert (e.value.code, e.value.status) == ("pack_rules_not_approved", 409)
    assert verifier.asked == [] and runner.asked == []
    await refused(database, first)


async def test_rule_tests_with_no_runner_block_activation(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path, SECTOR))
    admin = await person(database, first, Role.ADMIN)
    with pytest.raises(PackTestsCannotRun, match="rule engine is built .WP-RL-01.") as caught:
        await activate(database, first, admin, SECTOR)
    assert (caught.value.code, caught.value.status) == ("pack_tests_cannot_run", 409)
    await refused(database, first)


@pytest.mark.parametrize(
    ("kind", "package"),
    [("calculators", "WP-CA-01"), ("documents", "WP-RD-01"), ("workflows", "WP-RT-03")],
)
async def test_another_tested_kind_needs_its_runner(
    orgs: Orgs, tmp_path: Path, kind: str, package: str
) -> None:
    database, first, _ = orgs
    contents = f"contents:\n  {kind}: {kind}/\nsignatures:"
    source = Path(shutil.copytree(FIXTURES / "packs" / DEPARTMENT, tmp_path / DEPARTMENT))
    (source / kind).mkdir()
    (source / kind / "notes.md").write_bytes(b"Made up.\n")
    manifest = source / "pack.yaml"
    manifest.write_bytes(manifest.read_bytes().replace(b"signatures:", contents.encode()))
    await install(database, first, load_pack(source))
    admin = await person(database, first, Role.ADMIN)
    with pytest.raises(PackTestsCannotRun, match=package):
        await activate(database, first, admin)
    await refused(database, first)
    assert (await activate(database, first, admin, checks=checking(kind))).ledger is not None
    assert (await entries(database, first))[-1].refs["tests"] == "1"


async def test_a_runner_that_gives_no_result_blocks_activation(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path, SECTOR))
    admin = await person(database, first, Role.ADMIN)
    runners = {"rules": fakes.FakeRunner("rules", silent=True)}
    checks = PackChecks(verifier=fakes.FakeVerifier(), runners=runners)
    with pytest.raises(PackTestsCannotRun, match="rule tests gave no result"):
        await activate(database, first, admin, SECTOR, checks=checks)
    await refused(database, first)


async def test_a_failing_test_is_refused(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path, SECTOR))
    admin = await person(database, first, Role.ADMIN)
    runners = {"rules": fakes.FakeRunner("rules", failing=(2,))}
    checks = PackChecks(verifier=fakes.FakeVerifier(), runners=runners)
    failure = "This pack fails 1 of its 2 tests: example-rules test 2."
    with pytest.raises(PackTestsFailed, match=failure) as caught:
        await activate(database, first, admin, SECTOR, checks=checks)
    assert (caught.value.code, caught.value.status) == ("pack_tests_failed", 409)
    await refused(database, first)


async def test_a_dependency_must_be_active_and_in_range(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 1.2.0"))
    await install(database, first, newer, load(tmp_path, SECTOR))
    admin = await person(database, first, Role.ADMIN)
    # Active in another organisation, which counts for nothing here.
    await install(database, second, load(tmp_path))
    await activate(database, second, await person(database, second, Role.ADMIN))
    needs = "Activate example-department >=0.2 <1.0 first."
    with pytest.raises(PackNeeds, match=needs) as caught:
        await activate(database, first, admin, SECTOR, checks=checking("rules"))
    assert (caught.value.code, caught.value.status) == ("pack_needs", 409)
    await refused(database, first)
    await activate(database, first, admin)  # 1.2.0, outside the range
    with pytest.raises(PackNeeds, match=needs):
        await activate(database, first, admin, SECTOR, checks=checking("rules"))
    assert await active(database, first) == [(DEPARTMENT, "1.2.0")]


async def retire(
    database: Database, org_id: uuid.UUID, by: uuid.UUID, pack_id: str = DEPARTMENT
) -> Changed:
    async with database.org_session(org_id) as session:
        return await retire_pack(session, pack_id, by=by)


async def test_retiring_turns_the_version_off_and_writes_its_entry(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    pack = load(tmp_path)
    await install(database, first, pack)
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    changed = await retire(database, first, admin)
    entry = (await entries(database, first))[-1]
    row = changed.version
    assert (row.version, row.active, row.activated_at, row.activated_by) == (
        "0.3.0",
        False,
        None,
        None,
    )
    assert changed.ledger == entry.seq and await active(database, first) == []
    assert (entry.type, entry.actor) == ("pack.retire", user_actor(admin))
    assert entry.refs == {"pack": DEPARTMENT, "pack_version": "0.3.0", "pack_sha256": pack.sha256}


async def test_retiring_is_refused_while_an_active_pack_needs_it(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    other = load(
        tmp_path,
        DEPARTMENT,
        ("id: example-department", "id: example-other"),
        ("locales:", "depends:\n  - { id: example-department, version: '>=0.2' }\nlocales:"),
    )
    await install(database, first, load(tmp_path), load(tmp_path, SECTOR), other)
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    await activate(database, first, admin, SECTOR, checks=checking("rules"))
    written = len(await entries(database, first))
    one = "example-sector needs it. Retire that first."
    with pytest.raises(PackNeededBy, match=one) as caught:
        await retire(database, first, admin)
    assert (caught.value.code, caught.value.status) == ("pack_needed_by", 409)
    assert len(await entries(database, first)) == written
    await activate(database, first, admin, "example-other")
    two = "example-other and example-sector need it. Retire those first."
    with pytest.raises(PackNeededBy, match=two):
        await retire(database, first, admin)
    assert (DEPARTMENT, "0.3.0") in await active(database, first)
    # A pack that needs it but is off holds nothing up.
    await retire(database, first, admin, SECTOR)
    await retire(database, first, admin, "example-other")
    assert (await retire(database, first, admin)).ledger is not None
    assert await active(database, first) == []


async def test_retiring_an_inactive_pack_writes_nothing(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.4.0"))
    await install(database, first, load(tmp_path), newer)
    changed = await retire(database, first, await person(database, first, Role.ADMIN))
    assert (changed.ledger, changed.version.version) == (None, "0.4.0")
    assert len(await entries(database, first)) == 2


async def test_retiring_an_inactive_pack_reads_no_version_number(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.4.0"))
    await install(database, first, newer, load(tmp_path))
    statement = update(PackVersion).where(PackVersion.version == "0.4.0")
    await run_sql(database, first, statement.values(version="tampered"))
    changed = await retire(database, first, await person(database, first, Role.ADMIN))
    # Nothing is turned off, so no column can refuse it: the answer is the one installed last.
    assert (changed.ledger, changed.version.version) == (None, "0.3.0")
    assert len(await entries(database, first)) == 2


async def test_a_retired_pack_activates_again_and_its_tests_run_again(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path), load(tmp_path, SECTOR))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    runner = fakes.FakeRunner("rules")
    checks = PackChecks(verifier=fakes.FakeVerifier(), runners={"rules": runner})
    await activate(database, first, admin, SECTOR, checks=checks)
    await retire(database, first, admin, SECTOR)
    assert (await activate(database, first, admin, SECTOR, checks=checks)).ledger is not None
    assert len(runner.asked) == 2


async def test_after_retiring_another_version_can_be_activated(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.4.0"))
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    await install(database, first, newer)
    assert (await retire(database, first, admin)).version.version == "0.3.0"
    await activate(database, first, admin)
    assert await active(database, first) == [(DEPARTMENT, "0.4.0")]


async def test_only_an_admin_or_a_pack_approver_retires(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    demoted = await person(database, first, Role.ADMIN)
    async with database.org_session(first) as session:
        users = {user.id: user for user in await session.scalars(select(User))}
        users[demoted].roles = [Role.VIEWER]
    for who in (demoted, await person(database, second, Role.ADMIN)):
        with pytest.raises(Forbidden, match="Admin or Pack Approver role"):
            await retire(database, first, who)
    assert await active(database, first) == [(DEPARTMENT, "0.3.0")]
    approver = await person(database, first, Role.PACK_APPROVER)
    assert (await retire(database, first, approver)).ledger is not None


async def test_a_pack_not_installed_cannot_be_retired(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    with pytest.raises(PackNotFound, match="That pack is not installed"):
        await retire(database, first, admin, SECTOR)
    with pytest.raises(PackNotFound):
        await retire(database, second, await person(database, second, Role.ADMIN))
    assert await active(database, first) == [(DEPARTMENT, "0.3.0")]


async def test_a_pack_altered_since_it_was_activated_can_still_be_retired(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    statement = update(PackVersionFile).where(PackVersionFile.path == "pack.yaml")
    await run_sql(database, first, statement.values(content=b"id: ["))
    await run_sql(database, first, update(PackVersion).values(version="tampered"))
    assert (await retire(database, first, admin)).ledger is not None
    assert await active(database, first) == []
    assert (await entries(database, first))[-1].refs["pack_version"] == "tampered"


async def test_the_active_packs_are_listed_by_id_without_reading_a_file(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, second = orgs
    department, sector = load(tmp_path), load(tmp_path, SECTOR)
    other = load(tmp_path, DEPARTMENT, ("id: example-department", "id: example-other"))
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.4.0"))
    # Installed out of id order, so the order of the rows is not the order of the list.
    await install(database, first, sector, other, department, newer)
    admin = await person(database, first, Role.ADMIN)
    async with database.org_session(first) as session:
        assert await active_packs(session) == []
    # The department is not at its newest version.
    await activate(database, first, admin, version="0.3.0")
    await activate(database, first, admin, SECTOR, checks=checking("rules"))
    await activate(database, first, admin, "example-other")
    statements: list[str] = []

    def seen(connection: object, cursor: object, statement: str, *rest: object) -> None:
        statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", seen)
    async with database.org_session(first) as session:
        packs = await active_packs(session)
    event.remove(database.engine.sync_engine, "before_cursor_execute", seen)
    assert statements and not any("pack_files" in statement for statement in statements)
    assert [pack.id for pack in packs] == [DEPARTMENT, "example-other", SECTOR]
    found = packs[-1]
    assert (found.version, found.sha256) == ("0.3.0", sector.sha256)
    assert found.manifest == {k: v for k, v in sector.manifest.items() if k != "signatures"}
    assert found.rule_packs == sector.rule_packs
    assert (found.subjects, found.roles) == (sector.subjects, sector.roles)
    assert [subject["id"] for subject in found.subjects] == [f"{SECTOR}/record"]
    assert [role["id"] for role in found.roles] == [f"{SECTOR}/preparer"]
    assert packs[0].version == "0.3.0" and packs[0].rule_packs == ()
    await retire(database, first, admin, SECTOR)
    async with database.org_session(first) as session:
        assert [pack.id for pack in await active_packs(session)] == [DEPARTMENT, "example-other"]
    async with database.org_session(second) as session:
        assert await active_packs(session) == []
