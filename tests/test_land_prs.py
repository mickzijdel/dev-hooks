"""scripts/land_prs.py: batches PRs whose only shared conflict is the version bump."""

import json
import subprocess
import sys

import pytest
from conftest import ROOT, init_git_repo

SCRIPT = ROOT / "scripts" / "land_prs.py"
MANIFEST = "plugins/p/.claude-plugin/plugin.json"


def _git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout


def _write(repo, files):
    for path, text in files.items():
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "change")


def _manifest(version, description="d"):
    return (
        json.dumps({"name": "p", "description": description, "version": version}) + "\n"
    ).replace(", ", ",\n")


@pytest.fixture
def repo(tmp_path):
    """A clone whose origin has main at 1.0.0; `pr(n, files)` publishes PR n from there."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    clone = tmp_path / "clone"
    clone.mkdir()
    init_git_repo(clone, remote=str(origin))
    _write(clone, {MANIFEST: _manifest("1.0.0"), "shared.txt": "base\n"})
    _git(clone, "push", "-q", "origin", "main")
    start = _git(clone, "rev-parse", "HEAD").strip()

    def pr(number, files, onto=start, rename=None):
        _git(clone, "checkout", "-q", "--detach", onto)
        if rename:
            _git(clone, "mv", *rename)
        _write(clone, files)
        _git(clone, "push", "-q", "origin", f"HEAD:refs/pull/{number}/head")
        head = _git(clone, "rev-parse", "HEAD").strip()
        _git(clone, "checkout", "-q", "main")
        return head

    return clone, pr


def _land(clone, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=clone, capture_output=True, text=True
    )


def _landed(clone, path):
    return _git(clone, "show", f"land-prs:{path}")


def test_each_pr_keeps_its_own_kind_of_bump(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.1.0"), "a.txt": "a"})
    pr(2, {MANIFEST: _manifest("1.0.1"), "b.txt": "b"})
    result = _land(clone, "1", "2")
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(_landed(clone, MANIFEST))["version"] == "1.1.1"
    assert _landed(clone, "a.txt") + _landed(clone, "b.txt") == "ab"


def test_two_prs_with_the_same_version_still_bump_twice(repo):
    """Git merges these without a conflict, which would ship two changes as one version."""
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.1.0"), "a.txt": "a"})
    pr(2, {MANIFEST: _manifest("1.1.0"), "b.txt": "b"})
    assert _land(clone, "1", "2").returncode == 0
    assert json.loads(_landed(clone, MANIFEST))["version"] == "1.2.0"


def test_a_real_conflict_leaves_that_pr_out_and_goes_on(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1"), "shared.txt": "one\n"})
    pr(2, {MANIFEST: _manifest("1.0.1"), "shared.txt": "two\n"})
    pr(3, {MANIFEST: _manifest("1.0.1"), "c.txt": "c"})
    result = _land(clone, "1", "2", "3")
    assert result.returncode == 1
    assert "#2: left out, conflicts in shared.txt" in result.stdout
    assert "#3: in" in result.stdout
    assert _landed(clone, "shared.txt") == "one\n"
    assert json.loads(_landed(clone, MANIFEST))["version"] == "1.0.2"


def test_a_conflict_elsewhere_in_the_manifest_is_not_settled(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1", "one")})
    pr(2, {MANIFEST: _manifest("1.0.1", "two")})
    result = _land(clone, "1", "2")
    assert result.returncode == 1
    assert f"#2: left out, conflicts in {MANIFEST}" in result.stdout
    assert json.loads(_landed(clone, MANIFEST))["description"] == "one"


def test_the_checkout_is_untouched_and_prs_become_ancestors(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1")})
    (clone / "wip.txt").write_text("mine")
    assert _land(clone, "1").returncode == 0
    assert _git(clone, "branch", "--show-current").strip() == "main"
    assert _git(clone, "status", "--porcelain").strip() == "?? wip.txt"
    assert len(_git(clone, "worktree", "list").splitlines()) == 1
    _git(clone, "fetch", "-q", "origin", "refs/pull/1/head")
    _git(clone, "merge-base", "--is-ancestor", "FETCH_HEAD", "land-prs")


def test_an_existing_branch_is_refused(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1")})
    _git(clone, "branch", "land-prs")
    result = _land(clone, "1")
    assert result.returncode == 2
    assert "already exists" in result.stderr


def test_a_pr_with_several_bumps_keeps_its_whole_step(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.2.3")})
    pr(2, {MANIFEST: _manifest("1.0.2")})
    assert _land(clone, "1", "2").returncode == 0
    assert json.loads(_landed(clone, MANIFEST))["version"] == "1.2.5"


def test_an_unknown_pr_does_not_stop_the_rest(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1")})
    result = _land(clone, "9999", "1")
    assert result.returncode == 1
    assert "#9999: left out" in result.stdout
    assert "#1: in" in result.stdout


def test_a_stacked_pr_waits_for_the_one_beneath_it(repo):
    clone, pr = repo
    below = pr(1, {MANIFEST: _manifest("1.0.1")})
    pr(2, {MANIFEST: _manifest("1.0.2")}, onto=below)
    result = _land(clone, "2")
    assert "#2: left out, contains #1" in result.stdout
    assert json.loads(_landed(clone, MANIFEST))["version"] == "1.0.0"
    assert _land(clone, "--branch", "both", "1", "2").returncode == 0
    landed = json.loads(_git(clone, "show", f"both:{MANIFEST}"))
    assert landed["version"] == "1.0.2"


def test_a_plugin_rename_is_left_out(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.1.0")})
    moved = MANIFEST.replace("/p/", "/q/")
    pr(2, {moved: _manifest("1.1.0")}, rename=("plugins/p", "plugins/q"))
    assert "#2: left out, renames a plugin" in _land(clone, "1", "2").stdout


def test_a_failing_pre_commit_hook_does_not_stop_the_batch(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1")})
    hook = clone / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    assert _land(clone, "1").returncode == 0
