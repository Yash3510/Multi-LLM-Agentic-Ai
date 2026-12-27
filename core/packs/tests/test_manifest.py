"""What the pack schema can't say about a manifest is checked too."""

import json
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from fource.packs import PackInvalid, load_pack, manifest_problems

WritePack = Callable[[Path, Mapping[str, str | bytes]], Path]

MANIFEST: dict[str, object] = {
    "id": "example-sector",
    "title": "Example Sector",
    "version": "0.3.0",
    "kind": "sector",
    "risk_tier": 2,
    "summary": "An example.",
    "locales": ["en-IN"],
}
RECORD = {"id": "record", "label": "Record"}
PREPARER = {"id": "preparer", "label": "Preparer", "core_role": "Author"}
SIGNED = {"key": "ed25519:example-author", "signed_at": "2026-10-12T10:00:00Z"}


@pytest.mark.parametrize(
    ("changed", "problem"),
    [
        (
            {"code": [{"path": "sums.py", "purpose": "Adds the totals."}]},
            "code: This pack carries code, which can't run until signing and the sandbox are "
            "built (WP-PK-03, WP-SB-01).",
        ),
        (
            {"roles": [PREPARER | {"core_role": "Wizard"}]},
            "roles/0/core_role: 'Wizard' is not a core role: Admin, Author, Reviewer, Viewer, "
            "Auditor, Pack Author, Pack Approver, Skill Approver",
        ),
        ({"subjects": [RECORD, RECORD]}, "subjects/1/id: 'record' is used twice"),
        ({"roles": [PREPARER, PREPARER]}, "roles/1/id: 'preparer' is used twice"),
        (
            {"depends": [{"id": "example-department", "version": "~1.0"}]},
            "depends/0/version: '~1.0' is not a version range such as \">=0.2 <1.0\"",
        ),
        (
            {"depends": [{"id": "example-sector", "version": ">=0.1"}]},
            "depends/0/id: a pack can't depend on itself",
        ),
        (
            {"signatures": {"author": SIGNED | {"key": "ed25519:a\n"}}},
            "signatures/author/key: must be printable text of at most 1000 characters",
        ),
        (
            {"signatures": {"author": SIGNED, "approver": SIGNED | {"key": "k" * 1001}}},
            "signatures/approver/key: must be printable text of at most 1000 characters",
        ),
        ({"id": "a" * 65}, "id: is longer than 64 characters"),
        ({"version": "1.0." + "1" * 29}, "version: is longer than 32 characters"),
        (
            {"contents": {"rules": "shared/", "policies": "shared/"}},
            "contents/policies: names the same folder as rules",
        ),
    ],
)
def test_what_the_schema_cannot_say_is_a_problem(
    tmp_path: Path, write_pack: WritePack, changed: dict[str, object], problem: str
) -> None:
    manifest = MANIFEST | changed
    assert manifest_problems(manifest) == [problem]
    with pytest.raises(PackInvalid) as caught:
        load_pack(write_pack(tmp_path, {"pack.yaml": json.dumps(manifest)}))
    assert caught.value.problems == (f"pack.yaml: {problem}",)


def test_the_longest_names_and_an_empty_code_list_pass() -> None:
    longest: dict[str, object] = {"id": "a" * 64, "version": "1.0." + "1" * 28, "code": []}
    longest["signatures"] = {"author": SIGNED | {"key": "k" * 1000}}
    assert manifest_problems(MANIFEST | longest) == []


def test_a_wrong_type_is_left_to_the_schema() -> None:
    assert manifest_problems(MANIFEST | {"roles": 5}) == ["roles: 5 is not of type 'array'"]
