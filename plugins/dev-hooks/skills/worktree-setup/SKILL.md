---
name: worktree-setup
description: Use right after creating a git worktree (EnterWorktree or `git worktree add`), or when a new worktree says "config file is not trusted", lacks .env or other gitignored secrets, can't boot the app, has non-executable scripts, or shares a dev-server port or database with another worktree.
allowed-tools:
  - Read
  - Bash
  - Glob
---

# worktree-setup

A fresh worktree is a clean `git` checkout — and that's the problem. The committed files are
there, but everything the working tree needs that git *doesn't* track is not: the mise config
is untrusted, gitignored secrets/config (`config/master.key`, `.env`, service-account JSON) are
absent, and `core.fileMode=false` checkouts can land shebang scripts without `+x`. So the app
won't boot and the tooling errors until you fix each by hand — every single time.

This skill closes those gaps in one step. It **provisions** a worktree; it does not create one
(only the harness can switch the session into a worktree). Use it *with* [[using-git-worktrees]],
not instead of it.

## Workflow

1. **Ensure `.worktrees/` is ignored.** Before creating any project-local worktree, confirm the
   directory is gitignored so its contents never get tracked:
   ```bash
   git check-ignore -q .worktrees || printf '.worktrees/\n' >>.gitignore   # then commit it
   ```
   (The native `EnterWorktree` tool uses `.claude/worktrees/`, which is already kept out of
   status; only the manual `git worktree add` fallback needs this.)

2. **Branch from local HEAD, not origin.** Your local `main` often leads or lags `origin`; a
   worktree branched from origin silently drops local commits.
   ```bash
   git config worktree.baseref head
   ```
   (`setup-worktree.sh` also sets this, idempotently, for next time.)

3. **Create the worktree.** Prefer the native tool so the session switches into it:
   - **Native:** `EnterWorktree` (with `worktree.baseref head` set, it branches from local HEAD).
   - **Fallback:** `git worktree add .worktrees/<name> -b <branch> HEAD && cd .worktrees/<name>`

