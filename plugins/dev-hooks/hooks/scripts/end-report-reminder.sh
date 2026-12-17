#!/bin/bash
# bet: model closes a working turn without bringing the session brief up to date, so the panes show stale status and asks
# sunset: work turns reliably write the brief (State now, Path, Waiting on Mick) unprompted
# Stop: on a turn that did work (a file edit, or DEV_HOOKS_END_REPORT_TOOLS tool calls,
# default 10), block when the main thread wrote no brief file this turn with Write or Edit
# (brief*.md in a scratchpad, or .claude/briefs/*.md: hook_helpers.turn_brief). The brief is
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
from hook_helpers import end_report_missing, turn_activity, turn_brief, turn_reported
with open(sys.argv[2], encoding="utf-8") as f:
    payload = json.load(f)
last = payload.get("last_assistant_message") or ""
path = payload.get("transcript_path") or ""
calls, edits = turn_activity(path)
if last and (edits or calls >= int(sys.argv[3])) and not turn_brief(path):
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
