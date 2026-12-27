import subprocess
from pathlib import Path

import pytest

import repo_check


def flagged(problems: list[str], path: str) -> bool:
    return any(problem.startswith(f"{path}:") for problem in problems)


GOOD_PACKAGE = [
    "core/rules/pyproject.toml",
    "core/rules/README.md",
    "core/rules/src/fource/rules/__init__.py",
    "core/rules/src/fource/rules/_internal/band_lookup.py",
    "core/rules/tests/test_engine.py",
]


def test_good_layout_passes() -> None:
    paths = [
        "README.md",
        "justfile",
        ".github/workflows/ci.yml",
        ".github/ISSUE_TEMPLATE/work-package.md",
        ".obsidian/app.json",
        "docs/architecture/rule-engine.md",
        "docs/log/2026/10/2026-10-12-wp-f-12-repo-check.md",
        "docs/history/2026-10-12-owned-skeleton.md",
        "deploy/third-party/minio/LICENSE",
        "packs/sector/industrial-energy/pack.yaml",
        "packs/sector/industrial-energy/rules/sop-mec-014.json",
        "core/rules/AGENTS.md",
        "docs/architecture/renewal.md",  # "new" inside a word is fine
        *GOOD_PACKAGE,
    ]
    assert repo_check.check_paths(paths) == []


def test_root_holds_only_the_listed_entries() -> None:
    problems = repo_check.check_paths(["README.md", "notes.txt", "scripts/run.sh"])
    assert flagged(problems, "notes.txt")
    assert flagged(problems, "scripts/run.sh")
    assert not flagged(problems, "README.md")


def test_the_secrets_scan_ignore_file_sits_at_the_root() -> None:
    # gitleaks reads .gitleaksignore from the root; it holds one approved finding (ADR-0047).
    assert repo_check.check_paths([".gitleaksignore"]) == []


def test_github_and_obsidian_hold_only_shared_files() -> None:
    problems = repo_check.check_paths(
        [
            ".github/dependabot.yml",
            ".github/copilot-instructions.md",
            ".obsidian/core-plugins.json",
            ".obsidian/workspace.json",
        ]
    )
    assert flagged(problems, ".github/copilot-instructions.md")
    assert flagged(problems, ".obsidian/workspace.json")
    assert len(problems) == 2


def test_hidden_files_below_the_root_are_rejected() -> None:
    problems = repo_check.check_paths(
        ["core/rules/.cursorrules", "docs/.agent/rules.md", *GOOD_PACKAGE]
    )
    assert flagged(problems, "core/rules/.cursorrules")
    assert flagged(problems, "docs/.agent/rules.md")


def test_only_known_uppercase_names_are_allowed() -> None:
    problems = repo_check.check_paths(
        ["core/rules/GEMINI.md", "docs/Rule-Engine.md", "docs/README.md", *GOOD_PACKAGE]
    )
    assert flagged(problems, "core/rules/GEMINI.md")
    assert flagged(problems, "docs/Rule-Engine.md")
    assert not flagged(problems, "docs/README.md")


def test_naming_conventions() -> None:
    problems = repo_check.check_paths(
        [
            "packs/cross/Finance_Expenses/pack.yaml",
            "core/rules/src/fource/rules/RuleEngine.py",
            "deploy/config/grafana/Overview.json",
            *GOOD_PACKAGE,
        ]
    )
    assert flagged(problems, "packs/cross/Finance_Expenses/pack.yaml")
    assert flagged(problems, "core/rules/src/fource/rules/RuleEngine.py")
    assert flagged(problems, "deploy/config/grafana/Overview.json")
    assert len(problems) == 3


def test_banned_words_and_spaces() -> None:
    problems = repo_check.check_paths(
        [
            "docs/architecture/rules-final.md",
            "packs/sector/old/pack.yaml",
            "docs/my page.md",
            "deploy/compose/core-v2.yml",
            "docs/research/test2.md",
        ]
    )
    for path in (
        "docs/architecture/rules-final.md",
        "packs/sector/old/pack.yaml",
        "docs/my page.md",
        "deploy/compose/core-v2.yml",
        "docs/research/test2.md",
    ):
        assert flagged(problems, path)


