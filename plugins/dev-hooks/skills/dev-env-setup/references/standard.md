# The standard (v31) — full specification

The detailed per-artifact requirements behind the summary in `../SKILL.md`. Read this before
writing or editing any of the standard's files. The version here tracks `../VERSION` (guarded
by the test suite).

## Required artifacts

A repo is **compliant at v31** when it has all of:

- **`mise.toml`** — `[tools]` pins `hk`, `pkl`, the stack tool (`uv` for Python), `gitleaks`,
  `zizmor` + `actionlint` (GitHub Actions security + correctness checks, added in v18), and (all stacks that run jscpd — Python,
  shell, Ruby/Rails, **and JS/TypeScript**) `node` (to run jscpd via `npx`; for JS it also serves
  as the stack tool); `[settings] lockfile = true` and `minimum_release_age = "3d"` (3-day
  supply-chain cooldown on `mise upgrade`; `mise install` always reproduces `mise.lock` exactly
  — see "Lockfile & supply-chain verification" in `../SKILL.md`); `[env]` carries the version
  stamp `DEV_ENV_VERSION = "31"`. Any config path mise reads works (v29): `mise.toml`,
  `.mise.toml`, `mise/config.toml`, `.config/mise.toml` or `.config/mise/config.toml`, with a pin
  written inline (`ruby = "4.0.9"`) or as a `[tools.ruby]` table with `version = "4.0.9"`. The
  checker, `fleet_roster.sh` and the version-sync gate read the first that exists (the checker
  and roster: the first carrying the stamp); the hk `versions` glob must name that file and the
  lock beside it.
- **`mise.lock`** (committed) — records resolved tool versions + per-platform checksums so installs
  are reproducible and checksum-verified. mise writes it beside the config (`mise/mise.lock` for
  `mise/config.toml`, the root `mise.lock` for `.mise.toml`), and every tool here reads it there.
  See "Lockfile & supply-chain verification" in `../SKILL.md`.
- **`.jscpd.json`** (all stacks) — duplication config: `minTokens 70`, `threshold 0`,
  `reporters ["ai","threshold"]`, `gitignore true`, path excludes under `ignore` — the key must
  be `ignore`, **not** `ignorePattern` (inert for paths in jscpd v5; see the exclusions note)
  (vendored/generated dirs incl. `node_modules`, `vendor`, `dist`, `build`). The `missing-test-reminder` hook also reads this file to skip those dirs.
- **`scripts/run-jscpd.sh`** (all stacks, added in v14) — the shared jscpd runner, copied
  verbatim from `templates/run-jscpd.sh` (a repo's own hk fix step may re-indent it to local
  style — fine; never hand-edit the logic, the next policy change should be a plain re-copy). It is the **single home of the jscpd
  version-cooldown policy** (see the version-policy note below) and takes the stack's format
  list as its argument; the hk step runs `bash scripts/run-jscpd.sh <formats>` and CI's audit
  job runs the same with `--require` (offline + no cached jscpd then *fails* the job instead
  of warn-and-pass — pre-commit keeps warn-and-pass so a commit is never blocked by an
  unreachable registry).
- **`scripts/check_version_sync.sh`** (all stacks, added in v23) — the shared version-pin
  agreement gate, copied verbatim from `templates/check_version_sync.sh` (same
  never-hand-edit-the-logic rule as the jscpd runner). It asserts that every file naming a
  toolchain or service version names the *same* one; the hk `versions` step and CI's `versions`
  job both run `bash scripts/check_version_sync.sh`, so the two gates can't drift. See
  "Version pins must agree across files" below.
- **`hk.pkl`** — amends a pinned hk `Config.pkl`, defines per-stack linter steps **plus the
  audits (dead-code + duplication), the `exec-bit-scripts` gate (v15), the `versions` gate (v23),
  the `actionlint` + `zizmor`
  GitHub Actions checks (v18), `gitleaks`, and `check-added-large-files`** (`Builtins.*`),
  and wires `pre-commit` (`fix = true`, `stash = "git"`), `fix`, and `check` hooks. Every step —
  including the audits — lives in one `linters` mapping shared by all three hooks, so the audits
  **run on pre-commit** too (each is glob-gated, so a docs-only commit skips them); `check` is
  just the same set under one name that CI invokes. **Prefer an hk built-in** (`Builtins.<name>`)
  over a hand-rolled step whenever the built-in's command matches: `gitleaks`,
  `check_added_large_files`, `zizmor`, and `actionlint` are always built-ins (the `actionlint`
  one amended with `-shellcheck=`, below), and the shell stack uses
  `Builtins.ruff`/`Builtins.ruff_format` because there `ruff` is a mise tool (bare command on
  PATH). A stack that runs a tool through its package manager — `uv run ruff` (Python),
  `npx prettier` (JS), `bundle exec rubocop`/`bin/rubocop` (Ruby), `golangci-lint ./...` (Go) —
  keeps a **custom** step, because the bare-command built-in would resolve a different
  (or missing) binary and bypass the project-pinned version.
- **Executable-bit gate** (all stacks, added in v15) — the hk `exec-bit-scripts` step plus a
  mirroring step in CI's `lint` job fail when any git-tracked file whose **first line is a
  shebang** sits at index mode `100644`. A fresh clone or plugin-cache install receives the
  **index** mode, not local working-tree permissions — and with `core.fileMode = false` a local
  `chmod +x` never reaches git — so a 100644 script dies with exit 126 "Permission denied" on
  every other machine while working fine on the author's. Fix:
  `git update-index --chmod=+x <file>`. See "Executable bits on shipped scripts" below.
- **`.gitleaks.toml`** (all stacks) — a root allowlist file. The hk `gitleaks` step runs
  `gitleaks dir` over the **whole working tree** — `dir` has no respect-gitignore flag — so
  without this, any repo with a local `.env`, `log/`, `tmp/`, or a Rails
  `config/credentials/*.key` fails every commit and `hk run check` stays red, even though
  none of those are tracked. The file `[extend]`s the default ruleset and allowlists those
  gitignored runtime/secret **paths only** (source stays fully scanned). gitleaks auto-loads it
  from the scan root, so neither the hk builtin nor CI's `gitleaks git` needs a `--config`.
  See "gitleaks whole-tree allowlist" in `../SKILL.md`.
- **`.fasterer.yml`** (Ruby only, added in v20) — a root config with `exclude_paths`
  (`vendor/**`, `node_modules/**`, `tmp/**`). fasterer walks the tree, and CI's `bundler-cache`
  installs gems into `vendor/bundle` **inside the checkout**, so without this it scans every
  vendored gem's source (~113s). debride and flay have the same problem but no config file, so
  they're scoped in their ci/hk commands instead (`debride --exclude …`, `flay app lib`).
