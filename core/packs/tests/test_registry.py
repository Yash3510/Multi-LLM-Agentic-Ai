"""The registry's reads: one summary per pack and one pack in full, per organisation."""

import shutil
import uuid
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path

import pytest
from sqlalchemy import event, select, update

from fource.common import new_id
from fource.db import Database
from fource.packs import (
    LoadedPack,
    PackDetail,
    PackNotFound,
    PackSummary,
    PackVersion,
    install_pack,
    installed_versions,
    list_packs,
    load_pack,
    pack_detail,
)

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
FIXTURES = Path(__file__).parent / "fixtures"
PACKS = FIXTURES / "packs"
DEPARTMENT, SECTOR = "example-department", "example-sector"
OLDER = ("version: 0.3.0", "version: 0.9.0")
NEWER = ("version: 0.3.0", "version: 0.10.0")
# Each line of the signature blocks becomes a comment.
UNSIGNED = (("signatures:", "#"), ("  author:", "#"), ("  approver:", "#"))


def load(
    tmp_path: Path, name: str, *changes: tuple[str, str], files: Mapping[str, str] | None = None
) -> LoadedPack:
    """A copy of an example pack, with text changed in its `pack.yaml` and files written."""
    root = Path(shutil.copytree(PACKS / name, tmp_path / str(new_id()) / name))
    manifest = root / "pack.yaml"
    text = manifest.read_bytes().decode()
    for old, new in changes:
        assert old in text
        text = text.replace(old, new)
    manifest.write_bytes(text.encode())
    for path, content in (files or {}).items():
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_bytes(content.encode())
    return load_pack(root)


async def install(database: Database, org_id: uuid.UUID, *packs: LoadedPack) -> None:
    for pack in packs:
        async with database.org_session(org_id) as session:
            await install_pack(session, pack, by=None)


async def activate(database: Database, org_id: uuid.UUID, pack_id: str, version: str) -> None:
    """Sets the flag on the row itself: these reads don't ask what activation checked."""
    async with database.org_session(org_id) as session:
        found = await session.scalars(
            select(PackVersion).where(
                PackVersion.pack_id == pack_id, PackVersion.version == version
            )
        )
        found.one().active = True


async def listed(database: Database, org_id: uuid.UUID) -> list[PackSummary]:
    async with database.org_session(org_id) as session:
        return await list_packs(session)


async def detailed(database: Database, org_id: uuid.UUID, pack_id: str) -> PackDetail:
    async with database.org_session(org_id) as session:
        return await pack_detail(session, pack_id)


