#!/bin/bash
# bet: model hands the person (or a colleague) steps it could have done itself
# sunset: the asks hold only what needs the person's sign-in, decision or hands
# Stop: block once when the asks hold a code block (a command for the person to run) or a
# colleague's first name (a step handed to someone else), and ask Claude to justify each
# hand-over or do the step itself. The asks are the Waiting on Mick section of the brief
# written this turn, else (a session that predates it) the old `**Your move:**` block of
# Claude's last message (hook_helpers.handoff_signals). Names come
# from DEV_HOOKS_HANDOFF_NAMES (comma-separated; default below). One pass per message
# (reminder_once_per_stop), so it never loops. Skips headless runs. Opt out with
# DEV_HOOKS_HANDOFF=false.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

reminder_opt_out DEV_HOOKS_HANDOFF
reminder_is_headless && exit 0
reminder_stop_init "" --when-active
reminder_once_per_stop handoff

# Set but empty: no names, only the code-block check.
NAMES="${DEV_HOOKS_HANDOFF_NAMES-Brian,Huw,Sam,Luca,JP,David,Jenna,Conor,Lucia,Weronika}"
IFS=, read -ra NAME_LIST <<<"$NAMES"
reminder_last_message_check handoff_signals "${NAME_LIST[@]:-}"
[ -z "$REPLY" ] && exit 0
FOUND=$(printf '%s' "$REPLY" | paste -sd, - | sed 's/,/, /g')

reminder_mark_stop
reminder_emit_stop "[handoff] Your asks for the person hand work over ($FOUND). For each step you hand over, name what only Mick or that person can supply (password, sign-in, a one-way decision, hands), and what you searched first (connectors, Claude in Chrome, CLI, the Slack thread, Asana, session transcripts). If you cannot name both, do the step yourself."
