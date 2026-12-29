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
is built on another PR's commits, changes a
plugin's folder without bumping it, or meets a renamed plugin.

Commits skip the git hooks: the pre-commit checks can't run in the temporary worktree, and
CI runs them on the PR you open.

The branch stays local. Push it and open one PR; merged with a merge commit (not a
squash), it makes GitHub mark every PR in it as merged too.

  scripts/land_prs.py 51 52 56              # branch land-prs, from origin/main
  scripts/land_prs.py --branch batch 51 52

Exit status: 0 when every PR went in, 1 when any was left out, 2 on a setup error.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MANIFESTS = (".claude-plugin/marketplace.json", "plugins/*/.claude-plugin/plugin.json")
MAIN = "origin/main"
FETCHED_RE = re.compile(r"^(\w+)\t.*'refs/pull/(\d+)/head'", re.MULTILINE)
VERSION_RE = re.compile(r'("version"\s*:\s*")(\d+)\.(\d+)\.(\d+)(")')


# GIT_DIR and friends override cwd, so every command would act on the caller's checkout.
ENV = {
    k: v
    for k, v in os.environ.items()
    if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"}
}


def git(*args, cwd, check=True):
    return run("git", *args, cwd=cwd, check=check)


def run(*args, cwd=None, check=True):
    result = subprocess.run(
        args,
        cwd=cwd,
        env=ENV,
        capture_output=True,
        encoding="utf-8",
        errors="surrogateescape",
        check=False,
    )
    if check and result.returncode:
        raise RuntimeError(f"{' '.join(args)}: {result.stderr.strip()}")
    return result


def version(text):
    match = VERSION_RE.search(text)
    if not match:
        raise RuntimeError("a manifest has no x.y.z version")
    return tuple(int(part) for part in match.group(2, 3, 4))


def version_at(tree, ref, path):
    """The version in path at ref, or None where ref has no such file."""
    text = git("show", f"{ref}:{path}", cwd=tree, check=False).stdout
    return version(text) if text else None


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
    """Fetch every open PR; return {number: (head, base branch, its own commits)}."""
    query = "repos/{owner}/{repo}/pulls?state=open&per_page=100"
    pages = json.loads(run("gh", "api", "--paginate", "--slurp", query).stdout)
    listed = [pull for page in pages for pull in page]
    if not listed:
        return {}
    refs = [f"refs/pull/{pull['number']}/head" for pull in listed]
    git("fetch", "-q", "origin", *refs, cwd=None)
    # The heads as fetched: a push since the listing would leave its sha unknown here.
    fetched = Path(
        git("rev-parse", "--git-path", "FETCH_HEAD", cwd=None).stdout.strip()
    )
    heads = {int(n): sha for sha, n in FETCHED_RE.findall(fetched.read_text("utf-8"))}
    prs = {}
    for pull in listed:
        head = heads[pull["number"]]
        own = git("rev-list", f"{MAIN}..{head}", cwd=None).stdout.split()
        prs[pull["number"]] = (head, pull["base"]["ref"], set(own))
    return prs


def land(tree, number, prs):
    """Merge one PR into the branch checked out in tree; raise if it has to stay out."""
    if number not in prs:
        raise RuntimeError("not an open PR")
    pr, target, own = prs[number]
    if target != "main":
        raise RuntimeError(f"targets {target}, not main")
    if not own:
        raise RuntimeError("already on main")
    # A PR sharing all of this one's commits is built on it, which is fine. One that
    # targets another branch is the upper half of a stack, so it can't be beneath this one.
    built_on = [
        f"#{n}"
        for n, (_, into, theirs) in prs.items()
        if into == "main" and set() < own & theirs < own
    ]
    if built_on:
        raise RuntimeError(
            f"shares commits with {', '.join(built_on)}; merge it by hand"
        )

    base = git("merge-base", MAIN, pr, cwd=tree).stdout.strip()
    diff = ("diff", "--name-only", "--find-renames", base)
    if names(tree, *diff, pr, "--diff-filter=R", "--", *MANIFESTS):
        raise RuntimeError("renames a plugin; merge it by hand")
    changed = names(tree, *diff, pr, "--diff-filter=M", "--", *MANIFESTS)
    for path in names(tree, "ls-tree", "-r", "--name-only", base, "--", "plugins"):
        plugin = path.removesuffix("/.claude-plugin/plugin.json")
        if plugin == path or not names(
            tree, "diff", "--name-only", base, pr, "--", plugin
        ):
            continue
        if version_at(tree, "HEAD", path) is None:
            raise RuntimeError(f"changes {plugin}, which main moved or deleted")
        bumped = version_at(tree, pr, path)
        if bumped and bumped <= version_at(tree, base, path):
            raise RuntimeError(f"changes {plugin} without a version bump")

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
    landed = 0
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
                    landed += 1
                    print(f"#{number}: in", flush=True)
                except RuntimeError as error:
                    print(f"#{number}: left out, {error}", flush=True)
                    git("reset", "-q", "--hard", cwd=tree)
        except (RuntimeError, OSError) as error:
            print(f"land_prs: {error}", file=sys.stderr)
            return 2
        finally:
            if tree.exists():
                git("worktree", "remove", "--force", str(tree), cwd=None)
                if not landed:
                    git("branch", "-q", "-D", args.branch, cwd=None)
    if landed:
        print(
            f"\nBranch {args.branch} is local. Next: git push -u origin {args.branch}"
        )
    return int(landed < len(args.prs))


if __name__ == "__main__":
    sys.exit(main())
