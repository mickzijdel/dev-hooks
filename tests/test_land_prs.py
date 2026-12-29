"""scripts/land_prs.py: batches PRs whose only shared conflict is the version bump."""

import json
import os
import shutil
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
def repo(tmp_path, monkeypatch):
    """A clone whose origin has main at 1.0.0; `pr(n, files)` publishes PR n from there."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    gh = tmp_path / "bin" / "gh"
    gh.parent.mkdir()
    gh.write_text(f"#!/bin/sh\ncat '{tmp_path}/pulls.json'\n")
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{gh.parent}{os.pathsep}{os.environ['PATH']}")
    clone = tmp_path / "clone"
    clone.mkdir()
    init_git_repo(clone, remote=str(origin))
    _write(clone, {MANIFEST: _manifest("1.0.0"), "shared.txt": "base\n"})
    _git(clone, "push", "-q", "origin", "main")
    start = _git(clone, "rev-parse", "HEAD").strip()

    def pr(number, files, onto=start, rename=None, base="main", is_open=True):
        _git(clone, "checkout", "-q", "--detach", onto)
        if rename:
            _git(clone, "mv", *rename)
        _write(clone, files)
        _git(clone, "push", "-q", "origin", f"+HEAD:refs/pull/{number}/head")
        head = _git(clone, "rev-parse", "HEAD").strip()
        pulls = clone.parent / "pulls.json"
        known = json.loads(pulls.read_text())[0] if pulls.exists() else []
        known = [pull for pull in known if pull["number"] != number]
        known.append({"number": number, "head": {"sha": head}, "base": {"ref": base}})
        pulls.write_text(json.dumps([known if is_open else known[:-1]]))
        _git(clone, "checkout", "-q", "main")
        return head

    return clone, pr


def _land(clone, *args, **env):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=clone,
        capture_output=True,
        text=True,
        env=os.environ | env,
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


def test_a_stacked_pr_is_left_out_even_when_the_one_beneath_moved_on(repo):
    clone, pr = repo
    below = pr(1, {MANIFEST: _manifest("1.0.1")})
    pr(2, {MANIFEST: _manifest("1.0.2")}, onto=below)
    result = _land(clone, "1", "2")
    assert "#1: in" in result.stdout
    assert "#2: left out, shares commits with #1" in result.stdout
    pr(1, {"more.txt": "m"}, onto=below)
    again = _land(clone, "--branch", "again", "2")
    assert "#2: left out, shares commits with #1" in again.stdout


def test_a_plugin_main_renamed_is_left_out(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1")})
    _git(clone, "mv", "plugins/p", "plugins/q")
    _write(clone, {MANIFEST.replace("/p/", "/q/"): _manifest("1.0.1")})
    _git(clone, "push", "-q", "origin", "main")
    assert (
        "#1: left out, changes plugins/p, which main moved" in _land(clone, "1").stdout
    )


def test_a_pr_that_merged_main_bumps_only_what_it_touched(repo):
    clone, pr = repo
    other = MANIFEST.replace("/p/", "/q/")
    _write(clone, {other: _manifest("1.0.1")})
    _git(clone, "push", "-q", "origin", "main")
    pr(1, {MANIFEST: _manifest("1.0.1")}, onto="main")
    pr(2, {MANIFEST: _manifest("1.0.1"), "b.txt": "b"})
    assert _land(clone, "1", "2").returncode == 0
    assert json.loads(_landed(clone, MANIFEST))["version"] == "1.0.2"
    assert json.loads(_landed(clone, other))["version"] == "1.0.1"


def test_the_marketplace_version_is_settled_too(repo):
    clone, pr = repo
    market = ".claude-plugin/marketplace.json"
    _write(clone, {market: _manifest("2.0.0")})
    _git(clone, "push", "-q", "origin", "main")
    pr(1, {market: _manifest("2.1.0")}, onto="main")
    pr(2, {market: _manifest("2.1.0"), "b.txt": "b"}, onto="main")
    assert _land(clone, "1", "2").returncode == 0
    assert json.loads(_landed(clone, market))["version"] == "2.2.0"


def test_a_non_utf8_file_name_in_a_conflict_is_reported(repo):
    clone, pr = repo
    name = os.fsdecode(b"caf\xe9.txt")
    pr(1, {name: "one"})
    pr(2, {name: "two"})
    pr(3, {"c.txt": "c"})
    result = _land(clone, "1", "2", "3")
    assert "#2: left out, conflicts in caf" in result.stdout
    assert "#3: in" in result.stdout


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


def test_only_open_prs_into_main_count(repo):
    clone, pr = repo
    closed = pr(1, {MANIFEST: _manifest("1.0.1")}, is_open=False)
    pr(2, {MANIFEST: _manifest("1.0.2")}, onto=closed)
    pr(3, {MANIFEST: _manifest("1.0.3")}, base="feature")
    result = _land(clone, "1", "2", "3")
    assert "#1: left out, not an open PR" in result.stdout
    assert "#2: in" in result.stdout
    assert "#3: left out, targets feature, not main" in result.stdout


@pytest.mark.parametrize("version", ["1.1.0", "1.0.9"])
def test_no_net_bump_after_merging_main_is_reported(repo, version):
    clone, pr = repo
    _write(clone, {MANIFEST: _manifest("1.1.0")})
    _git(clone, "push", "-q", "origin", "main")
    pr(1, {MANIFEST: _manifest(version), "plugins/p/new.txt": "n"}, onto="main")
    result = _land(clone, "1")
    assert "#1: left out, changes plugins/p without a version bump" in result.stdout


def test_an_unbumped_change_to_a_plugin_main_renamed_is_left_out(repo):
    clone, pr = repo
    pr(1, {"plugins/p/new.txt": "n"})
    _git(clone, "mv", "plugins/p", "plugins/q")
    _write(clone, {MANIFEST.replace("/p/", "/q/"): _manifest("1.0.1")})
    _git(clone, "push", "-q", "origin", "main")
    assert (
        "#1: left out, changes plugins/p, which main moved" in _land(clone, "1").stdout
    )


def test_git_dir_in_the_environment_does_not_redirect_the_merges(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1")})
    before = _git(clone, "rev-parse", "main")
    assert _land(clone, "1", GIT_DIR=str(clone / ".git")).returncode == 0
    assert _git(clone, "rev-parse", "main") == before
    assert json.loads(_landed(clone, MANIFEST))["version"] == "1.0.1"


def test_the_lower_pr_of_a_stack_lands_after_it_moved_on(repo):
    clone, pr = repo
    below = pr(1, {MANIFEST: _manifest("1.0.1")})
    pr(2, {MANIFEST: _manifest("1.0.2")}, onto=below, base="feat/one")
    pr(1, {"more.txt": "m"}, onto=below)
    assert "#1: in" in _land(clone, "1").stdout


def test_a_missing_gh_is_a_setup_error(repo, tmp_path):
    clone, _ = repo
    only_git = tmp_path / "only-git"
    only_git.mkdir()
    (only_git / "git").symlink_to(shutil.which("git"))
    result = _land(clone, "1", PATH=str(only_git))
    assert result.returncode == 2
    assert result.stderr.startswith("land_prs: ")


def test_a_run_that_lands_nothing_leaves_no_branch(repo):
    clone, pr = repo
    pr(1, {"plugins/p/new.txt": "n"})
    result = _land(clone, "1")
    assert result.returncode == 1
    assert "git push" not in result.stdout
    assert _git(clone, "branch", "--list", "land-prs") == ""


def test_a_pr_pushed_since_the_listing_does_not_stop_the_batch(repo):
    clone, pr = repo
    pr(1, {MANIFEST: _manifest("1.0.1")})
    stale = pr(2, {"b.txt": "b"})
    pulls = clone.parent / "pulls.json"
    pulls.write_text(pulls.read_text().replace(stale, "0" * 39 + "1"))
    assert _land(clone, "1").returncode == 0
