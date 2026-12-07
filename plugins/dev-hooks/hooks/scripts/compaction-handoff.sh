#!/bin/bash
# bet: model keeps working in place through compaction after compaction, losing decisions each time
# sunset: long sessions hand off on their own before a second compaction
# SessionStart (matcher "compact"): Claude Code raises SessionStart with source "compact"
# right after each compaction, and its additionalContext lands in the compacted
# conversation (PreCompact can't add context). Counts this session's compactions in
# reminder_state_file; from the 2nd on, tells Claude to rewrite its brief and hand off
# rather than continue in place. Opt out with DEV_HOOKS_COMPACTION_HANDOFF=false; the
# threshold is DEV_HOOKS_COMPACTION_HANDOFF_AT (default 2).

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

reminder_opt_out DEV_HOOKS_COMPACTION_HANDOFF
# A claude -p or SDK run has no one to hand off to.
reminder_is_headless && exit 0
reminder_session_init
[ "$(printf '%s' "$INPUT" | jq -r '.source // ""' 2>/dev/null)" = compact ] || exit 0
[ "$SESSION" = nosession ] && exit 0

reminder_state_file compactions
COUNT=$(cat "$REPLY" 2>/dev/null)
case "$COUNT" in '' | *[!0-9]*) COUNT=0 ;; esac
COUNT=$((COUNT + 1))
printf '%s' "$COUNT" >"$REPLY" 2>/dev/null

AT="${DEV_HOOKS_COMPACTION_HANDOFF_AT:-2}"
case "$AT" in '' | *[!0-9]*) AT=2 ;; esac
[ "$COUNT" -lt "$AT" ] && exit 0

reminder_emit_session "[compaction-handoff] This session has compacted $COUNT times. Rewrite the brief file, then hand off: call hand_off_to_session (desktop app) or start a new session with the brief. Do not continue in place."
