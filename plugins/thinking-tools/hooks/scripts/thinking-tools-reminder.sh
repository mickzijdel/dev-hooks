#!/bin/bash
# SessionStart: remind Claude that the thinking-tools skills exist and should be reached for
# PROACTIVELY at the moments they fit — not only when the user says a magic phrase. The skill
# descriptions are trigger lists keyed on user asks; this nudge adds the Claude-side "do it on
# your own initiative" framing. Advisory only: injects additionalContext and exits 0.
#
# Deliberately self-contained: thinking-tools installs without dev-hooks, so this script cannot
# source dev-hooks' lib/reminder-common.sh.
#
# Opt out with THINKING_TOOLS=false (in .claude settings "env").

case "${THINKING_TOOLS:-}" in
  false | 0 | no | off) exit 0 ;;
esac

command -v jq >/dev/null 2>&1 || exit 0

MSG="Reach for the thinking-tools skills (Skill tool) on your own initiative, not only when asked: when the person hands you a task -> \`thinking-tools:brief-back\` (open with the contract sized to the task, keep the session brief current, end with a short closing message in plain prose); before the first edit of a change that is not fully specified -> \`thinking-tools:the-algorithm\` (show its five steps: question requirements, delete, simplify, accelerate, automate); before committing to a non-trivial plan or irreversible change, or presenting a non-trivial plan, design or batch of decisions to the person for a yes -> \`thinking-tools:premortem\`; before claiming something is done/fixed/working -> \`thinking-tools:but-for-real\`; when a plan or draft needs hard, independent critique -> \`thinking-tools:board\`; before returning work you're unsure about -> \`thinking-tools:self-rate\`; after modifying code -> \`thinking-tools:code-simplifier\`; when a significant architectural decision gets made -> \`thinking-tools:adr\`; when a decision, plan, priority call or proposal has real stakes -> \`thinking-tools:ea-mindset\` (counterfactual, opportunity cost, a rough number, the strongest case against); when drawing a conclusion from data -> \`thinking-tools:question-the-numbers\`."
jq -cn --arg msg "$MSG" \
  '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $msg}}'
exit 0
