"""Shared helpers for the hooks' embedded-python heredocs.

Import from a heredoc by passing this directory as an argv:

    python3 - "$SELF_DIR/lib" <<'PYEOF'
    import sys
    sys.path.insert(0, sys.argv[1])
    from hook_helpers import git, is_test_path
    PYEOF

(Heredocs can't read piped stdin, so argv is already the convention — see CLAUDE.md.)
"""

import datetime
import fnmatch
import glob
import inspect
import itertools
import json
import os
import re
import subprocess


def git(args):
    """Run git, returning stdout on success and '' on any failure."""
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
        return r.stdout if r.returncode == 0 else ""
    except OSError:
        return ""


# every Oct-Nov 2026 transcript had a timestamp by line 50; the jq fallback reads as many
SESSION_START_SCAN = 50


def session_start(transcript_path):
    """The session's start timestamp (ISO): the first record's within SESSION_START_SCAN
    lines that has a string `timestamp`; "" if unknown.

    Why any of this exists: CLAUDE.md mandates commit-as-you-go, so by the time a Stop hook
    runs the working tree is usually clean and `git status` sees nothing. The session start
    is what lets a hook ask "what happened since" instead."""
    if not transcript_path:
        return ""
    try:
        # newline="\n": a line ends only at \n, as it does for `head -n` in the jq fallback.
        with open(
            transcript_path, encoding="utf-8", errors="replace", newline="\n"
        ) as fh:
            head = list(itertools.islice(fh, SESSION_START_SCAN))
    except OSError:
        return ""
    # not line 1: bridge-session, session-owner and ai-title records carry no timestamp
    stamp = None
    for line in head:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and isinstance(rec.get("timestamp"), str):
            stamp = rec["timestamp"]
            break
    if stamp is None:
        return ""
    # A string is not enough: `git log --since="hello world"` exits 0 with zero commits, so
    # an unparseable stamp reads as "the session did nothing". Only return what a date
    # parser accepts, and this stays the one answer both the python and shell callers use.
    return stamp if session_start_epoch(stamp) is not None else ""


def session_start_epoch(since):
    """ISO-8601 (git's fractional-Z form) to epoch seconds; None when unparseable.

    In python rather than `date`, because the shell tools disagree across platforms in ways
    that fail silently: GNU `date -d` parses this, while on BSD `-d` is the set-kernel-DST
    flag and exits 0 printing the CURRENT time — a wrong answer, not an error."""
    if not isinstance(since, str) or not since:
        return None
    # Hour 24 is rejected outright: fromisoformat accepts "T24:00" from 3.14 and not before,
    # so leaving it to the parser makes the answer depend on the interpreter.
    if re.match(r"[^T ]+[T ]24", since):
        return None
    # fromisoformat takes a trailing Z only from 3.11; macOS ships 3.9
    since = re.sub(r"Z$", "+00:00", since)
    try:
        return int(datetime.datetime.fromisoformat(since).timestamp())
    except Exception:  # noqa: BLE001 - a hook gets None for any bad stamp, never a traceback
        return None


def untracked_files(pathspecs=()):
    """Untracked, non-ignored files. `-z` because git C-quotes non-ASCII paths otherwise."""
    out = git(["ls-files", "-z", "--others", "--exclude-standard", "--", *pathspecs])
    return [p for p in out.split("\0") if p]


def untracked_since(since, pathspecs=()):
    """Untracked files modified at or after the session start.

    One stat() per file replaces `find -newermt`/`-newer` plus an `xargs` hand-off, each of
    which had its own platform trap: `-newermt "@epoch"` is GNU-only, and xargs appends its
    arguments AFTER find's predicates, where find reads them as more predicates and matches
    nothing. Both failed by returning an empty list, which reads as "this session did
    nothing" — so they were invisible until measured.

    With no parseable session start, every untracked file is returned: over-reporting is
    recoverable, silence is not."""
    epoch = session_start_epoch(since)
    files = untracked_files(pathspecs)
    return files if epoch is None else _modified_since(files, epoch)


def _modified_since(paths, epoch, root=""):
    keep = []
    for path in paths:
        try:
            if os.stat(os.path.join(root, path)).st_mtime >= epoch:
                keep.append(path)
        except OSError:
            continue
    return keep


# Skip an untracked file bigger than this when reading contents. A widened pathspec would
# otherwise pull a multi-hundred-MB build artifact into memory at every Stop.
MAX_READ_BYTES = 1_048_576


def untracked_text(since, pathspecs=()):
    """Contents of this session's untracked files, size-capped, as one string.

    The cap is in bytes on purpose: `find -size -1M` rounds every file up to one 1M unit,
    so it matches only EMPTY files — it excluded everything rather than only the huge."""
    chunks = []
    for path in untracked_since(since, pathspecs):
        try:
            if os.path.getsize(path) > MAX_READ_BYTES:
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                chunks.append(fh.read())
        except OSError:
            continue
    return "".join(chunks)


def new_lines(paths):
    """Yield (path, lineno, text) for every line Claude *newly introduced* in `paths`
    (repo-relative; run from the repo root): added lines in `git diff HEAD` plus every line
    of untracked files. Pre-existing committed lines are skipped, so committing or
    reverting clears whatever a Stop hook flagged. Used by the debug-leftover Stop hook;
    kept as a shared walker so a second such hook doesn't copy-paste it (jscpd runs at
    threshold 0)."""
    if not paths:
        return
    specs = [f":(literal){p}" for p in paths]
    # Tracked edits vs HEAD (only when HEAD exists).
    if git(["rev-parse", "--verify", "HEAD"]).strip():
        cur, new_ln = None, None
        diff = git(
            ["-c", "core.quotePath=false", "diff", "HEAD", "--no-color", "--unified=0"]
            + ["--", *specs]
        )
        for line in diff.splitlines():
            if line.startswith("+++ "):
                # git ends the name with a tab when it holds a space
                cur = line[4:].removeprefix("b/").rstrip("\t")
            elif line.startswith("@@"):
                m = re.search(r"\+(\d+)", line)
                new_ln = int(m.group(1)) if m else None
            elif (
                line.startswith("+")
                and not line.startswith("+++")
                and cur is not None
                and new_ln is not None
            ):
                yield cur, new_ln, line[1:]
                new_ln += 1
    # Untracked files: every line is new.
    for f in git(
        ["-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard"]
        + ["--", *specs]
    ).splitlines():
        if not f:
            continue
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for i, text in enumerate(fh, 1):
                    yield f, i, text.rstrip("\n")
        except OSError:
            pass


def collect_new_line_hits(keep, paths, limit=15):
    """Walk new_lines(paths), keep those where keep(path, text) is truthy, dedup by (path, line),
    and return up to `limit` formatted "  path:line: text" strings — with a trailing
    "  ... and N more" when truncated, or [] when nothing matched. Used by the
    debug-leftover Stop hook (jscpd runs at threshold 0)."""
    hits = []
    seen = set()
    for path, lineno, text in new_lines(paths):
        if not keep(path, text):
            continue
        key = (path, lineno)
        if key in seen:
            continue
        seen.add(key)
        hits.append(f"  {path}:{lineno}: {text.strip()[:120]}")
    if not hits:
        return []
    shown = hits[:limit]
    extra = len(hits) - limit
    if extra > 0:
        shown.append(f"  ... and {extra} more")
    return shown