- **`.github/workflows/ci.yml`** — runs the same lint + test + gitleaks checks, plus an
  `audit` job (dead-code + duplication + a large-file guard), on push/PR. The `gitleaks` job
  runs the MIT-licensed gitleaks **CLI** via mise — `jdx/mise-action` +
  `mise exec -- gitleaks git --redact --no-banner .`, with `fetch-depth: 0` so the full commit history
  is scanned — **not** `gitleaks/gitleaks-action`, which requires a paid `GITLEAKS_LICENSE`
  on org-owned repos (the free tier covers exactly 1 repo per org; personal-account repos are
  unaffected, so the failure stays invisible until CI runs on an org repo). The CLI is free
  for every repo and is the same mise.lock-pinned binary the local hk hook runs. The templates
  pin `jdx/mise-action` v5 (v29), which installs a mise binary at least 24 hours old and keeps
  its GitHub token inside its own step: every tool a later step runs must be installed by that
  job's mise-action step (in `install_args` when the step narrows it), never lazily by
  `mise exec` or a shim, which would fetch it without a token.
- **SHA-pinned actions + read-only token** (all stacks, added in v16) — applies to **every file
  under `.github/workflows/`**, not just `ci.yml` (a repo's `deploy.yml`, `release.yml`, etc.
  count too). In each, every `uses:` pins a full commit SHA with the release tag in a trailing
  comment (`owner/repo@<sha> # vX.Y.Z`), and the workflow declares a top-level
  `permissions: { contents: read }` (a job needing more — a deploy needing `pages: write` /
  `id-token: write`, say — declares its own job-level block, or the workflow widens its own
  top-level block; never remove an existing wider block a deploy relies on). Tags are mutable,
  so an action-account takeover repoints `@v4` to malicious code that every downstream run picks
  up silently (tj-actions repointed 76 of 77 trivy-action tags to an infostealer); a SHA can't
  be moved, and a read-only default token contains the blast radius if a step is compromised.
  The checker enforces SHA-pinning across all workflow files (`has_sha_pinned_ci`);
  `scripts/check_action_refs.sh` scans the whole `.github/workflows/` dir and verifies each
  pin's comment resolves to the pinned commit on the remote. Bump pins with `pinact run -u`
  (it rewrites every workflow file). See "Keeping GitHub Actions current" in `../SKILL.md` and
  the **[[github-actions]]** skill's full security checklist.
- **GitHub Actions checks: actionlint + zizmor** (all stacks, added in v18) — hk steps
  (`Builtins.actionlint` + `Builtins.zizmor`) and a single CI `actions-lint` job run both over
  every workflow + `action.yml`, statically catching the workflow-level problems the SHA-pin rule
  doesn't. **actionlint** = *correctness*: schema/typo errors, invalid `${{ }}` expressions,
  undefined `needs:` (run as `actionlint -shellcheck=` so its shellcheck-of-`run:` pass doesn't
  duplicate the dedicated shellcheck step and trip on deliberately word-split commands).
  **zizmor** = *security*: credential persistence, `${{ … }}` template injection, over-broad
  `GITHUB_TOKEN` permissions, dangerous triggers; runs from the mise-pinned binary (so `mise.lock`
  checksum-verifies it) with offline audits only — no `GH_TOKEN` needed. Pairing zizmor: **every
  `actions/checkout` sets `persist-credentials: false`** (zizmor's `artipacked` finding) so the
  workflow's `GITHUB_TOKEN` isn't written into `.git/config` on the runner where a later step
  could exfiltrate it; a job that genuinely needs the persisted token (e.g. it pushes commits)
  keeps the default and adds a per-line `# zizmor: ignore[artipacked]`. The checker enforces both
  tools + hk steps (`has_zizmor`, `has_actionlint`). See the **[[github-actions]]**
  skill.
- **`README.md`** and **`CLAUDE.md`** (added in v3; an `AGENTS.md` counts in place of
  `CLAUDE.md` from v29) — both present at the repo root, and both
  recording the **current versions of the project's key packages** (main framework, Tailwind,
  Bootstrap, etc.) so the human-facing docs don't drift from the manifests. The checker only
  enforces that both files exist; keeping the version numbers accurate is the writer's job (the
  `latest-deps-reminder` hook nudges Claude to update them on every manifest edit). If either
  doc is missing, the setup/upgrade flow **dispatches a subagent to create it** — see
  "Project docs (README + CLAUDE.md)" in `../SKILL.md`.
- **`.claude/settings.json`** (added in v28): committed, with `attribution.sessionUrl` set to
  `false` (copied from `templates/claude-settings.json`; into an existing file, merge only that
  key). By default Claude Code ends every commit and PR a web or Remote Control session makes
  with a link to that session. A private session stays private, but once it is set to Public,
  any signed-in claude.ai account (free ones included) can read the whole transcript through
  the link already in the git history: every command it ran and every secret it printed. A
  cloud session reads no user settings, only this file, so the user-level setting can't cover
  it. The Co-Authored-By line stays; `"attribution": false` also passes but hides that too. The
  checker (`has_session_url_off`) also fails a gitignored `.claude/`, since the file has to reach
  the clone a cloud session works in. Remote Control sessions read the user's
  `~/.claude/settings.json`, so set the same key there.
- **Dependency cooldown** (added in v6) — a Python repo pins a 3-day uv cooldown in
  `pyproject.toml` (`[tool.uv] exclude-newer`), so newly-published deps aren't resolved until
  they've been public long enough for a malicious release to be caught and yanked. The checker
  enforces this on Python stacks, and beside each JS lockfile at the root or one directory down
  the npm (`.npmrc`), pnpm (`pnpm-workspace.yaml`) or yarn Berry (`.yarnrc.yml`) setting; Ruby
  repos get the same window via Bundler and bun repos via `bunfig.toml` (recommended, not
  gated) — see "Dependency cooldown (supply-chain)" in `../SKILL.md`. From v31 the checker
  also reads the machine-wide guard of each package manager on PATH (`has_machine_cooldown`,
  advisory like `suggests_fnox`: it reports the machine and never affects status).
