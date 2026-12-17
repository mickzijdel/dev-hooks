#!/bin/bash
# bet: model closes a working turn without bringing the session brief up to date, so the panes show stale status and asks
# sunset: work turns reliably write the brief (State now, Path, Waiting on Mick) unprompted
# Stop: on a turn that did work (a file edit other than to the brief, or
# DEV_HOOKS_END_REPORT_TOOLS tool calls, default 10, in a session that has written a brief,
# or one call to a tool that does more than read while the brief still lists an ask),
# block when the main thread wrote no brief file this turn with Write or Edit (brief.md or
# brief-<topic>.md in a scratchpad, or .claude/briefs/*.md: hook_helpers.brief_activity). A
# read-only turn in a session with no brief passes. The brief is
# where the session-status and Asks panes read status and asks; the closing message stays
# plain prose. --when-active: it also checks the reply another Stop hook forced, still
# blocking at most once per natural stop. Skips headless runs (claude -p, the Agent SDK),
# whose panes nobody reads. Opt out with DEV_HOOKS_END_REPORT=false.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

reminder_opt_out DEV_HOOKS_END_REPORT
reminder_is_headless && exit 0
reminder_stop_init "" --when-active

reminder_once_per_stop end-report

reminder_mktemp
printf '%s' "$INPUT" >"$REPLY"
OWED=$(
  python3 - "$SELF_DIR/lib" "$REPLY" "${DEV_HOOKS_END_REPORT_TOOLS:-10}" <<'PYEOF'
import json, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from hook_helpers import (
    brief_activity,
    brief_still_asks,
    end_report_missing,
    turn_activity,
    turn_reported,
)
with open(sys.argv[2], encoding="utf-8") as f:
    payload = json.load(f)
last = payload.get("last_assistant_message") or ""
path = payload.get("transcript_path") or ""
calls, acts = turn_activity(path)
wrote_now, brief, edits = brief_activity(path)
# Work: a file edit other than to the brief, a long turn in a session that keeps a brief,
# or any call that does more than read while the brief still lists an ask (the person may
# have answered it in chat, and the Asks pane shows it again until the brief drops it).
# A read-only turn in a session with no brief needs none.
worked = (
    edits
    or (brief and calls >= int(sys.argv[3]))
    or (acts and brief_still_asks(brief))
)
if last and worked and not wrote_now:
    # shortcut: a session started before the brief carried status still closes with Changed
    # and Your move lines (or one line after such a report); let it through. Sunset: drop
    # with end_report_missing and turn_reported once no running session writes them
    # (by 2027-01-31).
    old = not end_report_missing(last) or (
        "\n" not in last.strip() and turn_reported(path)
    )
    if not old:
        print("brief")
PYEOF
)
[ -z "$OWED" ] && exit 0

reminder_mark_stop
reminder_emit_stop "[end-report] This turn did work, and you did not update the session brief. The Session status and Asks panes read status and asks from the brief, not from your message. Update it now with Write or Edit (brief-<topic>.md in your scratchpad, else .claude/briefs/<topic>.md): State now, Path, and Waiting on Mick (- none, or one numbered line per ask with its Recommend, Blocks and Undo sub-bullets). Then send a short closing message in plain prose: what is different now, and each action still waiting on the person, one line each."
