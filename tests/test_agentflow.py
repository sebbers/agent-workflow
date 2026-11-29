import subprocess
from pathlib import Path

import pytest

from agentflow import coverage, ownership, worktree
from agentflow.cli import main
from agentflow.git import added_lines, changed_files


def sh(cwd, *args):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


def write(root: Path, rel: str, text: str):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    sh(tmp_path, "git", "init", "-q", "-b", "main")
    sh(tmp_path, "git", "config", "user.email", "test@example.com")
    sh(tmp_path, "git", "config", "user.name", "test")
    write(tmp_path, "src/tax/rates.py", "def rate():\n    return 0\n")
    write(tmp_path, "web/checkout/page.ts", "export const x = 1;\n")
    write(tmp_path, "CHANGELOG.md", "# changes\n")
    sh(tmp_path, "git", "add", "-A")
    sh(tmp_path, "git", "commit", "-qm", "init")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def commit_in(path: Path, files: dict[str, str], msg="work"):
    for rel, text in files.items():
        write(path, rel, text)
    sh(path, "git", "add", "-A")
    sh(path, "git", "commit", "-qm", msg)


OWN = ownership.Ownership(
    agents={"tax-api": ["src/tax/**"], "checkout-ui": ["web/checkout/**"]},
    shared=["CHANGELOG.md"],
)


# --- worktrees ---------------------------------------------------------------

def test_worktree_lifecycle(repo):
    path = worktree.create("tax-api", base="main")
    assert path == repo / ".agent-worktrees" / "tax-api"
    assert (path / "src/tax/rates.py").exists()
    assert [a["name"] for a in worktree.list_agents()] == ["tax-api"]
    # the worktree directory never shows up as untracked in the main checkout
    status = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True).stdout
    assert ".agent-worktrees" not in status
    worktree.remove("tax-api", delete_branch=True)
    assert worktree.list_agents() == []


def test_worktree_refuses_bad_names_and_duplicates(repo):
    with pytest.raises(ValueError):
        worktree.create("../escape")
    worktree.create("a")
    with pytest.raises(FileExistsError):
        worktree.create("a")


def test_remove_refuses_to_delete_unmerged_branch(repo):
    path = worktree.create("tax-api", base="main")
    commit_in(path, {"src/tax/rates.py": "def rate():\n    return 7.25\n"})
    with pytest.raises(Exception):
        worktree.remove("tax-api", delete_branch=True)
    # worktree is gone but the unmerged branch survives
    assert "agent/tax-api" in subprocess.run(["git", "branch"], cwd=repo, capture_output=True, text=True).stdout


# --- ownership ---------------------------------------------------------------

@pytest.mark.parametrize("path,patterns,expected", [
    ("src/tax/rates.py", ["src/tax/**"], True),
    ("src/tax/deep/x/y.py", ["src/tax/**"], True),
    ("src/taxes/rates.py", ["src/tax/**"], False),
    ("src/tax/rates.py", ["src/*.py"], False),
    ("src/a.py", ["src/*.py"], True),
    ("README.md", ["**/*.md"], True),
])
def test_glob_matching(path, patterns, expected):
    assert ownership.matches(path, patterns) is expected


def test_ownership_flags_out_of_scope_and_overlap(repo):
    tax = worktree.create("tax-api", base="main")
    ui = worktree.create("checkout-ui", base="main")
    commit_in(tax, {"src/tax/rates.py": "x\n", "web/checkout/page.ts": "y\n", "CHANGELOG.md": "a\n"})
    commit_in(ui, {"web/checkout/page.ts": "z\n", "CHANGELOG.md": "b\n"})

    vs = ownership.check(OWN, "main", {"tax-api": "agent/tax-api", "checkout-ui": "agent/checkout-ui"})
    reasons = {(v.agent, v.path, v.reason.split(" ")[0]) for v in vs}
    assert ("tax-api", "web/checkout/page.ts", "outside") in reasons
    assert any(v.path == "web/checkout/page.ts" and v.reason.startswith("also changed") for v in vs)
    assert not any(v.path == "CHANGELOG.md" for v in vs)  # shared files may overlap


