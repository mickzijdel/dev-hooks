#!/bin/bash
# Shared preamble + helpers for the "reminder" hooks. PostToolUse(Write|Edit|MultiEdit)
# hooks source it and call `reminder_init <OPT_OUT_ENV_VAR>`; Stop hooks source it and
# call `reminder_opt_out` / `reminder_stop_init` instead (reminder_init's payload schema
# is PostToolUse-specific). Reach for the other helpers as needed.
#
# On any gate miss reminder_init exits 0 (silent). On success it sets these in the
# caller's scope:
#   INPUT   — raw hook stdin
#   FILE    — .tool_input.file_path
#   SESSION — .session_id (or "nosession")
#   TOOL    — .tool_name (Write / Edit / MultiEdit / …)
#   BASE    — basename of FILE
#
# Sourced, not executed: `exit` here terminates the hook, exactly as the inline code did.

# Exit 0 (silent) when the named env var opts the hook out — the per-repo/user
# opt-out documented in each hook's header ("DEV_HOOKS_X=false in settings env").
reminder_opt_out() {
  # Indirect expansion: $1 is the *name* of the opt-out var.
  case "${!1:-}" in
    false | 0 | no | off) exit 0 ;;
  esac
}

reminder_init() {
  reminder_opt_out "$1"

  INPUT=$(cat 2>/dev/null)
  # One jq spawn for all three scalars. A file path containing a newline would mis-split;
  # accepted edge — such paths don't occur in practice and only cost a silent exit.
  local _ri
  mapfile -t _ri < <(printf '%s' "$INPUT" |
    jq -r '(.tool_input.file_path // ""), (.session_id // "nosession"), (.tool_name // "")' 2>/dev/null)
  FILE=${_ri[0]:-}
  [ -z "$FILE" ] && exit 0
  # SESSION/TOOL/BASE are consumed by the sourcing hook, not here.
  # shellcheck disable=SC2034
  SESSION=${_ri[1]:-nosession}
  # shellcheck disable=SC2034
  TOOL=${_ri[2]:-}
  # shellcheck disable=SC2034
  BASE=${FILE##*/}
}

# Sets CONTENT to everything the tool call writes: Write's content, Edit's new_string,
# and every MultiEdit edits[].new_string. The single source of payload-schema knowledge —
# extend HERE when the schema grows, so all content-reading hooks stay in sync.
reminder_content() {
  # shellcheck disable=SC2034
  CONTENT=$(printf '%s' "$INPUT" | jq -r '(.tool_input.content // "")
    + "\n" + (.tool_input.new_string // "")
    + "\n" + ([.tool_input.edits[]?.new_string // ""] | join("\n"))' 2>/dev/null)
}

# Sets OLD to the text the tool call replaces (Edit old_string, MultiEdit edits[].old_string)
# — the "was it already there?" side of reminder_content.
reminder_old_content() {
  # shellcheck disable=SC2034
  OLD=$(printf '%s' "$INPUT" | jq -r '(.tool_input.old_string // "")
    + "\n" + ([.tool_input.edits[]?.old_string // ""] | join("\n"))' 2>/dev/null)
}

# Stop-hook preamble: read hook stdin into INPUT, resolve TRANSCRIPT and SESSION, and
# exit 0 (silent) when the given sentinel string already appears in the transcript — the
# once-per-session guard: the sentinel is embedded in the hook's own reminder, so
# finding it means we already prompted, and a re-fire would loop the Stop hook.
# Pass "" as the sentinel to skip the guard (a hook managing its own re-arm state).
# Exits on stop_hook_active unless $2 is --when-active, for a ground-truth hook that caps
# its own blocks: verify-work.
reminder_stop_init() {
  INPUT=$(cat 2>/dev/null)
  local _si
  mapfile -t _si < <(printf '%s' "$INPUT" |
    jq -r '(.transcript_path // ""), (.session_id // "nosession"), (.stop_hook_active // false)' 2>/dev/null)
  TRANSCRIPT=${_si[0]:-}
  # shellcheck disable=SC2034
  SESSION=${_si[1]:-nosession}
  # The dev-hooks mod marks its session and runs the Stop hooks itself (setting
  # DEV_HOOKS_ORCHESTRATED), so this direct run stands down. Matched on the session id:
  # a nested claude inherits the marker but not the id.
  [ -n "${DEV_HOOKS_MOD_SESSION:-}" ] && [ "$DEV_HOOKS_MOD_SESSION" = "$SESSION" ] &&
    [ -z "${DEV_HOOKS_ORCHESTRATED:-}" ] && exit 0
  # At most one forced continuation per natural stop
  STOP_HOOK_ACTIVE=${_si[2]:-false}
  [ "$STOP_HOOK_ACTIVE" = "true" ] && [ "${2:-}" != "--when-active" ] && exit 0
  if [ -n "$1" ] && [ -n "$TRANSCRIPT" ] && [ -f "$TRANSCRIPT" ]; then
    grep -qF "$1" "$TRANSCRIPT" 2>/dev/null && exit 0
  fi
}

# Session start as a `git log --since` argument, in $REPLY (empty when unknown).
# It is the transcript's first timestamp (hook_helpers.session_start) — git parses that ISO
# fractional-Z form as-is. Needs $TRANSCRIPT, i.e. reminder_stop_init must have run first.
#
# Why every Stop hook that looks at "this session's work" needs it: CLAUDE.md mandates
# incremental commits, so by the time Stop fires the tree is usually clean and
# `git status --porcelain` / `git diff HEAD` see nothing. Without this, such a hook
# measures only the sessions that forgot to commit.
#
# Cached per session in the state dir since the transcript's head never changes. Keyed on a real session
# id and checked against the transcript path, so a reused id or a rewritten transcript is
# recomputed. Empty answers are not cached.
reminder_session_since() {
  REPLY=""
  [ -n "$TRANSCRIPT" ] && [ -f "$TRANSCRIPT" ] || return 0
  if [ -z "${SESSION:-}" ] || [ "$SESSION" = nosession ]; then
    _reminder_session_since_compute
    return 0
  fi
  local _cache _path _stamp
  reminder_state_file session-since
  _cache=$REPLY
  if { IFS= read -r _path && IFS= read -r _stamp; } 2>/dev/null <"$_cache" &&
    [ "$_path" = "$TRANSCRIPT" ] && [ -n "$_stamp" ]; then
    REPLY=$_stamp
    return 0
  fi
  _reminder_session_since_compute
  [ -n "$REPLY" ] || return 0
  # temp + mv: concurrent Stop hooks race to fill it
  printf '%s\n%s\n' "$TRANSCRIPT" "$REPLY" >"$_cache.$$" 2>/dev/null &&
    mv -f "$_cache.$$" "$_cache" 2>/dev/null
  return 0
}

_reminder_session_since_compute() {
  REPLY=""
  # hook_helpers.session_start is the single implementation, so this cannot drift from the
  # python side that untracked_since uses.
  # Gate on the call SUCCEEDING, not on a non-empty answer: an empty answer is python
  # rejecting the stamp, and falling through on it would let jq re-supply the very value
  # session_start threw out.
  if REPLY=$(
    python3 - "$REMINDER_LIB_DIR" "$TRANSCRIPT" <<'PYEOF' 2>/dev/null
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from hook_helpers import session_start

sys.stdout.write(session_start(sys.argv[2]))
PYEOF
  ); then
    return 0
  fi
  # No python3: jq, plus a shape check mirroring hook_helpers.session_start.
  #
  # Why the check is this thorough: `git log --since=` never rejects a malformed stamp, it
  # reinterprets it (measured: 63 commits against 297 for "2026-01-32T00:00:00.000Z"), so
  # anything let through is a wrong answer rather than an error — and anything wrongly
  # REJECTED blanks REPLY, which hides the session's commits just as quietly. The rules
  # below each cost a round of that.
  # first(), not head -n1: a stamp holding a newline must reach the shape check whole
  REPLY=$(head -n 50 "$TRANSCRIPT" |
    jq -nRr 'first(inputs | fromjson? | select(type == "object" and (.timestamp | type) == "string") | .timestamp)' 2>/dev/null)
  # Anchored, with every field checked numerically: character classes cannot express month
  # lengths and leap years, or a UTC offset whose TOTAL must be under 24h (+02:99 is valid,
  # normalising to +03:39; +23:99 is not). Hour 24 is rejected, as session_start_epoch does.
  # test_jq_stamp_mirror_agrees_with_python sweeps generated stamps through this and
  # hook_helpers.session_start, and mutation-tests every branch below.
  local _iso _y _m _d _hh _mm _ss _sign _offbody _oh _om _os _max
  _iso='^([0-9]{4})-([0-9]{2})-([0-9]{2})'
  _iso="$_iso"'([T ]([0-9]{2}):([0-9]{2})(:([0-9]{2})(\.[0-9]+)?)?'
  # The offset body is captured whole and parsed separately: one pattern with each colon
  # independently optional accepts mixed separators like "+0000:30", which python rejects.
  # No length cap: datetime.isoformat() emits +00:00:00.123456, fifteen characters. The
  # two alternatives below do the real validation, so an open capture admits nothing.
  _iso="$_iso"'(Z|([+-])([0-9:.]{2,}))?)?$'
  if [[ ! $REPLY =~ $_iso ]]; then
    REPLY=""
    return 0
  fi
  _y=$((10#${BASH_REMATCH[1]}))
  _m=$((10#${BASH_REMATCH[2]}))
  _d=$((10#${BASH_REMATCH[3]}))
  _hh=${BASH_REMATCH[5]:-00}
  _mm=${BASH_REMATCH[6]:-00}
  _ss=${BASH_REMATCH[8]:-00}
  _sign=${BASH_REMATCH[11]:-}
  _offbody=${BASH_REMATCH[12]:-}
  _oh=00
  _om=00
  _os=00
  if [ -n "$_sign" ]; then
    # One separator style throughout, or none — never a mix.
    if [[ $_offbody =~ ^([0-9]{2})(:([0-9]{2})(:([0-9]{2})(\.[0-9]+)?)?)?$ ]]; then
      _oh=${BASH_REMATCH[1]}
      _om=${BASH_REMATCH[3]:-00}
      _os=${BASH_REMATCH[5]:-00}
    elif [[ $_offbody =~ ^([0-9]{2})([0-9]{2})(([0-9]{2})(\.[0-9]+)?)?$ ]]; then
      _oh=${BASH_REMATCH[1]}
      _om=${BASH_REMATCH[2]}
      _os=${BASH_REMATCH[4]:-00}
    else
      REPLY=""
      return 0
    fi
  fi
  _hh=$((10#$_hh))
  _mm=$((10#$_mm))
  _ss=$((10#$_ss))

  case $_m in
    2) _max=28 ;;
    4 | 6 | 9 | 11) _max=30 ;;
    *) _max=31 ;;
  esac
  if [ "$_m" -eq 2 ] &&
    { [ $((_y % 4)) -eq 0 ] && { [ $((_y % 100)) -ne 0 ] || [ $((_y % 400)) -eq 0 ]; }; }; then
    _max=29
  fi

  # Deliberate divergence: session_start also needs .timestamp() to succeed, which
  # underflows within the local UTC offset of datetime.min — here 0001-01-01 alone, and
  # which instants qualify is timezone-dependent, so no portable shell check expresses it.
  # The mirror over-accepts it, the recoverable direction.
  if [ "$_y" -lt 1 ] || [ "$_m" -lt 1 ] || [ "$_m" -gt 12 ] ||
    [ "$_d" -lt 1 ] || [ "$_d" -gt "$_max" ] ||
    [ "$_hh" -gt 23 ] || [ "$_mm" -gt 59 ] || [ "$_ss" -gt 59 ]; then
    REPLY=""
    return 0
  fi
  if [ -n "$_sign" ] &&
    [ $((10#$_oh * 3600 + 10#$_om * 60 + 10#$_os)) -ge 86400 ]; then
    REPLY=""
  fi
}

# ── PreToolUse(Bash) helpers ─────────────────────────────────────────────────────
# PreToolUse preamble for Bash-command guards: opt-out, read stdin, and set in the
# caller's scope:
#   INPUT    — raw hook stdin
#   COMMAND  — .tool_input.command (the bash command about to run; may be multi-line)
#   CWD      — .cwd (where it will run; falls back to $PWD)
#   SESSION  — .session_id (or "nosession")
# Exits 0 (silent → normal permission flow) on opt-out or when there's no command.
# COMMAND is read on its own (not via mapfile) so a multi-line command isn't truncated.
# An optional jq filter ($2) reads another tool's text into COMMAND (an Agent prompt, say).
reminder_pre_init() {
  reminder_opt_out "$1"
  INPUT=$(cat 2>/dev/null)
  COMMAND=$(printf '%s' "$INPUT" | jq -r "${2:-.tool_input.command} // \"\"" 2>/dev/null)
  [ -z "$COMMAND" ] && exit 0
  reminder_cwd_session
}

# PostToolUse(Bash) preamble: opt-out, then from stdin set INPUT and COMMAND
# (.tool_input.command, read here rather than via reminder_init so a multi-line command
# isn't truncated); exits 0 when there is no command. Deliberately does NOT set CWD/SESSION
# — see reminder_cwd_session, which the caller runs after its command-shape match.
reminder_post_bash_init() {
  reminder_opt_out "$1"
  INPUT=$(cat 2>/dev/null)
  COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // ""' 2>/dev/null)
  [ -z "$COMMAND" ] && exit 0
}

# From INPUT set CWD (.cwd, → $PWD) and SESSION (.session_id), in one jq pass.
# The tail of the PreToolUse(Bash)/UserPromptSubmit/SessionStart preambles, and public
# because the PostToolUse(Bash) hooks call it *themselves*, after their command-shape
# match: those run on every Bash tool call, so the second jq spawn is deliberately not
# paid by a `git status` that the hook is going to ignore anyway. Call it before any
# reminder_emit_* — SESSION is what makes the fire log attributable to a repo (a session
# id resolves to its transcript under ~/.claude/projects/<dir>/<session>.jsonl), and a
# hook that emits without it logs "nosession" and cannot be evaluated by the Retire pass.
reminder_cwd_session() {
  local _cs
  mapfile -t _cs < <(printf '%s' "$INPUT" |
    jq -r '(.cwd // ""), (.session_id // "nosession")' 2>/dev/null)
  # shellcheck disable=SC2034
  CWD=${_cs[0]:-$PWD}
  [ -z "$CWD" ] && CWD=$PWD
  # shellcheck disable=SC2034
  SESSION=${_cs[1]:-nosession}
}

# Does this path name a file whose *contents* are secret values? Judged on the
# basename as literal text, so an absolute, relative, or quoted path reads alike.
reminder_is_secret_path() {
  local base=${1##*/}
  # Templates and public key halves carry placeholders, not values.
  case "$base" in
    *.example | *.sample | *.template | *.dist | *.pub) return 1 ;;
  esac
  case "$base" in
    .env | .env.* | *.key | *.pem | *.p12 | *.pfx | *.jks | *.keystore | \
      id_rsa | id_dsa | id_ecdsa | id_ed25519 | \
      .netrc | .pgpass | .npmrc | .pypirc | .git-credentials | \
      credentials | credentials.json | credentials.yml.enc | \
      client_secret*.json | service*account*.json | \
      secrets.json | secrets.yml | secrets.yaml) return 0 ;;
  esac
  # gh keeps its OAuth token in hosts.yml when no keyring is available, and docker its
  # registry logins in config.json when no credential store is set; the names alone are
  # too common to match without their directory.
  case "$1" in
    *gh/hosts.yml | *gh/hosts.yaml | *.docker/config.json) return 0 ;;
  esac
  return 1
}

# Emit a PreToolUse permission decision ("deny" | "ask") with a reason, then exit 0.
# Safe commands never call this — the hook stays silent and the normal permission flow
# proceeds. We never emit "allow": that would bypass the user's own allowlist.
reminder_emit_decision() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  jq -cn --arg decision "$1" --arg reason "$2" \
    '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: $decision, permissionDecisionReason: $reason}}'
  exit 0
}

# PostToolUse result <- JSON file $2. MCP tools ($1) use updatedMCPToolOutput, others updatedToolOutput.
reminder_emit_tool_output() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  local field=updatedToolOutput
  case "$1" in mcp__*) field=updatedMCPToolOutput ;; esac
  jq -c --arg f "$field" '{hookSpecificOutput: {hookEventName: "PostToolUse", ($f): .}}' "$2"
  exit 0
}

# Per-session state file, keyed on hook name + $SESSION (+ an optional extra key), under
# $XDG_STATE_HOME/dev-hooks: not $TMPDIR, which a reboot empties while a resumed session keeps
# its id. Sets REPLY to the path. reminder_fire_once tracks bare existence through it;
# hooks that must re-arm (compress-comments-reminder) read/write a value there instead.
# Once a day, files untouched for 30 days are pruned.
reminder_state_file() {
  local root="${XDG_STATE_HOME:-$HOME/.local/state}/dev-hooks" day
  printf -v day '%(%F)T' -1
  if [ ! -e "$root/.pruned-$day" ]; then
    mkdir -p "$root" 2>/dev/null
    find "$root" -mindepth 2 -type f -mtime +30 -delete 2>/dev/null
    rm -f "$root"/.pruned-* 2>/dev/null
    : >"$root/.pruned-$day" 2>/dev/null
  fi
  mkdir -p "$root/$1" 2>/dev/null
  REPLY="$root/$1/${SESSION:-nosession}${2:+-$2}"
}

# Fire-at-most-once guard. Needs $SESSION, i.e. reminder_init/reminder_stop_init must
# have run. Callers:
#   reminder_fire_once <name> [extra] || exit 0
reminder_fire_once() {
  reminder_state_file "$1" "$2"
  [ -e "$REPLY" ] && return 1
  : >"$REPLY" 2>/dev/null
  return 0
}

# A `claude` started from another session's shell (a fan-out script, `claude -p` in a Bash
# call): a program writes its prompts and reads its replies. Claude Code gives every process it
# starts CLAUDE_CODE_CHILD_SESSION, this hook included, so only the claude process's own
# environment tells: one a person started has none. Mirrored by voice_is_nested_run and by the
# mod, which reads that environment as $.env.
# Linux reads /proc; macOS has none, so there `ps e` prints the environment after the command
# line, which is cut off first: an argument may quote the variable.
# The two copies must stay equal and can't be shared across plugins.
# jscpd:ignore-start
reminder_is_nested_run() {
  case "${CLAUDE_PID:-}" in '' | *[!0-9]*) return 1 ;; esac
  if [ -r "/proc/$CLAUDE_PID/environ" ]; then
    grep -qz '^CLAUDE_CODE_CHILD_SESSION=' "/proc/$CLAUDE_PID/environ"
  else
    local args all
    args=$(ps ww -o command= -p "$CLAUDE_PID" 2>/dev/null) || return 1
    all=$(ps eww -o command= -p "$CLAUDE_PID" 2>/dev/null)
    [[ ${all#"$args"} == *' CLAUDE_CODE_CHILD_SESSION='* ]]
  fi
}
# jscpd:ignore-end

# A throwaway session whose fires and prompts would skew automation-review's counts:
# a made-up id (a hand-run smoke test), a `claude -p` probe run from Claude Code's
# scratchpad, a replay harness (DEV_HOOKS_PROBE set, or a disposable clone under
# ~/.cache), or a nested run. Mirrored by _voice_log_fire in the writing plugin, which can't
# source this, and by isProbeSession in the mod (hooks/nudge-outcomes.ts), pinned by
# test_nudge_parity.py.
reminder_is_probe_session() {
  [[ ${SESSION:-} =~ ^[0-9a-f]{8}-[0-9a-f]{4}- ]] || return 0
  case "${DEV_HOOKS_PROBE:-}" in 1 | true | yes | on) return 0 ;; esac
  case "${CWD:-$PWD}" in /tmp/claude-* | /private/tmp/claude-* | "$HOME"/.cache/*) return 0 ;; esac
  reminder_is_nested_run && return 0
  return 1
}

# Opt-in fire telemetry: when DEV_HOOKS_FIRE_LOG is explicitly enabled, append one JSONL line
# per emitted reminder to ~/.claude/automation-review/hook-fires.jsonl, so automation-review's
# Retire pass can see which hooks actually fire (and which never do). OFF by default —
# no surprise writes, and the test suite (which shares $HOME) stays clean. Best-effort: never
# fails the hook. $1 = firing hook's basename.
_reminder_log_fire() {
  case "${DEV_HOOKS_FIRE_LOG:-}" in 1 | true | yes | on) ;; *) return 0 ;; esac
  reminder_is_probe_session && return 0
  local dir="$HOME/.claude/automation-review"
  [ -d "$dir" ] || return 0
  printf '{"hook":"%s","session":"%s","ts":%s}\n' \
    "$1" "${SESSION:-nosession}" "$(date +%s 2>/dev/null || echo 0)" \
    >>"$dir/hook-fires.jsonl" 2>/dev/null || true
}

# Emit an advisory reminder (additionalContext) and exit 0 — never blocks. The event is
# PostToolUse unless $2 names another (PostToolUseFailure takes the same answer shape).
reminder_emit() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  jq -cn --arg msg "$1" --arg event "${2:-PostToolUse}" \
    '{hookSpecificOutput: {hookEventName: $event, additionalContext: $msg}}'
  exit 0
}

# SessionStart preamble: read hook stdin into INPUT and set in the caller's scope:
#   DIR     — .cwd, the project directory the session opened in (falls back to $PWD)
#   SESSION — .session_id (or "nosession")
# No opt-out argument: SessionStart hooks gate differently from one another (a plain env
# var, a CLAUDE.md marker, an ownership heuristic), so each calls reminder_opt_out itself.
reminder_session_init() {
  INPUT=$(cat 2>/dev/null)
  reminder_cwd_session
  # SessionStart hooks name the project directory DIR; CWD is reminder_cwd_session's.
  # shellcheck disable=SC2034
  DIR=$CWD
}

# Emit a SessionStart advisory (additionalContext is injected into Claude's context at the
# start of the session) and exit 0 — never blocks.
reminder_emit_session() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  jq -cn --arg msg "$1" '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $msg}}'
  exit 0
}

# ── UserPromptSubmit helpers ─────────────────────────────────────────────────────
# UserPromptSubmit preamble: opt-out, read stdin, and set in the caller's scope:
#   INPUT   — raw hook stdin
#   PROMPT  — .prompt (the submitted prompt; may be multi-line)
#   CWD     — .cwd (→ $PWD)   SESSION — .session_id (or "nosession")
# Exits 0 (silent) on opt-out or empty prompt. PROMPT is read on its own (not via
# mapfile) so a multi-line prompt isn't truncated — mirrors reminder_pre_init.
reminder_prompt_init() {
  reminder_opt_out "$1"
  INPUT=$(cat 2>/dev/null)
  # shellcheck disable=SC2034
  PROMPT=$(printf '%s' "$INPUT" | jq -r '.prompt // ""' 2>/dev/null)
  [ -z "$PROMPT" ] && exit 0
  reminder_cwd_session
}

# The words the person typed, in $REPLY (needs PROMPT): empty for a prompt Claude Code or an
# agent injected (a finished background task, a subagent's report, the mod's CI watch), and
# without IDE context, pasted blocks or a forwarded side-agent note's quoted lines, so a hook
# keyed on what was asked doesn't fire on someone else's words. Cross-session messages stay:
# they relay briefs. The writing and thinking-tools plugins carry copies of the filter (they
# can't source this lib), pinned equal by test_typed_prompt_filters_match.
# jscpd:ignore-start
REMINDER_TYPED_JQ='gsub("<ide_(?<t>[a-z_]+)>[\\s\\S]*?</ide_\\k<t>>"; "")
  | sub("\\A\\s+"; "")
  | if test("\\A(<task-notification>|\\[dev-hooks CI watch\\]|<agent-message[^>]*>\\s*\\[Subagent hand-back\\])")
    then ""
    else gsub("<pasted_content(?<a>[^>]*)>[\\s\\S]*?</pasted_content\\k<a>>"; "")
      | if startswith("Here is a note offered by a side agent:")
        then split("\n")[1:] | map(select(test("\\A\\s*>") | not)) | join("\n")
        else . end
    end
  | sub("\\A\\s+"; "") | sub("\\s+\\z"; "")'
# jscpd:ignore-end
reminder_prompt_typed() {
  REPLY=""
  reminder_is_nested_run && return 0
  REPLY=$(jq -rn --arg p "$PROMPT" "\$p | $REMINDER_TYPED_JQ" 2>/dev/null) || REPLY=$PROMPT
}

# Emit a UserPromptSubmit advisory (additionalContext is injected into Claude's context
# before it acts on the prompt) and exit 0 — never blocks.
reminder_emit_prompt() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  jq -cn --arg msg "$1" '{hookSpecificOutput: {hookEventName: "UserPromptSubmit", additionalContext: $msg}}'
  exit 0
}

# Emit a PostToolUse correction on stderr and exit 2 — the write already landed, so the
# message is fed back to Claude to fix it now. Louder than reminder_emit's advisory
# additionalContext; use it only for a hook that fires on every occurrence.
reminder_emit_correction() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  printf '%s\n' "$1" >&2
  exit 2
}

# Emit a plain Stop-hook note on stdout and exit 0 — shown to the user, NOT fed back to
# Claude (that's reminder_emit_stop). The quietest emit path; use it when the session
# should end regardless and the message is just a heads-up.
reminder_emit_note() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  printf '%s\n' "$1"
  exit 0
}

# Closes every Stop reason: the reply to a Stop hook is Claude's last message, so it has to
# be a closing message again, after the brief is brought up to date. Copied into
# voice-common.sh and register.tsx (which adds it once to its merged block), pinned by
# test_end_report_footers_match.
REMINDER_END_REPORT_FOOTER='Whatever the above asks, do it without narrating it. If doing it changed the state, update the session brief (State now, Path, Waiting on Mick) and reply with a closing message in plain prose, written for someone who reads only that message: what is different now, and each action still waiting on the person, one line each; no fixed labels, and no Status, Assumed or Not checked lists. Report that work only as what it changed, what it found that needs the person, or what it left undone: never a clean result, an ask that did not apply, a hook name, why a hook fired, or that it misfired. If doing it changed nothing, reply with one line saying so.'

# A `claude -p` or Agent SDK run (sdk-cli, sdk-py, sdk-ts), or a nested run, which keeps the
# entrypoint of the session that started it: nobody reads its closing message.
reminder_is_headless() {
  case ${CLAUDE_CODE_ENTRYPOINT:-} in
    sdk-*) return 0 ;;
  esac
  reminder_is_nested_run
}

# One block per natural stop for a hook that reads the last message: a natural stop clears
# the mark, a forced one (another hook's continuation) honours it, so the reply to its own
# block is never blocked again. Use after `reminder_stop_init "" --when-active`, and call
# reminder_mark_stop just before the emit.
reminder_once_per_stop() {
  reminder_state_file "$1"
  STOP_MARK=$REPLY
  if [ "$STOP_HOOK_ACTIVE" = "true" ]; then
    [ -e "$STOP_MARK" ] && exit 0
  else
    rm -f "$STOP_MARK"
  fi
}

reminder_mark_stop() { : >"$STOP_MARK"; }

# Runs hook_helpers.<function> on the Stop payload's last assistant message (the
# transcript's when the payload has none), extra arguments passed on; its lines in $REPLY.
reminder_last_message_check() {
  reminder_mktemp
  printf '%s' "$INPUT" >"$REPLY"
  REPLY=$(PYTHONUTF8=1 python3 -c 'import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); from hook_helpers import last_message_check; last_message_check(*sys.argv[2:])' \
    "$REMINDER_LIB_DIR" "$REPLY" "$@")
}

# decision:block keeps Claude working on the reason. Never continue:false: it halts Claude,
# and the reminder then waits for the user's next prompt.
reminder_emit_stop() {
  _reminder_log_fire "${BASH_SOURCE[1]##*/}"
  local msg=$1
  if [ -z "${DEV_HOOKS_ORCHESTRATED:-}" ] && ! reminder_is_headless; then
    msg+=$'\n\n'"$REMINDER_END_REPORT_FOOTER"
  fi
  jq -cn --arg msg "$msg" '{decision: "block", reason: $msg}'
  exit 0
}

# Simple-command segments as lib/shell-segments.awk prints them: words joined by \037, each
# redirection a word starting with \035. Shared by dangerous-command-guard.sh and the hooks
# that ask "does this command run git <sub>?".
US=$'\037'
RDM=$'\035'

# Dissect one segment into NAME (the command word, any path prefix stripped), ARGS, and
# REDIRS (its redirections, marker stripped: `>/dev/null`, `2>&1`, `<file`).
seg_parse() {
  local -a w
  local x
  IFS="$US" read -ra w <<<"$1"
  NAME="" ARGS=() REDIRS=()
  [ "${#w[@]}" -eq 0 ] && return
  NAME="${w[0]##*/}"
  for x in "${w[@]:1}"; do
    case "$x" in
      "$RDM"*) REDIRS+=("${x#"$RDM"}") ;;
      *) ARGS+=("$x") ;;
    esac
  done
}

# git's subcommand, skipping the global options that take a separate value; GIT_REST
# holds the subcommand's own non-flag operands.
seg_git_sub() {
  GIT_SUB="" GIT_REST=()
  local skip="" a
  for a in "${ARGS[@]}"; do
    if [ -n "$skip" ]; then
      skip=""
      continue
    fi
    if [ -n "$GIT_SUB" ]; then
      case "$a" in -*) ;; *) GIT_REST+=("$a") ;; esac
      continue
    fi
    case "$a" in
      -C | -c | --git-dir | --work-tree | --namespace) skip=1 ;;
      -*) ;;
      *) GIT_SUB="$a" ;;
    esac
  done
}

# Does $COMMAND run `git <sub> [first operand]` (`git push`, `git worktree add`)? Read from the
# segments the shell would run, so text that only mentions it (an echo, a commit message, a
# heredoc body) doesn't count.
reminder_runs_git() {
  local seg
  while IFS= read -r seg; do
    seg_parse "$seg"
    [ "$NAME" = git ] || continue
    seg_git_sub
    [ "$GIT_SUB" = "$1" ] || continue
    if [ -z "${2:-}" ] || [ "${GIT_REST[0]:-}" = "$2" ]; then return 0; fi
  done < <(printf '%s' "$COMMAND" | awk -f "$REMINDER_LIB_DIR/shell-segments.awk")
  return 1
}

# Changed files (staged + unstaged + untracked) from porcelain status, one per line,
# into CHANGED — the "did Claude touch code this session?" gate for Stop hooks.
# -z, because plain porcelain quotes a path holding a space and prints a rename as
# "old -> new"; under -z a path is never quoted and a rename's source follows as a field
# of its own, skipped here.
reminder_changed_files() {
  local _entry _source=""
  CHANGED=""
  while IFS= read -r -d '' _entry; do
    if [ -n "$_source" ]; then
      _source=""
      continue
    fi
    case "${_entry:0:2}" in [RC]? | ?[RC]) _source=1 ;; esac
    CHANGED="$CHANGED${CHANGED:+$'\n'}${_entry:3}"
  done < <(git status --porcelain -z 2>/dev/null)
}

# Composable temp files: result in $REPLY (a command substitution would run the array
# append in a subshell and lose it). The lib owns ONE cleanup trap over the array, so
# hooks needing several temp files don't clobber each other's `trap … EXIT`.
declare -a REMINDER_TMPFILES
reminder_mktemp() {
  local f
  f=$(mktemp) || exit 0
  REMINDER_TMPFILES+=("$f")
  trap 'rm -f "${REMINDER_TMPFILES[@]}"' EXIT
  REPLY=$f
}

# Replace credential-shaped substrings in $1 with [REDACTED]; result in $REPLY. For the
# logging path (prompt-log.sh), so a token pasted mid-incident is never persisted to disk.
# Two rule classes: known vendor prefixes (zero false positives, and they caught every real
# leak found in the log), then one assignment rule reusing the secret-name vocabulary from
# dangerous-command-guard.sh. The assignment rule requires the value to start with an
# alphanumeric, which is what keeps "$(cat …)" command substitutions and ../relative paths
# readable — the log is only useful to the automation review if ordinary text survives intact.
# The vendor prefixes deliberately carry NO leading \b: a real leak in the log was typed
# glued to the previous word ("…here api key to fix" + "ptr_845Hk…"), so requiring a word
# boundary there silently missed it. Only the loose generic sk- rule keeps a left boundary.
reminder_redact_secrets() {
  # Portable to BSD (macOS) sed: the c\ text sits on its own line (one-line `c\text` is an
  # error there, and the empty output blanked every prompt-log line), and word boundaries are
  # spelled as character classes because BSD ERE has no \b.
  REPLY=$(printf '%s' "$1" | sed -E \
    -e '/-----BEGIN [A-Z ]*PRIVATE KEY( BLOCK)?-----/,/-----END [A-Z ]*PRIVATE KEY( BLOCK)?-----/c\
[REDACTED PRIVATE KEY]' \
    -e 's|(github_pat_)[A-Za-z0-9_]{20,}|\1[REDACTED]|g' \
    -e 's|(gh[pousr]_)[A-Za-z0-9]{20,}|\1[REDACTED]|g' \
    -e 's|(ptr_)[A-Za-z0-9+/=_-]{20,}|\1[REDACTED]|g' \
    -e 's|(sk-ant-)[A-Za-z0-9_-]{20,}|\1[REDACTED]|g' \
    -e 's#(^|[^A-Za-z0-9_])(sk-)[A-Za-z0-9_-]{20,}#\1\2[REDACTED]#g' \
    -e 's|(xox[baprs]-)[A-Za-z0-9-]{10,}|\1[REDACTED]|g' \
    -e 's#AKIA[0-9A-Z]{16}([^A-Za-z0-9_]|$)#AKIA[REDACTED]\1#g' \
    -e 's|(glpat-)[A-Za-z0-9_-]{20,}|\1[REDACTED]|g' \
    -e 's|(bws_)[A-Za-z0-9._-]{20,}|\1[REDACTED]|g' \
    -e 's|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|[REDACTED JWT]|g' \
    -e 's#([A-Za-z0-9_]*(TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|APIKEY|API_KEY|_KEY|KEY_)[A-Za-z0-9_]*)(['"'"'"]?[[:space:]]*[=:][[:space:]]*)['"'"'"]?[A-Za-z0-9_+][A-Za-z0-9_+/=.~-]{19,}['"'"'"]?#\1\3[REDACTED]#g' \
    -e 's#([A-Za-z0-9_]*(token|secret|password|passwd|credential|api_?key|access_key|private_key|Token|Secret|Password)[A-Za-z0-9_]*)(['"'"'"]?[[:space:]]*[=:][[:space:]]*)['"'"'"]?[A-Za-z0-9_+][A-Za-z0-9_+/=.~-]{7,}[0-9][A-Za-z0-9_+/=.~-]{7,}['"'"'"]?#\1\3[REDACTED]#g' \
    -e 's#([a-z][a-z0-9+.-]*://[^:/@[:space:]]+:)[^@/[:space:]]{3,}@#\1[REDACTED]@#g' \
    2>/dev/null)
}

# prefilter for reminder_redact_secrets; keep it a superset of its rules
# shellcheck disable=SC2034  # read by redact-tool-output.sh
REMINDER_SECRET_HINT_RE='PRIVATE KEY|github_pat_|gh[pousr]_|ptr_|sk-|xox[baprs]-|AKIA|glpat-|bws_|eyJ|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|APIKEY|API_KEY|_KEY|KEY_|[Tt]oken|[Ss]ecret|[Pp]assw|credential|api_?key|access_key|private_key|://[^/[:space:]:@]+:[^@/[:space:]]+@'

# Frontend markup/script/style files where inline-UI hooks apply. One list for every hook
# (*.html.erb ends in .erb).
reminder_is_frontend_file() {
  case "$1" in
    *.js | *.mjs | *.cjs | *.ts | *.jsx | *.tsx | *.vue | *.svelte | *.astro | *.html | *.htm | *.erb | *.haml | *.slim | *.php | *.twig | *.heex | *.css | *.scss) return 0 ;;
    *) return 1 ;;
  esac
}

# Test files/dirs. Keep in sync with is_test_path() in lib/hook_helpers.py — same
# semantics, two languages.
reminder_is_test_path() {
  case "$1" in
    */test/* | */tests/* | */spec/* | */__tests__/* | *.test.* | *.spec.* | *_test.* | *_spec.* | test_*.py | */test_*.py) return 0 ;;
    *) return 1 ;;
  esac
}

# ── "This session's work" helpers (Stop hooks) ───────────────────────────────────
# Absolute path to this lib dir, resolved at source time, so helpers can hand it to an
# embedded-python heredoc without every caller recomputing $SELF_DIR/lib.
REMINDER_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"

# The code extensions every Stop hook agrees on. ONE list: review-reminder's regex and
# compress-comments-reminder's glob array were separate copies and had already drifted
# (*.sh counted as code for one hook and not the other).
REMINDER_CODE_EXTS=(rb erb rake py js ts jsx tsx vue mjs cjs sh)

reminder_code_globs() {
  CODE_GLOBS=()
  local ext
  for ext in "${REMINDER_CODE_EXTS[@]}"; do CODE_GLOBS+=("*.$ext"); done
}

reminder_is_code_file() {
  local ext
  for ext in "${REMINDER_CODE_EXTS[@]}"; do
    [ "${1##*.}" = "$ext" ] && return 0
  done
  return 1
}

# True when any line of $1 (newline-separated paths) names a code file.
reminder_has_code_file() {
  local path
  while IFS= read -r path; do
    [ -n "$path" ] && reminder_is_code_file "$path" && return 0
  done <<<"$1"
  return 1
}

# Repo-relative files this session's write tools touched, subagents' via the facts, into
# SESSION_OWN_PATHS. Returns 1 with no transcript, facts or python3: count nothing then,
# since other sessions share the checkout. A Bash write counts when the file changed after
# the session start and a successful command or a scratch script of this session names it.
reminder_session_own_paths() {
  if [ -z "${_REMINDER_OWN_READ:-}" ]; then
    _REMINDER_OWN_READ=1
    _REMINDER_OWN_OK=1
    SESSION_OWN_PATHS=$(
      python3 - "$REMINDER_LIB_DIR" "${TRANSCRIPT:-}" "${DEV_HOOKS_FACTS_FILE:-}" \
        "$(git rev-parse --show-toplevel 2>/dev/null)" <<'PYEOF' 2>/dev/null
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from hook_helpers import session_own_paths

paths = session_own_paths(sys.argv[2], sys.argv[3], sys.argv[4])
if paths is None:
    sys.exit(3)
print("\n".join(paths))
PYEOF
    ) || {
      _REMINDER_OWN_OK=""
      SESSION_OWN_PATHS=""
    }
  fi
  [ -n "$_REMINDER_OWN_OK" ]
}

# Untracked files modified since the session started, one per line; optional pathspecs
# narrow it as `git ls-files -- <spec>` would.
#
# hook_helpers.untracked_since does the work, not shell. `date -d`, `find -newermt`,
# `find -size` and xargs each behave differently across platforms, and each failure mode
# returns nothing — indistinguishable from "this session did no work".
# shellcheck disable=SC2120  # pathspecs are optional; reminder_session_files passes none.
reminder_untracked_since() {
  local _out
  reminder_session_since
  if _out=$(
    python3 - "$REMINDER_LIB_DIR" "$REPLY" "$@" <<'PYEOF' 2>/dev/null
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from hook_helpers import untracked_since

for path in untracked_since(sys.argv[2], tuple(sys.argv[3:])):
    print(path)
PYEOF
  ); then
    printf '%s' "$_out"
    [ -n "$_out" ] && printf '\n'
    return 0
  fi
  # python3 missing or broken: skip the filter and list everything. Over-reporting is
  # recoverable; an empty result reads as "the session did no work".
  git ls-files -z --others --exclude-standard -- "$@" 2>/dev/null | tr '\0' '\n'
}

# Contents of this session's untracked files, size-capped, on stdout. Same reasoning as
# reminder_untracked_since: one python implementation rather than a per-platform pipeline.
reminder_untracked_text() {
  local _out _f _size
  reminder_session_since
  if _out=$(
    python3 - "$REMINDER_LIB_DIR" "$REPLY" "$@" <<'PYEOF' 2>/dev/null
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from hook_helpers import untracked_text

sys.stdout.write(untracked_text(sys.argv[2], tuple(sys.argv[3:])))
PYEOF
  ); then
    printf '%s' "$_out"
    return 0
  fi
  # Same invariant as reminder_untracked_since. `wc -c` keeps the size cap portable:
  # `find -size -1M` rounds up, so it matches only empty files.
  while IFS= read -r _f; do
    [ -f "$_f" ] || continue
    _size=$(wc -c 2>/dev/null <"$_f") || continue
    [ "$_size" -le 1048576 ] && cat "$_f" 2>/dev/null
  done < <(git ls-files -z --others --exclude-standard -- "$@" 2>/dev/null | tr '\0' '\n')
}

# Every file this session touched — uncommitted (porcelain) AND committed since the
# session started — one per line, into SESSION_FILES, kept to reminder_session_own_paths.
# --any-writer skips that filter: verify-work must also see what sed or a formatter changed.
# Needs $TRANSCRIPT, so reminder_stop_init must have run.
#
# Prefer this over reminder_changed_files for any "did Claude do work this session?" gate.
# CLAUDE.md mandates commit-as-you-go, so by the time Stop fires the tree is usually clean
# and a porcelain-only gate exits silently on exactly the sessions that did the most work.
reminder_session_files() {
  local own_only=1
  [ "${1:-}" = --any-writer ] && own_only=""
  SESSION_FILES=""
  if [ -n "$own_only" ]; then
    reminder_session_own_paths || return 0
    [ -n "$SESSION_OWN_PATHS" ] || return 0
  fi
  reminder_changed_files
  local committed="" untracked=""
  reminder_session_since
  # quotePath off: a quoted "caf\303\251.py" never matches the own path café.py
  [ -n "$REPLY" ] &&
    committed=$(git -c core.quotePath=false log --name-only --format= --since="$REPLY" 2>/dev/null)
  # Enumerated separately because porcelain collapses an untracked *directory* into one
  # entry, hiding every file inside it — and restricted to files touched since the session
  # started, or a long-standing untracked tree (a scratch dir, a vendored dump) would count
  # as this session's work in every session and trip the size gates on its own.
  # From the root, so the paths are root-relative like porcelain's and the log's.
  # shellcheck disable=SC2119  # no pathspecs = every untracked file, by design.
  untracked=$(cd "$(git rev-parse --show-toplevel)" && reminder_untracked_since)
  # shellcheck disable=SC2034
  SESSION_FILES=$(printf '%s\n%s\n%s\n' "$CHANGED" "$committed" "$untracked" |
    grep -v '^$' | sort -u)
  [ -n "$own_only" ] &&
    SESSION_FILES=$(printf '%s\n' "$SESSION_FILES" | grep -Fx -f <(printf '%s\n' "$SESSION_OWN_PATHS"))
  return 0
}

# Lines of code this session added, into $REPLY: the added side of one diff from the last
# commit before the session started to the working tree, plus every line of an untracked
# code file. One cumulative diff, not a sum of per-commit patches: summing counted a line
# again each time a later commit rewrote it, so compressing comments read as growth.
# The growth signal reminder_rearm compares against, and the shared half of
# compress-comments-reminder's comment count (which filters these lines further).
# Pass globs to widen beyond code ("*" counts every file, as big-change-reminder does);
# with no arguments it uses REMINDER_CODE_EXTS. Kept to reminder_session_own_paths.
reminder_session_added_lines() {
  if [ "$#" -gt 0 ]; then
    CODE_GLOBS=("$@")
  else
    reminder_code_globs
  fi
  local own=() path glob top
  REPLY=""
  reminder_session_own_paths || return 0
  while IFS= read -r path; do
    [ -n "$path" ] || continue
    for glob in "${CODE_GLOBS[@]}"; do
      # shellcheck disable=SC2053  # the glob is a pattern on purpose
      if [[ $path == $glob ]]; then
        own+=("$path")
        break
      fi
    done
  done <<<"$SESSION_OWN_PATHS"
  [ "${#own[@]}" -gt 0 ] || return 0
  top=$(git rev-parse --show-toplevel 2>/dev/null) || return 0
  local since base=HEAD
  reminder_session_since
  since=$REPLY
  if [ -n "$since" ] && git rev-parse -q --verify HEAD >/dev/null 2>&1; then
    base=$(git rev-list -1 --before="$since" HEAD 2>/dev/null)
    # No older commit: the repo was born this session, unless a shallow clone hid history
    if [ -z "$base" ]; then
      if [ "$(git rev-parse --is-shallow-repository 2>/dev/null)" = true ]; then
        base=HEAD
      else
        base=$(git hash-object -t tree /dev/null)
      fi
    fi
  fi
  REPLY=$(
    # own paths are repo-relative and literal, not pathspec globs
    cd "$top" || exit 0
    export GIT_LITERAL_PATHSPECS=1
    {
      git diff "$base" --no-color -- "${own[@]}" 2>/dev/null |
        grep -E '^\+' | grep -vE '^\+\+\+' | cut -c2-
      reminder_untracked_text "${own[@]}"
    } | cat
  )
}

# Did this session actually *invoke* one of the named skills/agents/slash-commands?
# $REPLY = 1|0. $1 is a sentinel string ("" for none — a hook's own prior reminder text);
# the rest are needles. Wraps hook_helpers.transcript_invoked, which walks tool_use blocks
# rather than grepping: the transcript carries a skill_listing attachment naming every
# installed skill, so a bare-name grep matches in EVERY session and would suppress the
# caller forever. Needs $TRANSCRIPT.
# The directory the first `git <words…>` in $COMMAND runs in — following `cd` segments and
# git's `-C` — in $REPLY ($CWD when none). Use it, not $CWD, for "the repo this git command
# acts on": `cd other && git commit` from a session sitting elsewhere acts on `other`.
reminder_git_target_dir() {
  REPLY=$(
    python3 - "$REMINDER_LIB_DIR" "$COMMAND" "${CWD:-$PWD}" "$@" <<'PYEOF'
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from hook_helpers import git_target_dir

print(git_target_dir(sys.argv[2], sys.argv[3], tuple(sys.argv[4:])))
PYEOF
  ) || REPLY=""
  [ -n "$REPLY" ] || REPLY=${CWD:-$PWD}
}

# reminder_transcript_invoked [--since <epoch>] <sentinel> <needles…> — $REPLY 0|1.
reminder_transcript_invoked() {
  local since=""
  if [ "$1" = "--since" ]; then
    since=$2
    shift 2
  fi
  local sentinel=$1
  shift
  REPLY=0
  # The mod's session facts (DEV_HOOKS_FACTS_FILE, set when it runs the Stop hooks) also
  # see skills and agents run inside subagents, which the transcript never records.
  { [ -n "$TRANSCRIPT" ] && [ -f "$TRANSCRIPT" ]; } || [ -f "${DEV_HOOKS_FACTS_FILE:-}" ] || return 0
  command -v python3 >/dev/null 2>&1 || return 0
  REPLY=$(
    python3 - "$TRANSCRIPT" "$sentinel" "$REMINDER_LIB_DIR" "${DEV_HOOKS_FACTS_FILE:-}" "$since" "$@" <<'PYEOF'
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[3])
from hook_helpers import facts_invoked, transcript_invoked

needles = tuple(sys.argv[6:])
since = float(sys.argv[5]) if sys.argv[5] else None
print(
    1
    if (sys.argv[4] and facts_invoked(sys.argv[4], needles, since=since))
    or transcript_invoked(sys.argv[1], needles, sentinel=sys.argv[2] or None, since=since)
    else 0
)
PYEOF
  )
  [ "$REPLY" = "1" ] || REPLY=0
}

# ── Re-arming baselines ──────────────────────────────────────────────────────────
# Why every "before you finish" Stop hook wants one: a once-per-session sentinel fires
# once and then goes quiet for the rest of the session, however little of the work the
# single nudge actually got done. The fire log bears this out — compress-comments-reminder
# (re-arming) averages ~3.9 fires per session it speaks in; review-reminder (sentinel)
# averages exactly 1.0.
#
# Keyed per repo too: one session stops in main and in worktrees, and an empty worktree
# would reset main's baseline to 0.
_reminder_repo_key() {
  if [ -z "${_REMINDER_REPO_KEY:-}" ]; then
    _REMINDER_REPO_KEY=$(git rev-parse --show-toplevel 2>/dev/null | cksum | cut -d' ' -f1)
  fi
  REPLY=$_REMINDER_REPO_KEY
}

# Current baseline for $1 into $REPLY ("" when the hook has not fired yet this session).
reminder_rearm_baseline() {
  _reminder_repo_key
  reminder_state_file "$1" "$REPLY"
  REPLY=$(cat "$REPLY" 2>/dev/null)
  case "$REPLY" in *[!0-9]* | "") REPLY="" ;; esac
}

# Record $2 as the baseline for $1 without firing — "this much is already handled".
reminder_rearm_seed() {
  _reminder_repo_key
  reminder_state_file "$1" "$REPLY"
  printf '%s' "$2" >"$REPLY" 2>/dev/null
}

# Decide whether to fire, given state name $1, current count $2 and growth threshold $3.
# Sets REPLY to one of:
#   first   — no baseline yet and count >= threshold
#   growth  — count grew by >= threshold since the last fire
#   silent  — below threshold, or unchanged (which is what keeps Stop from looping)
# A count that DROPPED means the work was done: rebase the baseline and stay silent rather
# than nag. REMINDER_REARM_DELTA carries the growth the decision was made on.
reminder_rearm() {
  local stored
  reminder_rearm_baseline "$1"
  stored=$REPLY
  REMINDER_REARM_DELTA=$2
  if [ -z "$stored" ]; then
    if [ "$2" -lt "$3" ]; then
      REPLY=silent
      return 0
    fi
    reminder_rearm_seed "$1" "$2"
    REPLY=first
    return 0
  fi
  if [ "$2" -lt "$stored" ]; then
    reminder_rearm_seed "$1" "$2"
    REPLY=silent
    return 0
  fi
  REMINDER_REARM_DELTA=$(($2 - stored))
  if [ "$REMINDER_REARM_DELTA" -lt "$3" ]; then
    REPLY=silent
    return 0
  fi
  reminder_rearm_seed "$1" "$2"
  REPLY=growth
}