def test_dates_only_in_dated_folders() -> None:
    problems = repo_check.check_paths(
        ["docs/research/2026-10-12-notes.md", "docs/assurance/2026-10-12/core.md"]
    )
    assert flagged(problems, "docs/research/2026-10-12-notes.md")
    assert not flagged(problems, "docs/assurance/2026-10-12/core.md")


def test_every_package_has_a_readme_and_tests() -> None:
    problems = repo_check.check_paths(
        [*GOOD_PACKAGE, "core/calc/pyproject.toml", "core/calc/src/fource/calc/__init__.py"]
    )
    assert any("core/calc" in p and "README.md" in p for p in problems)
    assert any("core/calc" in p and "tests" in p for p in problems)
    assert not any(p.startswith("core/rules") for p in problems)


def test_only_uv_dependency_files() -> None:
    problems = repo_check.check_paths(
        [*GOOD_PACKAGE, "core/rules/requirements-dev.txt", "core/rules/Pipfile"]
    )
    assert flagged(problems, "core/rules/requirements-dev.txt")
    assert flagged(problems, "core/rules/Pipfile")


def test_contents_never_tell_anyone_to_use_pip() -> None:
    install = "pip" + " install"  # split so this file doesn't trip the check it tests
    problems = repo_check.check_contents(
        {"deploy/compose/core.yml": f"command: {install} fource", "README.md": "uv sync"}
    )
    assert flagged(problems, "deploy/compose/core.yml")
    assert not flagged(problems, "README.md")


def test_todos_carry_an_issue_number() -> None:
    marker = "TO" + "DO"
    problems = repo_check.check_contents(
        {
            "core/rules/src/fource/rules/engine.py": f"# {marker}: handle units\n",
            "core/calc/src/fource/calc/engine.py": f"# {marker}(#12): handle units\n",
        }
    )
    assert flagged(problems, "core/rules/src/fource/rules/engine.py")
    assert not flagged(problems, "core/calc/src/fource/calc/engine.py")


def test_files_over_one_megabyte_must_be_in_lfs() -> None:
    problems = repo_check.check_sizes(
        {"packs/sector/x/demo/report.pdf": 2_000_000, "docs/README.md": 4_000}
    )
    assert flagged(problems, "packs/sector/x/demo/report.pdf")
    assert len(problems) == 1


MANIFEST = """\
id: example-sector
title: Example Sector
version: 0.1.0
kind: sector
risk_tier: 3
summary: An example.
locales: [en-IN]
"""


def test_every_pack_manifest_validates() -> None:
    good = {"packs/sector/example-sector/pack.yaml": MANIFEST.encode()}
    assert repo_check.check_packs(good) == []
    bad = {
        "packs/sector/example-sector/pack.yaml": MANIFEST.replace(
            "risk_tier: 3", "risk_tier: 9"
        ).encode()
    }
    problems = repo_check.check_packs(bad)
    assert problems and problems[0].startswith("packs/sector/example-sector/pack.yaml:")


def test_a_pack_lives_under_its_own_id_and_kind() -> None:
    misplaced = {"packs/cross/other-name/pack.yaml": MANIFEST.encode()}
    problems = repo_check.check_packs(misplaced)
    assert any("other-name" in p for p in problems)
    assert any("cross" in p for p in problems)


def test_a_pack_folder_needs_a_manifest() -> None:
    problems = repo_check.check_paths(["packs/sector/example-sector/README.md"])
    assert problems == ["packs/sector/example-sector: pack has no pack.yaml"]


def test_commit_subjects_are_conventional() -> None:
    assert repo_check.check_subject("feat(rules): add authority rule type") == []
    assert repo_check.check_subject("docs: add AGENTS.md") == []
    assert repo_check.check_subject("fix(industrial-energy): correct seal leak band") == []
    assert repo_check.check_subject("Added stuff") != []
    assert repo_check.check_subject("feat(rules):missing space") != []
    assert repo_check.check_subject("feature(rules): unknown type") != []


def test_formatting_only_commits_may_use_the_style_type() -> None:
    assert repo_check.check_subject("style(web): format the details mapper") == []
    assert repo_check.check_subject("styles(web): unknown type") != []