- **Dependabot grouping** (v31, for a repo with a `.github/dependabot.yml`) — every
  `package-ecosystem` entry keeps its own `cooldown: default-days: 3` and has two groups: `<eco>`
  (`gems`, `npm`, `python`, `actions`, …) with `patterns: ["*"]` and `update-types: [minor,
  patch]`, so majors keep their own PR, and `<eco>-security` with `applies-to: security-updates`
  and `patterns: ["*"]`, so related security fixes land in one PR. The cooldown only delays
  version updates; security updates skip it. The security group does nothing where the repo
  has Dependabot security updates switched off (Settings → Advanced Security). zizmor's
  `dependabot-cooldown` audit fails a cooldown under 7 days, so the repo also carries
  `.github/zizmor.yml` lowering that minimum to 3. Templates: `templates/dependabot.yml` and
  `templates/zizmor.yml`. The checker reports a gap as `has_dependabot_groups=0`
  (advisory, never affects status).

## Per-stack checks

See `templates/`. **When each runs:** every step — linters, large-file, and the dead-code +
duplication audits — runs on pre-commit (each glob-gated) and again in `check`/CI.

| Stack | Linters (pre-commit) | Tests | Secrets | Large file | Dead code (pre-commit) | Duplication (pre-commit) |
|-------|---------|-------|---------|------------|-----------|-------------|
| Python | `ruff check`, `ruff format` (via `uv run`; format covers `.md` too) | `pytest` | gitleaks | `check-added-large-files` | `vulture` | `jscpd` |
| Ruby/Rails | `bin/rubocop` (omakase + rubocop-minitest\|-rspec + house cops `rubocop-mick`; plain-rubocop adds rubocop-rails/-performance too), `herb` (ERB analyze + lint) | `bin/rails test` | gitleaks | `check-added-large-files` | `debride` | `jscpd` (polyglot gate) + `flay` (Ruby structural, advisory) |
| JS/TypeScript | `prettier` (check/fix) | — | gitleaks | `check-added-large-files` | — | `jscpd` (`-f javascript,typescript,css,scss`) |
| Go | `golangci-lint run` + `golangci-lint fmt` (gofmt/goimports), `shellcheck`/`shfmt` (shipped `.sh`) | `go test` (CI: `go build`/`go vet`/`go test -race`) | gitleaks | `check-added-large-files` | golangci-lint `unused` (built in) | `jscpd` (`-f golang`) |
| Shell / CC plugin | `shellcheck`, `shfmt`, `ruff` (any `.py`; format covers `.md` too) | `pytest` over bundled scripts (see below) | gitleaks | `check-added-large-files` | `vulture` (any `.py`) | `jscpd` |

> Dead-code (`vulture`/`debride`) and duplication (`jscpd`/`flay`) run on pre-commit alongside the
> linters (each is glob-gated, so they only fire when a matching file is staged) and again in
> `check`/CI. They're fast enough warm — vulture ~0.15s, jscpd ~1s (cooldown resolve + scan) — and
> catching dead code / clones before push beats finding out in CI. Thresholds are tunable — see
> `upgrade-guide.md`.
>
> **vulture** walks every `*.py` under `.` and ignores `.gitignore`, so its `--exclude` must name
> the in-repo worktree directories (v29), or the main checkout's pre-commit scans every
> worktree's copy of the code. vulture matches the patterns against **absolute** paths, and one
> without a `*` matches anywhere in them, so every pattern starts at the checkout:
> `$(pwd -P)/<dir>/*`, plus `$(pwd -P)/*/<dir>/*` for `.venv`, `build` and `dist` at any depth.
> A bare `.worktrees` would match every file of a checkout that is itself a worktree, and a bare
> `build` every file whose path holds the word (`scripts/build_docs.py`), and vulture passes
> having never scanned them.
>
> **jscpd** runs via `npx` (its v5 Rust engine — the `cpd` binary — ships through npm optional
> platform packages that `npx` resolves but the mise `npm:` backend doesn't), reading
> `.jscpd.json`. It uses the agent-friendly **`ai`** reporter (compact clone output) and the
> **`threshold`** reporter (CI gate). (Making it a real mise tool is deferred: `cargo:jscpd` works
> but needs a Rust toolchain per repo, and there are no prebuilt release binaries for an
> `aqua`/`ubi` backend — see `dropped-from-nate.md` for the tested comparison and
> revisit triggers, 2026-06-09.)
>
> **jscpd version policy (pre-commit + CI):** the gate neither pins a fixed version nor calls
> `@latest` blindly. Since v14 the whole policy lives in one place — `scripts/run-jscpd.sh` —
> which both the hk step and CI's audit job call, so the two can't drift. It tracks latest with
> a **3-day cooldown** — the same supply-chain seasoning as the dependency cooldowns (see
> "Dependency cooldown (supply-chain)" in `../SKILL.md`) — via `npx --before=<3 days ago>`, which
> resolves the newest release that has existed at least 3 days. It's **floored at v5** (the major
> `.jscpd.json` targets) so the cooldown can't regress to v4 while the v5 line is still <3 days
> old; if the cooldown pick is below the floor the script falls back to `latest`. It also
> **degrades gracefully offline**: when the registry is unreachable it runs the cached jscpd, and
> when nothing is cached it warns and passes rather than blocking the commit — unless invoked
> with `--require` (CI does), which fails instead. The cooldown resolve costs one registry
> round-trip (~0.9s) per commit that stages matching files.
>
> Configuring exclusions:
> - **Exclude paths** with `ignore` (a glob array) in `.jscpd.json`. **`ignorePattern` does NOT
>   exclude paths in jscpd v5** — it's silently inert there, which let CI scan the
>   CI-installed `vendor/bundle` gems and fail on their clones (seen in a Rails app, 2026-06-10;
>   fixed in v12). When testing exclusions, beware that jscpd loads `.jscpd.json` from the
>   **cwd**, not from the scanned directory — verifying against another path needs `-c <config>`,
>   otherwise you read the wrong config and conclude the wrong key works (how the original
>   "`ignore` has no effect" note happened). `gitignore: true` also skips gitignored paths, but
>   don't lean on it alone: CI-only dirs like `vendor/bundle` (created by `ruby/setup-ruby`
>   bundler-cache) are typically **not** gitignored, so the `ignore` globs must cover them.
> - **Restrict which file types are scanned** with `-f` on the command — there is no config
>   option for it, and without it jscpd also scans markdown/yaml/json and trips `threshold 0` on
>   README/CI/template duplication. Each stack passes the `-f` matching its glob: `-f python`
>   (Python), `-f python,bash` (shell/plugin), `-f ruby,erb,javascript,typescript,css,scss,sass,vue`
>   (Ruby), `-f javascript,typescript,css,scss` (JS/TypeScript), `-f golang` (Go). Add `ignore`
>   globs on top to skip
>   tracked code (e.g. generated `db/schema.rb`). For extensionless **PEP 723** scripts (e.g. `bin/foo`),
> jscpd keys off extensions, so duplication on extensionless scripts isn't auto-covered. To
> auto-fix clones, agents can run
> `npx skills add https://github.com/kucherenko/jscpd --skill dry-refactoring`.