4. **Provision it** — run from inside the new worktree:
   ```bash
   bash "$CLAUDE_PLUGIN_ROOT/skills/worktree-setup/scripts/setup-worktree.sh"
   ```
   It trusts the worktree's mise config wherever it lives — `mise.toml`, `mise/config.toml`,
   `.config/mise.toml` and the other paths mise supports (safe — it's a worktree of a repo you
   already trust, so
   this does **not** contradict [[dev-env-setup]]'s "never auto-trust unknown configs" rule),
   brings in the gitignored files (secrets as symlinks; see [What gets copied](#what-gets-copied)),
   and re-marks shebang scripts executable (only where
   `core.fileMode` is false; elsewhere git already checks out the recorded modes). For a worktree in a
   gitignored dir inside the repo (`.worktrees/`, `.claude/worktrees/`) it also writes a
   `.miserc.toml` there that makes that dir mise's config ceiling: without it, mise in the
   worktree loads the main checkout's config too, and `mise install`, `mise upgrade` or an
   installing `mise x` rewrites the main checkout's `mise.lock`. It reports `copied`, `linked`,
   `skipped_heavy`, `skipped_secret`, `mise_trusted`, `mise_ceiling`, `exec_fixed`, and
   `isolated`, then one `# Skipped <path>: <reason>` line per file it left out. Pass
   `--source DIR` to override the copy origin, `--include-prod-env` to also link `.env.prod*`
   files, or a positional worktree path to provision one you're not currently inside.
   If the repo carries a `.worktree-isolate.conf`, this step also allocates the worktree its own
   port + database (see [Per-worktree isolation](#per-worktree-isolation) below).

5. **Verify, then work.** Confirm the toolchain loads (`mise exec -- <tool> --version`) and the
   baseline tests pass, then proceed with the worktree-per-agent workflow (incremental commits →
   merge to main → clean up via [[finishing-a-development-branch]]).

## What gets copied

Everything gitignored **and present** in the main checkout comes into the worktree, by these
rules on each file's name (inside an ignored dir too):

| File | What happens | Why |
|---|---|---|
| `*.bak*` | skipped | a backup copy is never needed to run the app |
| `.env.prod*` | skipped; linked with `--include-prod-env` | production credentials; a symlink still exposes them |
| other `.env*`, `*.pem`, `*.key`, `credentials*.json` | symlink to the main checkout's file | one real copy of each secret, not one per worktree |
| anything else | copied, owner-only (600, or 700 if executable) | uploads, fixtures, blobs the app reads |

The `.env` and backup rules match any part of the path (`.env.d/production.env` is linked,
`.env.prod.d/*` is skipped), and a symlink in the main checkout is judged by what it points at
too. Matching is by name only: `prod.env`, `id_rsa` or `secrets.yml` are copied like any other
file (owner-only).

Laptop audits (23, 25 and 27 Nov 2026) found real copies of `.env.prod`, `*.bak*` files and
mode-644 env files left behind in old worktrees, and one run copied a production write role's
`.env.prod.write`. A symlink has no mode of its own, so the script warns when the main
checkout's file is readable by other users. Re-running the script on an older worktree swaps
its secret copies for links and deletes its `.env.prod*` and `*.bak*` copies (and prod links
from an earlier `--include-prod-env` run).

Known-heavy build/dependency dirs (`node_modules`, `.venv`, `venv`, `vendor/bundle`, `tmp`,
`dist`, `build`, `.next`, `.nuxt`, `target`, `__pycache__`, `.pytest_cache`, `.ruff_cache`,
`.mypy_cache`, `coverage`, `.git`) and the worktree dirs themselves (`.worktrees`,
`.claude/worktrees`) are skipped. The script uses `git ls-files --others --ignored
--directory`, so a fully-ignored `node_modules/` is one entry to skip, not 40k files to walk.

**A write to a linked file lands in the main checkout.** A tool that rewrites `.env.local` in
place from inside the worktree (`vercel env pull`, a setup script that appends a key) changes
the main checkout's file, and every other worktree sees the change. A tool that writes a new
file and renames it over the old one replaces the link with a worktree-only copy instead. When a
worktree needs its own value, delete the link (`rm .env.local`) and write a real file; keep
per-worktree ports and database names in `mise.local.toml` (below), not in `.env`.

None of this is ever staged: the links and copies are gitignored in the worktree too. If a repo
carries a gitignored dir you *do* want (uploads, fixtures) it comes along automatically unless
its name is on the heavy list; if it's huge and unwanted, delete it from the worktree after.

## Per-worktree isolation

Linking `.env` means every worktree points at the **same** port and the **same**
database — so two dev servers fight over `:3000` and parallel migrations stomp one shared DB.
Opt in by committing a `.worktree-isolate.conf` at the repo root; `setup-worktree.sh` then hands
off to `isolate-worktree.sh`, which allocates each worktree a stable, collision-free offset and
writes the derived values into a gitignored `mise.local.toml` overlay at the repo root, which
mise reads whichever path the committed config lives at (the linked `.env` is never touched).

```sh
# .worktree-isolate.conf — committed; declares what to isolate (ports/hostnames aren't secrets)
WT_BASE_PORT=3000                    # PORT = base + per-worktree offset (offset 0 = main checkout)
WT_DB_SUFFIX_VAR=WORKTREE_DB_SUFFIX  # export "_<slug>" for database.yml to read
WT_REDIS_URL_VAR=REDIS_URL           # redis://localhost:6379/<offset>
WT_COMPOSE_NAME=myapp                # emit COMPOSE_PROJECT_NAME=<name>_<slug> for compose/devcontainers
WT_POST_SETUP="bin/rails db:prepare && bin/rails db:test:prepare"  # seed what those names point at
```

The offset is stable across re-runs and self-heals: a shared registry in the git *common* dir
tracks slug→offset, and removing a worktree frees its offset for the next one. Host-native runs
read `PORT` + the DB suffix; a per-worktree devcontainer reads `COMPOSE_PROJECT_NAME`. See
[references/isolation.md](references/isolation.md) for the full Rails recipe (`database.yml`
suffix + `bin/rails db:prepare`), the devcontainer notes, and the dotenv alternative.
`WT_POST_SETUP` runs the seeding commands as part of provisioning — isolation allocates the
port and database *names*, but nothing exists behind them until those commands run, and an
unseeded worktree fails like a broken branch rather than like a missing setup step.

A uv venv outside the checkout is shared too. Where the committed mise config sets
`UV_PROJECT_ENVIRONMENT` outside the repo (often the venv a live service runs from), `uv sync` in
the worktree rewrites it, and a prefix on your own commands misses `mise x -- hk run …`, which
applies the config's value again. Point it at the worktree in a `mise.local.toml` you never
commit, and delete that file when you finish:

```toml
[env]
UV_PROJECT_ENVIRONMENT = "{{config_root}}/.venv"
```
