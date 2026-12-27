"""A pack is checked against the published schemas before anything uses it."""

import shutil
from pathlib import Path

import pytest

from fource.packs import PackInvalid, PackUnreadable, load_pack, pack_sha256
from fource.packs.validate import rule_pack_paths

PACKS = Path(__file__).parent / "fixtures" / "packs"
RULES = "rules/example-rules.yaml"
# One line each, added after the one rule of example-rules.
DATE_RULE = (
    "  - {{ id: {}, parameter: length, type: date, compare: before, reference: {}, "
    'pass: {{ verdict: PASS, clause: "2" }}, fail: {{ verdict: FAIL, clause: "2" }} }}\n'
)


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
    paths = [
        "rules/b.yaml",
        "rules/README.md",
        "vocabulary/c.yaml",
        "rules/old/d.yaml",
        "rules/a.yaml",
    ]
    assert rule_pack_paths(paths, {"rules": "rules/"}) == ["rules/a.yaml", "rules/b.yaml"]


def date_rules(*rules: tuple[str, str]) -> str:
    """The text that adds these date rules, each an id and a reference."""
    return "".join(DATE_RULE.format(*rule) for rule in rules) + "missing_reading:"


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        (
            "pack: example-sector/",
            "pack: example-department/",
            "pack: 'example-department/example-rules' is in another pack's namespace: "
            "it must start with example-sector/",
        ),
        (
            "parameters:\n",
            "parameters:\n  - { id: length, label: Length }\n",
            "parameters/1/id: 'length' is used twice",
        ),
        ("missing_reading:", date_rules(("R1", "run_date")), "rules/1/id: 'R1' is used twice"),
        (
            "parameter: length",
            "parameter: width",
            "rules/0/parameter: 'width' is not a declared parameter",
        ),
        (
            "missing_reading:",
            date_rules(("R2", "run_date"), ("R3", "length"), ("R4", "issued")),
            "rules/3/reference: 'issued' is not run_date or a declared parameter",
        ),
        (
            "{ length: 18 }",
            "{ width: 18 }",
            "tests/0/readings: 'width' is not a declared parameter",
        ),
        ("{ R1: PASS }", "{ R9: PASS }", "tests/0/expect: 'R9' is not a rule of this rule pack"),
        ("2026-10-01", "2026-02-30", "effective_from: '2026-02-30' is not a date"),
    ],
)
def test_what_the_rule_pack_schema_cannot_say_is_a_problem(
    tmp_path: Path, old: str, new: str, problem: str
) -> None:
    root = copied(tmp_path)
    change(root / RULES, old, new)
    assert problems(root) == (f"{RULES}: {problem}",)


def test_a_rule_pack_is_in_a_file_named_by_its_id(tmp_path: Path) -> None:
    root = copied(tmp_path)
    (root / RULES).rename(root / "rules" / "other.yaml")
    assert problems(root) == (
        "rules/other.yaml: pack: the file of rule pack 'example-rules' must be named "
        "example-rules.yaml, .yml or .json",
    )


def test_a_rule_pack_id_is_used_once(tmp_path: Path) -> None:
    root = copied(tmp_path)
    shutil.copy(root / RULES, root / "rules" / "example-rules.yml")
    assert problems(root) == (
        "rules/example-rules.yml: pack: the rule pack id 'example-rules' is also in "
        "rules/example-rules.yaml",
    )


def test_a_pack_under_packs_sits_in_its_kind_and_id_folders(tmp_path: Path) -> None:
    source = PACKS / "example-sector"
    # Anywhere else the folder's name is the author's business.
    load_pack(Path(shutil.copytree(source, tmp_path / "anywhere")))
    load_pack(Path(shutil.copytree(source, tmp_path / "packs" / "sector" / "example-sector")))
    wrong = Path(shutil.copytree(source, tmp_path / "packs" / "cross" / "other"))
    assert problems(wrong) == (
        "pack.yaml: id: 'example-sector' must match its folder other",
        "pack.yaml: kind: 'sector' must match its folder cross",
    )


def test_every_data_file_is_parsed(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / "pack.yaml", "rules: rules/", "rules: rules/\n  vocabulary: vocabulary/")
    (root / "vocabulary").mkdir()
    (root / "vocabulary" / "words.yaml").write_text("a: 1\na: 2\n", encoding="utf-8")
    with pytest.raises(PackUnreadable) as caught:
        load_pack(root)
    assert caught.value.problems == ("vocabulary/words.yaml: line 2: duplicate key 'a'",)


def test_a_rule_pack_without_an_approver_still_loads(tmp_path: Path) -> None:
    root = copied(tmp_path)
    change(root / RULES, "approved_by: approver@site\n", "")
    assert "approved_by" not in load_pack(root).rule_packs[0]


def test_ids_are_namespaced_by_their_pack() -> None:
    for pack_id in ("example-department", "example-sector"):
        pack = load_pack(PACKS / pack_id)
        # The two packs declare the same local ids, and come out apart (the acceptance's clash).
        assert [subject["id"] for subject in pack.subjects] == [f"{pack_id}/record"]
        (role,) = pack.roles
        assert role == {"id": f"{pack_id}/preparer", "label": "Preparer", "core_role": "Author"}