def is_test_path(path):
    """Test files/dirs. Keep in sync with reminder_is_test_path() in reminder-common.sh —
    same semantics, two languages."""
    base = os.path.basename(path)
    if re.match(r"test_.*\.py$", base):
        return True
    # _test.rb, .test.ts, _spec.rb, .spec.js, _test.go, ...
    if re.search(r"[._](?:test|spec)\.", base):
        return True
    return any(p in ("spec", "tests", "test", "__tests__") for p in path.split("/"))


def _transcript_lines(transcript_path):
    """Yield the transcript's stripped, non-empty JSONL lines. An unreadable/missing
    transcript yields nothing — "no evidence", the safe default for every caller."""
    try:
        with open(transcript_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    yield line
    except OSError:
        return


def _tool_use_blocks(line):
    """Yield the tool_use content blocks of one transcript line (nothing for non-JSON)."""
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:
        return
    msg = rec.get("message", rec)
    content = msg.get("content") if isinstance(msg, dict) else None
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            yield block


# A real slash-command marker holds a short bare name. Bounded and newline-free on
# purpose: an unbounded `.*?` (even non-greedy) happily spans a whole API-request line and
# matched the docstring below, which documents the tag it was looking for.
_COMMAND_NAME_RE = re.compile(r"<command-name>([^<>\n]{1,100})</command-name>")


# Opening verbs of an implementer, not a checker: "Fix final review blockers"
_AGENT_DOER_RE = re.compile(
    r"\s*(?:fix|fixes|implement|build|add|create|write|update|refactor|address|apply"
    r"|predict|simulate)\b",
    re.IGNORECASE,
)


def _agent_job_re(word):
    """Match `word` as a description's job, not a modifier: "Review task 8" matches,
    "Add product review form" does not. Calibrated on real Agent descriptions."""
    w = re.escape(word)
    return re.compile(
        rf"^\s*(?:re-?)?{w}(?:ing)?\b"
        rf"|\bre-?{w}\b"
        rf"|^\s*(?:code|final|whole-branch|final whole-branch)[- ]{w}\b(?!\s+fix)"
        rf"|\bwhole-branch {w}\b"
        rf"|\b{w}(?:ing)?(?=\s*(?:$|[:,;(—–-]|\s+(?:of|for|round|pass|loop)\b))",
        re.IGNORECASE,
    )


def _split_needles(needles):
    """Plain needles (skill / subagent-type substrings) and the `agent:<word>` job regexes."""
    jobs = [
        _agent_job_re(n[len("agent:") :]) for n in needles if n.startswith("agent:")
    ]
    return tuple(n for n in needles if not n.startswith("agent:")), jobs


# Claude Code's file-based memory: per project (~/.claude/projects/<slug>/memory/) or
# global (~/.claude/memory/). A repo's own "memory" folder is not it.
MEMORY_DIR_RE = re.compile(r"/\.claude/(?:projects/[^/]+/)?memory/")
SKILL_QUEUE_RE = re.compile(r"/dev-hooks/skill-candidates\.md$")
# A Bash command that writes to the queue: a `>`/`>>` redirect into it (`cat >> … <<EOF`) or
# `tee` onto it. A read (`cat`, `rg`, `sed -n`) is not a proposal. Group 1, the path as typed,
# is one SKILL_QUEUE_RE accepts.
SKILL_QUEUE_WRITE_RE = re.compile(
    r"""(?:>>?\|?\s*|\btee(?:\s+[^\s|;&<>]+)*?\s+)["']?([^\s"'<>|;&]*/dev-hooks/skill-candidates\.md)(?![\w.])"""
)
_WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")


def path_written(transcript_path, facts_path, pattern, command_pattern=None):
    """True when this session wrote a file whose path matches `pattern`: a Write/Edit tool
    call in the transcript, or — via the dev-hooks mod's session facts — such an edit made
    by a subagent, which the parent transcript never records. With `command_pattern`, a
    Bash command it matches counts too (the facts' `bashNamed` for a subagent's)."""
    if facts_path:
        try:
            with open(facts_path, encoding="utf-8") as f:
                facts = json.load(f) or {}
            repos = facts.get("repos") or []
            named = list(facts.get("bashNamed") or {}) if command_pattern else []
        except (OSError, ValueError, TypeError, AttributeError):
            repos, named = [], []
        files = [p for repo in repos for p in (repo or {}).get("files") or []]
        if any(pattern.search(str(p)) for p in files + named):
            return True
    for line in _transcript_lines(transcript_path):
        for block in _tool_use_blocks(line):
            given = block.get("input") or {}
            if block.get("name") in _WRITE_TOOLS:
                text, rule = given.get("file_path"), pattern
            elif block.get("name") == "Bash" and command_pattern:
                text, rule = given.get("command"), command_pattern
            else:
                continue
            if rule.search(str(text or "")):
                return True
    return False


def _transcript_calls(transcript_path):
    """(name, input) of each tool call in one transcript whose result was not an error:
    a denied Edit, an old_string miss or a failed command changed nothing."""
    calls, failed = [], set()
    for line in _transcript_lines(transcript_path):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        msg = rec.get("message", rec) if isinstance(rec, dict) else None
        content = msg.get("content") if isinstance(msg, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_result" and block.get("is_error"):
                failed.add(block.get("tool_use_id"))
            elif block.get("type") == "tool_use" and isinstance(
                block.get("input"), dict
            ):
                calls.append((block.get("id"), block.get("name"), block["input"]))
    return [
        (name, given) for cid, name, given in calls if cid is None or cid not in failed
    ]


# A script or patch written outside the repo (a scratchpad) is how a multi-file edit names
# its targets; a repo file naming another repo path is ordinary code.
_PATCH_EXTS = (".patch", ".diff")


def _changed_since_start(root, since):
    """Repo-relative files changed in the checkout (porcelain, every untracked file, and
    commits since `since`) whose mtime is at or after the session start."""
    epoch = session_start_epoch(since)
    if epoch is None:
        return []
    base = ["-C", root, "-c", "core.quotePath=false"]
    paths = []
    entries = iter(git([*base, "status", "--porcelain", "-z", "-uall"]).split("\0"))
    for entry in entries:
        if not entry:
            continue
        if "R" in entry[:2] or "C" in entry[:2]:
            next(entries, None)
        paths.append(entry[3:])
    log = [*base, "log", f"--since={since}", "--name-only", "--format="]
    paths += git(log).splitlines()
    return _modified_since(sorted({p for p in paths if p}), epoch, root)


def _named_in(text, rel, root, top):
    """True when `text` names the repo file `rel` as a whole path."""
    for form in {rel, os.path.join(top, rel), os.path.join(root, rel)}:
        if form in text and re.search(
            rf"(?<![\w.-]){re.escape(form)}(?![\w/-])(?!\.\w)", text
        ):
            return True
    return False


def session_own_paths(transcript_path, facts_path, root):
    """Paths under the repo `root`, relative to it, that this session's own write tools
    touched: Write/Edit/MultiEdit/NotebookEdit calls that did not fail, in the transcript and
    its subagents' transcripts, plus the mod's facts. Also a file changed since the session
    started that one of its successful Bash commands names (sed -i, a formatter), or a
    script or patch it wrote outside the repo names. None when no source exists.

    Several sessions share one checkout, so git status, `git log --since` and mtimes all
    include other sessions' work; these calls are the only record that is this session's.
    None means "cannot tell", and the Stop hooks then stay silent rather than count the
    whole checkout. Ownership is per file: another session's lines in a file this one
    touched still count."""
    have_transcript = bool(transcript_path) and os.path.isfile(transcript_path)
    facts = None
    if facts_path:
        try:
            with open(facts_path, encoding="utf-8") as f:
                facts = json.load(f)
        except (OSError, ValueError):
            facts = None
    if not have_transcript and facts is None:
        return None
    raw, calls = [], []
    if isinstance(facts, dict):
        for repo in facts.get("repos") or []:
            files = repo.get("files") if isinstance(repo, dict) else None
            if isinstance(files, list):
                raw.extend(files)
    if have_transcript:
        # Claude Code keeps subagent transcripts in <session>/subagents/ beside the parent
        sub = os.path.join(os.path.splitext(transcript_path)[0], "subagents")
        extra = sorted(glob.glob(os.path.join(glob.escape(sub), "*.jsonl")))
        for path in [transcript_path, *extra]:
            calls.extend(_transcript_calls(path))
    # realpath on both sides: macOS reports /private/var for a /var checkout
    top = os.path.realpath(root)

    def in_repo(path):
        if not isinstance(path, str) or not path:
            return None
        rel = os.path.relpath(os.path.realpath(os.path.join(root, path)), top)
        return None if rel in (".", "..") or rel.startswith("../") else rel

    texts = []
    for name, given in calls:
        if name == "Bash":
            texts.append(str(given.get("command") or ""))
        elif name in _WRITE_TOOLS:
            path = given.get("file_path") or given.get("notebook_path")
            raw.append(path)
            if isinstance(path, str) and (
                in_repo(path) is None or path.endswith(_PATCH_EXTS)
            ):
                texts.append(_script_text(path, given))
    own = {rel for rel in map(in_repo, raw) if rel}
    blob = "\n".join(texts)
    if blob.strip():
        since = session_start(transcript_path)
        for rel in _changed_since_start(root, since) if since else ():
            if rel not in own and _named_in(blob, rel, root, top):
                own.add(rel)
    return sorted(own)


def _script_text(path, given):
    """A written script's text: the file as it is now, else what the calls wrote."""
    try:
        if os.path.getsize(path) <= MAX_READ_BYTES:
            with open(path, encoding="utf-8", errors="replace") as fh:
                return fh.read()
    except OSError:
        pass
    edits = given.get("edits") if isinstance(given.get("edits"), list) else []
    parts = [given.get("content"), given.get("new_string")]
    parts += [e.get("new_string") for e in edits if isinstance(e, dict)]
    return "\n".join(p for p in parts if isinstance(p, str))


def memory_written(transcript_path, facts_path=None):
    """True when this session wrote a memory file (see `path_written`)."""
    return path_written(transcript_path, facts_path, MEMORY_DIR_RE)


def _is_human_turn(rec):
    """A user message carrying real human input, not just a tool_result."""
    msg = rec.get("message", rec)
    if not isinstance(msg, dict) or msg.get("role") != "user":
        return False
    content = msg.get("content")
    if isinstance(content, str):
        return content.strip() != ""
    if isinstance(content, list):
        return any(
            isinstance(b, dict) and b.get("type") != "tool_result" for b in content
        )
    return False


def human_turns(transcript_path, sentinel):
    """The number of human turns in the transcript, or None once `sentinel` appears in it
    (the hook already spoke this session)."""
    turns = 0
    for line in _transcript_lines(transcript_path):
        if sentinel in line:
            return None
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and _is_human_turn(rec):
            turns += 1
    return turns


# The calls that make a session an overseer: it started agents, a workflow or sessions.
DELEGATING_TOOLS = (
    "Agent",
    "Task",
    "Workflow",
    "mcp__ccd_session__start_session",
    "mcp__ccd_session__hand_off_to_session",
)


def delegated(transcript_path):
    """Did the main thread call one of DELEGATING_TOOLS? A tool_use walk of assistant
    messages (a subagent's own calls are sidechain records or its own transcript), never a
    name grep: the tool schemas and skill text name every tool in every session."""
    for line in _transcript_lines(transcript_path):
        if '"tool_use"' not in line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if (
            not isinstance(rec, dict)
            or rec.get("type") != "assistant"
            or rec.get("isSidechain")
        ):
            continue
        content = (rec.get("message") or {}).get("content")
        for block in content if isinstance(content, list) else []:
            if (
                isinstance(block, dict)
                and block.get("type") == "tool_use"
                and block.get("name") in DELEGATING_TOOLS
            ):
                return True
    return False


_SEGMENT_WRAPPERS = {"sudo", "command", "nohup", "time", "env", "exec"}
_ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def git_target_dir(command, cwd, words):
    """The directory the first `git <words…>` in `command` runs in: follows the `cd` segments
    before it and git's own `-C` flags, falling back to `cwd`. Hooks that inspect "the repo
    this git command acts on" must use this, not the session cwd — `cd other && git commit`
    and `git -C other push` act on another repo. Unparseable quoting falls back to `cwd`."""
    import shlex

    try:
        lexer = shlex.shlex(
            command.replace("\n", " ; "), posix=True, punctuation_chars=";&|"
        )
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return cwd

    def resolve(base, path):
        return os.path.normpath(
            os.path.join(base, os.path.expandvars(os.path.expanduser(path)))
        )

    segments, current = [], []
    for token in tokens:
        if token and set(token) <= set(";&|"):
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)

    here = cwd
    for seg in segments:
        while seg and (_ASSIGNMENT_RE.match(seg[0]) or seg[0] in _SEGMENT_WRAPPERS):
            seg = seg[1:]
        if not seg:
            continue
        name = os.path.basename(seg[0])
        if name in ("cd", "pushd"):
            target = next((t for t in seg[1:] if not t.startswith("-")), "~")
            here = resolve(here, target)
        elif name == "git":
            gdir, rest, i = here, seg[1:], 0
            while i < len(rest) and rest[i].startswith("-"):
                if rest[i] == "-C" and i + 1 < len(rest):
                    gdir = resolve(gdir, rest[i + 1])
                    i += 2
                elif rest[i] in ("-c", "--git-dir", "--work-tree", "--namespace"):
                    i += 2
                else:
                    i += 1
            if tuple(rest[i : i + len(words)]) == tuple(words):
                return gdir
    return cwd


def facts_invoked(facts_path, needles, since=None):
    """True when the dev-hooks mod's session facts (DEV_HOOKS_FACTS_FILE) show one of
    `needles` ran: a skill or subagent type naming it, or — for `agent:<word>` — a
    subagent described as doing that job. Unlike the transcript, the facts include
    skills run *inside* subagents. A missing or unreadable file is no evidence.
    `since` (epoch seconds) counts only runs at or after it."""
    try:
        with open(facts_path, encoding="utf-8") as f:
            facts = json.load(f)
    except (OSError, ValueError, TypeError):
        return False
    if not isinstance(facts, dict):
        return False
    names, agent_res = _split_needles(needles)

    def recent(entry):
        at = entry.get("at")
        return since is None or (isinstance(at, (int, float)) and at >= since * 1000)

    for skill in facts.get("skills") or []:
        skill = skill or {}
        if recent(skill) and any(n in str(skill.get("skill", "")) for n in names):
            return True
    for agent in facts.get("agents") or []:
        agent = agent or {}
        if not recent(agent):
            continue
        if any(n in str(agent.get("subagentType", "")) for n in names):
            return True
        desc = str(agent.get("description") or "")
        if not _AGENT_DOER_RE.match(desc) and any(r.search(desc) for r in agent_res):
            return True
    return False


def _line_epoch(line):
    """Epoch seconds of a transcript line's `timestamp`; None when absent or unparseable."""
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:
        return None
    return session_start_epoch(rec.get("timestamp")) if isinstance(rec, dict) else None


def transcript_invoked(transcript_path, needles, sentinel=None, since=None):
    """True when the session transcript shows one of `needles` was actually *invoked*: a
    tool_use block whose input `skill`/`subagent_type` names it, or a `<command-name>`
    slash-command line — or when `sentinel` appears verbatim on any line (a hook's own
    prior reminder). Deliberately ignores plain-text mentions: the transcript records a
    skill_listing attachment naming every installed skill, so a bare grep for a skill name
    matches in EVERY session and would permanently suppress the caller. Shared by the
    review-reminder and compress-comments-reminder Stop hooks. `since` (epoch seconds)
    skips lines stamped before it."""

    # agent:<word> matches an Agent/Task description naming <word> as its job; subagent
    # reviews run as general-purpose agents with no review skill or type
    needles, agent_res = _split_needles(needles)
    for line in _transcript_lines(transcript_path):
        if sentinel and sentinel in line:
            return True
        if since is not None and (_line_epoch(line) or 0) < since:
            continue
        if _line_invokes(line, needles, agent_res):
            return True
    return False


def _line_invokes(line, needles, agent_res):
    """Whether one transcript line invokes a needle (see transcript_invoked)."""

    def hit(value):
        return isinstance(value, str) and any(n in value for n in needles)

    # Slash-command marker: the needle must sit INSIDE <command-name>…</command-name>,
    # not merely somewhere on the same line. A transcript line is often a whole API
    # request: the Skill tool's own schema documents "<command-name> block" and the
    # skill listing names every installed skill, so "both substrings present" matched
    # in every session and silently pinned the caller to its already-ran branch.
    for name in _COMMAND_NAME_RE.findall(line):
        if any(n in name for n in needles):
            return True
    for block in _tool_use_blocks(line):
        inp = block.get("input") or {}
        if hit(inp.get("skill")) or hit(inp.get("subagent_type")):
            return True
        if block.get("name") in ("Agent", "Task"):
            desc = str(inp.get("description") or "")
            if not _AGENT_DOER_RE.match(desc) and any(
                r.search(desc) for r in agent_res
            ):
                return True
    return False


def turn_invoked(transcript_path, facts_path, *needles):
    """Whether a needle ran in the current turn: a transcript walk that resets at each
    turn-opening prompt, needing no timestamps, plus the mod's facts (subagents) from
    the opening prompt's time when it has one. Prints 1 or 0."""
    split, agent_res = _split_needles(needles)
    ran, start = False, None
    for line in _transcript_lines(transcript_path):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict) and _opens_turn(rec):
            start = session_start_epoch(rec.get("timestamp"))
            ran = _line_invokes(line, split, agent_res)
        elif _line_invokes(line, split, agent_res):
            ran = True
    if not ran and facts_path and start is not None:
        ran = facts_invoked(facts_path, needles, since=start)
    print(1 if ran else 0)


