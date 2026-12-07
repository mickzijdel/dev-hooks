#!/bin/bash
# bet: a session that started agents or sessions keeps doing the work itself, filling its own context
# sunset: overseers reliably delegate edits outside their brief, plan and memory files
# PreToolUse(Edit|Write|NotebookEdit): once a session's main thread has called Agent, Task,
# Workflow, start_session or hand_off_to_session (a tool_use walk of its transcript), an
# edit to a file outside the exempt paths gets one reminder in additionalContext, at most
# once per user turn (keyed on prompt_id). Never blocks. Exempt: .claude/briefs/**,
# .claude/current_plan.md, **/memory/**, and the session scratchpad (/private/tmp/claude-*,
# /tmp/claude-*). A subagent (agent_id in the hook input) is never an overseer, even when it
# calls Agent itself. Opt out with DEV_HOOKS_OVERSEER_REMINDER=false.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

# Sets INPUT, COMMAND (here the file path), CWD, SESSION.
reminder_pre_init DEV_HOOKS_OVERSEER_REMINDER '(.tool_input.file_path // .tool_input.notebook_path)'
FILE=$COMMAND

case "$FILE" in
  */.claude/briefs/* | .claude/briefs/* | */.claude/current_plan.md | .claude/current_plan.md | \
    */memory/* | memory/* | /private/tmp/claude-* | /tmp/claude-*) exit 0 ;;
esac

mapfile -t _ov < <(printf '%s' "$INPUT" |
  jq -r '(.agent_id // ""), (.transcript_path // ""), (.prompt_id // "")' 2>/dev/null)
[ -n "${_ov[0]:-}" ] && exit 0
TRANSCRIPT=${_ov[1]:-}
[ -n "$TRANSCRIPT" ] && [ -f "$TRANSCRIPT" ] || exit 0
# Cheap first pass; the python walk below rules out schema and skill text.
grep -qE '"name": ?"(Agent|Task|Workflow|mcp__ccd_session__(start_session|hand_off_to_session))"' "$TRANSCRIPT" || exit 0
python3 -c 'import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); from hook_helpers import delegated; sys.exit(0 if delegated(sys.argv[2]) else 1)' \
  "$REMINDER_LIB_DIR" "$TRANSCRIPT" || exit 0

# Once per user turn: prompt_id is new with each prompt; without one, the human turn count.
TURN=${_ov[2]:-}
if [ -z "$TURN" ]; then
  TURN=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from hook_helpers import human_turns; print(human_turns(sys.argv[2], "\0") or 0)' \
    "$REMINDER_LIB_DIR" "$TRANSCRIPT")
fi
reminder_fire_once overseer-reminder "$TURN" || exit 0

reminder_emit "You are an overseer: you have started sessions or agents. Delegate this change to a worker (Agent, or start_session for a deliverable of its own) instead of making it yourself, so your context stays small. Make it yourself only when it is the brief or plan file, a memory file, or a one-line fix that a worker would take longer to brief." PreToolUse