def test_git_default_revert_subjects_are_accepted() -> None:
    assert repo_check.check_subject('Revert "feat(rules): add authority rule type"') == []


def test_todos_in_build_files_and_scripts_need_an_issue_too() -> None:
    marker = "TO" + "DO"
    problems = repo_check.check_contents(
        {
            "deploy/config/minio/minio.dockerfile": f"# {marker}: pin the base image\n",
            "justfile": f"# {marker}: add release\n",
            "deploy/installer/windows/setup.ps1": f"# {marker}: sign it\n",
        }
    )
    assert len(problems) == 3


def test_database_migrations_keep_their_numbered_names() -> None:
    migration = "core/domain/src/fource/domain/migrations/versions/0007_add_cases_table.py"
    assert not any(p.startswith(f"{migration}:") for p in repo_check.check_paths([migration]))


def test_pack_signature_times_must_be_real_timestamps() -> None:
    signed = MANIFEST + 'signatures:\n  author: { key: "k", signed_at: "last tuesday" }\n'
    path = "packs/sector/example-sector/pack.yaml"
    problems = repo_check.check_packs({path: signed.encode()})
    assert problems and "signed_at" in problems[0]
    valid = MANIFEST + 'signatures:\n  author: { key: "k", signed_at: "2026-10-12T10:00:00Z" }\n'
    assert repo_check.check_packs({path: valid.encode()}) == []


def test_an_unquoted_time_is_text_as_the_pack_loader_reads_it() -> None:
    signed = MANIFEST + "signatures:\n  author: { key: k, signed_at: 2026-10-12T10:00:00Z }\n"
    assert repo_check.check_packs({"packs/sector/example-sector/pack.yaml": signed.encode()}) == []


@pytest.mark.parametrize(
    ("added", "problem"),
    [
        ("subjects:\n  - &one { id: record, label: Record }\n", "anchors and aliases"),
        ("roles:\n  - { id: lead, label: Lead, core_role: Wizard }\n", "not a core role"),
    ],
)
def test_the_repo_check_refuses_what_the_pack_loader_refuses(added: str, problem: str) -> None:
    path = "packs/sector/example-sector/pack.yaml"
    (found,) = repo_check.check_packs({path: (MANIFEST + added).encode()})
    assert found.startswith(f"{path}: ") and problem in found


