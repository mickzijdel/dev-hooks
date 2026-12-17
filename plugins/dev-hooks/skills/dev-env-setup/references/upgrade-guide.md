# dev-env standard — upgrade guide

The current standard version is in [`../VERSION`](../VERSION). Each repo records the version
it targets via `DEV_ENV_VERSION` in its `mise.toml`. When a repo's stamp is behind, apply every
section **strictly newer** than the repo's current version, in order, then re-stamp
`DEV_ENV_VERSION` to the new version and re-run the checker.

To find a repo's current version:

```bash
grep DEV_ENV_VERSION mise.toml   # absent ⇒ treat as v0
```

---

## v0 → v1 (baseline)

v0 = "has hk + mise + CI but predates this standard" (ruff/pytest or rubocop/rails-test via hk,
CI mirroring it, but **no gitleaks step and no version stamp**). To reach v1:

1. **Add the version stamp.** Add to `mise.toml`:
   ```toml
   [env]
   DEV_ENV_VERSION = "1"
   ```
2. **Add gitleaks + large-file to hk `linters`.** Add the import and two builtin steps to
   `hk.pkl` (large-file runs on pre-commit; gitleaks runs everywhere):
   ```pkl
   import "package://github.com/jdx/hk/releases/download/v1.46.0/hk@1.46.0#/Builtins.pkl"
   // inside the `linters` mapping:
   ["gitleaks"] = Builtins.gitleaks
   ["check-added-large-files"] = Builtins.check_added_large_files
   ```
   (Match the `amends` version already pinned in the file; bump both together if you like.)
3. **Add the dead-code + duplication audits to the `check` hook only** (noisy, so NOT on
   pre-commit). Change `["check"] { steps = linters }` to amend `linters` with the per-stack
   audit steps (see `templates/hk.<stack>.pkl`):
   - **python**: `vulture` (`uv run vulture --min-confidence 80 --exclude '*/.venv/*,.venv,build,dist' .`,
     plus extensionless PEP 723 scripts via the `git ls-files ':!*.py' | … shebang` snippet) +
     `jscpd` (`npx --yes jscpd@latest .`, config in `.jscpd.json`)
   - **ruby**: `debride` (`bundle exec debride .`) + `flay` (`bundle exec flay .`, Ruby
     structural, advisory) + `jscpd` (`npx --yes jscpd@latest .`, polyglot gate over
     `.rb`/`.erb`/`.js`/`.css`/`.scss`, config in `.jscpd.json`)
   - **shell**: same `vulture` (via `uvx`) + `jscpd` over `**/*.sh` and `**/*.py`
4. **Tools/deps:**
   - mise `[tools]`: `gitleaks = "latest"`; python + shell + **ruby** also add `node = "latest"`
     (for the `npx` that runs jscpd — jscpd is **not** a mise tool, see note below).
   - python dev deps: add `vulture`. ruby Gemfile dev group: add `flay`, `debride`.
   - copy `templates/.jscpd.json` to the repo root (**all stacks**): `minTokens 70`,
     `threshold 0`, `reporters ["ai","threshold"]`, `gitignore true`.
   - **Ruby/Rails Node cost:** adding jscpd means a Node dependency in the repo — accepted
     because a Rails app's JS/CSS/SCSS/ERB also needs duplication coverage (flay only parses
     Ruby). See the "Duplication: flay vs jscpd" note in `standard.md`.
5. **CI** mirroring the hooks (see `templates/ci.*.yml`): a `gitleaks` job
   (historically `gitleaks/gitleaks-action@v3` with a `GITHUB_TOKEN` env, see v6 → v7 —
   **superseded in v10 → v11** by the CLI-via-mise job; when applying multiple sections in one
   pass, write the v11 form directly) and an
   `audit` job (dead-code + duplication + a large-file guard step).
6. **Verify:** `mise install && hk install && hk run check` (gitleaks + audits run clean), then
   confirm `hk run pre-commit --all` does **not** run vulture/jscpd/flay/debride (only linters +
   large-file), then `bash scripts/dev_env_check.sh .` → `status=compliant`.

**jscpd note (v5):** jscpd 5.x ships its engine as a Rust binary via npm *optional* platform
packages. `npx --yes jscpd@latest` resolves them; the mise `npm:` backend does **not**, so jscpd
runs via `npx` (needs `node`), not as a pinned mise tool. It uses the **`ai`** reporter
(token-efficient clone output for agents) and the **`threshold`** reporter (exit 1 when
duplication exceeds `threshold`). To auto-fix clones, agents can install jscpd's refactoring
skill: `npx skills add https://github.com/kucherenko/jscpd --skill dry-refactoring`.

Thresholds are tunable in `.jscpd.json` (`minTokens`, `threshold`) and on the CLI:
`--min-confidence` (vulture), `--mass` (flay), and the `limit` in the CI large-file guard
(default 500 KB).

A repo with **no** dev-env setup at all goes straight to the full v1 layout — copy
`templates/{mise,hk,ci}.<stack>.*` and fill in stack specifics.

**Claude Code plugin / script-bundle repos** additionally need (part of v1): a dev-only
`pyproject.toml` (`templates/pyproject.plugin.toml`), a `tests/` suite running each
bundled script as a subprocess (`templates/test_scripts.example.py`), and `uv run --script` +
PEP 723 inline metadata on every Python script. See the "Claude Code plugin repos" section in
`standard.md`.

---

## v1 → v2 (mise lockfile + supply-chain verification)

v2 adds a committed `mise.lock` so the mise toolchain installs reproducibly and with checksum
verification (aqua-backed tools also bring Cosign / SLSA). Tools stay spec'd `"latest"`; the lock
just records what that resolved to. To reach v2:

1. **Turn on the lockfile.** Add to `mise.toml`:
   ```toml
   [settings]
   lockfile = true
   ```