# ── Script-library helpers ──────────────────────────────────────────────────────────
# The marker a saved script carries so the SessionStart index can describe it, e.g.
#   # short-description: Fetch a PR diff by number.
# Matches "# short-description: …" (optional space after #). The shebang line "#!…" never
# matches, so it's safe to scan from line 1. Mirrored by the script-library skill's standard.
SHORT_DESC_RE = re.compile(r"#\s*short-description:\s*(.+)", re.IGNORECASE)


# Don't recurse below this many levels under a root — a scripts repo is organised a couple
# of levels deep; a deeper walk only risks scanning an accidental large tree.
_SCAN_MAX_DEPTH = 4


def _script_description(full):
    """If `full` is an executable file whose first bytes are a shebang, return its
    `# short-description:` text (or "" when it has none); return None when it isn't a script.
    Matches the dev-env "extensionless CLI = shebang on line 1" rule, so binaries and data
    files are skipped."""
    if not os.path.isfile(full) or not os.access(full, os.X_OK):
        return None
    try:
        with open(full, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return None
    if not head.startswith(b"#!"):
        return None
    for line in head.decode("utf-8", errors="replace").splitlines()[:20]:
        m = SHORT_DESC_RE.match(line.strip())
        if m:
            return m.group(1).strip()
    return ""


def scan_script_dirs(roots, ignore=()):
    """Inventory one or more library roots — each scanned recursively into subdirectories —
    for the SessionStart index. `roots` is an iterable of directory paths (a script repo can be
    organised into subdirs like `git/` or `images/`). `ignore` is an iterable of glob patterns
    (fnmatch); a script is skipped when its basename OR its absolute path matches any pattern —
    use it to hide installed/third-party or app-launcher scripts that aren't your own tools.
    Returns (described, undescribed): `described` is a sorted list of (abspath,
    short_description) and `undescribed` a sorted list of abspaths, for every executable shebang
    script found. Deduped across roots by abspath; hidden dirs (`.git`, …) are skipped and the
    walk is depth-limited."""
    ignore = [p for p in ignore if p]
    described, undescribed, seen = [], [], set()
    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        if not os.path.isdir(root):
            continue
        base_depth = root.rstrip(os.sep).count(os.sep)
        for dirpath, dirnames, filenames in os.walk(root):
            # Prune hidden dirs (.git, …) and stop descending past the depth cap.
            if dirpath.count(os.sep) - base_depth >= _SCAN_MAX_DEPTH:
                dirnames[:] = []
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for name in sorted(filenames):
                if name.startswith("."):
                    continue
                full = os.path.abspath(os.path.join(dirpath, name))
                if full in seen:
                    continue
                if any(
                    fnmatch.fnmatch(name, p) or fnmatch.fnmatch(full, p) for p in ignore
                ):
                    continue
                desc = _script_description(full)
                if desc is None:
                    continue
                seen.add(full)
                (described if desc else undescribed).append(
                    (full, desc) if desc else full
                )
    described.sort()
    undescribed.sort()
    return described, undescribed


def authored_scripts(transcript_path, exclude_dirs=()):
    """Scan a session transcript for *ephemeral* scripts Claude wrote this session — Write
    tool_use blocks whose content starts with a shebang (`#!`). Returns a deduped,
    order-preserving list of file_paths. Paths under any of `exclude_dirs` are skipped: pass
    the saved-script library (already kept) and the project working dir (committed work, not a
    throwaway), so only the genuine one-offs (scratchpad, /tmp, …) remain — the ones worth
    nudging into the library. Used by the save-script-reminder Stop hook."""
    prefixes = [
        os.path.abspath(os.path.expanduser(d)) + os.sep for d in exclude_dirs if d
    ]
    found, seen = [], set()
    for line in _transcript_lines(transcript_path):
        for block in _tool_use_blocks(line):
            if block.get("name") != "Write":
                continue
            inp = block.get("input") or {}
            path, body = inp.get("file_path"), inp.get("content")
            if not isinstance(path, str) or not isinstance(body, str):
                continue
            if not body.startswith("#!") or path in seen:
                continue
            full = os.path.abspath(os.path.expanduser(path))
            if any(full.startswith(p) for p in prefixes):
                continue
            seen.add(path)
            found.append(path)
    return found


_EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def _opens_turn(rec):
    """A prompt that starts a turn: the person's or a notification's. A tool result, a
    meta line (Stop hook feedback, skill text) or a compaction summary continues it, and a
    message sent mid-turn is an attachment, not a user line."""
    if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain"):
        return False
    if rec.get("isCompactSummary"):
        return False
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, list):
        return not any(
            isinstance(b, dict) and b.get("type") == "tool_result" for b in content
        )
    return isinstance(content, str)


