#!/bin/bash
# bet: asked to fix flaky tests or a slow CI test job, the model goes straight to `gh run list`
#      and a fix without loading test-suite-tuning (headless probe 2026-12-09: the skill was
#      picked in 5 of 10 such runs), so it re-fixes flakes main already fixed and widens waits
# sunset: the probe picks the skill on nearly every such prompt without this hook
# UserPromptSubmit hook: when the person's own words ask about flaky tests, a test that times
# out only in the full run, or slow tests or CI, inject one advisory pointing at the
# test-suite-tuning skill. It never blocks: on a match it emits additionalContext and exits 0.
#
# Fires only when ALL hold:
#   • a flake or slowness cue — "flaky"/"flake", "fails randomly/intermittently",
#     "passes alone", "times out in the full run", "slow"/"slower" or "speed up"
#   • a test cue, as a whole word — test(s), spec, suite, CI, e2e, unit, Playwright, Vitest,
#     Jest, pytest, Minitest, merge queue, Mergify — so flaky wifi and a slow page stay quiet
#   • typed — matched on the person's own words, not on a notification or pasted text
#   • once per session
# Replay (2026-12-09, 8,369 logged prompts): six typed prompts match, all six about flaky or
# slow tests.
#
# CRITICAL: a UserPromptSubmit hook's stdout is injected into Claude's context, so this hook
# prints ONLY the structured additionalContext JSON (via reminder_emit_prompt) and otherwise
# stays silent. Opt out with DEV_HOOKS_TEST_SUITE_TUNING=false.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"
reminder_prompt_init DEV_HOOKS_TEST_SUITE_TUNING # sets PROMPT; exits silently if empty/opted-out
reminder_prompt_typed                            # what the person typed, in REPLY
[ -n "$REPLY" ] || exit 0

p="${REPLY,,}"

cue='(flak(y|e|es|iness)|fails?[[:blank:]]+(randomly|intermittently|sometimes|now[[:blank:]]+and[[:blank:]]+then)|pass(es)?[[:blank:]]+(alone|on[[:blank:]]+its[[:blank:]]+own|in[[:blank:]]+isolation)|times?[[:blank:]]+out[[:blank:]]+(only[[:blank:]]+)?(in|under)[[:blank:]]+(the[[:blank:]]+)?(full|whole|loaded)|slow(er|ed|s)?|speed[[:blank:]]+up)'
[[ $p =~ (^|[^a-z])$cue([^a-z]|$) ]] || exit 0
tests='(tests?|specs?|suites?|ci|e2e|unit|playwright|vitest|jest|pytest|minitest|rspec|merge[[:blank:]]+queue|mergify)'
[[ $p =~ (^|[^a-z])$tests([^a-z]|$) ]] || exit 0

reminder_fire_once test_suite_tuning || exit 0

reminder_emit_prompt "This is about flaky or slow tests: load the \`test-suite-tuning\` skill before you look at CI or change a test (phase 2 for flakes, phase 3 for speed). It first reads main and merge-queue history with its scripts (\`ci_failures.sh\`, \`ci_timing.sh\`), drops every test that main, an open PR or another running session already fixed, and proves each fix with a measured rate. No sleeps, blanket retries, looser assertions or longer timeouts."