2. **Generate and commit `mise.lock`.**
   ```bash
   mise install   # resolves "latest", writes mise.lock for this platform
   mise lock       # backfills checksums for the other common platforms (linux/mac × arch)
   ```
   Commit `mise.lock`. From now on `mise install` re-verifies every artifact against it.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "2"` in `mise.toml`.
4. **Shell stack only — pin CI's shellcheck/shfmt via mise.** The CI `lint` job otherwise uses the
   runner's preinstalled shellcheck (drifts from local). Switch it to install via mise and add an
   `shfmt` check (pin the action to its current latest — see SKILL.md › "Keeping GitHub Actions
   current"):
   ```yaml
   lint:
     runs-on: ubuntu-latest
     steps:
       - uses: actions/checkout@v6
       - uses: jdx/mise-action@v2   # installs shellcheck/shfmt honoring mise.lock
       - name: Run shellcheck
         run: |
           shopt -s globstar nullglob
           shellcheck **/*.sh
       - name: Check formatting (shfmt)
         run: shfmt -d .
   ```
   Leave the Ruby/Python CI as-is: their tools come from the trusted, cached `setup-ruby` /
   `setup-uv` actions and don't run through mise in CI.
5. **Verify:** `mise install` re-verifies checksums clean; `mise.lock` is committed (`git status`);
   `bash scripts/dev_env_check.sh .` → `status=compliant` with `has_lockfile=1`.

**Lockfile vs. "latest" — how upgrades work:** `mise install` reproduces the locked versions
(same on laptop and CI). To pick up newer releases, run `mise upgrade`, which re-resolves `"latest"`
and rewrites `mise.lock`; commit the diff (e.g. `hk 1.46.0 → 1.47.0` with changed hashes) as an
intentional, reviewable bump. The `latest-deps-reminder` hook still nudges toward current versions —
the lock just makes each bump explicit instead of silent drift.

**Scope:** v2 covers only mise-managed tools (`hk`, `pkl`, `gitleaks`, `node`, `uv`, `ruff`,
`shellcheck`, `shfmt`). The `npx --yes jscpd@latest` audit step stays unpinned (jscpd 5.x ships only
as npm-distributed Rust platform packages — no clean mise backend). Project deps already lock via
`uv.lock` / `Gemfile.lock`.

---

## v2 → v3 (project docs with pinned versions)

v3 requires a **README.md** and a **CLAUDE.md** at the repo root, both recording the current
versions of the project's key packages (main framework, Tailwind, Bootstrap, …). The checker now
reports `has_readme` / `has_claude` and flags `needs-upgrade` when either is absent on a v3 repo.
To reach v3:

1. **Ensure both docs exist.** Run the checker and read `has_readme` / `has_claude`. For each that
   is `0`, **dispatch a subagent** (the `Task` tool) to write it — don't write them inline. See the
   "Project docs (README + CLAUDE.md)" section in `../SKILL.md` for the full brief. The essentials:
   - **Read key-package versions from the resolved manifests/lockfiles** (`uv.lock`/`pyproject.toml`,
     `Gemfile.lock`, `package.json`) — never from memory.
   - **README.md** via the `writing:github-readme` skill (if installed; otherwise write it by hand following its structure), with a tech-stack section listing those
     packages **and their pinned versions**.
   - **CLAUDE.md** with run/test/lint instructions mirroring the hk/mise setup, plus the same
     key-package-versions list.
2. **If both already exist,** only refresh the version numbers if they're visibly stale vs. the
   manifests. The `latest-deps-reminder` hook keeps them current on later manifest edits, so this is
   a one-time bootstrap.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "3"` in `mise.toml`.
4. **Verify:** `bash scripts/dev_env_check.sh .` → `status=compliant` with `has_readme=1`
   `has_claude=1`.

---

## v3 → v4 (robust large-file CI guard)

v4 fixes the `audit` job's "Large files" step, which failed under `bash -e` on **every** push
where no file was oversized. Its `while`-loop body ended in `[ "$s" -gt "$limit" ] && echo …`, so
on the final under-limit file the `[ … ]` test returned 1; that propagated through the loop and the
enclosing `large=$(…)` command substitution, which then exited non-zero and tripped `set -e`. The
guard therefore failed in the passing case (and only "passed" when it found an oversized file). To
reach v4:

1. **Patch the step.** In `.github/workflows/ci.yml`, replace the one-line
   `large=$(… [ "$s" -gt "$limit" ] && echo … )` with the `if`-based form from
   `references/templates/ci.*.yml`, so the loop's last command returns `0` when a file is within the
   limit:
   ```sh
   large=$(git ls-files | while read -r f; do
     s=$(stat -c%s "$f" 2>/dev/null || echo 0)
     if [ "$s" -gt "$limit" ]; then echo "$f ($s bytes)"; fi
   done)
   ```
   The real guard (`if [ -n "$large" ]; then … exit 1; fi`) is unchanged.
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "4"` in `mise.toml`.
3. **Verify:** the snippet exits `0` with no output on a clean tree
   (`bash -e -c '…'; echo "exit=$?"` → `exit=0`), and
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v4 → v5 (audits on pre-commit + jscpd cooldown)

v5 moves the dead-code and duplication **audits onto pre-commit** (they previously ran in the
`check` hook + CI only), so the class of failure where a commit passes pre-commit but fails CI's
`audit` job is caught before push. The audits are fast warm (vulture ~0.15s, jscpd ~1s) and each is
glob-gated, so a docs-only commit still skips them. v5 also gives jscpd a **version policy**: track
latest on a **4-day cooldown** (the same supply-chain seasoning as the Bundler cooldown), floored
at v5, and degrade gracefully when the npm registry is unreachable. To reach v5:

1. **Move the audit steps into the `linters` mapping** in `hk.pkl`. Cut each audit out of the
   `["check"] { steps = (linters) { … } }` amendment and paste it into the shared `linters`
   mapping (just before `gitleaks`), then collapse the hook to `["check"] { steps = linters }`.
   The audits per stack (see `templates/hk.<stack>.pkl`):
   - **python / shell**: `vulture` (+ shell keeps it under `uvx`, python under `uv run`) and `jscpd`
   - **ruby**: `debride`, `flay`, and `jscpd`

   Since `pre-commit`, `fix`, and `check` all use `linters`, the audits now run on all three; each
   keeps its `glob`, so it only fires when a matching file is staged.
2. **Adopt the jscpd cooldown wrapper.** Replace each `npx --yes jscpd@latest . -f <fmts>` with the
   cooldown + v5-floor + offline-graceful command (copy verbatim from `templates/hk.<stack>.pkl`,
   keeping that stack's `-f` formats):
   ```sh
   cutoff=$(date -u -d '4 days ago' +%F 2>/dev/null || date -u -v-4d +%F); if curl -sf -m 3 https://registry.npmjs.org/ >/dev/null 2>&1; then ver=$(npx --before=$cutoff --yes jscpd --version 2>/dev/null | awk 'END{print $NF}'); case $ver in ''|0.*|1.*|2.*|3.*|4.*) ver=latest;; esac; npx --yes jscpd@$ver . -f <fmts>; elif npx --offline jscpd --version >/dev/null 2>&1; then npx --offline jscpd . -f <fmts>; else echo 'jscpd unavailable offline; skipping duplication check'; fi
   ```
   It resolves the newest jscpd published ≥4 days ago (`npx --before`); if that lands below the v5
   floor (true while the v5 line is still <4 days old) it falls back to `latest`; offline it runs the
   cached jscpd, and with no cache it warns and passes so a commit is never blocked.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "5"` in `mise.toml`.
4. **Verify:** `hk run pre-commit --all` now runs the audits (vulture/jscpd, plus debride/flay on
   Ruby) — they're no longer excluded; `hk run check --all` is the same set, green. Confirm the
   jscpd step resolves a v5 release. Simulate offline (stub `npx`/`curl` to exit 1 on `PATH`) and
   confirm the jscpd step prints `jscpd unavailable offline; skipping…` and exits `0`. Then
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v5 → v6 (dependency cooldowns)

v6 adds a **4-day dependency cooldown** to a repo's own packages — the same supply-chain window the
standard already applies to its jscpd tooling and that the Bundler cooldown gives Ruby. The **uv
cooldown is checker-enforced** for Python repos, and so is the **JS cooldown** beside each
`package-lock.json`, `pnpm-lock.yaml` or yarn Berry `yarn.lock` at the root or one directory down;
the Ruby cooldown is recommended but not gated. See the
"Dependency cooldown (supply-chain)" section in `../SKILL.md` for the full per-ecosystem reference.
To reach v6:

1. **Add the cooldown to the repo (the enforced parts are uv and JS).**
   - **Python (uv)** — add to `pyproject.toml`:
     ```toml
     [tool.uv]
     exclude-newer = "4 days"
     ```
     A rolling duration (not a fixed date) so the window moves with today. Urgent override for one
     package: `exclude-newer-package = { foo = "0 days" }`. Then re-resolve: `uv lock` (an existing
     lock is honoured as-is; the cooldown only gates *new* resolutions).
   - **Ruby (Bundler ≥ 4.0.13)** — `source "https://rubygems.org", cooldown: 4` in the `Gemfile`.
   - **JS** — beside each lockfile, in a file git doesn't ignore: `.npmrc` `min-release-age=4`
     (npm), `pnpm-workspace.yaml` `minimumReleaseAge: 5760` (pnpm), or `.yarnrc.yml`
     `npmMinimalAgeGate: 5760` (yarn Berry; yarn 1 has no such setting). Minutes for pnpm/yarn;
     5760 = 4 days.
2. **(Optional) set a machine-wide default if missing** so repos that haven't opted in still get a
   floor — `bundle config set --global cooldown 4`, `npm config set min-release-age 4
   --location=user`, `pnpm config set minimumReleaseAge 5760 --global`, or `exclude-newer = "4 days"`
   in `~/.config/uv/uv.toml`. The per-repo setting overrides the global one.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "6"` in `mise.toml`.
4. **Verify:** `bash scripts/dev_env_check.sh .` → `status=compliant` with `has_cooldown=1`
   (Python and JS repos), and `uv lock` still resolves under the cooldown.

> **Future symmetry:** the Ruby `Gemfile` cooldown (a simple `cooldown:` grep) is not gated yet
> and could land in a later version if wanted.

---

## v6 → v7 (gitleaks PR scan needs GITHUB_TOKEN)

> **Superseded by v10 → v11**, which drops gitleaks-action for the CLI. When applying multiple
> sections in one pass, skip this and write the v11 gitleaks job directly.

`gitleaks/gitleaks-action` now hard-requires a `GITHUB_TOKEN` to scan **pull_request**
events — it calls the GitHub API to enumerate the PR's commits. Without it the `gitleaks`
job fails on every PR with `🛑 GITHUB_TOKEN is now required to scan pull requests` (push
events are unaffected, so the gap stays hidden until the first PR). v7 also bumps the
action major `@v2` → `@v3` to track its current release. To reach v7:

1. **Add the token to the gitleaks job** in `.github/workflows/ci.yml` and bump the pin:
   ```yaml
     gitleaks:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v6
           with:
             fetch-depth: 0
         - uses: gitleaks/gitleaks-action@v3
           env:
             GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }} # required to scan pull_request events
   ```
   The token is the auto-provisioned one — no secret to create. (See `templates/ci.*.yml`.)
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "7"` in `mise.toml`.
3. **Verify:** open a PR (or re-run a PR check) — the `gitleaks` job scans instead of
   failing on the missing token; `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v7 → v8 (shebang detector matches line 1 only)

The companion steps that lint extensionless scripts (`bin/foo`, hooks) detect them by **shebang**.
The detector used `git ls-files … | xargs -r grep -lE '^#!…' 2>/dev/null`, but `grep -lE '^#!…'`
matches a `#!` line **anywhere** in a file, not just line 1. So a markdown/docs file with a fenced
```` ```sh ```` block containing `#!/bin/bash` was misdetected as a script, and
shellcheck/shfmt/ruff/vulture then tried to parse the prose as code and failed (e.g.
`shfmt: a command can only contain words and redirects`). A shebang is only a shebang on line 1.
v8 replaces each detector with a `head -n1` per-file check. To reach v8:

1. **Fix the detectors in `hk.pkl` and `.github/workflows/ci.yml`.** In each companion step, replace
   the `xargs -r grep -lE 'REGEX' 2>/dev/null` detector with a line-1-only `head -n1` loop. The
   affected steps are `shellcheck-scripts`, `shfmt-scripts`, `ruff-check-scripts`,
   `ruff-format-scripts`, and `vulture` (hk), plus the `shellcheck`, `ruff`, and `vulture` steps in
   CI. The two shapes:

   **Pipe form** (hk lint companion steps) — before:
   ```sh
   git ls-files <excludes> | xargs -r grep -lE 'REGEX' 2>/dev/null | xargs -r <tool>
   ```
   after:
   ```sh
   git ls-files <excludes> | while IFS= read -r f; do head -n1 "$f" 2>/dev/null | grep -qE 'REGEX' && printf '%s\n' "$f"; done | xargs -r <tool>
   ```

   **Subshell form** (vulture, hk + CI) — before:
   ```sh
   $(git ls-files <excludes> | xargs -r grep -lE 'REGEX' 2>/dev/null)
   ```
   after:
   ```sh
   $(git ls-files <excludes> | while IFS= read -r f; do head -n1 "$f" 2>/dev/null | grep -qE 'REGEX' && printf '%s\n' "$f"; done)
   ```

   In `hk.pkl` the `check` is a double-quoted pkl string, so escape the inner quotes as `\"$f\"` and
   keep the doubled escapes (`\\b` in the regex, `\\n` in `printf '%s\\n'`). In `ci.yml` the detector
   sits in a `run: |` block (plain shell) — no extra escaping. Copy the exact lines from
   `templates/hk.<stack>.pkl` and `templates/ci.<stack>.yml`. (Ruby carries no shebang detectors, so
   a Ruby repo only bumps the stamp.)
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "8"` in `mise.toml`.
3. **Verify:** add a throwaway `docs.md` with a fenced ```` ```sh ```` block containing `#!/bin/bash`
   and run `hk run check --all` — it must pass (the docs file is no longer misdetected as a script),
   while a real extensionless script with a line-1 shebang is still linted. Then
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v8 → v9 (exclude bundled output from duplication + test nudges)

v9 adds `dist` and `build` to `.jscpd.json`'s `ignorePattern`, so bundled/compiled JS/CSS output
(webpack/rollup/`dist/`, `app/assets/builds`, generic `build/`) is excluded from the duplication
audit — generated artifacts aren't hand-written clones and only create noise. The same file is now
also read by the `missing-test-reminder` hook (dev-hooks plugin): it skips any directory listed in
the repo's `.jscpd.json` `ignorePattern` (plus minified `*.min.*` files) when nudging for missing
tests, so vendored/generated code no longer triggers false "add a test" prompts. To reach v9:

1. **Add `dist`/`build` to `.jscpd.json`** `ignorePattern` (all stacks):
   ```json
   "**/dist/**",
   "**/build/**",
   ```
   Keep any repo-specific excludes already present. (`node_modules`/`vendor` were added back in v1.)
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "9"` in `mise.toml`.
3. **Verify:** the jscpd audit still runs clean (`hk run check --all`); a new file under `dist/` or
   `build/` no longer trips the duplication gate or the `missing-test-reminder` hook; then
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v9 → v10 (gitleaks whole-tree allowlist + fnox nudge)

The hk `gitleaks` step runs `gitleaks dir` over the **whole working tree** — `dir` has no
respect-gitignore flag (verified with gitleaks 8.30.1), so it scans gitignored files too. In any
real repo with a local `.env`, `log/`, `tmp/cache/`, or a Rails `config/credentials/*.key`, that
means **every `git commit` fails** at the pre-commit hook and `hk run check` is permanently red,
even though none of those files are tracked (so `gitleaks git` is clean and CI — which scans
history — stays green, hiding the gap until a local commit). v10 ships a committed
`.gitleaks.toml` allowlist that fixes it, and adds an advisory nudge toward [[env-to-fnox]] when a
repo has plaintext secrets in use. To reach v10:

1. **Copy `.gitleaks.toml`** (all stacks) from `references/templates/.gitleaks.toml` → repo root.
   It `[extend]`s the default ruleset and allowlists the gitignored runtime/secret **paths**
   (`.env`, `log/`, `tmp/`, `.venv/`, `node_modules/`, `vendor/`, `config/credentials/*.key`).
   gitleaks auto-loads it from the scan root — no `--config` flag, no `hk.pkl`/CI change needed.
   Keep any repo-specific allowlist entries already present. (Path-scoped to gitignored locations
   only, so app/config **source** stays fully scanned — see SKILL.md › "gitleaks whole-tree
   allowlist", including the `git add -f` caveat.)
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "10"` in `mise.toml`.
3. **fnox nudge (advisory).** The checker now emits `suggests_fnox=1` when the repo has secrets in
   use (a non-empty `.env`/`.env.local`, a Rails master key, or source references to credentials)
   and no `fnox.toml`. If set, recommend the [[env-to-fnox]] skill to migrate the plaintext
   secrets out of the repo. This never gates compliance.
4. **Verify:** create a dummy `.env` with a fake key and a `log/test.log` with a JWT-shaped
   string, then `hk run check` must **exit 0** ("no leaks found"); a real key hardcoded in
   `app/`/source is still caught. Then `bash scripts/dev_env_check.sh .` →
   `has_gitleaks_config=1` and `status=compliant`.

---

## v10 → v11 (CI gitleaks: commercial action → MIT CLI via mise)

`gitleaks/gitleaks-action` moved from MIT to a commercial EULA at its v2.0.0: on **org-owned**
repos it hard-requires a `GITLEAKS_LICENSE` secret (the free "Starter" tier covers exactly 1 repo
per org; a 2nd org repo needs a paid license), failing the job with `🛑 missing gitleaks license`.
Personal-account repos need no key, so the gap stays invisible until CI runs on an org repo
(first hit: an org-owned repo). The gitleaks **CLI** stays MIT/free
for every repo — only the action wrapper carries the license — so v11 replaces the action with
the mise.lock-pinned CLI on **all** repos (one code path, no per-owner conditional, no secret to
provision), which is exactly the binary the local hk pre-commit hook already runs. To reach v11:

1. **Replace the `gitleaks` job** in `.github/workflows/ci.yml` with the CLI form (see
   `templates/ci.*.yml`):
   ```yaml
     gitleaks:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v6
           with:
             fetch-depth: 0 # gitleaks git scans the full commit history
         - uses: jdx/mise-action@v4
         - name: Scan git history for secrets
           run: mise exec -- gitleaks git --redact --no-banner .
   ```
   `gitleaks git` scans commit history — the scope the action covered, so `fetch-depth: 0` stays
   required — and auto-loads the root `.gitleaks.toml` (v10) with no `--config` flag. `mise exec`
   runs the gitleaks version pinned in `mise.lock` (in `[tools]` since v1), keeping local and CI
   scans on the same binary. `--redact` masks secret values in findings — without it a hit would
   print the secret into the CI log (public on public repos); the hk builtin already redacts.
   The v7 `GITHUB_TOKEN` env was an action-only requirement — drop it.
   (Scope note: CI scans history, the hk hook scans the working tree via `gitleaks dir` — same
   split as before, no regression.)
2. **Bump any existing `jdx/mise-action` pins to `@v4`** (latest major; v4.1.0 as of 2026-06-10)
   — e.g. the shell stack's `lint` job previously pinned `@v2`.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "11"` in `mise.toml`.
4. **Verify:** `bash scripts/check_action_refs.sh .github/workflows` → every pin resolves; push
   (or re-run CI) and confirm the `gitleaks` job passes with **no** `GITLEAKS_LICENSE` secret;
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v11 → v12 (jscpd path excludes: `ignorePattern` → `ignore`)

jscpd v5 (the Rust `cpd` engine every repo runs via `npx`) honors **`ignore`** for path
exclusion and **silently ignores `ignorePattern`** — the key all pre-v12 `.jscpd.json`s used.
The pre-v12 note claiming "plain `ignore` has no effect" came from a mistested verification:
jscpd loads `.jscpd.json` from the **cwd**, not the scanned path, so the test read a different
config than it thought (use `-c <config>` when scanning another directory). Symptom that
exposed it: on Ruby repos, CI's `ruby/setup-ruby` bundler-cache installs gems into
`vendor/bundle` (not gitignored, so `gitignore: true` doesn't skip it), and the audit job
failed on thousands of vendored-gem clone lines (seen in a Rails app, 2026-06-10). Locally the
same repo failed on `bin/` binstub clones despite `**/bin/**` being listed. To reach v12:

1. **Rename the key** in `.jscpd.json`: `"ignorePattern"` → `"ignore"` (values unchanged).
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "12"` in `mise.toml`.
3. **Verify:** run the repo's jscpd command (e.g. `npx --offline jscpd . -f <stack formats>`)
   from the repo root and confirm the previously-leaking paths report no clones; on Ruby,
   recreate a fake `vendor/bundle/**/*.rb` clone pair and confirm it stays excluded.

(The `missing-test-reminder` hook reads both keys, so not-yet-upgraded repos keep their
test-nudge exclusions either way — only jscpd itself needs the rename.)

---

## v12 → v13 (mise upgrade cooldown)

v13 adds `minimum_release_age = "4d"` to `[settings]` in `mise.toml`, extending the same 4-day
supply-chain window to **mise tool upgrades** that the standard already applies to jscpd
(`npx --before=<4 days ago>`) and project deps (Bundler, uv, npm cooldowns). With `mise.lock`
committed, `mise install` always reproduces the locked versions — unaffected by this setting; it
only prevents `mise upgrade` from resolving a tool version published in the last 4 days, giving the
community time to catch and yank a malicious release before it lands. To reach v13:

1. **Add `minimum_release_age` to `[settings]` in `mise.toml`:**
   ```toml
   [settings]
   lockfile = true
   minimum_release_age = "4d"   # ← add this line
   ```
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "13"` in `mise.toml`.
3. **Verify:** `mise install` still reproduces locked versions unchanged;
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v13 → v14 (shared jscpd runner: `scripts/run-jscpd.sh`)

