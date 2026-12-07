#!/bin/bash
# bet: model's last message points at things the reader can't resolve without scrolling or a browser
# sunset: last messages reliably title every PR/ticket number and repeat the words of any "option N"
# Stop: block once when Claude's last message has (a) a bare `#1234`, `PR 1234`, `CS-1234` or
# `migration 1234` with no title beside it (a markdown link whose text is the title, or a
# quoted or plain title within about 60 characters), or (b) "option N", "point N" or "item
# N" without that option's words in the message. Prose only: code blocks, inline code and
# URLs don't count. One fix-it pass per message (reminder_once_per_stop), so it never loops.
# Skips headless runs, whose last message nobody reads. Opt out with
# DEV_HOOKS_READABILITY=false.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

reminder_opt_out DEV_HOOKS_READABILITY
reminder_is_headless && exit 0
reminder_stop_init "" --when-active
reminder_once_per_stop readability

reminder_last_message_check readability_issues
[ -z "$REPLY" ] && exit 0
ISSUES=$(printf '%s\n' "$REPLY" | sed 's/^/- /')

reminder_mark_stop
reminder_emit_stop "[readability] Your last message is read cold, without the conversation above it. Fix these lines in it:
$ISSUES
Change only those lines; keep the rest of the message as it was."