> **Extensionless scripts (`bin/foo`, hook scripts) are linted by shebang — no glob
> surgery needed.** hk's `shellcheck`/`shfmt`/`ruff` builtins match by extension (`**/*.sh`,
> `**/*.py`), so they'd silently skip extensionless executables. **A Claude Code plugin keeps
> none in its root `bin/`**: claude.ai refuses a plugin with files there, and `claude plugin
> validate --strict` fails on one (Claude Code 2.1.336+). Put a plugin's scripts in
> `hooks/scripts/` or `scripts/` and run them by path; an audit that finds a plugin `bin/`
> flags it as a gap. The shell template (`hk.shell.pkl`) therefore carries companion steps —
> `shellcheck-scripts`, `shfmt-scripts`, `ruff-check-scripts`, `ruff-format-scripts` — that
> detect such files by **shebang on line 1 only** (`git ls-files | while read -r f; do head -n1
> "$f" | grep -qE '^#!.*…' && printf '%s\n' "$f"; done`), the same way the `vulture` step already
> does, and `ci.shell.yml` mirrors them. The `head -n1` matters: `grep -lE '^#!…'` would match a
> `#!` line **anywhere** in a file, so a `#!/bin/bash` inside a fenced code block in docs would be
> misdetected as a script and the linter would choke parsing prose as code — a shebang is only a
> shebang on line 1. They're **check-only**
> (a flagged script is fixed by hand or `ruff check --fix`/`shfmt -w`) and run full-tree.
> So you no longer hand-add extensionless CLIs to hk globs. `[tool.ruff] extend-include` is
> still worth setting (in `pyproject.toml`) to the **Python** extensionless scripts so a bare
> `ruff check .` covers them too — list them explicitly, never a blanket `bin/*` (it would
> make ruff try to parse a bash hook as Python). jscpd still keys off extensions, so verbatim
> duplication in extensionless scripts remains uncovered (acceptable).

## Ruby/Rails: ERB + security + correctness tooling (v17)

Beyond rubocop/flay/debride, v17 brings the Rails stack in line with modern practice (and with
Rails 8's own default `bin/rails new` CI). All are glob-gated in `hk.pkl` and mirrored in
`ci.ruby.yml`; the gems go in the Gemfile dev group (`require: false`) except `strong_migrations`
(a runtime railtie in `:development`). Non-Rails Ruby gems (no `app/` views) get none of these.

- **herb** — HTML-aware ERB toolchain. `herb analyze app/` is pure libherb (parse errors, offline);
  `herb lint app/` enforces `.herb.yml`'s HTML/ERB/a11y rules and delegates to
  `npx @herb-tools/linter` (version pinned to the herb gem, so deterministic — needs `node`, which
  the Ruby template already pins for jscpd). `lint-on-edit` applies `herb lint --fix` on write.
- **brakeman** — Rails SAST (`-q --no-pager --exit-on-warn`); offline, gates. Mirrors Rails 8's
  `scan_ruby` job.
- **bundler-audit** — gem CVE / insecure-source scan. Best-effort `bundle-audit update` refreshes
  the advisory DB when online (swallowed offline), then `bundle-audit check` gates against the
  bundled-or-updated DB — a real gate either way, just fresher with network.
- **importmap audit** — scans pinned JS for advisories (`bin/importmap audit`), guarded so it skips
  cleanly on jsbundling/esbuild apps. Mirrors Rails 8's `scan_js` job.
- **rubocop plugins** — enabled via `.rubocop.yml`'s `plugins:` key; no new step, they enrich the
  existing `bin/rubocop` run. **Omakase repos** (`rubocop-rails-omakase`) add only
  `rubocop-minitest`/`rubocop-rspec`: omakase already loads rubocop-rails + rubocop-performance and
  disables both departments wholesale (formatter-plus-a-few-lints; Security off too — brakeman
  covers it), so re-adding them is inert and force-enabling their cops fights the omakase
  philosophy. **Plain-rubocop repos** add the full `rubocop-rails` + `rubocop-performance` +
  `rubocop-minitest`/`-rspec`.
- **house cops — `rubocop-mick`** (added in v22) — a personal RuboCop extension gem
  ([mickzijdel/rubocop-mick](https://github.com/mickzijdel/rubocop-mick)) carrying semantic cops
  omakase can't express (e.g. `Mick/ParamsMutation`, forbidding in-place mutation of the request
  `params`). Added to **every** Ruby repo regardless of omakase-vs-plain — it's orthogonal to the
  testing-framework plugins. A github-sourced gem in the dev group
  (`gem "rubocop-mick", github: "mickzijdel/rubocop-mick", require: false`) plus `rubocop-mick`
  under the `.rubocop.yml` `plugins:` key. The gem ships its cops' defaults (each `Enabled: true`),
  so the `plugins:` line alone activates them — **no `inherit_gem:` line needed**. New cops land in
  the gem and reach every repo on the next `bundle update rubocop-mick`; the standard only pins the
  wiring, not the cop list.
- **strong_migrations** — runtime gem that raises on unsafe migrations (NOT NULL adds, column
  removes, in-transaction backfills). Not a CI/hk step; goes in the **main Gemfile (ungrouped, not
  `require: false`)** — its `config/initializers/strong_migrations.rb` references the
  `StrongMigrations` constant in every environment, so a `:development`-only gem crashes the
  test/production boot; ungrouped also lets it guard production `db:migrate`. Install with
  `bin/rails g strong_migrations:install`. Only enforces on Postgres/MySQL — a no-op on SQLite.
- **database_consistency** — compares model validations/associations to the DB schema (missing
  NOT NULL, indexes, etc.). Needs a reachable DB, so the hk step probes with `bin/rails runner
  "ActiveRecord::Base.connection"` and **gates when a dev/test DB is up, skips (exit 0) otherwise**
  so a fresh/un-migrated worktree won't block commits; in CI it gates unconditionally (the `test`
  job prepares the DB). Keep the probe loop-free — hk's internal `sh` aborts on `while read` in
  `$(...)`.
- **fasterer** — perf anti-pattern advisory (`|| true`).

## GitHub Actions checks: actionlint + zizmor (v18)

v16 made workflow *supply chain* safe (SHA-pinned actions, read-only `GITHUB_TOKEN`). v18 adds two
static analyzers that catch the *workflow-authoring* problems a pin can't, on every stack (every
stack ships a `ci.yml`): **actionlint** for correctness and **zizmor** for security. Both run as
hk built-ins at pre-commit and in one CI `actions-lint` job. Together they are the automated
enforcement of the **[[github-actions]]** skill's checklist.

