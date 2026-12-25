#!/bin/bash
# bet: none (L4 — consent boundary on handing a credential file to an outside service)
# sunset: never (safety)
# PreToolUse(mcp__*): ask before an MCP call names a file on this machine that holds secrets
# (.env, a private key, .npmrc...). Claude Code asks before the first file to a connector
# only, and never for Google Drive, Gmail or Microsoft 365, so a later upload goes unasked.
#
# Judged on each whole string argument, at any depth, as a path (absolute, ~, file://, or
# relative to the session's directory) to a file that exists. Text that only mentions .env
# stays silent. Which names count is reminder_is_secret_path, shared with
# dangerous-command-guard. Not seen: a folder that holds a secret file, a link or copy under
# another name, and file contents passed as text.
#
# Opt out with DEV_HOOKS_SECRET_UPLOAD_GUARD=false in settings env.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

reminder_pre_init DEV_HOOKS_SECRET_UPLOAD_GUARD \
  '[.tool_input | .. | strings | select(length < 4096 and (contains("\n") | not))] | unique | join("\n")'

FOUND=""
while IFS= read -r arg; do
  path=$arg
  case "$path" in
    file://*)
      path=${path#file://}
      path=${path#localhost}
      printf -v path '%b' "${path//%/\\x}"
      ;;
    [~]/*) path="$HOME/${path:2}" ;;
  esac
  reminder_is_secret_path "$path" || continue
  case "$path" in /*) ;; *) path="$CWD/$path" ;; esac
  [ -f "$path" ] || continue
  # A Keynote deck is a zip that shares the .key extension
  case "$path" in *.key) [ "$(head -c 2 "$path" 2>/dev/null | tr -d '\0')" = "PK" ] && continue ;; esac
  FOUND="${FOUND:+$FOUND, }$arg"
done <<<"$COMMAND"
[ -z "$FOUND" ] && exit 0

TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // "an MCP tool"' 2>/dev/null)
reminder_emit_decision ask "dev-hooks guard — please confirm: ${TOOL:-an MCP tool} is being given ${FOUND}, which normally holds secret values. If the tool uploads it, the credentials leave this machine and the only real fix is rotating them. Allow only if you want that service to have this file; otherwise Claude should send a template (.env.example) or name the variables without their values."