def test_ownership_clean_branches_pass(repo):
    tax = worktree.create("tax-api", base="main")
    commit_in(tax, {"src/tax/rates.py": "x\n"})
    assert ownership.check(OWN, "main", {"tax-api": "agent/tax-api"}) == []


def test_unknown_agent_is_a_violation():
    assert ownership.check_branch(OWN, "rogue", ["a.py"])[0].reason.startswith("agent 'rogue'")


def test_ownership_load(tmp_path):
    cfg = tmp_path / "ownership.toml"
    cfg.write_text('[agents.a]\npaths = ["x/**"]\n[shared]\npaths = ["y"]\n')
    own = ownership.Ownership.load(cfg)
    assert own.agents == {"a": ["x/**"]} and own.shared == ["y"]


# --- diff coverage -----------------------------------------------------------

def test_added_lines_tracks_new_and_modified_lines(repo):
    sh(repo, "git", "checkout", "-qb", "feature")
    commit_in(repo, {"src/tax/rates.py": "def rate():\n    return 725\n\ndef other():\n    return 1\n"})
    assert added_lines("main") == {"src/tax/rates.py": {2, 3, 4, 5}}
    assert changed_files("main") == ["src/tax/rates.py"]


LCOV = """TN:
SF:/repo/src/tax/rates.py
DA:1,1
DA:2,1
DA:4,0
DA:5,0
end_of_record
SF:/repo/src/other.py
DA:1,3
end_of_record
"""


def test_diff_coverage_counts_only_executable_changed_lines():
    lcov = coverage.parse_lcov(LCOV, strip_prefix="/repo")
    report = coverage.diff_coverage({"src/tax/rates.py": {2, 3, 4, 5}, "docs/x.md": {1}}, lcov)
    (f,) = report.files
    assert f.covered == [2] and f.uncovered == [4, 5]  # line 3 is blank: not executable
    assert report.percent == pytest.approx(100 / 3)
    assert report.not_in_report == ["docs/x.md"]


def test_diff_coverage_include_filter_and_empty_diff():
    lcov = coverage.parse_lcov(LCOV, strip_prefix="/repo")
    assert coverage.diff_coverage({"docs/x.md": {1}}, lcov, include=["src/**"]).percent == 100.0


def test_ranges():
    assert coverage.ranges([1, 2, 3, 7, 9, 10]) == "1-3, 7, 9-10"
    assert coverage.ranges([]) == ""


def test_cli_diff_coverage_gate(repo, capsys):
    sh(repo, "git", "checkout", "-qb", "feature")
    commit_in(repo, {"src/tax/rates.py": "def rate():\n    return 725\n"})
    lcov = repo / "lcov.info"
    lcov.write_text(f"SF:{repo}/src/tax/rates.py\nDA:1,1\nDA:2,0\nend_of_record\n")
    assert main(["diff-coverage", "--lcov", str(lcov), "--base", "main", "--min", "90"]) == 1
    assert "uncovered lines 2" in capsys.readouterr().out
    lcov.write_text(f"SF:{repo}/src/tax/rates.py\nDA:1,1\nDA:2,4\nend_of_record\n")
    assert main(["diff-coverage", "--lcov", str(lcov), "--base", "main"]) == 0


def test_cli_ownership_uses_agent_worktrees(repo, capsys):
    (repo / "ownership.toml").write_text('[agents.tax-api]\npaths = ["src/tax/**"]\n')
    tax = worktree.create("tax-api", base="main")
    commit_in(tax, {"web/checkout/page.ts": "nope\n"})
    assert main(["ownership", "--base", "main"]) == 1
    assert "outside this agent's assigned paths" in capsys.readouterr().out
