#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
# short-description: Merge several open PRs into one local branch, settling plugin version bumps.
"""Merge several open PRs into one local branch, settling the plugin version bumps.

Every PR here bumps `version` in the plugin.json files it touches, so merging one PR puts
all the others in conflict on that line. This merges the PRs you name, in order, onto
origin/main, and re-applies each PR's own bump (major, minor or patch) on top of the
version reached so far. A PR is left out and reported when it conflicts anywhere else,
contains another PR's head that is not in the batch yet, or renames a plugin.

Commits skip the git hooks: the pre-commit checks can't run in the temporary worktree, and
CI runs them on the PR you open.

The branch stays local. Push it and open one PR; merged with a merge commit (not a
squash), it makes GitHub mark every PR in it as merged too.

  scripts/land_prs.py 51 52 56              # branch land-prs, from origin/main
  scripts/land_prs.py --branch batch 51 52

Exit status: 0 when every PR went in, 1 when any was left out, 2 on a setup error.
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MANIFESTS = "plugins/*/.claude-plugin/plugin.json"
VERSION_RE = re.compile(r'("version"\s*:\s*")(\d+)\.(\d+)\.(\d+)(")')


def git(*args, cwd, check=True):
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )
    if check and result.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result


def version(text):
    match = VERSION_RE.search(text)
    if not match:
        raise RuntimeError("a plugin.json has no x.y.z version")
    return tuple(int(part) for part in match.group(2, 3, 4))


def with_version(text, new):
    return VERSION_RE.sub(rf"\g<1>{'.'.join(map(str, new))}\g<5>", text, count=1)


def rebump(base, theirs, ours):
    """Apply the whole step from base to theirs, however many bumps, on top of ours."""
    if theirs <= base:
        return ours
    level = next(i for i in range(3) if theirs[i] != base[i])
    step = theirs[level] - base[level]
    return (*ours[:level], ours[level] + step, *theirs[level + 1 :])


def settle_manifest(tree, path, base_ref, pr_ref):
    """Write path merged with its version re-bumped, unless its other lines conflict."""
    base, ours, theirs = (
        git("show", f"{ref}:{path}", cwd=tree).stdout
        for ref in (base_ref, "HEAD", pr_ref)
    )
    new = rebump(version(base), version(theirs), version(ours))
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
            files.append(Path(tmp, name))
            files[-1].write_text(with_version(text, new), encoding="utf-8")
        merged = git("merge-file", "-p", *map(str, files), cwd=tree, check=False)
    if merged.returncode == 0:
        Path(tree, path).write_text(merged.stdout, encoding="utf-8")
        git("add", "--", path, cwd=tree)


def names(tree, command, *args):
    return git(command, "-z", *args, cwd=tree).stdout.split("\0")[:-1]


def contained_prs(tree, pr):
    """Numbers of the other PRs whose head would come in with pr."""
    incoming = set(git("rev-list", f"HEAD..{pr}", cwd=tree).stdout.split()) - {pr}
    heads = git("ls-remote", "origin", "refs/pull/*/head", cwd=tree).stdout
    rows = (line.split("\t") for line in heads.splitlines())
    return [ref.split("/")[2] for sha, ref in rows if sha in incoming]


def land(tree, number):
    """Merge one PR into the branch checked out in tree; raise if it has to stay out."""
    git("fetch", "-q", "origin", f"refs/pull/{number}/head", cwd=tree)
    pr = git("rev-parse", "FETCH_HEAD", cwd=tree).stdout.strip()
    base = git("merge-base", "HEAD", pr, cwd=tree).stdout.strip()
    if base == pr:
        return  # already merged
    if contained := contained_prs(tree, pr):
        raise RuntimeError(f"contains #{', #'.join(contained)}; name that first")
    manifests = ("diff", "--name-only", "--find-renames", base, pr)
    if names(tree, *manifests, "--diff-filter=R", "--", MANIFESTS):
        raise RuntimeError("renames a plugin; merge it by hand")
    merge = git("merge", "--no-ff", "--no-commit", pr, cwd=tree, check=False)
    # A manifest the PR adds, or that is gone from HEAD, has no version to re-bump.
    changed = names(tree, *manifests, "--diff-filter=M", "--", MANIFESTS)
    kept = names(tree, "ls-tree", "-r", "--name-only", "HEAD", "--", "plugins")
    for path in set(changed) & set(kept):
        settle_manifest(tree, path, base, pr)
    conflicts = names(tree, "diff", "--name-only", "--diff-filter=U")
    if conflicts:
        raise RuntimeError(f"conflicts in {', '.join(conflicts)}")
    if not merging(tree):
        raise RuntimeError(f"did not merge: {merge.stderr.strip()}")
    git("commit", "-q", "--no-verify", "-m", f"Merge pull request #{number}", cwd=tree)


def merging(tree):
    head = git("rev-parse", "-q", "--verify", "MERGE_HEAD", cwd=tree, check=False)
    return bool(head.stdout)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("prs", nargs="+", type=int, metavar="PR", help="PR numbers")
    parser.add_argument("--branch", default="land-prs", help="new local branch")
    args = parser.parse_args()

    left_out = False
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp, "tree")
        try:
            git("fetch", "-q", "origin", "main", cwd=None)
            git(
                *("worktree", "add", "-q", "--no-track"),
                *("-b", args.branch, str(tree), "FETCH_HEAD"),
                cwd=None,
            )
            for number in args.prs:
                try:
                    land(tree, number)
                    print(f"#{number}: in", flush=True)
                except RuntimeError as error:
                    left_out = True
                    print(f"#{number}: left out, {error}", flush=True)
                    if merging(tree):
                        git("reset", "-q", "--hard", cwd=tree)
        except RuntimeError as error:
            print(f"land_prs: {error}", file=sys.stderr)
            return 2
        finally:
            if tree.exists():
                git("worktree", "remove", "--force", str(tree), cwd=None)
    print(f"\nBranch {args.branch} is local. Next: git push -u origin {args.branch}")
    return int(left_out)


if __name__ == "__main__":
    sys.exit(main())