# Tools that only read: a turn that calls nothing else acted on nothing.
_READ_ONLY_TOOLS = {
    "Read",
    "Grep",
    "Glob",
    "LS",
    "ToolSearch",
    "WebFetch",
    "WebSearch",
    "NotebookRead",
}


def turn_activity(transcript_path):
    """(tool calls, calls to tools that do more than read) the main thread made since the
    current turn opened."""
    calls = acts = 0
    for line in _transcript_lines(transcript_path):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict):
            continue
        if _opens_turn(rec):
            calls = acts = 0
        elif rec.get("type") == "assistant" and not rec.get("isSidechain"):
            for block in _tool_use_blocks(line):
                calls += 1
                acts += block.get("name") not in _READ_ONLY_TOOLS
    return calls, acts


# A session's brief: brief.md or brief-<topic>.md in its scratchpad, or any .md right under
# a repo's .claude/briefs/. brief.ts's STATUS_FILE, pinned by test_status_pane_parity.py.
BRIEF_FILE_RE = re.compile(
    r"/(?:scratchpad/brief(?:-[^/]+)?|\.claude/briefs/[^/]+)\.md$"
)
_BRIEF_WRITERS = {"Write", "Edit", "MultiEdit"}


def brief_activity(transcript_path):
    """(the brief file written this turn or "", the brief file the session last wrote or
    "", the main thread's file edits this turn other than to a brief). Briefs are written with
    Write or Edit by the main thread; a write whose result was an error (denied, an Edit
    that matched nothing) doesn't count."""
    writes, failed, other_edits = [], set(), 0
    turn_from = 0
    for line in _transcript_lines(transcript_path):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict) or rec.get("isSidechain"):
            continue
        if _opens_turn(rec):
            turn_from, other_edits = len(writes), 0
        elif rec.get("type") == "assistant":
            for block in _tool_use_blocks(line):
                path = (block.get("input") or {}).get("file_path")
                is_brief = isinstance(path, str) and bool(BRIEF_FILE_RE.search(path))
                if block.get("name") in _BRIEF_WRITERS and is_brief:
                    writes.append((block.get("id"), path))
                elif block.get("name") in _EDIT_TOOLS:
                    other_edits += 1
        elif rec.get("type") == "user":
            content = (rec.get("message") or {}).get("content")
            for b in content if isinstance(content, list) else []:
                if isinstance(b, dict) and b.get("is_error"):
                    failed.add(b.get("tool_use_id"))
    ok = [(n, p) for n, (i, p) in enumerate(writes) if i is None or i not in failed]
    this_turn = next((p for n, p in reversed(ok) if n >= turn_from), "")
    return this_turn, ok[-1][1] if ok else "", other_edits


