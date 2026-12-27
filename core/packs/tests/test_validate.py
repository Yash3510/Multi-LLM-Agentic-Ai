"""A pack is checked against the published schemas before anything uses it."""

import shutil
from pathlib import Path

import pytest

from fource.packs import PackInvalid, load_pack, pack_sha256
from fource.packs.validate import rule_pack_paths

PACKS = Path(__file__).parent / "fixtures" / "packs"


def copied(tmp_path: Path) -> Path:
    """A copy of example-sector, to change."""
    return Path(shutil.copytree(PACKS / "example-sector", tmp_path / "example-sector"))


def change(file: Path, old: str, new: str) -> None:
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def problems(root: Path) -> tuple[str, ...]:
    with pytest.raises(PackInvalid) as caught:
        load_pack(root)
    return caught.value.problems


def test_the_example_packs_load() -> None:
    department = load_pack(PACKS / "example-department")
    sector = load_pack(PACKS / "example-sector")
    assert department.manifest["id"] == "example-department"
    assert department.rule_packs == ()
    assert [rules["pack"] for rules in sector.rule_packs] == ["example-sector/example-rules"]
    assert sector.sha256 == pack_sha256(sector.manifest, sector.files)


def test_a_date_time_is_checked(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "pack.yaml", "2026-10-12T10:00:00Z", "yesterday")
    assert problems(root) == (
        "pack.yaml: signatures/author/signed_at: 'yesterday' is not a 'date-time'",
    )


def test_every_schema_problem_is_listed_with_its_file_and_place(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "pack.yaml", "kind: sector", "kind: industry")
    change(root / "pack.yaml", "summary:", "about:")
    change(root / "rules" / "example-rules.yaml", "NO DATA\ntests", "PASS\ntests")
    assert problems(root) == (
        "pack.yaml: manifest: Additional properties are not allowed ('about' was unexpected)",
        "pack.yaml: manifest: 'summary' is a required property",
        "pack.yaml: kind: 'industry' is not one of ['sector', 'cross']",
        "rules/example-rules.yaml: missing_reading: "
        "'PASS' is not one of ['NO DATA', 'REVIEW', 'FAIL']",
    )


def test_a_name_ending_in_a_line_break_is_refused(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "pack.yaml", "id: example-sector", r'id: "example-sector\n"')
    assert problems(root) == (
        r"pack.yaml: id: 'example-sector\n' does not match '^[a-z0-9]+(-[a-z0-9]+)*$'",
    )


def test_a_rule_pack_is_checked_whatever_its_ending(tmp_path: Path) -> None:
    root = copied(tmp_path)
    for name in ("other.json", "other.yml"):
        (root / "rules" / name).write_text("[]\n", encoding="utf-8")
    assert problems(root) == (
        "rules/other.json: rule pack: [] is not of type 'object'",
        "rules/other.yml: rule pack: [] is not of type 'object'",
    )


def test_a_mistake_inside_a_rule_is_reported_where_it_is(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "rules" / "example-rules.yaml", "verdict: PASS", "verdict: PAS")
    assert problems(root) == (
        "rules/example-rules.yaml: rules/0/bands/0/verdict: "
        "'PAS' is not one of ['PASS', 'REVIEW', 'FAIL']",
    )


def test_a_rule_of_no_known_type_is_reported_as_a_whole(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "rules" / "example-rules.yaml", "type: band", "type: guess")
    (problem,) = problems(root)
    assert problem.startswith("rules/example-rules.yaml: rules/0: {'id': 'R1'")


def test_a_label_with_a_type_key_is_not_taken_for_a_rule(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "pack.yaml", "label: Record", "label: { type: 5 }")
    assert problems(root) == (
        "pack.yaml: subjects/0/label: {'type': 5} is not valid under any of the given schemas",
    )


def test_the_rules_folder_is_the_one_contents_names(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "pack.yaml", "rules: rules/", "rules: my-rules/\n  vocabulary: vocabulary/")
    (root / "rules").rename(root / "my-rules")
    (root / "vocabulary").mkdir()
    (root / "my-rules" / "README.md").write_text("About these rules.\n", encoding="utf-8")
    (root / "vocabulary" / "words.json").write_text("[]\n", encoding="utf-8")
    pack = load_pack(root)
    assert [rules["pack"] for rules in pack.rule_packs] == ["example-sector/example-rules"]
    assert "my-rules/README.md" in [file.path for file in pack.files]
    (root / "my-rules" / "other.json").write_text("[]\n", encoding="utf-8")
    assert problems(root) == ("my-rules/other.json: rule pack: [] is not of type 'object'",)


def test_rule_packs_are_picked_in_path_order() -> None:
    paths = ["rules/b.yaml", "rules/README.md", "vocabulary/c.yaml", "rules/a.yaml"]
    assert rule_pack_paths(paths, {"rules": "rules/"}) == ["rules/a.yaml", "rules/b.yaml"]