async def test_one_summary_per_pack_by_id_with_the_newest_version(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    await install(
        database,
        first,
        load(tmp_path, SECTOR),
        load(tmp_path, DEPARTMENT, NEWER),
        load(tmp_path, DEPARTMENT, OLDER),
    )
    found = await listed(database, first)
    assert [(p.id, p.version, p.active, p.versions_installed) for p in found] == [
        (DEPARTMENT, "0.10.0", False, 2),
        (SECTOR, "0.3.0", False, 1),
    ]


async def test_the_active_version_is_the_one_described(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    renamed = ("title: Example Department", "title: Example Office")
    await install(
        database,
        first,
        load(tmp_path, DEPARTMENT, OLDER),
        load(tmp_path, DEPARTMENT, NEWER, renamed),
    )
    await activate(database, first, DEPARTMENT, "0.9.0")
    [found] = await listed(database, first)
    assert (found.version, found.title, found.active, found.versions_installed) == (
        "0.9.0",
        "Example Department",
        True,
        2,
    )


async def test_a_summary_says_what_its_version_declares(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path, SECTOR))
    [found] = await listed(database, first)
    assert asdict(found) == {
        "id": SECTOR,
        "title": "Example Sector",
        "summary": "Decisions about example records against an example rulebook.",
        "kind": "sector",
        "risk_tier": 2,
        "version": "0.3.0",
        "active": False,
        "versions_installed": 1,
        "depends": ({"id": DEPARTMENT, "version": ">=0.2 <1.0"},),
        "locale": "en-IN",
        "subjects": ({"id": f"{SECTOR}/record", "label": "Record"},),
        "roles": ({"id": f"{SECTOR}/preparer", "label": "Preparer", "core_role": "Author"},),
        "signatures": {
            "author": {"key": "ed25519:example-author", "signed_at": "2026-10-12T10:00:00Z"},
            "approver": {"key": "ed25519:example-approver", "signed_at": "2026-10-12T11:00:00Z"},
        },
        "verified": False,
        "tests": {"total": 2, "state": "not_run"},
    }
    await activate(database, first, SECTOR, "0.3.0")
    [active] = await listed(database, first)
    # Activation needs every test to pass, so an active version's have.
    assert (active.tests.total, active.tests.state) == (2, "passed")


async def test_a_label_is_in_the_packs_first_locale(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    pack = load(
        tmp_path,
        DEPARTMENT,
        ("locales: [en-IN]", "locales: [hi-IN, en-IN]"),
        ("label: Record", "label: { en-IN: Record, hi-IN: Abhilekh }"),
        # Nothing in the first locale, so the first label given.
        ("label: Preparer", "label: { en-IN: Preparer }"),
    )
    await install(database, first, pack)
    [found] = await listed(database, first)
    assert (found.locale, found.subjects[0].label, found.roles[0].label) == (
        "hi-IN",
        "Abhilekh",
        "Preparer",
    )


async def test_signatures_are_those_in_the_column(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    unsigned = load(tmp_path, DEPARTMENT, *UNSIGNED)
    author_only = load(tmp_path, SECTOR, ("  approver:", "  # "))
    await install(database, first, unsigned, author_only, load(tmp_path, SECTOR))
    department, sector = await listed(database, first)
    assert (department.signatures.author, department.signatures.approver) == (None, None)
    # The stored files are still the author's copy: only the column has the approver's block.
    assert sector.signatures.approver is not None
    assert sector.signatures.approver.key == "ed25519:example-approver"


@pytest.mark.parametrize(
    ("kind", "folder", "has_a_file", "state"),
    [
        ("calculators", "calculators", True, "not_run"),
        ("documents", "documents", True, "not_run"),
        ("workflows", "workflows", True, "not_run"),
        ("vocabulary", "vocabulary", True, "none"),
        ("calculators", "calculators", False, "none"),
        # A kind's folder is the one `contents` names, which need not be the kind's own name.
        ("calculators", "sums", True, "not_run"),
    ],
)
async def test_a_kind_with_tests_to_run_needs_a_runner(
    orgs: Orgs, tmp_path: Path, kind: str, folder: str, has_a_file: bool, state: str
) -> None:
    database, first, _ = orgs
    pack = load(
        tmp_path,
        DEPARTMENT,
        ("signatures:", f"contents:\n  {kind}: {folder}/\nsignatures:"),
        files={f"{folder}/notes.md": "Made up.\n"} if has_a_file else None,
    )
    await install(database, first, pack)
    [found] = await listed(database, first)
    # Only rule packs have tests that can be counted before a runner exists.
    assert (found.tests.total, found.tests.state) == (0, state)


async def test_another_organisation_lists_nothing(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path, DEPARTMENT))
    assert await listed(database, second) == []


async def test_detail_adds_what_the_list_leaves_out(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    # Every rule type there is. JSON reads as YAML too, so it can stand in the YAML file.
    rules = (FIXTURES / "rule-pack.json").read_bytes().decode()
    pack = load(
        tmp_path,
        SECTOR,
        ("locales: [en-IN]", "locales: [en-IN]\nmin_profile: workstation-24gb"),
        files={"rules/example-rules.yaml": rules},
    )
    await install(database, first, pack)
    found = await detailed(database, first, SECTOR)
    [summary] = await listed(database, first)
    full = asdict(found)
    assert {key: full[key] for key in asdict(summary)} == asdict(summary)
    assert (found.locales, found.min_profile, found.sha256) == (
        ("en-IN",),
        "workstation-24gb",
        pack.sha256,
    )
    [rule_pack] = full["rule_packs"]
    listed_rules = rule_pack.pop("rules")
    assert rule_pack == {
        "id": f"{SECTOR}/example-rules",
        "title": "Example rule pack",
        "effective_from": "2026-10-01",
        "approved": True,
        "missing_reading": "NO DATA",
        "tests": 2,
    }
    assert [(r["id"], r["type"], r["parameter"], r["clauses"]) for r in listed_rules] == [
        ("R1", "band", "length", ("1.1", "1.2", "1.3")),
        ("R2", "expression", "length", ("2.1",)),
        ("R3", "enum", "grade", ("3.1", "3.2", "3.3")),
        ("R4", "presence", "signature", ("4.1",)),
        ("R5", "date", "valid_until", ("5.1",)),
        ("R6", "authority", "amount", ("6.1", "6.2", "6.3")),
    ]


async def test_a_rule_pack_nobody_approved_says_so(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    rules = (PACKS / SECTOR / "rules" / "example-rules.yaml").read_bytes().decode()
    unapproved = {"rules/example-rules.yaml": rules.replace("approved_by: approver@site", "")}
    await install(database, first, load(tmp_path, SECTOR, files=unapproved))
    found = await detailed(database, first, SECTOR)
    assert [rule_pack.approved for rule_pack in found.rule_packs] == [False]
    assert found.min_profile is None


async def test_versions_are_newest_first_with_their_entries(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    older, newer = load(tmp_path, DEPARTMENT, OLDER), load(tmp_path, DEPARTMENT, NEWER)
    await install(database, first, older, newer)
    await activate(database, first, DEPARTMENT, "0.9.0")
    async with database.org_session(first) as session:
        old_row, new_row = await installed_versions(session)
    found = await detailed(database, first, DEPARTMENT)
    assert (found.version, found.sha256) == ("0.9.0", older.sha256)
    assert old_row.install_seq is not None and new_row.install_seq is not None
    assert [asdict(version) for version in found.versions] == [
        {
            "version": "0.10.0",
            "sha256": newer.sha256,
            "installed_at": new_row.created_at,
            "ledger": new_row.install_seq,
            "active": False,
        },
        {
            "version": "0.9.0",
            "sha256": older.sha256,
            "installed_at": old_row.created_at,
            "ledger": old_row.install_seq,
            "active": True,
        },
    ]


async def test_a_version_column_that_is_no_number_is_still_listed_as_the_oldest(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.4.0"))
    await install(database, first, load(tmp_path, DEPARTMENT), newer)
    async with database.org_session(first) as session:
        statement = update(PackVersion).where(PackVersion.version == "0.4.0")
        await session.execute(statement.values(version="tampered"))
    [found] = await listed(database, first)
    assert (found.version, found.versions_installed) == ("0.3.0", 2)
    detail = await detailed(database, first, DEPARTMENT)
    assert [each.version for each in detail.versions] == ["0.3.0", "tampered"]
    async with database.org_session(first) as session:
        rows = await installed_versions(session)
    assert [row.version for row in rows] == ["tampered", "0.3.0"]


async def test_a_pack_not_installed_here_is_not_found(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path, DEPARTMENT))
    for org_id, pack_id in ((second, DEPARTMENT), (first, SECTOR)):
        with pytest.raises(PackNotFound, match="That pack is not installed") as caught:
            await detailed(database, org_id, pack_id)
        assert (caught.value.code, caught.value.status) == ("pack_not_found", 404)


async def test_the_reads_load_no_file_bytes(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    pack = load(
        tmp_path,
        DEPARTMENT,
        ("signatures:", "contents:\n  calculators: calculators/\nsignatures:"),
        files={"calculators/notes.md": "Made up.\n"},
    )
    await install(database, first, pack)
    statements: list[str] = []

    def seen(connection: object, cursor: object, statement: str, *rest: object) -> None:
        statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", seen)
    await listed(database, first)
    await detailed(database, first, DEPARTMENT)
    assert any("pack_files.path" in statement for statement in statements)
    assert not any("pack_files.content" in statement for statement in statements)