Before v14 the jscpd cooldown one-liner (cutoff date, v5 floor, offline fallback) was
duplicated verbatim between `hk.pkl` and the CI audit job — any policy change had to be
patched in both, and they drifted silently. v14 moves it into a single
`scripts/run-jscpd.sh` (template: `references/templates/run-jscpd.sh`) that both gates
call. The script takes the stack's format list as an argument and a `--require` flag for
CI, where an unrunnable jscpd should fail the job instead of warn-and-pass (pre-commit
keeps warn-and-pass so a commit is never blocked by an unreachable registry). To reach v14:

1. **Copy the runner:** `references/templates/run-jscpd.sh` → `scripts/run-jscpd.sh`,
   `chmod +x` it. Don't hand-edit the logic — the next policy
   change should be a plain re-copy (your repo's hk fix step may re-indent the file to
   local style; that's fine).
2. **Point hk at it.** Replace the jscpd step's inline `check` command in `hk.pkl` with
   (keep the repo's existing `-f` format list, e.g. `python` or
   `ruby,erb,javascript,typescript,css,scss,sass,vue`):
   ```pkl
   check = "bash scripts/run-jscpd.sh <formats>"
   ```
3. **Point CI at it.** Replace the `Duplication (jscpd)` step's `run:` block in
   `.github/workflows/ci.yml` with:
   ```yaml
   run: bash scripts/run-jscpd.sh --require <formats>
   ```
4. **Bump the stamp.** Set `DEV_ENV_VERSION = "14"` in `mise.toml`.
5. **Verify:** `bash scripts/run-jscpd.sh <formats>` from the repo root scans clean (and
   `bash scripts/run-jscpd.sh --require <formats>` behaves the same online);
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v14 → v15 (executable-bit gate on shipped scripts)

Clones, CI checkouts, and Claude Code plugin-cache installs materialize the **git index
mode** — local working-tree permissions never leave the author's machine, and with
`core.fileMode = false` even a local `chmod +x` is invisible to git. A tracked shebang script
at index mode `100644` therefore works for the author and dies with exit 126 "Permission
denied" everywhere else (this shipped airtable-utils 1.3.3 with non-executable `bin/`
scripts). v15 gates the bit in both places: an hk `exec-bit-scripts` pre-commit step and a
mirroring step in CI's `lint` job, both failing on any tracked file whose first line is a
shebang sitting at `100644`. To reach v15:

1. **Fix any existing offenders first** (the new gates fire immediately otherwise):
   ```bash
   git ls-files -s | awk -F'\t' '$1 ~ /^100644/ { if ((getline line < $2) > 0 && line ~ /^#!/) print $2; close($2) }'
   git update-index --chmod=+x <each listed file>   # and chmod +x locally for consistency
   ```
2. **Add the hk step.** Copy the `exec-bit-scripts` step (with its comment) from
   `templates/hk.<stack>.pkl` into the `linters` mapping. It carries no glob (it's a
   single ~5ms awk over `git ls-files -s`, fine on every commit) and no `fix` —
   auto-chmodding could mask an intentional non-executable. **Keep the detection a single
   awk**: hk's internal `sh` aborts on a `while read` loop inside a `$(...)` command
   substitution even when the substitution exits 0, so the obvious shell rewrite passes
   under dash/bash/sh and dies only under hk's runner.
3. **Add the CI mirror.** Copy the `Executable bits on shipped scripts` step from
   `templates/ci.<stack>.yml` into the `lint` job. A plugin/script-bundle repo whose pytest
   suite runs in CI should also add the test form — same rule plus a sanity assertion that a
   known shipped script is among the detected executables (see dev-hooks'
   `tests/test_exec_bits.py`).
4. **Bump the stamp.** Set `DEV_ENV_VERSION = "15"` in `mise.toml`.
5. **Verify both directions:** `hk run check --all` is green; then
   `git update-index --chmod=-x` a shipped script and confirm the hk step (and the pytest
   test, if present) fails naming the file and the `git update-index --chmod=+x` fix;
   restore with `--chmod=+x`. Then `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v15 → v16 (SHA-pin GitHub Actions + read-only token)

GitHub Action tags are mutable: an action-account takeover repoints `@v4` to malicious code and
every downstream run picks it up silently with no PR (tj-actions repointed 76 of 77
trivy-action tags to an infostealer; the Trivy and Ultralytics campaigns rode the same vector).
v16 closes this in CI workflows — every `uses:` pins a **full commit SHA** with the release tag
in a trailing comment, and each workflow defaults its `GITHUB_TOKEN` to read-only so a
compromised step can't write. See the **[[github-actions]]** skill for the full checklist. To
reach v16:

This applies to **every file under `.github/workflows/`** — `ci.yml` plus any `deploy.yml`,
`release.yml`, etc. `pinact` and `check_action_refs.sh` both process the whole directory, so
you don't enumerate files by hand.

1. **SHA-pin every action.** Easiest with `pinact` (`mise use -g pinact`, then `pinact run -u`
   from the repo root) — it rewrites every `uses: owner/repo@tag` to
   `owner/repo@<sha> # vX.Y.Z` across all workflow files and updates already-pinned SHAs to the
   latest release. Without pinact, resolve each by hand and keep the version in the comment:
   ```bash
   a=actions/checkout
   tag=$(gh release view --repo "$a" --json tagName -q .tagName)
   sha=$(gh api "repos/$a/commits/$tag" --jq .sha)   # dereferences annotated tags
   # → uses: actions/checkout@<sha> # <tag>
   ```
   If `gh`/`pinact` is unavailable or unauthenticated, stop and ask the user — never guess a SHA.
2. **Add a read-only token default.** In each workflow that has no top-level `permissions:`
   block, insert one between `on:` and `jobs:` (copy from any `templates/ci.<stack>.yml`):
   ```yaml
   # Default GITHUB_TOKEN to read-only; a job needing more declares its own permissions: block.
   permissions:
     contents: read
   ```
   A job that genuinely needs write (releases, `id-token: write` for OIDC) declares its own
   job-level block instead of widening the default. **Leave a workflow that already declares a
   wider top-level block alone** — a `deploy.yml` with `pages: write` / `id-token: write` needs
   it; clobbering it with `contents: read` breaks the deploy.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "16"` in `mise.toml`.
4. **Verify.** `bash scripts/check_action_refs.sh .github/workflows` →
   `N ok, 0 unresolved` (each pin's `# vX.Y.Z` comment is resolved on the remote and must
   match the pinned commit). Then `bash scripts/dev_env_check.sh .` →
   `has_sha_pinned_ci=1` and `status=compliant`.

---

## v16 → v17 (Ruby: ERB + security + correctness tooling)

v17 modernizes the **Ruby/Rails** stack: an ERB-aware linter (`herb`), Rails security scanning
(`brakeman`), dependency-CVE scanning (`bundler-audit` + `importmap audit`), an unsafe-migration
guard (`strong_migrations`), schema/model consistency (`database_consistency`), a perf advisory
(`fasterer`), and Minitest/RSpec cops alongside rubocop. It mirrors what Rails 8's own
`bin/rails new` CI ships (brakeman + importmap audit) and goes beyond it. **Other stacks are a
no-op — just re-stamp.**

**Non-Rails repos (Python, JS, Go, shell, and Ruby gems with no `app/` views):** nothing applies.
Set `DEV_ENV_VERSION = "17"` in `mise.toml` and you're done.

**Rails apps — apply all of the following:**

1. **Add the gems** to the Gemfile (dev group, `require: false`, except where noted):
   ```ruby
   group :development, :test do
     gem "herb", require: false           # HTML-aware ERB lint/analyze (lint delegates to npx @herb-tools/linter)
     gem "brakeman", require: false       # Rails SAST
     gem "bundler-audit", require: false  # gem CVE scan
     gem "fasterer", require: false       # perf anti-patterns (advisory)
     gem "database_consistency", require: false  # model validations vs DB schema
     gem "rubocop-minitest", require: false   # or rubocop-rspec for an RSpec app
     # Plain-rubocop (non-omakase) repos also add:
     #   gem "rubocop-rails", require: false
     #   gem "rubocop-performance", require: false
   end
   # strong_migrations goes in the MAIN Gemfile (ungrouped, NOT require:false) — its
   # config/initializers/strong_migrations.rb references the StrongMigrations constant in EVERY
   # environment, so a :development-only gem crashes the test/production boot; ungrouped also lets
   # it do its real job — guarding `rails db:migrate` in production.
   gem "strong_migrations"
   ```
   Then `bundle install`. (`importmap audit` ships with importmap-rails — no new gem; skip it on a
   jsbundling/esbuild app. `strong_migrations` only enforces its checks on Postgres/MySQL — on
   SQLite the railtie loads but is a no-op.)

   **rubocop plugins depend on your existing config.** `rubocop-rails-omakase` already loads
   rubocop-rails + rubocop-performance and then *disables both departments wholesale* (it's a
   formatter-plus-a-few-lints config; Security is off too — brakeman covers it). Re-adding those
   two as plugins is **inert** under omakase, and force-enabling their departments fights the
   omakase philosophy and floods you with offenses — so on an omakase repo add **only**
   `rubocop-minitest` (or `rubocop-rspec`). A **plain-rubocop** repo (no omakase) gets the full
   `rubocop-rails` + `rubocop-performance` + `rubocop-minitest`/`-rspec` set.