- **Tools.** `zizmor = "latest"` (registry `aqua:zizmorcore/zizmor`) and `actionlint = "latest"`
  (`aqua:rhysd/actionlint`) in `mise.toml`, so `mise.lock` checksum-verifies both; the bare
  binaries are on PATH for the hk steps and CI.
- **actionlint (correctness).** `["actionlint"] = (Builtins.actionlint) { check = "actionlint -shellcheck= {{ files }}" }`
  — the built-in globs `.github/workflows/*.yml|yaml`. It catches schema errors (typo'd/misplaced
  keys), invalid `${{ }}` expressions, undefined `needs:`, bad globs, etc. We amend it with
  **`-shellcheck=`** to turn off its shellcheck-of-`run:` integration: the standard's `run:` blocks
  deliberately word-split a file list (`shellcheck $files`), which trips `SC2086`/`SC2035`, and
  real `*.sh` files are already covered by the dedicated `shellcheck` step — so re-shellchecking
  inline `run:` is noise. (Override the `check` command rather than relying on shellcheck being
  absent, because in shell/Go repos shellcheck *is* on PATH.)
- **zizmor (security).** `["zizmor"] = Builtins.zizmor` — globs `.github/workflows/*.yml`,
  `.github/dependabot.yml`, and `**/action.yml`; uses `check_diff` (scans just the changed files).
  Catches credential persistence, `${{ … }}` template injection into `run:`, over-broad per-job
  permissions, dangerous `pull_request_target`/`workflow_run` triggers, and more. No config needed.
- **CI job.** One `actions-lint` job (parallel to `gitleaks`) checks out, installs mise, and runs
  `actionlint -shellcheck=` then `zizmor --no-progress .github/workflows/`. zizmor uses offline
  audits only — no `GH_TOKEN`, so it's deterministic (online GitHub-API audits are skipped; the
  static audits that matter run regardless).
- **`persist-credentials: false` on every `actions/checkout`.** zizmor's `artipacked` audit flags
  a checkout that leaves the job's `GITHUB_TOKEN` in `.git/config` on the runner, where any later
  step (or a compromised action) can read it. The templates set `persist-credentials: false` on
  every checkout; `zizmor --fix=all` applies it mechanically (it's an "unsafe" fix only because a
  job that *pushes* needs the token persisted — those rare jobs keep the default and add a
  `# zizmor: ignore[artipacked]` comment on the `uses:` line).
- **Exit behaviour.** Each tool exits non-zero on a real finding (zizmor at/above the default
  persona's threshold), failing the hk step and the CI job. The shipped templates are clean —
  `actionlint -shellcheck= <file>` and `zizmor --no-progress <file>` both → exit 0.

## Version pins must agree across files (v23)

One version, many files — because different consumers read different ones:

| Pin | Read by |
| --- | --- |
| `mise.toml` `[tools]` (or `[tools.<tool>]`, in whichever config path the repo uses) + the exact release in the `mise.lock` beside it | local dev, `mise-action` in CI |
| `.ruby-version` / `.node-version` / `.python-version` / `.go-version` | `ruby/setup-ruby`, `actions/setup-node`, … |
| `Dockerfile` `ARG RUBY_VERSION` / `NODE_VERSION` / `YARN_VERSION` / … | the production image build |
| `package.json` `packageManager` | corepack (yarn/pnpm) |
| `docker-compose.yml` / `config/deploy.yml` / `.devcontainer/compose.yaml` service `image:` tags | what production and the dev container actually run |
| `.github/workflows/*.yml` `services:` `image:` tags | what CI tests against |
| `.github/workflows/*.yml` setup steps (`setup-python`/`-node`/`-ruby`/`-go`/`-bun`, `setup-uv`) | which language version CI actually runs |
| the root `uv.lock`'s `ruff` (v30) | `uv run ruff`, and editor hooks that prefer `.venv/bin/ruff` — compared with the mise lock's `ruff`, which hk and CI run |

Nothing makes them agree, so a bump that misses one file is **silent**: the image builds on a
different Ruby than the tests ran on, or the suite goes green against a database server nobody
deploys. It surfaces as different behaviour in production. On its first run in one repo the check
found `docker-compose.yml` on `mysql:8.3` while CI tested `mysql:8.4` — invisible to every other
gate.

Two gates run the same script so they can't drift: the hk **`versions`** step (glob-gated to the
pin files, so an unrelated commit skips it) and CI's **`versions`** job (needs no toolchain — it
only reads files, making it the cheapest job in the workflow).

- **Degrades on absence, never assumes presence.** Only files that exist are checked, and every
  skip is printed (`- no Dockerfile, so no image-build ARGs to cross-check`). A JS repo with no
  Dockerfile exits 0 — and its pass never looks like more coverage than it is.
- **Normalises version-file spellings.** `.ruby-version` may be bare (`3.4.10`) or prefixed
  (`ruby-3.4.10`); `.node-version` may carry a leading `v`. All are valid for `setup-*` and mise.
- **Matches the image *tag* only.** CI pins by digest (`mysql:8.4@sha256:…`), so the digest is
  stripped before comparing. Commented-out, templated (`${…}`, `{{…}}`, `<%…%>`) and untagged
  images are skipped.
- **Compares only services present in ≥2 files.** An image named in one file alone is not drift
  (CI may legitimately not need Redis) — it is reported, not failed.
- **`mise.lock` is the release everything is measured against.** It records what mise installs
  locally and mise-action installs in CI, so whenever it has the tool it joins the comparison —
  for a floating spec (`latest`) and a line (`3.12`) alike (v26, v27). A `mise.toml` spec or a
  `.<lang>-version` file or a Dockerfile `ARG` may name a line (`3.12`) that an exact release
  (`3.12.12`) satisfies; every other source names a release. Every pair must agree. A Dockerfile
  building on an older Node than `mise.lock`'s is drift, not a skip.