def brief_still_asks(brief):
    """Whether the brief at `brief` still lists an ask under the person's Waiting on."""
    return bool(brief) and bool(_brief_waiting(brief))


def turn_brief(transcript_path):
    """The brief file the main thread last wrote since the current turn opened, or ""."""
    return brief_activity(transcript_path)[0]


_HEADING_RE = re.compile(r"^\s*#{1,6}\s+(.*?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_ONE_LINE_FENCE_RE = re.compile(r"^\s*(```|~~~).*\S.*\1\s*$")


def _sections(text):
    """Each heading's (title, lines under it), skipping `#` lines inside a fenced block and
    a fence opened and closed on one line. brief.ts's allBounds."""
    found, fenced = [], False
    for line in text.split("\n"):
        line = line.removesuffix("\r")
        if _FENCE_RE.match(line) and not _ONE_LINE_FENCE_RE.match(line):
            fenced = not fenced
        heading = None if fenced else _HEADING_RE.match(line)
        if heading:
            found.append(
                (heading.group(1).replace("**", "").replace("__", "").strip(), [])
            )
        elif found:
            found[-1][1].append(line)
    return found


def waiting_section(text):
    """The person's "Waiting on …" section(s) of a brief, joined: the one named in its
    "Coming up for <name>" heading; else the only one; else "Waiting on Mick|me|you"; else
    all of them. brief.ts's waitingLines, pinned by tests/waiting-cases.ts."""
    sections = _sections(text)
    waiting = [s for s in sections if re.match(r"waiting on\b", s[0], re.IGNORECASE)]
    person = next(
        (
            m.group(1)
            for title, _ in sections
            if (m := re.match(r"coming up for (\S+)$", title, re.IGNORECASE))
        ),
        None,
    )
    named = [
        s
        for s in waiting
        if person
        and re.match(rf"waiting on {re.escape(person)}\b", s[0], re.IGNORECASE)
    ]
    own = [
        s
        for s in waiting
        if re.match(r"waiting on (?:mick|me|you)\b", s[0], re.IGNORECASE)
    ]
    # Two sections under the same heading are both read.
    if named:
        chosen = named
    elif len(waiting) <= 1:
        chosen = waiting
    else:
        chosen = own or waiting
    return "\n".join(line for _, lines in chosen for line in lines)


_W_NUMBERED_RE = re.compile(r"^(\d{1,2})[.)]\s+(.*)$")
_W_SUB_BULLET_RE = re.compile(r"^[-*+]\s+(.*)$")
_W_NOTHING_WAITS_RE = re.compile(r"^(?:none|nothing(?: waits)?)\.?$", re.IGNORECASE)
_W_SAYS_NONE_RE = re.compile(r"^(?:none|nothing)\b", re.IGNORECASE)
_W_CHECKBOX_RE = re.compile(r"^\[[ xX]\]\s+")
_W_CHECKED_RE = re.compile(r"^\[[xX]\]\s+")
_W_ASK_KEY_RE = re.compile(
    r"^(recommend(?:ed|ation)?|blocks?|undo|option\s*(\d{1,2}))\s*:", re.IGNORECASE
)


def waiting_has_asks(text):
    """Whether the brief `text`'s Waiting on section holds an ask: brief.ts's parseWaiting
    returning a non-empty list, by the same reading (pinned by tests/waiting-cases.ts)."""
    asks, top, fenced, none, checked = 0, None, False, False, False
    for line in waiting_section(text).splitlines():
        if not line.strip():
            continue
        if _FENCE_RE.match(line) and not _ONE_LINE_FENCE_RE.match(line):
            fenced = not fenced
        if _FENCE_RE.match(line) or fenced:
            continue
        parts = re.split(r"(`[^`]*`)", line.strip())
        body = "".join(
            p if i % 2 else re.sub(r"\*\*|__", "", p) for i, p in enumerate(parts)
        )
        indent = len(line) - len(line.lstrip())
        number = _W_NUMBERED_RE.match(body)
        is_top = indent <= (3 if top is None else top)
        if number and is_top and top is None:
            top = indent
        numbered = number if number and is_top else None
        bullet = _W_SUB_BULLET_RE.match(body)
        raw = numbered.group(2) if numbered else (bullet.group(1) if bullet else body)
        inner = _W_CHECKBOX_RE.sub("", raw)
        key = _W_ASK_KEY_RE.match(inner)
        sub = not numbered and (key or not is_top or not bullet)
        if (sub and checked) or (not asks and key and not numbered):
            continue
        if asks and sub:
            continue
        checked = bool(_W_CHECKED_RE.match(raw))
        if checked or (not numbered and _W_NOTHING_WAITS_RE.match(inner)):
            continue
        if not asks:
            none = (
                not numbered
                and bool(_W_SAYS_NONE_RE.match(inner))
                and "?" not in inner
                and len(inner.split()) <= 6
            )
        asks += 1
    return asks > 1 or (asks == 1 and not none)


# shortcut: the labels below are how a closing message reported before the brief carried
# status and asks; end-report-reminder still lets them pass for sessions started before.
# Sunset: drop with turn_reported once no running session writes them (by 2027-01-31).
_END_REPORT_LINES = {
    "Changed": r"(?:what\s+(?:i\s+)?)?changed",
    "Your move": r"your\s+move",
}


def turn_reported(transcript_path):
    """Whether a main-thread message since the current turn opened carried the end report."""
    reported = False
    for line in _transcript_lines(transcript_path):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict):
            continue
        if _opens_turn(rec):
            reported = False
        elif rec.get("type") == "assistant" and not rec.get("isSidechain"):
            content = (rec.get("message") or {}).get("content")
            text = "\n".join(
                b.get("text", "")
                for b in (content if isinstance(content, list) else [])
                if isinstance(b, dict) and b.get("type") == "text"
            )
            reported = reported or bool(text and not end_report_missing(text))
    return reported


def end_report_missing(text):
    """The end report's Changed / Your move lines `text` lacks. A line counts as a label
    ("**Changed:**", "Your move:", "What I changed this session:") or a heading
    ("## Changed"); a sentence that opens with the word doesn't."""
    tail = r"(?:\s+this\s+(?:turn|session))?"
    return [
        name
        for name, word in _END_REPORT_LINES.items()
        if not re.search(
            rf"^[\s>*_|-]*{word}{tail}[*_\s]*:|^\s*#+\s*{word}{tail}\s*$",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
    ]


def last_turn_text(transcript_path):
    """The main thread's last text message since the current turn opened ("" when none)."""
    last = ""
    for line in _transcript_lines(transcript_path):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict) or rec.get("isSidechain"):
            continue
        if _opens_turn(rec):
            last = ""
        elif rec.get("type") == "assistant":
            content = (rec.get("message") or {}).get("content")
            blocks = content if isinstance(content, list) else []
            texts = [b.get("text", "") for b in blocks if isinstance(b, dict)]
            last = "\n".join(t for t in texts if t) or last
    return last


# An offer of work Claude could have done: "Want me to…?", "Should I also…?", "Shall I…?",
# "Would you like me to…?", "Let me know if you want…", "Next steps could be…".
_OFFER_RE = re.compile(
    r"(?<!not )(?<!n['’]t )(?<!never )\b(?:want|like) me to\b"
    r"|\bshall i\b|\bwould you prefer i\b|\bwould it help if i\b"
    r"|\bshould i (?:also|go ahead|proceed|continue|now|add|update|fix|write|run|create"
    r"|implement|refactor)\b"
    r"|\b(?:let me know|tell me|say so) (?:if|whether)"
    r" (?:you(?:['’]d| would)? (?:want|like|prefer|need)|i should)\b"
    r"|\bjust say the word\b"
    r"|\bnext steps? (?:could|might|would) (?:be|include)\b|\bnext steps?\s*:"
    r"|\bif you(?:['’]d| would)? (?:like|want|prefer),? i (?:can|could|will|['’]ll)\b"
    r"|\bi (?:can|could) (?:also )?\b.{0,80}\bif you(?:['’]d| would)? (?:like|want|prefer)\b"
    r"|\b(?:happy|glad) to (?!say|report|confirm|see|hear)\b.{0,80}\bif you\b",
    re.IGNORECASE,
)
# The offer is the person's call: a one-way or outward-facing action, or the archive question.
_ONE_WAY_RE = re.compile(
    r"\b(?:merg(?:e|ing)|push(?:ing)?|send(?:ing)?|deploy(?:ing)?|delet(?:e|ing)|spend(?:ing)?"
    r"|pay|buy|purchase|publish|release|ship|overwrite|archive|production|prod"
    r"|prs?|pull requests?|emails?|slack|truncate|rotate|submit|invite|airtable"
    r"|post(?:ing)? (?:it|this|that|the|a|to|in|on)"
    r"|drop (?:the |that |this |old )*(?:table|database|column|index)"
    r"|live (?:database|db|data|site|system|base))\b",
    re.IGNORECASE,
)
# A person as the object ("message Sam", "ask them"): the capital is the name.
_TO_A_PERSON_RE = re.compile(
    r"\b(?i:message|notify|ping|tag|dm|ask|tell|reply)\s+"
    r"(?:him|her|them|@|[A-Z]|(?i:(?:to|in) )?the (?i:team|channel|thread))"
)
# The close already says which rule stopped the work.
_RULE_NAMED_RE = re.compile(
    r"\bone-way\b|\birreversible\b|\bnot reversible\b|\boutward-facing\b|\bshared branch\b"
    r"|\b(?:can['’]?t|cannot|can not) be (?:undone|reverted)\b"
    r"|\b(?:writes?|writing|written) to prod(?:uction)?\b|\bproduction (?:write|data|database)\b"
    r"|\b(?:spends?|costs?) money\b|\b(?:messages?|tags?) a person\b"
    r"|\bneeds? (?:your|the person['’]s|the user['’]s)(?: \S+){0,2}"
    r" (?:sign-?in|sign in|login|password|decision|approval|go-ahead|hands|credentials)\b"
    r"|\b(?:is|it['’]s|that['’]s) your (?:call|decision)\b",
    re.IGNORECASE,
)
_YOUR_MOVE_RE = re.compile(
    rf"[\s>*_|#-]*{_END_REPORT_LINES['Your move']}[*_\s]*(?::|$)", re.IGNORECASE
)
_DETAILS_RE = re.compile(r"[\s*_#-]*details \(skippable\)", re.IGNORECASE)
_QUOTED_RE = re.compile(r'"[^"\n]*"|“[^”\n]*”|`[^`\n]*`')
CLOSING_LINES = 5


def closing_offer(text):
    """The line in `text`'s close that offers undone work, or "". The close is the Your
    move block (judged as one ask: its options can name the one-way action) plus the
    last CLOSING_LINES prose lines of the message and of the part above "Details
    (skippable)". Code blocks, block quotes, table rows and quoted or inline-code spans
    are not Claude offering. Silent when the ask is the person's call (one-way,
    outward-facing, to a person, archive) or the close names the rule that stopped the
    work."""
    prose = re.sub(
        r"^\s*(```|~~~).*?^\s*\1[^\n]*$", "", text, flags=re.DOTALL | re.MULTILINE
    )
    lines = [ln.strip() for ln in prose.splitlines()]
    lines = ["" if ln.startswith((">", "|")) else ln for ln in lines]
    asks = []
    for i, ln in enumerate(lines):
        if _YOUR_MOVE_RE.match(ln):
            rest = lines[i:]
            # A bare label or heading: the ask follows a blank line.
            if rest[1:2] == [""] and ln.rstrip("*_ ").lower().endswith(("move", ":")):
                rest = rest[:1] + rest[2:]
            asks = [rest[: rest.index("")] if "" in rest else rest]
    cut = next((i for i, ln in enumerate(lines) if _DETAILS_RE.match(ln)), len(lines))
    in_move = set(asks[0]) if asks else set()
    for part in (lines[:cut], lines):
        tail = [ln for ln in part if ln][-CLOSING_LINES:]
        asks += [[ln] for ln in tail if ln not in in_move]
    if _RULE_NAMED_RE.search("\n".join(ln for ask in asks for ln in ask)):
        return ""
    for ask in asks:
        whole = "\n".join(ask)
        if _ONE_WAY_RE.search(whole) or _TO_A_PERSON_RE.search(whole):
            continue
        for ln in ask:
            if _OFFER_RE.search(_QUOTED_RE.sub("", ln).replace("*", "")):
                return ln[:300]
    return ""


# ── Readability and hand-off checks on the last message (Stop) ───────────────────
# A reference the reader can't resolve without leaving the message: an issue or PR
# number, a Linear-style ticket, a migration number.
_BARE_REF_RE = re.compile(
    r"(?<![\w/#-])(?:(?i:\bPRs?|\bpull\s+requests?)\s?#?\d+\b|#\d{4,}\b|\bCS-\d+\b"
    r"|(?i:\bmigration)\s+#?\d+\b)"
)
_CODE_FENCE_RE = re.compile(r"^\s*(```|~~~).*?^\s*\1[^\n]*$", re.DOTALL | re.MULTILINE)
_MD_LINK_RE = re.compile(r"\[([^\]\n]*)\]\([^)\s]*\)")
_URL_RE = re.compile(r"\bhttps?://\S+")
_TITLE_QUOTE_RE = re.compile(r'"[^"\n]*[A-Za-z][^"\n]*"|“[^”\n]*”')
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]+")
# a title right after the reference: "PR 1234: Fix the login race", "#1234 (Fix …)"
_TITLE_AFTER_RE = re.compile(r"\s*(?:[:(—–|]|\s-\s|,)\s*")
TITLE_WINDOW = 60
TITLE_WORDS = 3