def git(repo: Path, *args: str) -> str:
    # Signing is switched off so a developer's global commit.gpgsign can't prompt or fail.
    command = ["git", "-c", "commit.gpgsign=false", "-C", str(repo), *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def test_only_files_git_would_commit_are_checked(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    (tmp_path / "README.md").write_text("# x\n")
    git(tmp_path, "add", "README.md")
    (tmp_path / ".DS_Store").write_text("finder junk")
    (tmp_path / ".idea").mkdir()
    (tmp_path / ".idea" / "workspace.xml").write_text("<project/>")
    assert list(repo_check.tracked_sizes(tmp_path)) == ["README.md"]


def test_empty_and_whitespace_only_commits_are_rejected(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "dev@example.com")
    git(tmp_path, "config", "user.name", "Dev")
    (tmp_path / "a.txt").write_text("one\n")
    git(tmp_path, "add", "a.txt")
    git(tmp_path, "commit", "-q", "-m", "chore: start")
    base = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "chore: nothing")
    (tmp_path / "a.txt").write_text("one   \n")
    git(tmp_path, "commit", "-q", "-am", "chore: spaces")
    (tmp_path / "a.txt").write_text("two\n")
    git(tmp_path, "commit", "-q", "-am", "feat: real change")
    (tmp_path / "loop.py").write_text("for x in y:\n    f(x)\n    return x\n")
    git(tmp_path, "add", "loop.py")
    git(tmp_path, "commit", "-q", "-m", "feat: add the loop")
    (tmp_path / "loop.py").write_text("for x in y:\n    f(x)\nreturn x\n")
    git(tmp_path, "commit", "-q", "-am", "fix: return after the loop")

    problems = repo_check.check_commits(f"{base}..HEAD", tmp_path)
    assert any("chore: nothing" in p and "empty" in p for p in problems)
    assert any("chore: spaces" in p and "whitespace" in p for p in problems)
    assert not any("feat: real change" in p for p in problems)
    # Indentation is meaning in Python and YAML, so changing it is never "whitespace only".
    assert not any("return after the loop" in p for p in problems)


WEB = "apps/web"
WEB_BASE = [f"{WEB}/README.md", f"{WEB}/src/lib/format.test.ts"]


def test_svelte_components_are_pascal_case_and_routes_keep_sveltekit_names() -> None:
    good = [
        f"{WEB}/src/lib/ui/components/StatusMark.svelte",
        f"{WEB}/src/lib/ui/components/FieldHarness.test.svelte",
        f"{WEB}/src/lib/ui/components/StatusMark.test.ts",
        f"{WEB}/src/routes/+page.svelte",
        f"{WEB}/src/routes/+layout.ts",
        f"{WEB}/src/routes/ui/+layout.svelte",
        f"{WEB}/src/routes/api/+server.ts",
        "tools/design-lint/fixtures/good/Clean.svelte",
    ]
    assert repo_check.check_paths([*WEB_BASE, *good]) == []
    bad = [
        f"{WEB}/src/lib/ui/components/statusMark.svelte",
        f"{WEB}/src/lib/ui/components/Status_Mark.svelte",
        f"{WEB}/src/lib/ui/Format.ts",
        f"{WEB}/src/routes/+weird.svelte",
        "core/rules/src/fource/rules/Panel.svelte.py",
    ]
    problems = repo_check.check_paths([*WEB_BASE, *bad])
    for path in bad:
        assert flagged(problems, path), path


def test_route_parameter_folders_are_allowed_only_under_web_routes() -> None:
    good = [
        f"{WEB}/src/routes/chat/[id]/+page.svelte",
        f"{WEB}/src/routes/runs/[runId]/audit/+page.svelte",
    ]
    assert repo_check.check_paths([*WEB_BASE, *good]) == []
    bad = [
        f"{WEB}/src/lib/[id]/thing.ts",
        f"{WEB}/src/routes/[run id]/+page.svelte",
        f"{WEB}/src/routes/[...rest]/+page.svelte",
        "docs/[id]/notes.md",
    ]
    problems = repo_check.check_paths([*WEB_BASE, *bad])
    for path in bad:
        assert flagged(problems, path), path


def test_the_web_app_may_keep_its_formatter_config_and_message_project() -> None:
    allowed = [
        f"{WEB}/.prettierrc",
        f"{WEB}/.prettierignore",
        f"{WEB}/project.inlang/settings.json",
    ]
    assert repo_check.check_paths([*WEB_BASE, *allowed]) == []
    problems = repo_check.check_paths(
        [
            *WEB_BASE,
            f"{WEB}/.cursorrules",
            "core/rules/.prettierrc",
            "core/rules/project.inlang/x.json",
        ]
    )
    assert flagged(problems, f"{WEB}/.cursorrules")
    assert flagged(problems, "core/rules/.prettierrc")
    assert flagged(problems, "core/rules/project.inlang/x.json")


def test_colocated_and_browser_tests_count_for_the_web_app() -> None:
    assert not any(
        "has no tests" in p
        for p in repo_check.check_paths([f"{WEB}/README.md", f"{WEB}/src/lib/ui/Icon.test.ts"])
    )
    assert not any(
        "has no tests" in p
        for p in repo_check.check_paths([f"{WEB}/README.md", f"{WEB}/e2e/ui.spec.ts"])
    )
    assert any(
        "has no tests" in p
        for p in repo_check.check_paths([f"{WEB}/README.md", f"{WEB}/src/app.html"])
    )


def test_a_manifest_that_is_not_utf_8_is_a_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    git(tmp_path, "init", "-q")
    pack = tmp_path / "packs" / "sector" / "example-sector"
    pack.mkdir(parents=True)
    (pack / "pack.yaml").write_bytes(MANIFEST.replace("An ex", "An \xe9x").encode("latin-1"))
    git(tmp_path, "add", "packs")
    monkeypatch.chdir(tmp_path)
    assert repo_check.main([]) == 1
    assert "packs/sector/example-sector/pack.yaml: is not UTF-8" in capsys.readouterr().out