2. **Add `.herb.yml`** — copy `templates/herb.ruby.yml`, or generate the current default with
   `bundle exec herb lint --init` (recommended ruleset is on by default). Optionally enable the
   formatter for editor format-on-save.

3. **Enable the rubocop plugins** in `.rubocop.yml`. **Omakase repo** (inherits
   `rubocop-rails-omakase` — rails+performance are already loaded and curated) — add only the
   testing plugin:
   ```yaml
   plugins:
     - rubocop-minitest   # or rubocop-rspec
   ```
   **Plain-rubocop repo** (no omakase) — add the full set:
   ```yaml
   plugins:
     - rubocop-rails
     - rubocop-performance
     - rubocop-minitest   # or rubocop-rspec
   ```
   (Older rubocop used `require:` instead of `plugins:` — use `plugins:` on rubocop ≥ 1.72.)

4. **Install strong_migrations:** `bin/rails generate strong_migrations:install` (writes an
   initializer pinning `start_after` to the latest migration so it only guards new ones).

5. **Add the hk steps** to `hk.pkl`'s `linters` mapping — copy them verbatim from
   `templates/hk.ruby.pkl`: `herb-analyze`, `herb-lint` (glob `**/*.erb`), `brakeman` (`**/*.rb`),
   `bundler-audit` (`**/Gemfile.lock` — best-effort `bundle-audit update` then gate on `check`),
   `importmap-audit` (`**/importmap.rb`, guarded on `bin/importmap`), `fasterer` (`**/*.rb`,
   advisory), and `database_consistency` (DB-reachability-guarded so a fresh worktree without a
   migrated DB doesn't block commits).

6. **Add the CI steps** to `.github/workflows/ci.yml` — copy from `templates/ci.ruby.yml`:
   `herb analyze`/`herb lint --github` in the `lint` job, `database_consistency` in the `test` job
   (after `db:test:prepare`), a new **`scan` job** (brakeman + bundler-audit + importmap audit),
   and `fasterer` in the `audit` job. Keep every `uses:` SHA-pinned (v16) — do not introduce
   unpinned tags.

7. **Triage the first run.** `bundle exec rubocop -A` (autocorrect) then
   `--auto-gen-config` for a `.rubocop_todo.yml` if the new cops are noisy; run `brakeman`,
   `bundle-audit check`, and `database_consistency` and **fix or deliberately baseline** real
   findings — do not blanket-suppress. Surface any non-trivial security finding to the user.

8. **Bump the stamp.** Set `DEV_ENV_VERSION = "17"` in `mise.toml`.

9. **Verify:** `hk run check` passes (herb/brakeman/etc. green or only intended offenses);
   `bash scripts/dev_env_check.sh .` → `status=compliant`.

---

## v17 → v18 (GitHub Actions checks: actionlint + zizmor + hardened checkouts)

v18 adds two static analyzers for GitHub Actions workflows to the standard, on **every stack**
(each ships a `ci.yml`): **[actionlint](https://github.com/rhysd/actionlint)** for *correctness*
(schema/typo errors, invalid `${{ }}` expressions, undefined `needs:`) and
**[zizmor](https://docs.zizmor.sh)** for *security* (credential persistence, `${{ … }}` template
injection into `run:`, over-broad `GITHUB_TOKEN` permissions, dangerous triggers) — the
workflow-authoring problems SHA-pinning (v16) doesn't catch. The same step also brought the hk
configs in line with the **hk built-ins** — where a hand-rolled step exactly matched a built-in,
it's now the built-in. Apply all of:

1. **Add `zizmor` + `actionlint` to `mise.toml`.** Under `[tools]`, next to `gitleaks`:
   ```toml
   zizmor = "latest"       # GitHub Actions security static analysis (hk `zizmor` step + CI)
   actionlint = "latest"   # GitHub Actions workflow linter — syntax/expressions (hk `actionlint` step + CI)
   ```
   Then `mise install && mise lock` and commit the `mise.lock` diff (both are aqua-registry
   tools, so the lock checksum-verifies them).
2. **Add the hk steps.** In `hk.pkl`'s `linters` mapping, next to `gitleaks`:
   ```pkl
   // -shellcheck= turns off actionlint's shellcheck-of-run: pass — the standard's run: blocks
   // deliberately word-split ($files), and real *.sh files are covered by the shellcheck step.
   ["actionlint"] = (Builtins.actionlint) {
       check = "actionlint -shellcheck= {{ files }}"
   }
   ["zizmor"] = Builtins.zizmor
   ```
   Both built-ins are glob-gated to workflow files (zizmor also covers `.github/dependabot.yml`
   and `**/action.yml`), so they only fire when a workflow/action file is staged.
3. **Harden every `actions/checkout`.** zizmor's `artipacked` audit fails any checkout that leaves
   the job token in `.git/config` on the runner. Add `persist-credentials: false` to the `with:`
   block of **every** `actions/checkout` in **every** workflow file. The mechanical way is
   `zizmor --no-progress --fix=all .github/workflows/<file>.yml` (it inserts the line correctly,
   merging into an existing `with:` for `fetch-depth: 0` checkouts). A job that *pushes* with the
   token keeps the default and adds `# zizmor: ignore[artipacked]` on the `uses:` line instead.
4. **Add the CI job.** In each `.github/workflows/ci.yml`, add an `actions-lint` job (parallel
   to `gitleaks`) that runs both tools, copied from `templates/ci.<stack>.yml`:
   ```yaml
   actions-lint:
     runs-on: ubuntu-latest
     steps:
       - uses: actions/checkout@<sha> # v7.0.0
         with:
           persist-credentials: false
       - uses: jdx/mise-action@<sha> # v4.2.0
       - name: Lint workflows (actionlint)
         run: actionlint -shellcheck=
       - name: Scan workflows with zizmor
         run: zizmor --no-progress .github/workflows/
   ```
   Keep the `uses:` SHA-pinned (v16) — copy the pins from your existing jobs.
5. **Adopt hk built-ins where they match (optional but preferred).** Replace a hand-rolled step
   with its `Builtins.<name>` when the command is identical: `gitleaks` and
   `check_added_large_files` are already built-ins; the **shell stack** (where `ruff` is a mise
   tool, so `ruff` is bare on PATH) can use `["ruff-check"] = Builtins.ruff` and
   `["ruff-format"] = Builtins.ruff_format`. **Do not** convert a step that runs through a package
   manager — `uv run ruff` (Python), `npx prettier` (JS), `bundle exec rubocop`/`bin/rubocop`
   (Ruby), `golangci-lint ./...` (Go) — the bare-command built-in would bypass the project-pinned
   version. This step changes no behaviour, so it's not gated; skip it if you prefer.
6. **Bump the stamp.** Set `DEV_ENV_VERSION = "18"` in `mise.toml`.
7. **Verify.** `actionlint -shellcheck= .github/workflows/*.yml` and
   `zizmor --no-progress .github/workflows/` both exit 0 (no findings); `hk run check` passes;
   `bash scripts/dev_env_check.sh .` → `has_zizmor=1 has_actionlint=1` and `status=compliant`.

## v18 → v19 (mise-driven dev container, advisory)

v19 ships a **mise-driven `.devcontainer/` scaffold** and an advisory drift check. The dev
container is **optional/recommended, not gated** — a repo without one is fully compliant, and the
only mandatory step of this bump is re-stamping the version. The new requirement applies *only if*
a repo has (or wants) a dev container: it must be mise-driven, i.e. the image installs only mise +
OS libs and `mise install` (in the postCreate `setup.sh`) provisions the toolchain from the
bind-mounted `mise.toml`/`mise.lock`. See the **Dev container (mise-driven, advisory)** section in
`standard.md` for the core principle, the nine invariants, and the per-stack knob table.

1. **If your repo already has a `.devcontainer/`, make it mise-driven.** Run the checker
   (`bash scripts/dev_env_check.sh .`) and read `devcontainer_mise_driven` + the advisory line. Fix
   any drift it names, against `references/templates/devcontainer/`:
   - replace a hardcoded language base (`FROM ruby:x.y` / `FROM node:x` / `FROM python:x.y`) with a
     Debian base matching your **prod** image's release (invariant 1), and install **mise via
     `extrepo`** instead of `curl | sh` (invariant 2);
   - drop nodesource / `apt-get install nodejs` and any `npm install -g pnpm` — pin pnpm in
     `package.json`'s `packageManager` and enable corepack via a mise
     `[hooks] postinstall = "corepack enable"` (`experimental = true`) (invariant 7);
   - pre-create the mise data + state dirs as the non-root user **before** the named volume mounts
     (invariant 4), cache the toolchain on a named volume at `MISE_DATA_DIR` (invariant 5), and put
     the `setup.sh` steps in order (invariant 8).
2. **Optionally scaffold one** if you want containerized dev and don't have it: copy
   `references/templates/devcontainer/*` → `.devcontainer/` and adapt the `# KNOB:` markers for
   your stack (base image, OS build deps, accessory service, dep-install + DB step). Keep
   `setup.sh` executable in the git index (`git update-index --chmod=+x .devcontainer/setup.sh`).
   Copy `tasks.json.example` → `.vscode/tasks.json` if you use the DB/dev-server tasks.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "19"` in `mise.toml` (this is the only required step
   for a repo with no dev container).
4. **Verify.** `bash scripts/dev_env_check.sh .` → either no `.devcontainer/`
   (`has_devcontainer=0`) or `devcontainer_mise_driven=1` and no devcontainer advisory line, and
   `status=compliant`. If you scaffolded one, also `docker compose build` and run
   `.devcontainer/setup.sh` to confirm `mise install` resolves the toolchain and the container
   comes up green.

## v19 → v20 (scope Ruby audits to project source)

**Ruby repos only** — non-Ruby repos have no functional change and only re-stamp the version.

CI's `ruby/setup-ruby` with `bundler-cache: true` installs gems into `vendor/bundle` **inside the
repo checkout**. The audit gems (debride, flay, fasterer) walk `.` recursively, so they scanned
every vendored gem's source — reporting thousands of lines of "dead code" / "clones" / "perf
smells" and burning huge CI time (debride alone measured **818s** on one repo; flay ~91s,
fasterer ~113s). It only passed locally because gems live outside the checkout there. v20 scopes
each to project source:

- **debride** — has `--exclude` (comma-separated dirs): `bundle exec debride --exclude
  vendor,node_modules,tmp,log .`
- **flay** — has **no** dir `--exclude`, so pass explicit source dirs: `bundle exec flay app lib`
  (a missing dir is tolerated; non-Rails Ruby repos adjust to their source dirs, e.g. `lib`).
- **fasterer** — reads a root `.fasterer.yml` automatically, so it takes an `exclude_paths` config
  (no command change).

Debride/flay still exit 0 and still report **project-level** findings; only the vendored noise is
gone. Result on the reference repo: debride step 818s → ~1s, audit job ~16 min → ~4 min, green.

Steps for a Ruby repo:

1. **Edit `.github/workflows/ci.yml`** (the `audit` job): change the debride step to `bundle exec
   debride --exclude vendor,node_modules,tmp,log .` and the flay step to `bundle exec flay app lib
   || true`.
2. **Edit `hk.pkl`** to match (lockstep): the `["debride"]` check → `bundle exec debride --exclude
   vendor,node_modules,tmp,log .`, the `["flay"]` check → `bundle exec flay app lib`.
3. **Add `.fasterer.yml`** at the repo root (copy `references/templates/.fasterer.yml`) with
   `exclude_paths: ['vendor/**', 'node_modules/**', 'tmp/**']`. Merge into an existing one if
   present.
4. **Bump the stamp.** Set `DEV_ENV_VERSION = "20"` in `mise.toml` (the only required step for a
   non-Ruby repo).
5. **Verify.** `actionlint -shellcheck= .github/workflows/*.yml` + `zizmor --no-progress
   .github/workflows/` exit 0; `pkl eval hk.pkl` succeeds; `bundle exec debride --exclude
   vendor,node_modules,tmp,log .`, `bundle exec flay app lib`, and `bundle exec fasterer` each
   still surface real project findings; on the next push the `audit` job is green and the debride
   step runs in ~1s.

---

## v20 → v21 (devcontainer host ports are per-worktree-safe)

Only the **advisory devcontainer** template changed; repos without a `.devcontainer/` just bump
the stamp. The old `compose.yaml` published fixed host ports (`3000:3000` for the app, `3307:3306`
for MySQL). Two per-worktree devcontainers running at once (each on its own `$PORT` from
worktree-setup's isolation) then collided — `docker compose up` fails with "port is already
allocated". v21 makes the app's host publish track `$PORT` and stops publishing the DB's host port
entirely (the app reaches it over the compose network, so nothing is lost).

Steps for a repo **with** a `.devcontainer/compose.yaml` (skip 1–2 if you have none):

1. **App service `ports:`** — change the fixed mapping to track `$PORT`:
   ```yaml
   ports:
     - "${PORT:-3000}:${PORT:-3000}"   # was "3000:3000"
   ```
   (`$PORT` is unset in the plain single-checkout case, so it still resolves to `3000`. For
   per-worktree isolation, worktree-setup writes `PORT` into `.devcontainer/.env`, which compose
   reads automatically.)
2. **Accessory service `ports:`** — **delete** the host publish (e.g. the MySQL `ports: -
   "3307:3306"` block). The app already talks to it via `DB_HOST`; for an occasional host-side GUI,
   forward it on demand with `docker compose port mysql 3306`.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "21"` in `mise.toml` (the only required step for a
   repo without a devcontainer).
4. **Verify.** `docker compose -f .devcontainer/compose.yaml config` shows the app `published` port
   following `$PORT` (try `PORT=3007 docker compose … config`) and no `published` entry for the DB;
   opening two worktrees' devcontainers no longer errors on a port clash.

---

## v21 → v22 (Ruby: house cops via `rubocop-mick`)

**Ruby repos only**; every other stack just bumps the stamp. v22 adds the personal RuboCop
extension gem [`rubocop-mick`](https://github.com/mickzijdel/rubocop-mick) to the Ruby stack, so
semantic house cops omakase can't express (starting with `Mick/ParamsMutation` — forbids in-place
mutation of the request `params`) run inside the existing `bin/rubocop`. It's orthogonal to the
omakase-vs-plain split, so **both** kinds of Ruby repo add it. No new hk/CI step — `bin/rubocop`
already runs whatever `.rubocop.yml` loads.

Steps for a **Ruby** repo (non-Ruby repos: do only step 3):

1. **Gemfile** — add to the same dev group as the other rubocop plugins:
   ```ruby
   gem "rubocop-mick", github: "mickzijdel/rubocop-mick", require: false
   ```
   Then `bundle install` (commits `Gemfile.lock`).
2. **`.rubocop.yml`** — add `rubocop-mick` to the `plugins:` list:
   ```yml
   plugins:
     - rubocop-mick
     # …existing: rubocop-minitest / rubocop-rspec, and rubocop-rails/-performance on plain repos
   ```
   The gem ships its cops' defaults (each `Enabled: true`), so the `plugins:` line alone activates
   them — **do not** add an `inherit_gem:` line for it. On RuboCop < 1.72 (no `plugins:` key), use
   `require: rubocop-mick` instead.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "22"` in `mise.toml`.
4. **Verify.** `bundle exec rubocop --show-cops Mick/ParamsMutation` lists the cop (proves the
   plugin loaded), and `bin/rubocop` on a controller that does `params.merge!(…)` / `params[:x] = …`
   / `params.delete(…)` reports `Mick/ParamsMutation` offenses. A clean tree should stay clean —
   the cop is scoped to `app/controllers/**/*.rb` and ignores reads and non-bang copies.

> The gem is a public repo, so the `github:` source resolves without bundler auth (matters for CI).
> New house cops land in the gem and reach every repo on the next `bundle update rubocop-mick`; this
> section pins only the wiring, not the cop list, so no future standard bump is needed to add a cop.

---

## v22 → v23 (version pins must agree across files)

**Every stack.** A toolchain or service version is spelled out in several files at once because
different consumers read different ones — `mise.toml` for local dev, `.ruby-version` /
`.node-version` / `.python-version` for CI's `setup-*` actions, the `Dockerfile` `ARG`s for the
production image, `package.json`'s `packageManager` for corepack, and the `image:` tags in a
compose file / `config/deploy.yml` for what production runs versus what CI tests against. Nothing
made them agree, so a bump that missed one file was silent: the image built on a different Ruby
than the tests ran on, or the suite went green against a database server nobody deploys. v23 adds
`scripts/check_version_sync.sh` plus an hk `versions` step and a CI `versions` job that run it.

The check only inspects files that exist and prints what it skipped, so a repo with no Dockerfile
or no compose file passes — but its pass never looks like more coverage than it is.

Steps:

1. **Copy the script.** `references/templates/check_version_sync.sh` → `scripts/check_version_sync.sh`,
   then `chmod +x` it and — because the v15 exec-bit gate reads the *index* mode —
   `git update-index --chmod=+x scripts/check_version_sync.sh` after staging.
   **Then run `shfmt -w scripts/check_version_sync.sh`.** The template is 2-space indented
   because this marketplace's own `.editorconfig` says so; a repo without one gets shfmt's
   default tabs, so a byte-for-byte copy fails that repo's `shfmt -d .` lint job. Reindenting
   is expected (same as `run-jscpd.sh`) — just never touch the logic.
2. **hk step.** Add to the `linters` mapping in `hk.pkl` (adjust the glob to the version files
   and manifests this repo actually has):
   ```pkl
   ["versions"] {
       glob = List("mise.toml", ".ruby-version", ".node-version", "Dockerfile", "docker-compose.yml", "compose.yaml", "config/deploy.yml", ".devcontainer/compose.yaml", ".github/workflows/*.yml")
       check = "bash scripts/check_version_sync.sh"
   }
   ```
3. **CI job.** Add to `.github/workflows/ci.yml` (keep the repo's existing `actions/checkout` pin):
   ```yaml
   versions:
     runs-on: ubuntu-latest
     steps:
       - uses: actions/checkout@<sha> # vX.Y.Z
         with:
           persist-credentials: false
       - name: Toolchain and service versions agree across files
         run: bash scripts/check_version_sync.sh
   ```
   It reads files only, so it needs no toolchain — the cheapest job in the workflow.
4. **Fix whatever it reports.** Expect real findings on the first run; that is the point. The gate
   never rewrites a pin, because which file holds the *correct* value is a judgement call — on its
   first run in one repo the answer was to upgrade production, not to downgrade CI.
5. **Bump the stamp.** Set `DEV_ENV_VERSION = "23"` in `mise.toml`.
6. **Verify — including the negative test.** `bash scripts/check_version_sync.sh` exits 0 and
   prints a `✓` line per pin it compared plus a `-` line per thing it skipped. Then **break a pin
   deliberately** — edit `ARG RUBY_VERSION` (or a compose `image:` tag) to a different value — and
   confirm the script exits 1 and names the offending file with both values, e.g.
   `✗ Dockerfile ARG RUBY_VERSION (3.3.3) != .ruby-version (3.4.10)`. Restore the file. A gate
   nobody has watched fail is not known to work.

> The check verifies that whatever pins exist **agree**; it does not mandate a Dockerfile style.
> Hardcoding `ARG NODE_VERSION` and deriving the Node major from `.node-version` are both fine, so
> adopting v23 never forces a Dockerfile rewrite. `go.mod`'s `go` directive is deliberately not
> compared either — it is a *minimum*, not a pin, and is routinely older than `mise.toml`'s `go`.

---

## v23 → v24 (the version-sync gate reads every Dockerfile)

**Every stack.** v23's `scripts/check_version_sync.sh` discovered its Dockerfile with a loop that
`break`s on the first of `Dockerfile Containerfile`, so a repo carrying more than one had all but
one **silently unchecked**. The shape that costs you: a production `Dockerfile` on the right Node
beside a `Dockerfile.dev` that is a major behind. In one repo exactly that ran for months —
`Dockerfile.dev` on `node:22-alpine` while `.node-version`, `mise.toml` and the production
`Dockerfile` all said `24.19.0` — with the v23 gate green throughout and that repo's own CLAUDE.md
claiming Node 24 "everywhere". It took writing a *second*, repo-local script to find, so assume
your repo has the same hole rather than that it doesn't.

v24 iterates `Dockerfile Containerfile Dockerfile.* Containerfile.*` instead and compares each
file as its own source labelled by name. Output style, skip semantics and the exit-code contract
are unchanged, so no hk step or CI job needs editing. The same commit also makes the
"conflicting ARG defaults" branch reachable — it had been dead since v23, reporting a Dockerfile
that pins two versions as the concatenation of both (`24.19.020.0.0`).

Steps:

1. **Re-copy the script.** `references/templates/check_version_sync.sh` →
   `scripts/check_version_sync.sh`, then `shfmt -w scripts/check_version_sync.sh` only where the
   repo lints shell with shfmt or its committed copy is tab-indented (the template is 2-space
   indented for this marketplace's `.editorconfig`; a repo without one gets shfmt's default
   tabs). This is the whole migration — the logic is never hand-edited, and nothing else
   in the repo changes.
2. **Fix whatever the wider check now reports.** A second Dockerfile that has been drifting is the
   expected first finding; that is the point of the bump. As in v23, the gate names the file and
   both values and never rewrites a pin — which one holds the correct value is a judgement call.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "24"` in `mise.toml`.
4. **Verify — including the negative test.** `bash scripts/check_version_sync.sh` exits 0. Then,
   in a repo with two Dockerfiles, **break only the second one** — set `ARG NODE_VERSION` in
   `Dockerfile.dev` to a different value, leaving the production `Dockerfile` agreeing with every
   other pin — and confirm the script exits 1 with
   `✗ Dockerfile.dev ARG NODE_VERSION (22.11.0) != .node-version (24.19.0)`. That exact case
   exits **0** on the v23 script, so it is the one that proves you re-copied it. Restore the file.

> A repo that carries a workaround for this gap — impamp-3 grew a
> `scripts/check_extra_dockerfiles.sh` purely to cover the second Dockerfile, wired into its own
> hk step and CI job — should drop it as part of this upgrade: the shared gate now covers it, and
> two gates for one rule is how they drift.

> Not checked, and unchanged from v23: `Dockerfile.bak` / `.orig` / `.rej` / editor swap files and
> templates (`.j2`, `.tpl`, `.erb`) are excluded by suffix. Neither is a build input, and a
> template's `ARG NODE_VERSION={{ node_version }}` would fail forever with no correct value
> available to fix it. The two known blind spots in `standard.md` — repo root only, and `ARG
> NAME=value` rather than `FROM` — are also unchanged.

---

## v24 → v25 (the gitleaks allowlist covers Python caches)

**Every stack** — but it only bites where Python tests run, so a Ruby or JS repo can apply this
in seconds and never notice the difference.

`gitleaks dir` has no respect-gitignore flag and walks the whole working tree, which is the
entire reason the v10 `.gitleaks.toml` allowlist exists. That allowlist grew from a Rails/JS
starting point and never gained the two directories `pytest` writes: `__pycache__/` and
`.pytest_cache/`.

The failure is nastier than "a noisy finding". Compiled bytecode is a dense, high-entropy blob,
and a test file carrying credential-**shaped** fixtures — the synthetic `ghp_…` and `sk-ant-…`
strings a redaction test needs — puts a `ghp_` prefix into the .pyc near enough to arbitrary
bytes for gitleaks' `github-pat` rule to match on entropy alone. So:

- `pytest` (or an editor's test runner) regenerates `tests/__pycache__/*.pyc`
- `git commit` runs hk → gitleaks → `leaks found: 1`
- the finding names a **gitignored file you never staged**, at a path with no connection to your
  change, and the byte count in the log is the whole repo rather than your two files

It reads exactly like you committed a credential. It cost two blocked commits in one session
before the `File:` line was read closely enough to notice it said `.pyc`, and the workaround —
clear the caches, and do **not** re-run pytest before committing, because a verification run puts
them straight back — is not something anyone should have to know.

Steps:

1. **Re-copy the allowlist.** `references/templates/.gitleaks.toml` → the repo root's
   `.gitleaks.toml`. If your copy has repo-specific additions, merge instead — the new entries are
   the two `(^|/)__pycache__/` and `(^|/)\.pytest_cache/` lines beside the existing `^\.venv/`.
   They are deliberately **not** `^`-anchored: `tests/__pycache__/` is the common case, a
   top-level one is the rare one.
2. **Bump the stamp.** Set `DEV_ENV_VERSION = "25"` in `mise.toml`.
3. **Verify, and verify the negative.** `gitleaks dir --redact --no-banner .` exits 0 with the
   caches **present** — run `pytest` first so they exist, or the check proves nothing. Then
   confirm you have not blinded the scanner to real code: write the *same* literal into an
   ordinary source file and into a `__pycache__/` one, and check that the pair gives exit 1 and
   exit 0 respectively.

   Generate that literal with `python3 -c 'import secrets,string;
   print("ghp_"+"".join(secrets.choice(string.ascii_letters+string.digits) for _ in range(36)))'`
   and delete both files after. It has to be **high-entropy**: the credential-shaped fixtures
   already in a redaction test suite are built from sequential filler precisely so gitleaks stays
   quiet about them, so reusing one as a positive control gives a green result that means nothing
   — which is a mistake worth making once at the terminal rather than trusting in a repo.

> Nothing else is allowlisted here on purpose. `.mypy_cache/` and `.ruff_cache/` are the obvious
> neighbours and are left scanned: neither has been observed producing a finding, and every path
> added to this list is a path a `git add -f` could smuggle a real secret through. Add them if and
> when one actually fires.

---

## v25 → v26 (CI runs the version local pins)

**Every stack.** Through v25 the version-sync gate compared the pin *files* and never looked at
what CI installs. A workflow could float (`node-version: lts/*`), hardcode something else
(`node-version: 22` beside a `mise.lock` on 24), or name nothing at all — `setup-uv` installs
uv, not Python, so uv quietly took the runner's `python3`. dev-hooks ran its suite on 3.12 in CI
against 3.14 locally that way, and only found out when a stdlib difference turned CI red. The v26
gate's first fleet run flagged the Python case in seven repos and a hardcoded Node 22 in two.

v26 changes two things in `scripts/check_version_sync.sh`, and the templates to match:

- A floating `mise.toml` spec (`latest`, `lts`) is compared through the exact release in
  `mise.lock` instead of being skipped.
- A new **CI setup steps** section: every `setup-python` / `setup-node` / `setup-ruby` /
  `setup-go` / `setup-bun` / `setup-uv` step must read the pin — a version file, or
  `jdx/mise-action` installing the tool from `mise.toml` in the same job. Floating, matrix and
  missing versions fail; a hardcoded one must match the other pins. The full table is in
  `standard.md` › "Version pins must agree across files".

Steps:

1. **Re-copy the script.** `references/templates/check_version_sync.sh` →
   `scripts/check_version_sync.sh`, then `shfmt -w` it only where the repo lints shell with
   shfmt or its committed copy is tab-indented.
2. **Run it and fix what the CI section reports.** For a repo on mise (the template shape):
   - Python / shell: add `python = "latest"` to `mise.toml`'s `[tools]`, run `mise install`
     (and `mise lock python` if the lock entry lacks per-platform checksums), and copy the
     template's two `[env]` lines, `UV_PYTHON_PREFERENCE = "only-system"` and
     `UV_PYTHON_DOWNLOADS = "never"`. Without them uv prefers its own managed interpreters: on
     the canary, CI ran mise's 3.14.6 while local `uv run` picked a uv-managed 3.13. With them
     uv rebuilds a stale `.venv` on its next run. In every job that used `astral-sh/setup-uv`,
     replace it — and any `uv python install X` step — with `jdx/mise-action` and
     `install_args: python uv`. Leave `requires-python` alone; it is the floor you support, not
     the version you test.
   - JS: replace `actions/setup-node` with `jdx/mise-action` and `install_args: node`; add the
     `actions/cache` step on `~/.npm` from `ci.js.yml` to each job that runs `npm ci`.
   - A repo that already pins with a version file and reads it
     (`ruby-version: .ruby-version`, `node-version-file: .node-version`) passes as-is — keep it.

   A hardcoded version that differs (`node-version: 22` against `mise.lock` 24) is a real
   finding: decide which is right, then make CI read the pin rather than retyping it.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "26"` in `mise.toml`.
4. **Verify — including the negative test.** `bash scripts/check_version_sync.sh` exits 0 and its
   *CI setup steps* section lists a ✓ per setup step, or says the workflows install their
   toolchain with mise-action. Then put back what this upgrade removed — swap one job's
   mise-action step for a bare `astral-sh/setup-uv`, or set a setup step to
   `node-version: lts/*` — and confirm it exits 1 naming that workflow and job. (Narrowing
   `install_args` instead proves nothing: a job with no setup step leaves the gate nothing to
   judge.) Restore. Once pushed, check the CI log shows the locked
   release — for Python, uv's `Using CPython 3.14.6 interpreter at: …/mise/installs/python/…`
   — and that local agrees: `uv run python -c 'import sys; print(sys.base_prefix)'` names the
   same mise install.

> Deliberately not checked: which version a `run:` step installs by hand (`uv python install
> 3.12`, `nvm use`). The template shape has none; remove any you find in step 2.

---

## v26 → v27 (the version-sync gate checks full releases)

**Every stack.** An adversarial review of the v26 gate, plus the fleet rollout, found it passing
drift it was built to catch:

- **A major.minor pin passed.** `.python-version` = `3.12` read by `setup-uv`: CI resolved the
  newest 3.12 (3.12.14) while `mise.lock` pinned 3.12.12 locally, with the gate green, because a
  `mise.toml` spec with digits never consulted `mise.lock`. Now `mise.lock` always joins the
  comparison, and a file or literal CI reads must name a full release.
- **Version files were only checked for existence.** `.nvmrc`, `.tool-versions` and go.mod
  contents now join the comparison; `package.json` and `pyproject.toml` fail as ranges.
- **A compact job-level list (`needs:` with its dash at the key's indent) hid a job's steps**, so
  a floating `setup-node` disappeared. Only the `steps:` list starts steps now.
- **Healthy repos failed:** `setup-uv` after `setup-python`, and setup-ruby's own defaults
  (`ruby-version: default`, `.tool-versions`, `mise.toml`). Both pass now.
- Smaller: an empty input shifted the columns, flow-style `with: {…}` and block-scalar
  `install_args: >-` were unread, an unquoted `3.10` passed as 3.1, and composite actions
  weren't scanned. A literal pin is now listed under *CI setup steps* too.

Steps:

1. **Re-copy the script** (`references/templates/check_version_sync.sh` →
   `scripts/check_version_sync.sh`, then `shfmt -w` it only where the repo lints shell with
   shfmt or its committed copy is tab-indented).
2. **Fix what it newly reports.** The expected finding is a `.<lang>-version` that names a line
   (`3.12`) where CI reads it: write the full release `mise.lock` pins — or better, install the
   tool with mise-action as the templates do. A floating `mise.toml` spec now also compares a
   Dockerfile's `ARG NODE_VERSION` / `ARG PYTHON_VERSION` against `mise.lock`; a Dockerfile a
   major behind is drift, so align it (or pin mise to the image's version) rather than
   silencing it.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "27"` in `mise.toml`.
4. **Verify — including the negative test.** `bash scripts/check_version_sync.sh` exits 0. Then
   shorten one pin CI reads to major.minor (`3.14.6` → `3.14` in `.python-version`, or a
   `node-version-file`'s file) and confirm it exits 1 with `… reads <file> (3.14) — CI resolves
   the newest 3.14.x …`. That case exits **0** on the v26 script. Restore.

---

## v27 → v28 (commits never link the claude.ai session)

**Every stack.** A commit or PR made from a cloud or Remote Control session ends with a link to
that session. Once the session is set to Public, any signed-in claude.ai account can read its
whole transcript through the link already in the git history. A cloud session reads only the
repo's committed `.claude/settings.json`, so the setting has to live there.

Steps:

1. **Add the setting.** No `.claude/settings.json` yet: copy
   `references/templates/claude-settings.json` there. One exists: merge in only the key, keeping
   everything else (`jq '.attribution = ((.attribution | objects) // {}) + {sessionUrl: false}'`,
   or leave an existing `"attribution": false` alone, which already hides the link).
2. **Make sure git tracks it.** `git check-ignore -v .claude/settings.json` must print nothing.
   If a rule matches, rewrite it as `.claude/*` followed by `!.claude/settings.json`. A
   `.claude` or `.claude/` rule excludes the directory itself, and git never re-includes a file
   inside an excluded directory, so a `!` line after either one does nothing.
3. **Bump the stamp.** Set `DEV_ENV_VERSION = "28"` in `mise.toml`.
4. **Verify, including the negative test.** The checker reports `has_session_url_off=1` and
   `status=compliant`. Then flip the value to `true` and confirm it reports
   `has_session_url_off=0` / `needs-upgrade`. Restore.

---

## v28 → v29 (mise-action v5, vulture skips worktrees, mise config outside the root)

**Every stack**, except step 2 (only where `hk.pkl` runs vulture: the Python and shell
templates).

- **mise-action v5.** The CI templates move `jdx/mise-action` from v4.2.0 to v5.2.3. Its one
  breaking change (v5.0.0): without a `version` input the action now installs the newest mise
  release that is **at least 24 hours old** (`minimum_release_age` defaults to `24h`), so a mise
  binary published in the last day is not used yet. It applies to the mise binary only, not to
  the tools mise installs, which still come from `mise.lock`. Also from v5.1.1 the action no
  longer exports `MISE_GITHUB_TOKEN` to later steps, so a tool a later step installs lazily is
  fetched without a token; and the cache key format changed (v5.2.0, v5.2.3), so the first run
  after the bump misses the cache once.
- **vulture skips in-repo worktrees, and only what it means to skip.** vulture collects every
  `*.py` under `.` and ignores `.gitignore`; only `--exclude` filters it. Neither `.worktrees/`
  (the default worktree spot) nor `.claude/worktrees/` (where `EnterWorktree` and the Agent
  tool's worktree isolation put one) was excluded, so the main checkout's pre-commit scanned
  every worktree's copy of the code, and dead code in one agent's unfinished work failed
  another session's commit. And vulture matches the patterns against absolute paths, where one
  without a `*` matches anywhere: the bare `build` and `dist` skipped every file whose path
  holds either word (`scripts/build_docs.py`, `tests/test_distance.py`, a whole repo cloned
  under such a path). Every pattern now starts at the checkout. jscpd needs no change:
  `.jscpd.json`'s `"gitignore": true` skips both worktree directories, as long as git ignores
  them.
- **mise config outside a root `mise.toml`.** mise also reads `.mise.toml`, `mise/config.toml`,
  `.config/mise.toml` and `.config/mise/config.toml`, and writes the lock beside the config
  (`mise/mise.lock`, `.config/mise/mise.lock`, `.config/mise.lock`; a root `mise.lock` for
  `.mise.toml`). The checker read only the root files and reported such a repo `needs-setup`
  at `repo_version=0`, the fleet roster never listed it, and the version-sync gate skipped
  `[tools.ruby]`-style tables and read only a root `mise.lock`. The hk `versions` glob also
  never named the lock, which the gate has compared since v26, so a lock-only `mise upgrade`
  skipped it at pre-commit. The checker now also accepts `AGENTS.md` in place of `CLAUDE.md`,
  and the dev-env-reminder hook reads its `dev-env: skip` opt-out from `AGENTS.md` too.

Steps:

1. **Bump mise-action to v5.2.3.** List the pins first:
   `grep -rn 'jdx/mise-action@' .github/`.
   - **Every line already reads `jdx/mise-action@82a612c5ab8bcda7cc5db6b7e81a8e7584c3dc6e #
     v5.2.3`** (most repos, after the 2026-10-29 dependency sweep): change nothing here; go to
     step 2. A newer v5 pin that is out of its 4-day cooldown is fine too; keep it.
   - **Any v4 pin:** replace the SHA and tag on every `jdx/mise-action` line with
     `82a612c5ab8bcda7cc5db6b7e81a8e7584c3dc6e # v5.2.3`, keeping any text after the tag in the
     comment. Do not add `minimum_release_age: 0s`; the 24-hour wait is the point.
   - **Either way, check what v5 stopped exporting.** For each job with a mise-action step that
     has `install_args:`, or where the mise config marks a tool `lazy = true`: if a later step in
     that job runs `mise exec`, `mise x`, `mise run` or a mise shim for a tool the action step did
     not install, add that tool to the step's `install_args` (for example
     `install_args: "actionlint zizmor"`). zizmor's install checks its attestations through the
     GitHub API, so a lazy zizmor install there can fail. The templates' `mise exec -- gitleaks`
     follows a mise-action step with no `install_args`, which installs every non-lazy tool, so
     it needs nothing.
   - While the file is open, bring the other pins up to date as usual (the templates now pin
     `actions/checkout` v7.0.1, `ruby/setup-ruby` v1.335.0 and `actions/cache` v6.1.0), then run
     `bash "$CLAUDE_PLUGIN_ROOT/skills/dev-env-setup/scripts/check_action_refs.sh"
     .github/workflows`: it must report `0 unresolved` and no `FAIL` line.
2. **Anchor vulture's excludes at the checkout** (only where `hk.pkl` has a `["vulture"]`
   step). Replace the step's whole `--exclude '…'` argument with this value, exactly as it
   appears in `hk.pkl` (`\"` is a double quote inside the Pkl string, so the shell expands
   `$(pwd -P)`):
   ```
   --exclude \"$(pwd -P)/.venv/*,$(pwd -P)/*/.venv/*,$(pwd -P)/build/*,$(pwd -P)/*/build/*,$(pwd -P)/dist/*,$(pwd -P)/*/dist/*,$(pwd -P)/.worktrees/*,$(pwd -P)/.claude/worktrees/*\" .
   ```
   It skips `.venv/`, `build/` and `dist/` directories at any depth and both worktree
   directories, and nothing else. Carry over any entry the repo added, written the same way
   (`$(pwd -P)/<dir>/*`). Never leave a pattern without a `*`: vulture matches `--exclude`
   against absolute paths, and such a pattern matches anywhere in them, so a bare `.worktrees`
   matches every file of a checkout that is itself a worktree (`<repo>/.worktrees/<branch>`,
   where the fleet's agents work) and vulture silently scans nothing there. CI needs no
   change: its vulture step reads `git ls-files`, which never lists a worktree.

   Files the bare `build`/`dist` patterns skipped are now scanned, so
   `hk run check --all -S vulture` may report findings the repo never saw. Delete code that is
   plainly dead. Otherwise silence the finding the way the repo already does (a whitelist file
   passed to vulture, or an inline `# noqa` comment, which vulture honours), and report it.
3. **Make sure git ignores both worktree directories** (every stack; jscpd skips them only
   through this). `git check-ignore -v .worktrees/x .claude/worktrees/x` must print two lines.
   For each path it leaves out, add `.worktrees/` or `.claude/worktrees/` to `.gitignore`. A
   `.claude/*` rule from v28 already covers `.claude/worktrees/`.
4. **Name the mise config and its lock in the hk `versions` glob** (every stack), so an edit
   to either one, a lock-only `mise upgrade` included, runs the gate at pre-commit.
   - Root `mise.toml`: add `"mise.lock"` after `"mise.toml"`, so the glob starts
     `List("mise.toml", "mise.lock", …`.
   - Any other config: put that config and the lock beside it in place of `"mise.toml"`, for
     example `List("mise/config.toml", "mise/mise.lock", …` (`mise.lock` for `.mise.toml`).
     Keep the `DEV_ENV_VERSION` stamp in that config's `[env]`, and commit that lock.
5. **Re-copy the version-sync script** (every stack: it now also reads `[tools.<tool>]` tables
   and the lock beside the config). `references/templates/check_version_sync.sh` →
   `scripts/check_version_sync.sh`. Run `shfmt -w` on it only where the repo lints shell with
   shfmt (an hk or CI `shfmt` step) or where its committed copy is tab-indented; otherwise keep
   the template's 2-space copy verbatim. Without an `.editorconfig`, `shfmt -w` re-indents the
   whole script with tabs, a 600-line diff in a repo that never runs shfmt.
   A repo that carried its own patch for these two cases (BlackLightning did) drops the patch:
   the template now does the same.
6. **Bump the stamp.** Set `DEV_ENV_VERSION = "29"` in the mise config that carries it.
7. **Verify, including the negative tests.**
   - The checker reports `status=compliant` with `repo_version=29`, `has_mise=1`,
     `has_lockfile=1` and `has_claude=1` (this is the check that read `needs-setup` before for a
     repo with `mise/config.toml`).
   - `hk run pre-commit --plan mise.lock` (or the lock beside your config) lists
     `✓ versions (1 file matched)`, not `○ versions (no files matched filters)`.
   - `bash scripts/check_version_sync.sh` exits 0. With a non-root config or a
     `[tools.<tool>]` table, the Toolchain lines name the config and the lock, for example
     `✓ ruby 4.0.9 — .ruby-version, mise/config.toml ruby, mise/mise.lock ruby, Dockerfile ARG
     RUBY_VERSION`. Negative test: change that tool's `version` in the config by one patch
     release and confirm it exits 1 with a `✗ … != …` line naming the config. Restore.
   - vulture (only where step 2 applied). In the checkout you upgrade (normally a worktree
     itself, which is the case a bare pattern breaks), write the same dead code in three places:
     ```bash
     mkdir -p .worktrees/v29-probe .claude/worktrees/v29-probe
     printf 'def probe():\n    return 1\n    print("dead")\n' |
       tee .worktrees/v29-probe/probe.py .claude/worktrees/v29-probe/probe.py >build_v29_probe.py
     hk run check --all -S vulture
     ```
     The step must fail on `build_v29_probe.py:3: unreachable code after 'return'` and name
     neither worktree file. A pass with no finding means a pattern is still bare (`build` hides
     the root file; `.worktrees` hides everything in a worktree checkout). Use unreachable code,
     not an unused function: vulture rates an unused function at 60% confidence, below the
     step's `--min-confidence 80`, so it is never reported anywhere and proves nothing. Delete
     the three files and both `v29-probe` directories before you commit, or the pre-commit
     vulture step fails on `build_v29_probe.py`.

---

## v29 → v30 (ruff pinned to its minor, its default rules, Python blocks in Markdown)

**Every repo that runs ruff**; a repo without ruff only bumps the stamp. ruff 0.16 did two
things a `ruff = "latest"` spec and an unpinned uv `"ruff"` let in without review:

- **A wider default rule set.** With no `select`, ruff now checks far more than `E4`, `E7`, `E9`
  and `F` (`PLW1510`, `ISC004`, `FURB…`, `I001`, `UP…`, `BLE001`, `RUF100`, …). dev-hooks went
  from 0 findings to 122 on ruff 0.17.2.
- **Python blocks in Markdown.** `ruff format` now formats the Python code blocks in `*.md`
  files, and `ruff format --check .` walks them. Every hk ruff-format glob was `*.py` only, so
  the first failure on a Markdown file showed up in CI and never at pre-commit (fringe-chat).

The two ruff copies a repo can hold had also drifted: mise's (hk, CI) and uv's (`uv run ruff`,
plus dev-hooks' `verify-work.sh` and `lint-on-edit.sh`, which prefer `.venv/bin/ruff`).
dev-hooks itself had mise.lock on 0.15.18 and uv.lock on 0.15.22.

v30 pins both copies to the **0.17 minor** (the release that locks is 0.17.2, the newest past
the 4-day cooldown on 2026-10-29), so the next default-rule change takes a standard bump. The
version-sync gate now fails when the two locks name different releases. The standard adds one
shared lint config, and the hk ruff-format step and CI both format the Python blocks in
Markdown.

**Which steps apply.** A repo **runs ruff** when its mise config has a `ruff` tool, a
`pyproject.toml` lists `ruff` in a dependency group, or `hk.pkl` has a `ruff-check` step. Such a
repo does steps 1–9. A repo with none of these re-copies the version-sync script (the copy and
the `shfmt` rule at the start of step 3, so every repo carries the same script) and does step 8.
Leave the global `~/.config/mise/config.toml` ruff pin alone: it moves after the fleet backfill.
Never run a bare `mise upgrade`; name the tool.

**In a worktree, keep uv off a venv outside the checkout.** Where the mise config sets
`UV_PROJECT_ENVIRONMENT` to a path outside the repo (readwise-digest points it at the venv its
live timer runs from), step 2's `uv sync` and every `uv run` in the worktree rewrite that venv. A
prefix on your own uv commands is not enough: `mise x -- hk run …` applies `mise.toml`'s value
again. Before step 2, give the worktree a `mise.local.toml` that points it at the worktree, never
commit that file, and delete it when you finish:

```toml
[env]
UV_PROJECT_ENVIRONMENT = "{{config_root}}/.venv"
```

Steps:

1. **Pin mise's ruff** (only where the mise config has `ruff`). Replace the line with
   `ruff = "0.17"`, keeping a comment that says why, for example
   `ruff = "0.17"   # minor pinned (dev-env v30); uv's ruff pins the same minor`. Then run
   `mise install ruff`: it resolves the newest 0.17.x past the cooldown and rewrites the lock's
   `[[tools.ruff]]` entry. Check that the lock now says `version = "0.17.<n>"`.
2. **Pin uv's ruff** (only where a `pyproject.toml` lists `ruff`). In the dependency group,
   replace the entry (`"ruff"`, `"ruff>=0.6"`, `"ruff>=0.17"`) with `"ruff>=0.17,<0.18"`. Then
   run `uv lock --upgrade-package ruff` and `uv sync` (add `--project <dir>` when the
   pyproject is not at the root). Where both copies exist, `uv.lock` and the mise lock must name
   the same release. If they differ, move the older one up: `mise upgrade ruff` or
   `uv lock --upgrade-package ruff==<the other release>`.
3. **Re-copy the version-sync script and run it at pre-commit on `uv.lock` too.** Copy
   `references/templates/check_version_sync.sh` to `scripts/check_version_sync.sh`. Run
   `shfmt -w` on it only where the repo lints shell with shfmt (an hk or CI `shfmt` step) or
   where its committed copy is tab-indented; otherwise keep the template's 2-space copy
   verbatim (v28 → v29 step 5 says why). It now compares `mise.toml`'s ruff spec,
   the mise lock's ruff and the root `uv.lock`'s ruff. Where a root `uv.lock` exists, add
   `"uv.lock"` to the hk `versions` glob after the mise lock, so the glob starts
   `List("mise.toml", "mise.lock", "uv.lock", …`. A `uv lock` that changes only `uv.lock` then
   runs the gate at pre-commit.
4. **Add the shared lint config** to the `pyproject.toml` that holds `[tool.ruff]` (in a
   `ruff.toml`, drop the `tool.ruff.` prefix from the table names). Merge into tables that
   already exist; never add a second `[tool.ruff.lint]`:
   ```toml
   [tool.ruff.lint]
   ignore = ["UP031"]  # %-format → .format(): style only, the fix doesn't produce f-strings

   [tool.ruff.lint.per-file-ignores]
   "**/tests/**" = ["PLW1510"]  # tests assert returncode themselves
   "**/test_*.py" = ["PLW1510"]
   "**/conftest.py" = ["PLW1510"]
   ```
   Do not add `BLE001` to `ignore`. Keep `ISC004`, `RUF059`, `I001`, `FURB167` and `RUF100` on;
   their fixes are mechanical. A repo with an explicit `select` keeps it only where this guide
   names the repo below; otherwise remove `select`, so the default rule set applies.
5. **Format Markdown at pre-commit.** Add `**/*.md` to the hk `ruff-format` step's glob. Leave
   `ruff-check` alone: `ruff check` skips Markdown.
   - Shell template (`["ruff-format"] = Builtins.ruff_format`): replace that line with
     ```pkl
     ["ruff-format"] = (Builtins.ruff_format) {
         glob = List("**/*.py", "**/*.pyi", "**/*.md")
     }
     ```
   - Python template (a custom step with `glob = "**/*.py"` and `uv run ruff format
     --force-exclude`): set `glob = List("**/*.py", "**/*.md")`.
   - A glob scoped to a directory (`backend/**/*.py`): add the same directory's Markdown
     (`List("backend/**/*.py", "backend/**/*.md")`), matching what CI's
     `ruff format --check backend` walks.

   Keep `--force-exclude` in the command (the builtins and the Python template have it). It
   makes a listed file obey the config's `exclude`/`extend-exclude`, so a Markdown exclude
   still holds at pre-commit.
6. **Format Markdown in CI** (only for a workflow that hands ruff an explicit file list, as
   `ci.shell.yml` does). Replace the ruff step's `run:` with the template's: it lists
   `git ls-files '*.md'` for the format check and passes `--force-exclude` to both commands.
   Without `--force-exclude`, a file listed by name skips the config's excludes. A workflow
   that runs `ruff format --check .` (the Python template) already walks Markdown and obeys
   the excludes, so it needs no change.
7. **Fix what the new rules and the Markdown formatter report**, in this order, with the
   repo's own ruff (`uv run ruff` in a Python-stack repo, `ruff` from mise otherwise):
   1. `ruff check --fix .` applies the safe fixes (`I001`, `FURB167`, `RUF100`, `UP017`, …).
      Where `RUF100` finds a `# noqa` unneeded, it deletes the whole comment, including a reason
      written after the code (`# noqa: BLE001 - <reason>`). Look in `git diff` for deleted
      `noqa` comments and keep each reason as a plain comment (`# <reason>`).
   2. `ruff check --unsafe-fixes --diff .` shows the rest of the fixes. Read every hunk before
      you apply them with `ruff check --fix --unsafe-fixes .`. `ISC004` wraps two adjacent
      strings in a list or tuple in parentheses; where the two were meant as separate items, add
      the missing comma instead, because that comma is the bug the rule exists to find.
   3. Fix the remaining findings by hand. `PLW1510` outside tests: write `check=False` where the
      code reads `returncode` itself, `check=True` where a failure should raise. `BLE001`:
      catch a narrower exception, or, where catching everything is the point, annotate the
      line `# noqa: BLE001 - <reason>`. For any other rule, follow its message.
   4. `ruff format .` formats Python and the Python blocks in Markdown. Read each Markdown
      hunk. Accept it, or shorten a trailing comment so the line fits and stays one line. A
      deliberately bad "before" example goes between `<!-- fmt: off -->` and
      `<!-- fmt: on -->` lines, which ruff skips. A block labelled `python` that holds
      something else is skipped without a warning: label it for what it is (`text`, `console`).
   5. Run the repo's own test suite. Behaviour must not change; these are lint fixes.
8. **Bump the stamp.** Set `DEV_ENV_VERSION = "30"` in the mise config that carries it.
9. **Verify, including the negative tests.**
   - `ruff check . && ruff format --check .` exits 0 (with `uv run` in a Python-stack repo).
   - `bash scripts/check_version_sync.sh` exits 0. With both copies it prints
     `✓ ruff 0.17.2 — mise.toml ruff, mise.lock ruff, uv.lock ruff`; with only uv's, it prints
     `- ruff: pinned only in uv.lock ruff (0.17.2), nothing to cross-check`. Negative test
     (both copies only): back up `uv.lock` (`cp uv.lock uv.lock.bak`), change the `version`
     under `name = "ruff"` in `uv.lock` to a different 0.17 release and confirm it exits 1 with
     `✗ uv.lock ruff (…) != mise.lock ruff (…)`. Then restore the backup
     (`mv uv.lock.bak uv.lock`). Before the commit, `git checkout uv.lock` would also undo step
     2's relock; after the commit, it is safe.
   - `hk run pre-commit --plan README.md` lists `✓ ruff-format (1 file matched)` (a file under
     `backend/` for a scoped glob), not `○ ruff-format (no files matched filters)`. Negative
     test: write a Markdown file with a `python` block holding `x=1`, then
     `hk run check -S ruff-format <file>` must fail and name the file. Delete the file.
   - The checker reports `status=compliant` with `repo_version=30`.

**Repos with their own steps:**

- **aisafety-radar**: delete `select = ["E", "F", "I", "UP", "B"]` from `[tool.ruff.lint]` and
  put the step 4 `ignore` there instead, so the default rule set applies. Keep
  `extend-exclude = ["*.md"]` in `[tool.ruff]`: its Markdown under `skills/` is checksummed
  pipeline output, which a formatter must never rewrite. Still add `**/*.md` to the hk glob
  (step 5); `--force-exclude` makes it skip those files, and a later, narrower exclude then
  works at pre-commit with no hk change. Expect more findings in step 7 than other repos have,
  because the default set is wider than the `select` it had. Step 9's Markdown negative test
  cannot fail here: `extend-exclude = ["*.md"]` with `--force-exclude` skips every Markdown
  file, the probe included. Check instead that the probe fails under
  `uv run ruff format --isolated --check <file>` (`--isolated` ignores the config).
- **fringe-chat**: keep `select = ["E4", "E7", "E9", "F"]` in `backend/pyproject.toml` and do
  not add the step 4 config yet; adopting the default rule set gets its own pass later. Do steps
  2, 3, 5, 8 and 9: pin `"ruff>=0.17,<0.18"` in `backend/pyproject.toml` and run
  `uv lock --project backend --upgrade-package ruff`; re-copy the version-sync script but leave
  the `versions` glob alone; set the hk `ruff-format` step's glob (not `ruff-check`'s) to
  `List("backend/**/*.py", "backend/**/*.md")`. CI already runs `ruff format --check backend`,
  so step 6 does not apply. Its mise config has no ruff and its `uv.lock` is in `backend/`, so
  the version-sync gate prints nothing for ruff; that is expected.
- **server-setup**: runs no ruff, so it re-copies the version-sync script (verbatim: it has no
  shfmt step and its copy uses 2 spaces) and does step 8, plus one correction. The `hk.pkl`
  header says "This repo ships no Python source of its own", which is wrong: it tracks
  `tests/fake-github-api.py`, `tests/ntfy-listener.py`, `tests/lib/env_secrets.py`,
  `tests/lib/tasks.py` and `vps/backup-docker-volumes.py`. Replace the sentence with: "Its
  Python (test helpers under tests/ and vps/backup-docker-volumes.py) is not linted: there is
  no ruff/vulture/pytest step — only the linters relevant to Ansible/YAML/bash content." Do not
  add ruff in the backfill; report the unlinted Python as a gap.

---

## v30 → v31 (3-day cooldown, Dependabot groups, bun row, machine-wide guard check, sfw)

**Every repo shortens its cooldowns from 4 days to 3 and bumps the stamp.** v31 changes the
window and the comments in the templates, and no gate: a repo still on 4 days passes the checker
(4 ≥ 3), so nothing turns red before the backfill reaches it.

- **The window is 3 days, not 4.** GitHub's review of 21 supply-chain incidents found poisoned
  versions pulled within hours, and Dependabot's own default cooldown is 3 days
  ([GitHub blog](https://github.blog/security/supply-chain-security/the-case-for-a-cooldown-why-dependabot-now-waits-before-issuing-version-updates/)).
  The fourth day bought little, and an urgent security fix now takes dependency-upgrade's
  one-package bypass instead of waiting or turning the window off.
- The laptop had per-repo cooldowns but no machine-wide npm or uv one, so every ad-hoc
  `npx`/`uvx` took same-day releases. The checker now reports `has_machine_cooldown` and an
  advisory line naming each package manager on PATH whose user config lacks the window. It
  never affects status.
- The cooldown tables had no bun row. bun reads `minimumReleaseAge` (seconds) under `[install]`
  in `bunfig.toml`, and globally in `~/.bunfig.toml`.
- The obvious Socket Firewall install, `npm i -g sfw`, is a launcher that fetches the newest
  binary at run time. The skill now has a short sfw section (mise github backend).

Steps per repo:

1. **Bump the stamp** to `DEV_ENV_VERSION = "31"`.
2. **Shorten every cooldown the repo sets**, in each tool's own unit (skip the rows the repo
   doesn't have):

   | File | From | To |
   |------|------|----|
   | mise config `[settings]` | `minimum_release_age = "4d"` | `minimum_release_age = "3d"` |
   | `pyproject.toml` `[tool.uv]` | `exclude-newer = "4 days"` | `exclude-newer = "3 days"` |
   | `Gemfile` source line | `cooldown: 4` | `cooldown: 3` |
   | `.npmrc` | `min-release-age=4` | `min-release-age=3` |
   | `pnpm-workspace.yaml` | `minimumReleaseAge: 5760` | `minimumReleaseAge: 4320` |
   | `.yarnrc.yml` | `npmMinimalAgeGate: 5760` | `npmMinimalAgeGate: 4320` |
   | `bunfig.toml` `[install]` | `minimumReleaseAge = 345600` | `minimumReleaseAge = 259200` |
   | `.github/dependabot.yml` `cooldown:` | `default-days: 7` (or 4) | `default-days: 3` |

   Then run `uv lock` in a uv repo: `uv.lock` records the window (`exclude-newer-span =
   "P3D"`), and `uv sync --locked` fails until it matches. Only that line should change.
3. **Re-copy `scripts/run-jscpd.sh`** from `templates/run-jscpd.sh` (its cutoff is now
   `3 days ago`), and change "4-day" to "3-day" in the hk and CI comments that mention it.
4. **bun repo** (a `bun.lock` or `bun.lockb`): add to `bunfig.toml` at the repo root, creating
   it if needed, and commit it:
   ```toml
   [install]
   minimumReleaseAge = 259200 # 3 days, in seconds (dev-env cooldown)
   ```
5. **Group Dependabot's PRs** (a repo with `.github/dependabot.yml`). In jambook, spotify-tools
   and booking-overview each one-gem Dependabot PR failed bundler-audit, because the other
   vulnerable gems were still on main: about 12 red PRs at once. Grouping lands them together.
   Give every `package-ecosystem` entry the two groups from `templates/dependabot.yml`, named
   for its ecosystem (`gems`, `npm`, `python`, `actions`):
   ```yaml
     groups:
       gems:
         patterns: ["*"]
         update-types: [minor, patch]
       gems-security:
         applies-to: security-updates
         patterns: ["*"]
   ```
   Majors keep a PR each. The security group only acts where Dependabot security updates are
   switched on; they were off in booking-overview and spotify-tools on 2026-10-28. Report such a
   repo to the user (Settings → Advanced Security → Dependabot security updates); don't switch
   it on yourself. Copy `templates/zizmor.yml` to `.github/zizmor.yml` too: zizmor's
   `dependabot-cooldown` audit fails any cooldown under 7 days, so `default-days: 3` alone turns
   the hk `zizmor` step red (CI's actions-lint job scans only `.github/workflows/`). The checker's
   `has_dependabot_groups=0` names each entry still missing a group or the 3-day cooldown, and a
   missing zizmor config.

   *Correction after the 2026-11-05 backfill:* this step first shipped without the zizmor config.
   The repos swept that day kept `default-days: 7` and got only the groups. Move them to 3 days,
   with `.github/zizmor.yml`, at their next upgrade.
6. **Run the checker.** If it prints `has_machine_cooldown=0`, put the advisory line and the
   matching "Global guard" commands from SKILL.md in the report for the user. Machine config is
   not part of a repo backfill: don't run them yourself. A machine still on 4 days passes; tell
   the user the global settings can drop to 3 too.

---

## v31 → v32 (mise-action v5.6.0)

**Every stack.** Each CI workflow moves `jdx/mise-action` from v5.2.5 to v5.6.0; nothing else
changes.

- **v5.4.0 runs only the verified mise binary** (jdx/mise-action#753). v5.2.5 checked
  `<mise_dir>/bin/mise` against its checksum, then ran `mise` by name. The shims directory came
  first on PATH, so a `mise` found there ran instead, both inside the action and in later
  `run: mise …` steps. A poisoned cache could plant one. The action now calls the binary by
  its absolute path and puts the bin directory ahead of the shims.
- **v5.2.6 exits after run and post** (#718), so a failed cache restore can no longer hang the
  job until its timeout. v5.2.7 retries transient download failures (#722).
- The new inputs (`mise_env`, `min_version`, `cache_tasks`) are opt-in; the templates use none.

Steps per repo:

1. **Bump the stamp** to `DEV_ENV_VERSION = "32"`.
2. **Repin every `jdx/mise-action` line** in `.github/workflows/*.yml`:
   ```yaml
   - uses: jdx/mise-action@138657d3802327733c2c415677eb495ff96a46ca # v5.6.0
   ```
   Keep any trailing comment the line already has after the version. Then run
   `scripts/check_action_refs.sh` to confirm the SHA is the tag's commit.

---

## Adding a future version

When the standard changes, bump `../VERSION`, then add a `## vN-1 → vN` section here listing the
exact migration steps. The skill and the reminder hook pick up the new number automatically (both
read `../VERSION`). Candidate future bumps are parked in
[`dropped-from-nate.md`](dropped-from-nate.md).
