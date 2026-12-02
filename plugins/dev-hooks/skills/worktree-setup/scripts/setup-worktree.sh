#!/usr/bin/env bash
# worktree-setup: provision a freshly-created git worktree so it's ready to work in.
#
# The native EnterWorktree tool (or `git worktree add`) checks out a worktree but leaves it
# unprovisioned. This script — run *inside* the new worktree, right after creation — closes
# the gaps:
#   1. mise:      trusts the worktree's mise config at any supported path (it's the same repo
#                 you already trust, so this does NOT contradict dev-env-setup's "never auto-trust unknown configs")
#                 and sets `worktree.baseref head` so future worktrees branch from local HEAD.
#                 For a worktree inside the main checkout it also caps mise's config search at
#                 the worktrees dir, so mise run in the worktree stops relocking the main
#                 checkout's mise.lock.
#   2. secrets:   brings in gitignored-but-needed files from the main checkout, since git
#                 never put them in the worktree. Secret-looking files (.env*, *.pem, *.key,
#                 credentials*.json) become symlinks to the main checkout's file; .env.prod*
#                 and *.bak* are skipped; the rest is copied owner-only. Known-heavy
#                 build/dependency dirs (node_modules, .venv, …) and the worktree dir itself
#                 are skipped. Every skip is printed with its reason.
#   3. exec bits: in a core.fileMode=false repo, re-applies +x to tracked shebang scripts the
#                 checkout may have dropped.
#
# It does NOT create the worktree (only the harness can switch the session into one) and never
# mutates the git index or commits anything.
#
# Usage: setup-worktree.sh [WORKTREE] [--source DIR] [--include-prod-env]
#   WORKTREE           the worktree to provision (default: $PWD)
#   --source DIR       the main checkout to take gitignored files from
#                      (default: auto-detected as the repo's main working tree)
#   --include-prod-env also link .env.prod* files (skipped by default)
#
# Emits machine-readable KEY=VALUE lines on stdout, then "# " summary lines. Keys:
#   source         absolute path of the main checkout copied from
#   worktree       absolute path of the provisioned worktree
#   mise_trusted   1 if `mise trust` ran on the worktree's mise config, else 0
#   mise_ceiling   the .miserc.toml written beside the worktree, or `no`
#   copied         number of gitignored entries copied in (a dir copied whole counts once)
#   linked         number of secret files symlinked to the main checkout
#   skipped_heavy  number of gitignored entries skipped as heavy/excluded
#   skipped_secret number of .env.prod* and *.bak* files skipped
#   exec_fixed     number of shebang scripts re-marked executable
#   isolated       per-worktree offset allocated, or `no`
#   post_setup     ok | failed | none — result of the config's WT_POST_SETUP command

set -u

WT=""
SRC=""
include_prod_env=0
while [ $# -gt 0 ]; do
  case "$1" in
    --include-prod-env)
      include_prod_env=1
      shift
      ;;
    --source)
      SRC="${2:-}"
      shift 2
      ;;
    --source=*)
      SRC="${1#--source=}"
      shift
      ;;
    -h | --help)
      sed -n '2,43p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      WT="$1"
      shift
      ;;
  esac
done

[ -n "$WT" ] || WT="$PWD"
if ! WT="$(cd "$WT" 2>/dev/null && pwd -P)"; then
  echo "setup-worktree: worktree path does not exist" >&2
  exit 1
fi

# Source = the repo's main working tree (first entry of `git worktree list`), unless overridden.
if [ -z "$SRC" ]; then
  SRC="$(git -C "$WT" worktree list --porcelain 2>/dev/null | sed -n 's/^worktree //p' | head -1)"
fi
if [ -z "$SRC" ] || ! SRC="$(cd "$SRC" 2>/dev/null && pwd -P)"; then
  echo "setup-worktree: could not resolve source repo (run inside a git worktree, or pass --source)" >&2
  exit 1
fi

# ── 1. mise trust + baseref ─────────────────────────────────────────────────────────
git -C "$SRC" config worktree.baseref head 2>/dev/null || true
mise_trusted=0
# mise reads its config from any of several paths, not just ./mise.toml — a repo may keep it
# in mise/config.toml, .config/mise.toml and so on, and moving it there is a normal tidy-up.
# Gating the trust on ./mise.toml alone silently skipped it for those repos, and the worktree
# then failed later with "config file is not trusted", nowhere near this step.
mise_config_path=""
for candidate in \
  mise.toml .mise.toml mise/config.toml .mise/config.toml \
  .config/mise.toml .config/mise/config.toml; do
  if [ -f "$WT/$candidate" ]; then
    mise_config_path="$candidate"
    break
  fi