def _blank(m):
    return re.sub(r"[^\n]", " ", m.group(0))


def _prose(text, link=None):
    """`text` without code blocks, inline code and bare URLs: what the reader reads as
    sentences. Lengths are kept, so offsets still line up with the words around them.
    `link` rewrites each markdown link first, before its URL is blanked."""
    text = _CODE_FENCE_RE.sub(_blank, text)
    text = re.sub(r"`[^`\n]*`", _blank, text)
    if link:
        text = _MD_LINK_RE.sub(link, text)
    return _URL_RE.sub(_blank, text)


def _has_title(prose, start, end):
    """Is the reference at prose[start:end] named: a quoted title within TITLE_WINDOW
    characters, words after it ("PR 12: Fix the race"), or words before it in brackets
    ("Fix the race (#12)")?"""
    near = prose[max(0, start - TITLE_WINDOW) : end + TITLE_WINDOW]
    if any(len(_WORD_RE.findall(q)) >= 2 for q in _TITLE_QUOTE_RE.findall(near)):
        return True
    after = _TITLE_AFTER_RE.match(prose, end)
    if after:
        rest = prose[after.end() : after.end() + TITLE_WINDOW].split("\n")[0]
        if len(_WORD_RE.findall(re.split(r"[.;]", rest)[0])) >= TITLE_WORDS:
            return True
    before = prose[max(0, start - TITLE_WINDOW) : start].split("\n")[-1]
    return (
        before.rstrip().endswith("(") and len(_WORD_RE.findall(before)) >= TITLE_WORDS
    )


