"""The session-status pane (hooks/status-pane.ts) and end-report-reminder agree on what a
report is: the brief file (which path is a brief) and, for sessions that predate it, the
old end-report labels. A drifted copy doesn't error: the hook would accept a report the
pane can't read, and the pane would show "brief not updated"."""

import re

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
        r'^BRIEF_FILE_RE = re\.compile\(r"([^"]+)"\)', HELPERS_PY, re.MULTILINE
    ).group(1)
    assert ts.replace(r"\/", "/") == py


def test_asks_reads_briefs_as_the_status_pane_does():
    # The asks plugin installs without dev-hooks, so it ships its own copy of the brief
    # format: which file is a session's brief, and how its Path and Coming up sections read.
    # A drifted copy would show a session's step in one pane and not the other.
    shared = (DEV_HOOKS / "hooks" / "brief.ts").read_text()
    assert (ASKS / "hooks" / "brief.ts").read_text() == shared
