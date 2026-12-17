"""The session-status pane (hooks/status-pane.ts) and end-report-reminder agree on what a
report is: the brief file (which path is a brief) and, for sessions that predate it, the
old end-report labels. A drifted copy doesn't error: the hook would accept a report the
pane can't read, and the pane would show "brief not updated"."""

import json
import re
import sys

from conftest import ASKS, DEV_HOOKS, HOOKS

PANE_TS = (DEV_HOOKS / "hooks" / "status-pane.ts").read_text()
HELPERS_PY = (HOOKS / "lib" / "hook_helpers.py").read_text()


def test_end_report_labels_match_the_hook():
    mirrored = dict(
        re.findall(
            r"^\s+(changed|yourMove): String\.raw`([^`]+)`,", PANE_TS, re.MULTILINE
        )
    )
    canon = dict(
        re.findall(r'^\s+"(Changed|Your move)": r"([^"]+)",', HELPERS_PY, re.MULTILINE)
    )
    assert mirrored == {"changed": canon["Changed"], "yourMove": canon["Your move"]}


def test_label_suffix_matches_the_hook():
    mirrored = re.search(
        r"^const TAIL = String\.raw`([^`]+)`", PANE_TS, re.MULTILINE
    ).group(1)
    canon = re.search(r'^\s+tail = r"([^"]+)"', HELPERS_PY, re.MULTILINE).group(1)
    assert mirrored == canon


def test_end_report_hook_finds_briefs_as_the_panes_do():
    # end-report-reminder passes a turn that wrote the brief; the panes read status and asks
    # from the same file. A drifted pattern would pass a turn whose brief no pane reads.
    ts = re.search(
        r"^const STATUS_FILE = /(.+)/$",
        (DEV_HOOKS / "hooks" / "brief.ts").read_text(),
        re.MULTILINE,
    ).group(1)
    py = re.search(
        r'^BRIEF_FILE_RE = re\.compile\(\s*r"([^"]+)"\s*\)', HELPERS_PY, re.MULTILINE
    ).group(1)
    assert ts.replace(r"\/", "/") == py
    brief = re.compile(py)
    for path in (
        "/s/scratchpad/brief.md",
        "/s/scratchpad/brief-pane.md",
        "/r/.claude/briefs/x.md",
    ):
        assert brief.search(path), path
    for path in ("/s/scratchpad/briefing-notes.md", "/s/scratchpad/notes/brief-x.md"):
        assert not brief.search(path), path


def test_handoff_picks_the_waiting_section_as_the_panes_do():
    # brief.ts's waitingLines picks the person's Waiting on section (by the Coming up
    # heading's name, else Mick/me/you, else all of them); the handoff hook must pick the same.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HOOKS / "lib"))
    from hook_helpers import waiting_has_asks, waiting_section

    source = (DEV_HOOKS / "tests" / "waiting-cases.ts").read_text()
    cases = json.loads(re.search(r"= (\[.*\])\s*$", source, re.DOTALL).group(1))
    assert len(cases) >= 7
    for case in cases:
        assert waiting_section(case["text"]) == "\n".join(case["lines"] or []), case[
            "name"
        ]
        if "asks" in case:
            assert waiting_has_asks(case["text"]) == case["asks"], case["name"]


def test_asks_reads_briefs_as_the_status_pane_does():
    # The asks plugin installs without dev-hooks, so it ships its own copy of the brief
    # format: which file is a session's brief, and how its Path and Coming up sections read.
    # A drifted copy would show a session's step in one pane and not the other.
    shared = (DEV_HOOKS / "hooks" / "brief.ts").read_text()
    assert (ASKS / "hooks" / "brief.ts").read_text() == shared