done
mise_ceiling=no
if command -v mise >/dev/null 2>&1 && [ -n "$mise_config_path" ]; then
  mise trust "$WT" >/dev/null 2>&1 && mise_trusted=1
  # mise loads every config from the cwd up to $HOME, so in <repo>/.worktrees/<name> it also
  # loads the main checkout's config, and with lockfiles on, `mise install`, `mise upgrade` or
  # a `mise x` that installs re-locks that config too: the main checkout's mise.lock changes.
  # A .miserc.toml in the worktrees dir makes that dir a ceiling for every worktree in it,
  # including mise commands run later outside this script. Only in a gitignored dir: a
  # ceiling at the repo root would hide the main checkout's own config from itself.
  wt_dir="$(dirname "$WT")"
  miserc="$wt_dir/.miserc.toml"
  marker="# Written by dev-hooks worktree-setup: mise stops its config search at this dir."
  case "$WT" in
    "$SRC"/*)
      if git -C "$SRC" check-ignore -q -- "$miserc" &&
        { [ ! -e "$miserc" ] || [ "$(head -n1 "$miserc")" = "$marker" ]; }; then
        printf '%s\nceiling_paths = ["%s"]\n' "$marker" "$wt_dir" >"$miserc" &&
          mise_ceiling="$miserc"
      fi
      ;;
  esac
fi

# ── 2. copy gitignored-but-present files, skipping heavy dirs ─────────────────────────
# A gitignored entry is skipped when any path segment is a known-heavy build/dependency dir
# or the worktree dir itself (`.worktrees` / `.claude/worktrees`) — the latter is critical,
# else a worktree living under the repo would be copied into itself.
is_excluded() {
  case "/$1" in
    */node_modules/* | */node_modules | \
      */.venv/* | */.venv | \
      */venv/* | */venv | \
      */vendor/bundle/* | */vendor/bundle | \
      */tmp/* | */tmp | \
      */dist/* | */dist | \
      */build/* | */build | \
      */.next/* | */.next | \
      */.nuxt/* | */.nuxt | \
      */target/* | */target | \
      */__pycache__/* | */__pycache__ | \
      */.pytest_cache/* | */.pytest_cache | \
      */.ruff_cache/* | */.ruff_cache | \
      */.mypy_cache/* | */.mypy_cache | \
      */coverage/* | */coverage | \
      */.git/* | */.git | \
      */.worktrees/* | */.worktrees | \
      */.claude/worktrees/* | */.claude/worktrees)
      return 0
      ;;
  esac
  return 1
}

# Secrets never get a second real copy: audits found copies of .env.prod, *.bak* backups and
# mode-644 env files left in worktrees, and one run copied a production write role's env file.
#   skip-bak   *.bak*                          a backup is never needed to run the app
#   skip-prod  .env.prod*                      production credentials; a symlink still exposes
#                                              them, so they come only with --include-prod-env
#   link       other .env*, *.pem, *.key,      symlink to the main checkout's file
#              credentials*.json
#   copy       everything else                 copied, then owner-only (go-rwx)
# The .env and backup rules match any part of the path, so .env.d/production.env is linked and
# old.bak/x is skipped. Matching is by name only: prod.env or id_rsa still count as "copy".
classify() {
  local part parts class=copy
  IFS=/ read -r -a parts <<<"$1"
  for part in "${parts[@]}"; do
    case "$part" in
      *.bak*) class=skip-bak && break ;;
      .env.prod*)
        class=skip-prod
        [ "$include_prod_env" = 1 ] && class="link"
        ;;
      .env*) [ "$class" = copy ] && class="link" ;;
    esac
  done
  case "$class:${1##*/}" in
    copy:*.pem | copy:*.key | copy:credentials*.json) class="link" ;;
  esac
  echo "$class"
}

# The stricter class of a path and, for a symlink, of the path it points at: a link named
# app.env that points at .env.prod is still a production file.
classify_with_target() {
  local class target tclass
  class="$(classify "$1")"
  if [ -L "$SRC/$1" ]; then
    target="$(readlink "$SRC/$1")"
    tclass="$(classify "${target#/}")"
    case "$tclass" in skip-*) class="$tclass" ;; link) [ "$class" = copy ] && class="link" ;; esac
  fi
  echo "$class"
}

