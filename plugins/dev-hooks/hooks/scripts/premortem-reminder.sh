#!/bin/bash
# bet: model presents a plan or a batch of decisions for a yes without a premortem, and the person has to ask for one
# sunset: the premortem skill fires on its own at that moment (headless trigger probe), or the person stops asking for one by hand
# Stop: block once per natural stop when the last message puts a plan or batch of decisions
# to the person (hook_helpers.premortem_ask; the asks of the brief written this turn count
# as the message's Your move block) and thinking-tools:premortem did not run this turn. Skips headless runs. Opt out with DEV_HOOKS_PREMORTEM=false.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

reminder_opt_out DEV_HOOKS_PREMORTEM
reminder_is_headless && exit 0
reminder_stop_init "" --when-active
reminder_once_per_stop premortem

reminder_last_message_check premortem_ask
WHY=$REPLY
[ -z "$WHY" ] && exit 0

RAN=$(PYTHONUTF8=1 python3 -c 'import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); from hook_helpers import turn_invoked; turn_invoked(*sys.argv[2:])' \
  "$REMINDER_LIB_DIR" "$TRANSCRIPT" "${DEV_HOOKS_FACTS_FILE:-}" premortem)
[ "$RAN" = 1 ] && exit 0

reminder_mark_stop
reminder_emit_stop "[premortem] Your last message puts $WHY to the person for a yes, and no premortem ran this turn. Run the thinking-tools:premortem skill on it now (if that skill is not installed, do its steps: assume the plan failed, list the likely causes, rank them). Then rewrite the message: change the plan or the recommendations where a top risk calls for it, and add one line per risk that is left, so the yes is an informed one."
