#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
# short-description: Merge several open PRs into one local branch, settling plugin version bumps.
"""Merge several open PRs into one local branch, settling the plugin version bumps.

Every PR here bumps `version` in the manifests it touches, so merging one PR puts
all the others in conflict on that line. This merges the PRs you name, in order, onto
origin/main, and re-applies each PR's own bump (major, minor or patch) on top of the
version reached so far. A PR is left out and reported when it conflicts anywhere else,
is built on another PR's commits, or meets a renamed plugin.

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

MANIFESTS = (".claude-plugin/marketplace.json", "plugins/*/.claude-plugin/plugin.json")
MAIN = "origin/main"
VERSION_RE = re.compile(r'("version"\s*:\s*")(\d+)\.(\d+)\.(\d+)(")')


def git(*args, cwd, check=True):
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
        errors="surrogateescape",
        check=False,
    )
    if check and result.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result


def version(text):
    match = VERSION_RE.search(text)
    if not match:
        raise RuntimeError("a manifest has no x.y.z version")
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


def write(path, text):
    path.write_text(text, encoding="utf-8", errors="surrogateescape")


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
            write(files[-1], with_version(text, new))
        merged = git("merge-file", "-p", *map(str, files), cwd=tree, check=False)
    if merged.returncode == 0:
        write(Path(tree, path), merged.stdout)
        git("add", "--", path, cwd=tree)


def names(tree, command, *args):
    return git(command, "-z", *args, cwd=tree).stdout.split("\0")[:-1]


def fetch_prs():
    """Fetch every PR; return {number: (head, its commits that are not on main)}."""
    listing = git("ls-remote", "origin", "refs/pull/*/head", cwd=None).stdout
    heads = [line.split("\t") for line in listing.splitlines()]
    if heads:
        git("fetch", "-q", "origin", *(ref for _, ref in heads), cwd=None)
    prs = {}
    for head, ref in heads:
        own = git("rev-list", f"{MAIN}..{head}", cwd=None).stdout.split()
        prs[int(ref.split("/")[2])] = (head, set(own))
    return prs


def land(tree, number, prs):
    """Merge one PR into the branch checked out in tree; raise if it has to stay out."""
    if number not in prs:
        raise RuntimeError("no such PR")
    pr, own = prs[number]
    if not own:
        raise RuntimeError("already on main")
    # Sharing all of its commits means the other PR is built on this one, which is fine.
    built_on = [f"#{n}" for n, (_, theirs) in prs.items() if set() < own & theirs < own]
    if built_on:
        raise RuntimeError(
            f"shares commits with {', '.join(built_on)}; merge it by hand"
        )

    base = git("merge-base", MAIN, pr, cwd=tree).stdout.strip()
    diff = ("diff", "--name-only", "--find-renames", base)
    if names(tree, *diff, pr, "--diff-filter=R", "--", *MANIFESTS):
        raise RuntimeError("renames a plugin; merge it by hand")
    changed = names(tree, *diff, pr, "--diff-filter=M", "--", *MANIFESTS)
    gone = set(changed) - set(names(tree, "ls-tree", "-r", "--name-only", "HEAD"))
    if gone:
        raise RuntimeError(f"changes {', '.join(gone)}, which main moved or deleted")

    merge = git("merge", "--no-ff", "--no-commit", pr, cwd=tree, check=False)
    if git(
        "rev-parse", "-q", "--verify", "MERGE_HEAD", cwd=tree, check=False
    ).returncode:
        raise RuntimeError(f"did not merge: {merge.stderr.strip()}")
    for path in changed:
        settle_manifest(tree, path, base, pr)
    conflicts = names(tree, "diff", "--name-only", "--diff-filter=U")
    if conflicts:
        raise RuntimeError(f"conflicts in {', '.join(conflicts)}")
    git("commit", "-q", "--no-verify", "-m", f"Merge pull request #{number}", cwd=tree)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("prs", nargs="+", type=int, metavar="PR", help="PR numbers")
    parser.add_argument("--branch", default="land-prs", help="new local branch")
    args = parser.parse_args()

    sys.stdout.reconfigure(errors="backslashreplace")
    left_out = False
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp, "tree")
        try:
            git("fetch", "-q", "origin", f"+main:refs/remotes/{MAIN}", cwd=None)
            prs = fetch_prs()
            git(
                *("worktree", "add", "-q", "--no-track"),
                *("-b", args.branch, str(tree), MAIN),
                cwd=None,
            )
            for number in args.prs:
                try:
                    land(tree, number, prs)
                    print(f"#{number}: in", flush=True)
                except RuntimeError as error:
                    left_out = True
                    print(f"#{number}: left out, {error}", flush=True)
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