- **CI setup steps must read the pin** (v26). Files that agree prove nothing if the job running
  the tests installs something else, and a setup step with no version runs the runner's own —
  `setup-uv` installs uv, not Python, so on its own uv takes the runner's `python3`. Per job:

  | The step's version | Verdict |
  |---|---|
  | Reads a version file naming a full release (`node-version-file: .node-version`, `ruby-version: .ruby-version`, `.nvmrc`, a `.tool-versions` line) | ✓, and a file other than the tool's own pin joins the comparison |
  | Reads a file naming a line (`3.12`, `24`) | ✗ — CI resolves the newest patch while `mise.lock` pins one (v27) |
  | Reads `package.json` or `pyproject.toml` | ✗ — `engines` / `requires-python` name a range, not a release (v27) |
  | None, but `jdx/mise-action` in the same job installs the tool from `mise.toml` | ✓ |
  | None, and the action's own default finds a pin — `.python-version` for setup-python/setup-uv; `.ruby-version`, `.tool-versions`, then `mise.toml` for setup-ruby (`ruby-version: default` too) | ✓ if that pin is a full release |
  | `setup-uv` with no Python after `setup-python` in the same job | ✓ — uv uses that interpreter (v27) |
  | A full literal (`python-version: "3.12.4"`) | joins the comparison above, so it must match |
  | A partial or floating literal (`20`, `lts/*`, `22.x`), an expression (`${{ matrix.python }}`), or an unquoted `3.10` (YAML's 3.1) | ✗ — the standard tests one version, the pinned one |
  | None, and nothing above supplies it | ✗ |

  Composite actions under `.github/actions/*/action.yml` are walked the same way (v27).

  The templates take every language version from `mise.toml` via mise-action (Ruby from
  `.ruby-version` via setup-ruby). The Python and shell `mise.toml` also set
  `UV_PYTHON_PREFERENCE = "only-system"` and `UV_PYTHON_DOWNLOADS = "never"` in `[env]`: uv
  otherwise prefers its own managed interpreters over mise's — locally, where they exist, so
  local ran 3.13 while CI ran mise's 3.14 — and mise's shims and mise-action apply `[env]` in
  both places.
- **Prints what it verified on success**, not just silence:
  `✓ ruby 3.4.10 — .ruby-version, mise.toml ruby, Dockerfile ARG RUBY_VERSION`. A gate that says
  nothing when it passes teaches nobody what it covers.
- **Names the offending file on failure**, with both values:
  `✗ Dockerfile ARG RUBY_VERSION (3.3.3) != .ruby-version (3.4.10)`.
- **Reads every Dockerfile in the repo root, not just the first** (v24) —
  `Dockerfile`, `Containerfile`, and any `Dockerfile.*` / `Containerfile.*` beside them. Each is
  its own source, labelled by name, so the ✓ line lists them all and a failure says *which* file:
  `✗ Dockerfile.dev ARG NODE_VERSION (22.11.0) != .node-version (24.19.0)`. Backup and patch
  leftovers (`.bak`, `.orig`, `.rej`, editor swap files) and templates (`.j2`, `.tpl`, `.erb`)
  are skipped — neither is a build input, and a template's `ARG NODE_VERSION={{ … }}` would fail
  forever with no correct value to change it to.

Two things it deliberately does **not** do:

- **It doesn't mandate a Dockerfile style.** Hardcoding `ARG NODE_VERSION` and deriving the Node
  major from `.node-version` are both internally consistent choices; the check verifies that
  whatever pins exist agree. Enforcing one style would force a Dockerfile rewrite on every repo
  adopting the standard.
- **It doesn't auto-fix.** Which file holds the correct value is a judgement call — in the
  `mysql:8.3` case above the right answer was to upgrade production, not to downgrade CI.

`go.mod`'s `go` directive is also left alone: it declares the module's *minimum* language version,
not a toolchain pin, so it is routinely and correctly older than `mise.toml`'s `go`.

**Two blind spots to know about** — both found on the v23 fleet rollout, both real gaps rather
than design choices. (There were three. The first Dockerfile only, with every other one
unchecked, was the third; v24 closed it — see the bullet above.)

- **Repo root only.** The toolchain half reads `./mise.toml`, `./.<lang>-version`, the root
  `./Dockerfile*` / `./Containerfile*` and `./package.json`. A monorepo that keeps its pins in `backend/` and `frontend/` gets a
  green gate that compared nothing — e.g. a `frontend/Dockerfile` on `FROM node:24-alpine` while
  CI builds on whatever `node = "latest"` resolved to. The skip lines make the thin coverage
  visible, but the drift itself is invisible.
- **`ARG NAME=value` only, not `FROM`.** A Dockerfile that pins its toolchain as
  `FROM node:22-alpine` rather than `ARG NODE_VERSION=22` carries a real pin the gate never
  reads. Per-repo fix: add a `.<lang>-version` and switch the image to
  `ARG NODE_VERSION` / `FROM node:${NODE_VERSION}-alpine`.

Both are candidates for a future bump (subdirectory discovery; `FROM` parsing). Until then, a
pass on a monorepo or a `FROM`-pinned image means less than it looks like — read the skip lines.

## ruff: one minor, one config, Markdown too (v30)

Applies to every repo that runs ruff (a mise `ruff` tool, `ruff` in a `pyproject.toml`
dependency group, or an hk `ruff-check` step).

- **Both copies pin the minor.** ruff 0.16 widened the default rule set (it was `E4`, `E7`,
  `E9`, `F`) and started formatting the Python blocks in Markdown, so a floating spec turns new
  rules on with no review. mise: `ruff = "0.17"`. uv's dev group: `"ruff>=0.17,<0.18"`. Both
  locks name the same release; the version-sync gate fails when the root `uv.lock`'s ruff
  differs from the mise lock's. hk and CI run mise's copy (`uv run ruff` in the Python stack);
  dev-hooks' `verify-work.sh` and `lint-on-edit.sh` prefer uv's. Moving to the next minor is
  a standard bump.
- **One lint config.** No `select`: the default rule set applies, minus two rules:
  ```toml
  [tool.ruff.lint]
  ignore = ["UP031"]  # %-format → .format(): style only, the fix doesn't produce f-strings

  [tool.ruff.lint.per-file-ignores]
  "**/tests/**" = ["PLW1510"]  # tests assert returncode themselves
  "**/test_*.py" = ["PLW1510"]
  "**/conftest.py" = ["PLW1510"]
  ```
  `BLE001` stays on: a deliberate catch-all carries `# noqa: BLE001 - <reason>` on its line.
  `pyproject.plugin.toml` ships the block; a Python-stack repo adds it to its own
  `pyproject.toml`.
- **Markdown is formatted, at pre-commit and in CI alike.** `ruff format` formats the Python
  blocks in `*.md`, and `ruff format --check .` walks them. The hk `ruff-format` step adds
  `**/*.md` to its glob (the shell stack amends the built-in:
  `(Builtins.ruff_format) { glob = List("**/*.py", "**/*.pyi", "**/*.md") }`), and
  `ci.shell.yml` lists `git ls-files '*.md'` for its format check. `ruff check` skips
  Markdown, so its globs keep `*.py`. Every ruff command that is handed file names passes
  `--force-exclude`, so a file the config excludes (`extend-exclude = ["*.md"]`) stays excluded
  when hk or CI names it.
- **Keeping a bad example as written.** Wrap a deliberately unformatted "before" block in
  `<!-- fmt: off -->` and `<!-- fmt: on -->` lines; ruff leaves it alone. To make a block fit,
  prefer shortening its trailing comment over turning formatting off. A block labelled `python`
  that does not parse as Python is skipped without a warning, so label shell sessions and
  pseudo-code for what they are.

## Executable bits on shipped scripts (v15)

Any git-tracked file whose **first line is a shebang** must be index mode `100755`. Clones,
CI checkouts, and Claude Code plugin-cache installs all materialize the **git index mode** —
local working-tree permissions never leave the author's machine, and with
`core.fileMode = false` (common on mounted/synced filesystems) even a local `chmod +x` is
invisible to git. The failure shape: every script works for the author, then exits 126
"Permission denied" on every other machine (see the v14 → v15 section in
`upgrade-guide.md` for the incident that motivated this). Fix:
`git update-index --chmod=+x <file>`.

Two gates enforce the same rule so they can't drift:

- **hk `exec-bit-scripts`** (all `hk.<stack>.pkl` templates) — scans `git ls-files -s` for
  `100644` entries whose first line is `#!` and fails the commit, naming the files and the fix.
  The detection is a **single awk** on purpose: hk's internal `sh` aborts on a `while read`
  loop inside a `$(...)` command substitution — even when the substitution exits 0 — so every
  intermediate command must be zero-exit. Don't "simplify" it back to a shell loop; it passes
  under real dash/bash/sh and dies only under hk's runner.
- **CI `lint` job step** (all `ci.<stack>.yml` templates) — the same awk in plain shell. A
  plugin/script-bundle repo whose pytest suite runs in CI should *also* carry the test form
  (see this repo's `tests/test_exec_bits.py`): same rule, plus a sanity assertion that a known
  shipped script is among the detected executables, guarding against the scan silently
  matching nothing.

The shebang heuristic deliberately covers sourced libraries too (e.g. a `lib/common.sh` with a
shebang for shellcheck's benefit): the bit is harmless there, and one blanket rule beats
maintaining an exemption list.

## Duplication: flay vs jscpd (why Ruby runs both)

**flay** parses Ruby to an AST and hashes subtrees, so it catches **structural** duplication even
when identifiers, literals, or whitespace differ (renamed clones) — and verbatim Ruby too. But it
only understands Ruby (`.rb`/`.erb`), and it **exits 0** (advisory; great for refactoring sweeps,
useless as a gate). **jscpd** is a **token-based** (Rabin-Karp) detector across 200+ formats: it
catches verbatim copy-paste in **any** language and **gates** CI via its `threshold` reporter.

A Rails app is polyglot — Stimulus JS, CSS/SCSS, ERB markup all carry duplication that flay can't
parse — so **Ruby/Rails runs both**: jscpd as the cross-language enforcing gate (incl. Ruby
verbatim), flay as advisory Ruby structural depth. **Python/shell run jscpd only** (no
widely-used AST dup detector for Python; pylint's duplicate-code is token-ish and heavy). The cost
is that jscpd needs Node, so Ruby repos gain a Node dependency — acceptable because Rails already
ships JS/CSS worth checking. flay can be promoted from advisory to a hard gate later via a
`--mass` threshold wrapper if wanted.

## Claude Code plugin repos

**Claude Code plugin repos** (and any script-bundle repo) carry two extra requirements:

1. **All bundled scripts are tested.** Use the bundled-script test setup: a **dev-only**
   `pyproject.toml` (`[tool.uv] package = false`, deps in `[dependency-groups] dev`, see
   `templates/pyproject.plugin.toml`) and a `tests/` suite that runs each
   script/CLI/hook **as a subprocess** and asserts on real output
   (`templates/test_scripts.example.py`). The `pytest` hk step + the CI `test`
   job run it. No script ships without a test exercising it.
2. **Python scripts use uv + PEP 723 inline metadata.** Each Python script is self-contained:
   shebang `#!/usr/bin/env -S uv run --script` and a `# /// script … # ///` block declaring
   `requires-python` + `dependencies`, run via `uv run`. No repo-level runtime deps; mirror the
   script's libs into the dev group so tests can import them. (Mixed shell + Python is fine —
   shell via `shellcheck`/`shfmt`, Python via uv/PEP 723.)

## `.gitignore` gotchas

The standard ships **no `.gitignore` template** — Claude's defaults are usually right. Just
check these gotchas, where the default may be wrong or the standard's tooling expects something:

- **Ignore `.env` / `.env.local`.** The gitleaks step is the safety net; `.gitignore` is the
  first line — keep both. But **commit `fnox.toml`** in solo repos (it holds secret *references*,
  not values); gitignore it only in repos shared with others. See the `env-to-fnox` skill.
- **But `.env` must also be allowlisted in `.gitleaks.toml`** (committed, v10+) — `gitleaks dir`
  scans gitignored files too, so the ignored `.env`/`log/`/`*.key` still trip the scan without the
  allowlist. The same gitignored `.env` that this silences is what triggers the `suggests_fnox`
  nudge toward `env-to-fnox`. See "gitleaks whole-tree allowlist" in `../SKILL.md`.
- **Commit lockfiles, don't ignore them** (`mise.lock`, `uv.lock`, `Gemfile.lock`). The standard
  pins tools for reproducibility; a library-flavored default that drops lockfiles defeats that.
- **`mise.local.toml` is the ignorable one; `mise.toml` is committed** — the `DEV_ENV_VERSION`
  stamp lives in the committed file, machine-local overrides go in `mise.local.toml`.
- **Keep `.venv/` ignored** — CI's `git ls-files` and `.jscpd.json`'s `ignore` both assume it.
  The default already covers this; just don't un-ignore it.
- **Ignore `.worktrees/` and `.claude/worktrees/`** (v29) — the in-repo worktree locations
  (`.worktrees/` for a `git worktree add`, `.claude/worktrees/` for `EnterWorktree` and the Agent
  tool's worktree isolation). jscpd skips them only
  because `.jscpd.json` sets `"gitignore": true` (it honours `.git/info/exclude` too), and
  `.gitleaks.toml` allowlists both. `git check-ignore -v .worktrees/x .claude/worktrees/x` must
  print two lines; a v28 `.claude/*` rule already covers the second.

## Dev container (mise-driven, advisory — v19)

**Recommended, not part of the version-checked status** — having a `.devcontainer/` never blocks
an upgrade, and a repo without one is fully compliant. But *if* a repo ships a dev container, it
must be **mise-driven**, and the checker flags drift when it isn't (`devcontainer_mise_driven=0`,
advisory only — mirrors `suggests_fnox`). The scaffold lives in
[`templates/devcontainer/`](templates/devcontainer/) (`Dockerfile.dev`, `compose.yaml`,
`devcontainer.json`, `setup.sh`, `.gitignore`, `tasks.json.example`); the worked example is
Ruby+JS+MySQL, with `# KNOB:` markers for the per-stack axes. Pairs with the **[[dockerfile]]**
skill.

**Core principle.** `mise.toml` + `mise.lock` is the **single source of truth** for the toolchain.
The image installs **only mise + the OS libraries needed to build/run that toolchain** and pins
**no** language versions itself; the toolchain is installed by `mise install` in the postCreate
`setup.sh`, where the bind-mounted `mise.toml`/`mise.lock` are available — so the container always
matches the checked-out versions. A devcontainer that hardcodes `FROM ruby:x.y` / `FROM node:x`,
a nodesource repo, or `npm install -g pnpm` reintroduces the dual-source-of-truth drift this
standard exists to remove.

**Invariants** (the worked example proves each; don't regress them):

1. **Base image = the same OS/glibc as the project's prod/runtime image** — an explicit,
   documented KNOB. (Example: prod `ruby:4.0.2-slim` = Debian 13/trixie → devcontainer
   `debian:trixie-slim`.) Native extensions compiled into a persisted deps volume link against the
   build glibc; a mismatch (e.g. bookworm's 2.36 vs trixie's 2.41) makes them fail at load with
   `GLIBC_2.xx not found`. Bump both together.
2. **Install mise via Debian `extrepo`** (`extrepo enable mise` + GPG-verified apt), **not**
   `curl | sh` — in line with the standard's supply-chain posture (gitleaks, checksummed
   `mise.lock`, SHA-pinned actions).
3. **No hardcoded language versions** — no `ruby:`/`node:`/`python:` base, no nodesource
   `apt-get install nodejs`. To change a version, edit `mise.toml`.
4. **Pre-create the mise data + state dirs as the non-root user, BEFORE the named volume mounts**
   (`USER vscode`, then `mkdir -p "$MISE_DATA_DIR" ~/.local/state/mise`). A named volume mounts
   root-owned by default; pre-creating the parents as the dev user means a fresh volume
   initialises with the right ownership and mounting it doesn't leave `~/.local` root-owned —
   which would block mise from writing `~/.local/state/mise` (its trusted-configs live there).
   **The same applies to any cache volume you mount under `~/.cache/<x>`** (e.g. a Playwright
   browser cache at `~/.cache/ms-playwright`, or a `uv` cache at `~/.cache/uv`): pre-create both
   that dir **and `~/.cache/mise`** as the dev user, or Docker creates `~/.cache` root-owned at
   mount time and `mise install` dies with `create_dir_all: ~/.cache/mise/lockfiles: Permission
   denied`. Chowning only the volume's own subdir in `setup.sh` does not fix the root-owned parent.
5. **Cache the mise toolchain on a named volume** mounted at `MISE_DATA_DIR`, so any one-time
   from-source runtime compile (e.g. Ruby) persists across rebuilds.
6. **apt cache mounts + retries** — `# syntax=docker/dockerfile:1`, `--mount=type=cache,…` on the
   apt `RUN`s, and `-o Acquire::Retries=3`.
7. **JS: corepack + `package.json` `packageManager`, not a global pnpm.** Pin pnpm/yarn in the
   `packageManager` field (host, CI, and container all read that one pin) and let corepack provide
   it via a mise `[hooks] postinstall = "corepack enable"` (needs `experimental = true`). CI's
   `pnpm/action-setup` then reads `packageManager` too — no hardcoded pnpm version anywhere.
8. **`setup.sh` order:** chown the named volumes (deps cache + mise-data) to the dev user →
   `mise trust` → `mise install` (runs the corepack hook) → `hk install` → install project deps →
   prepare the DB.
9. **Accessory services (DB, …) start automatically via compose `depends_on`** — the developer
   doesn't "start" them. Any VS Code task that starts a *host* DB container must **no-op inside the
   container** (there's no docker CLI there): guard on `$REMOTE_CONTAINERS`/`$CODESPACES` or
   `command -v docker` (see `templates/devcontainer/tasks.json.example`).
10. **Host port publishing is per-worktree-safe** (added in v21) — the app publishes
    `"${PORT:-3000}:${PORT:-3000}"`, not a fixed `3000:3000`, so parallel per-worktree
    devcontainers (each on its own `$PORT` from worktree-setup's isolation) don't collide on one
    host port. Accessory services publish **no** host port at all — the app reaches them over the
    compose network (`DB_HOST: mysql`), and not publishing keeps two worktrees' DBs from clashing;
    forward one on demand (`docker compose port mysql 3306`) for an occasional host-side GUI.

**Per-stack knobs** (the mise-owns-the-toolchain core is identical; only these vary):

| Stack | OS build deps (beyond core) | Accessory service(s) | Dep install + DB step in `setup.sh` |
|-------|-----------------------------|----------------------|--------------------------------------|
| Ruby (+JS) | ruby-build chain (build-essential, libssl/libyaml/libffi/… , pkg-config) + DB client/libvips | DB (MySQL/Postgres) | `bundle install` + `pnpm install`; `bin/rails db:prepare` |
| JS/TS | none beyond core (mise installs prebuilt node) | optional DB | `pnpm install` / `npm ci`; app-specific |
| Python | optional CPython build deps (or none — mise uses prebuilt CPython) | optional DB | `uv sync`; app-specific |
| Go | none beyond core (mise installs prebuilt go) | optional DB | `go mod download`; app-specific |

**Checker signals (advisory).** `has_devcontainer` and `devcontainer_mise_driven` — the latter
drops to 0 (and emits an advisory line) on any drift listed above. Neither ever changes `status`.

## AGENTS.md symlink (advisory, not gated)

**Recommended, not part of the version-checked standard** — the checker doesn't look for it and
it never blocks an upgrade. Project instructions live in `CLAUDE.md`, but other AI coding tools
read `AGENTS.md`. To keep one source of truth, make `AGENTS.md` the real file and symlink
`CLAUDE.md` → `AGENTS.md`, then commit both. Migrate an existing real `CLAUDE.md` into
`AGENTS.md` first (never clobber it); on native Windows symlinks need Developer Mode, but WSL2
is fine. The coding-onboarding `getting-started` skill has the idempotent recipe.