def untitled_refs(text):
    """Bare references in `text` (`#1234`, `PR 1234`, `CS-1234`, `migration 1234`) that
    carry no title the reader can go by. A markdown link whose text holds a title beside
    the reference counts as titled; so does a title within TITLE_WINDOW characters."""
    found = []

    def link(m):
        label = m.group(1)
        refs = list(_BARE_REF_RE.finditer(label))
        if refs and len(_WORD_RE.findall(_BARE_REF_RE.sub(" ", label))) >= 2:
            # A titled link: blank it, so its reference isn't read again below.
            return " " * len(m.group(0))
        return label + " " * (len(m.group(0)) - len(label))

    prose = _prose(text, link)
    for m in _BARE_REF_RE.finditer(prose):
        if not _has_title(prose, m.start(), m.end()):
            ref = re.sub(r"\s+", " ", m.group(0))
            if ref not in found:
                found.append(ref)
    return found


# "at this point 3 tests fail" counts, not points to one.
_POINTER_RE = re.compile(
    r"(?<!this )(?<!that )\b(?i:option|point|item)s?\s+(\d+|[A-H])\b(?!\s+[a-z]+s\b)"
)
_POINTER_WORDS_RE = re.compile(r"\s*\**\s*(?:[:(—–]|\s-\s)\s*\**\s*")


def unnamed_pointers(text):
    """ "option N", "point N" or "item N" in `text` whose words the message does not give:
    not beside the mention ("option 2: merge now", "option 2 (merge now)") and not on a
    line that defines it ("2. Merge now", "**Option 2** — merge now")."""
    prose = _prose(text)
    found = []
    for m in _POINTER_RE.finditer(prose):
        label = m.group(1)
        words = _POINTER_WORDS_RE.match(prose, m.end())
        if (
            words
            and len(
                _WORD_RE.findall(prose[words.end() : words.end() + 60].split("\n")[0])
            )
            >= 2
        ):
            continue
        if any(
            len(_WORD_RE.findall(q)) >= 2
            for q in _TITLE_QUOTE_RE.findall(prose[m.end() : m.end() + 8])
        ):
            continue
        defines = re.compile(
            rf"^[ \t>*_#|-]*(?:(?i:option|point|item)[ \t]+)?{re.escape(label)}[ \t*]*[.):—–-][ \t*]*"
            r"[A-Za-z]",
            re.MULTILINE,
        )
        if defines.search(prose):
            continue
        mention = re.sub(r"\s+", " ", m.group(0))
        if mention.lower() not in (f.lower() for f in found):
            found.append(mention)
    return found


def readability_issues(text):
    """One line per problem the readability Stop check found in `text`, or []."""
    issues = []
    refs = untitled_refs(text)
    if refs:
        issues.append(
            "references with no title: "
            + ", ".join(f"`{r}`" for r in refs[:6])
            + ". Give each its title: a markdown link whose text is the title, or the"
            " title in quotes beside the number."
        )
    pointers = unnamed_pointers(text)
    if pointers:
        issues.append(
            "pointers to words this message does not give: "
            + ", ".join(f'"{p}"' for p in pointers[:6])
            + ". Write that option's words where you point to it."
        )
    return issues