copied=0
linked=0
skipped_heavy=0
skipped_secret=0
notes=()
note_skip() { notes+=("# Skipped $1: $2"); }

# Provision one gitignored file (not a directory) at relative path $1.
seen=$'\n'
provision_file() {
  local rel=$1 dst="$WT/$1"
  # `--directory` can list both `config/` and `config/master.key`; handle each file once.
  case "$seen" in *$'\n'"$rel"$'\n'*) return ;; esac
  seen+="$rel"$'\n'
  local class reason
  class="$(classify_with_target "$rel")"
  case "$class" in
    skip-*)
      reason="backup copy (*.bak*)"
      [ "$class" = skip-prod ] &&
        reason="production env file (pass --include-prod-env to link it)"
      skipped_secret=$((skipped_secret + 1))
      # An earlier run (or the old copy-everything script) may have left one here.
      if [ -e "$dst" ] || [ -L "$dst" ]; then
        rm -f "$dst" && reason="$reason; removed the earlier copy"
      fi
      # Keep the dir, so the provision reminder does not report it as missing.
      mkdir -p "$(dirname "$dst")"
      note_skip "$rel" "$reason"
      ;;
    link)
      mkdir -p "$(dirname "$dst")"
      # rm first: replace an earlier run's copy or link, never write through it.
      rm -f "$dst" && ln -s "$SRC/$rel" "$dst" && linked=$((linked + 1))
      # A link has no mode of its own; the main checkout's file is what a reader opens.
      [ -n "$(find -L "$SRC/$rel" -prune \( -perm -004 -o -perm -040 \) 2>/dev/null)" ] &&
        notes+=("# Warning: $SRC/$rel is readable by other users; run chmod 600 on it.")
      ;;
    copy)
      mkdir -p "$(dirname "$dst")"
      if cp -a "$SRC/$rel" "$dst" 2>/dev/null; then
        [ -L "$dst" ] || chmod go-rwx "$dst"
        copied=$((copied + 1))
      fi
      ;;
  esac
}

if [ "$SRC" != "$WT" ]; then
  while IFS= read -r -d '' entry; do
    [ -n "$entry" ] || continue
    entry="${entry%/}" # --directory collapses ignored dirs with a trailing slash
    if is_excluded "$entry"; then
      skipped_heavy=$((skipped_heavy + 1))
      note_skip "$entry" "heavy build/dependency dir or worktree dir"
      continue
    fi
    if [ -d "$SRC/$entry" ] && [ ! -L "$SRC/$entry" ]; then
      # A whole ignored dir: one bulk copy unless something inside needs the per-file rules
      # (a symlink too: it may point at a file the rules skip).
      if [ -z "$(find "$SRC/$entry" \( -name '*.bak*' -o -name '.env*' -o -name '*.pem' \
        -o -name '*.key' -o -name 'credentials*.json' -o -type l \) -print -quit 2>/dev/null)" ]; then
        mkdir -p "$WT/$entry"
        if cp -a "$SRC/$entry/." "$WT/$entry/" 2>/dev/null; then
          chmod -R go-rwx "$WT/$entry"
          copied=$((copied + 1))
        fi
      else
        while IFS= read -r -d '' f; do
          rel="${f#"$SRC/"}"
          if is_excluded "$rel"; then
            skipped_heavy=$((skipped_heavy + 1))
            note_skip "$rel" "inside a heavy build/dependency dir"
            continue
          fi
          provision_file "$rel"
        done < <(find "$SRC/$entry" \( -type f -o -type l \) -print0 2>/dev/null)
      fi
    else
      provision_file "$entry"
    fi
  done < <(git -C "$SRC" ls-files --others --ignored --exclude-standard --directory -z 2>/dev/null)
fi

# ── 3. re-apply exec bits to tracked shebang scripts (working tree only) ──────────────
exec_fixed=0
# Only where git ignores modes (core.fileMode=false): elsewhere the checkout already has the
# recorded modes, and a chmod would show every 100644 shebang file as modified.
[ "$(git -C "$WT" config --type=bool core.fileMode 2>/dev/null)" = false ] && while IFS= read -r -d '' line; do
  [ -n "$line" ] || continue
  mode="${line%% *}"
  path="${line#*$'\t'}"
  f="$WT/$path"
  [ -f "$f" ] && [ ! -x "$f" ] || continue
  if [ "$mode" = 100755 ] || [ "$(head -c2 "$f" 2>/dev/null)" = '#!' ]; then
    chmod +x "$f" && exec_fixed=$((exec_fixed + 1))
  fi