HANDOFF_NAMES = (
    "Brian",
    "Huw",
    "Sam",
    "Luca",
    "JP",
    "David",
    "Jenna",
    "Conor",
    "Lucia",
    "Weronika",
)
_LABEL_LINE_RE = re.compile(r"^\s*(?:\*\*[^*\n]{1,40}:?\*\*:?|#{1,6}\s)")


def your_move_block(text):
    """The `**Your move:**` block of `text`: from its label to the next bold label or
    heading, code blocks included ("" when there is none)."""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if _YOUR_MOVE_RE.match(ln):
            block, fence = [ln], False
            for nxt in lines[i + 1 :]:
                if nxt.lstrip().startswith(("```", "~~~")):
                    fence = not fence
                elif not fence and _LABEL_LINE_RE.match(nxt):
                    break
                block.append(nxt)
            return "\n".join(block)
    return ""


def _brief_waiting(brief):
    """The person's Waiting on section of the brief at `brief`, "" when there is none or
    it lists no ask (`- none`)."""
    try:
        with open(brief, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    return waiting_section(text) if waiting_has_asks(text) else ""


def turn_waiting(payload):
    """The person's Waiting on section of the brief written this turn (from the Stop
    `payload`'s transcript), "" when there is none or it lists no ask (`- none`)."""
    return _brief_waiting(turn_brief((payload or {}).get("transcript_path") or ""))


def handoff_signals(text, *names, payload=None):
    """What hands work over in the asks: the Waiting on Mick section of the brief written
    this turn (from the Stop `payload`'s transcript), else `text`'s old Your move block. A
    code block for the person to run, or a colleague's first name (`names`, else
    HANDOFF_NAMES). [] when nothing does."""
    names = names or HANDOFF_NAMES
    block = turn_waiting(payload) or your_move_block(text)
    if not block:
        return []
    found = []
    if re.search(r"^\s*(```|~~~)", block, re.MULTILINE):
        found.append("a code block")
    found += [n for n in names if n and re.search(rf"\b{re.escape(n)}\b", block)]
    return found


# ── Premortem before a plan goes to the person for a yes (Stop) ──────────────────
_NUMBER_WORDS = r"\d+|two|three|four|five|six|seven|eight|nine|ten|several"
_BATCH_RE = re.compile(
    rf"\b(?:{_NUMBER_WORDS})\s+(?:open\s+)?(?:asks|decisions|choices|questions)\b",
    re.IGNORECASE,
)
_YES_ASK_RE = re.compile(
    r"\byes to (?:all|both|each)\b|\brecommend:|\bi recommend\b"
    r"|\b(?:approve|sign off|go-?ahead|green-?light|go ahead|proceed|good to go"
    r"|start (?:on|with)|go with|agree)\b",
    re.IGNORECASE,
)
_PLAN_RE = re.compile(
    r"\b(?:plan|design|approach|architecture|migration|rollout|proposal|strategy"
    r"|phases?|stages?|options?)\b",
    re.IGNORECASE,
)
_LIST_ITEM_RE = re.compile(r"^\s*(?:\d+[.)]|[-*+])\s+\S")
# A question that opens on a routine action is one yes/no, unless it points at the
# laid-out plan ("Ship the rollout plan below?", "Deploy it in these 4 stages?").
_ROUTINE_ASK_RE = re.compile(
    r"^[\s>*_#-]*(?:your\s+move[*_\s]*:[*_\s]*)?"
    r"(?:merge|push|send|book|deploy|ship|archive|publish|post|queue|delete|close)\b"
    r"(?!.*\b(?:below|above|these|following|as follows|plan|steps|stages|phases)\b)",
    re.IGNORECASE,
)
PREMORTEM_MIN_CHARS = 400


_CHANGED_LABEL_RE = re.compile(
    rf"[\s>*_|#-]*{_END_REPORT_LINES['Changed']}[*_\s]*(?::|$)", re.IGNORECASE
)


def _changed_block(lines):
    """Indexes of the Changed block: its label to the next label, blank line or plain
    plan heading ("Design:"), since content asked for comes after Changed."""
    for i, ln in enumerate(lines):
        if _CHANGED_LABEL_RE.match(ln):
            end = i + 1
            while end < len(lines) and lines[end].strip():
                nxt = lines[end]
                if _LABEL_LINE_RE.match(nxt) or (
                    nxt.rstrip().endswith(":")
                    and not _LIST_ITEM_RE.match(nxt)
                    and _PLAN_RE.search(nxt)
                ):
                    break
                end += 1
            return set(range(i, end))
    return set()


def premortem_ask(text, payload=None):
    """Why `text` puts a non-trivial plan, design or batch of decisions to the person
    for a yes ("" when it doesn't): a batch of asks ("Three asks") in the ask, or a
    question naming a plan word, three or more list items and a yes-shaped word. The ask
    is the Your move block, else the last lines; when that finds nothing, the asks of the
    brief written this turn are read as the Your move block and the check runs again.
    Code blocks, quotes and the Changed block don't count."""
    found = _premortem_reason(text)
    asks = "" if found or your_move_block(text) else turn_waiting(payload)
    if asks:
        # An ask's sub-bullets (Recommend:, Option N:) are its lines, not list items.
        asks = re.sub(r"^\s+[-*+]\s+", "", asks, flags=re.MULTILINE)
        found = _premortem_reason(f"{text}\n\n**Your move:**\n{asks}")
    return found


def _premortem_reason(text):
    prose = _CODE_FENCE_RE.sub("", text)
    if len(prose.strip()) < PREMORTEM_MIN_CHARS:
        return ""
    all_lines = prose.splitlines()
    changed = _changed_block(all_lines)
    lines = [
        ln
        for i, ln in enumerate(all_lines)
        if i not in changed and not ln.lstrip().startswith((">", "|"))
    ]
    body = "\n".join(lines)
    move = your_move_block(body)
    ask = _QUOTED_RE.sub(
        "", move or "\n".join([ln for ln in lines if ln.strip()][-CLOSING_LINES:])
    )
    items = sum(1 for ln in lines if _LIST_ITEM_RE.match(ln))
    batch = _BATCH_RE.search(ask)
    # Without a Your move block, "three questions" in the last lines is often a report.
    if (
        batch
        and items >= 2
        and (move or re.search(r"asks|decisions", batch[0], re.IGNORECASE))
    ):
        return f'a batch of decisions ("{batch.group(0)}")'
    questions = [
        ln for ln in ask.splitlines() if "?" in ln and not _ROUTINE_ASK_RE.match(ln)
    ]
    plan = next((m for q in questions if (m := _PLAN_RE.search(q))), None)
    if plan and items >= 3 and _YES_ASK_RE.search(body):
        return f"a {plan.group(0).lower()} with {items} points"
    return ""


def last_message_check(payload_path, check, *args):
    """Run `check` (a function name in this module) on the Stop payload's last assistant
    message, falling back to the transcript's; print one result per line. A check that
    takes a `payload` keyword also gets the payload."""
    with open(payload_path, encoding="utf-8") as f:
        payload = json.load(f)
    last = payload.get("last_assistant_message") or last_turn_text(
        payload.get("transcript_path") or ""
    )
    fn = globals()[check]
    extra = (
        {"payload": payload} if "payload" in inspect.signature(fn).parameters else {}
    )
    result = fn(last, *args, **extra) if last else ""
    if isinstance(result, str):
        result = [result] if result else []
    print("\n".join(result))