done < <(git -C "$WT" ls-files -s -z 2>/dev/null)

# ── 4. per-worktree isolation (opt-in via .worktree-isolate.conf) ─────────────────────
# When the repo declares isolation, hand off to isolate-worktree.sh so parallel worktrees get
# distinct ports + databases. Absent the config it's a no-op, so setup stays backward-compatible.
isolated=no
SELF_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd -P)"
if [ -f "$WT/.worktree-isolate.conf" ] && [ -f "$SELF_DIR/isolate-worktree.sh" ]; then
  iso_offset="$(bash "$SELF_DIR/isolate-worktree.sh" "$WT" 2>/dev/null | sed -n 's/^offset=//p')"
  [ -n "$iso_offset" ] && isolated="$iso_offset"
fi

# ── 5. post-setup seeding (opt-in via WT_POST_SETUP in .worktree-isolate.conf) ────────
# Isolation allocates the port and database *names*; nothing exists behind them until these
# commands run, and an unseeded worktree fails like a broken branch rather than like a
# missing setup step (unprepared test DB → InnoDB deadlocks in unrelated tests; no
# `public/vite-test` → every JS-dependent system test at once).
#
# Runs after isolation so the commands see the generated mise.local.toml. Reported but
# non-fatal: a worktree with unseeded databases is still usable, and aborting would strand
# it half-provisioned.
post_setup=none
if [ "$isolated" != no ] || [ -f "$WT/.worktree-isolate.conf" ]; then
  POST_CMD="$(sed -n 's/^[[:space:]]*WT_POST_SETUP=//p' "$WT/.worktree-isolate.conf" 2>/dev/null |
    sed -e 's/#.*//' -e 's/[[:space:]]*$//' -e 's/^"//' -e 's/"$//' | tail -1)"
  if [ -n "$POST_CMD" ]; then
    echo "# WT_POST_SETUP: $POST_CMD"
    # `mise x` so the commands inherit the worktree's own PORT/DB suffix rather than the
    # ambient shell's — a worktree's mise env follows the shell, not the command's cwd.
    if command -v mise >/dev/null 2>&1; then
      runner=(mise x -- bash -c "$POST_CMD")
    else
      runner=(bash -c "$POST_CMD")
    fi
    # shortcut: uncapped where neither coreutils timeout nor Homebrew's gtimeout exists (a
    # bare macOS); add a fallback if a hung seed there ever matters.
    cap=()
    for t in timeout gtimeout; do
      if command -v "$t" >/dev/null 2>&1; then
        cap=("$t" "${WT_POST_SETUP_TIMEOUT:-600}")
        break
      fi
    done
    post_rc=0
    (cd "$WT" && ${cap[@]+"${cap[@]}"} "${runner[@]}") || post_rc=$?
    if [ "$post_rc" -eq 0 ]; then
      post_setup=ok
    else
      post_setup=failed
      echo "# WT_POST_SETUP failed (exit $post_rc) — the worktree is provisioned but not seeded." >&2
    fi
  fi
fi

# ── Output ────────────────────────────────────────────────────────────────────────────
cat <<EOF
source=$SRC
worktree=$WT
mise_trusted=$mise_trusted
mise_ceiling=$mise_ceiling
copied=$copied
linked=$linked
skipped_heavy=$skipped_heavy
skipped_secret=$skipped_secret
exec_fixed=$exec_fixed
isolated=$isolated
post_setup=$post_setup
EOF

echo "# Provisioned worktree $WT"
echo "# Copied $copied gitignored entries from $SRC; symlinked $linked secret file(s) to it."
[ ${#notes[@]} -eq 0 ] || printf '%s\n' "${notes[@]}"
if [ "$mise_trusted" = 1 ]; then
  echo "# mise trusted ($mise_config_path); set worktree.baseref=head."
  [ "$mise_ceiling" != no ] &&
    echo "# mise in $(dirname "$mise_ceiling")/* no longer loads or relocks the main checkout's config."
elif command -v mise >/dev/null 2>&1; then
  echo "# No mise config found — skipped mise trust; set worktree.baseref=head."
else
  echo "# mise not installed — skipped trust; set worktree.baseref=head."
fi
echo "# Re-marked $exec_fixed shebang script(s) executable."
[ "$isolated" != no ] && echo "# Isolated as offset $isolated (per-worktree port/database)."

exit 0
