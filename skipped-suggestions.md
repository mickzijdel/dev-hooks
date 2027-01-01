# Skipped Suggestions Log

Maintained by the `commit-digest` skill. Each dated section records every suggestion reviewed
that was **not** implemented, plus a "nothing skipped" row (with PR links) for runs where
everything was acted on.

Dedup rule: a suggestion already present anywhere in this file is never re-logged.

---

## 2026-10-25 (Run 38)

Sources scanned:
- `nateberkopec/dotfiles` — 6 commits 2026-10-22 to 2026-10-25 (`c3d8031` to `19ea6d8`); older ones were logged in Run 37.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-10-21 to 2026-10-24.
- RSS feed: https://code.claude.com/docs/en/changelog/rss.xml — 2.1.307 to 2.1.310.
- Unreachable (proxy 403): https://upliftai.substack.com/feed, https://claude.dev/rss.xml, https://ai-automations-db.vercel.app/database.

PRs opened this run: none.

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Paseo daemon (pinned, loopback-only) with pi providers; portable provider commands; UTF-8 locale for its launch agent | dotfiles commits `bdfd44f`, `62829d8`, `19ea6d8` | Out of scope | Personal agent-daemon setup on macOS launchd; no dev-hooks surface. |
| Herdr session-template sync while clients are attached | dotfiles commit `ec14181` | Out of scope | Personal fish/terminal-multiplexer tooling. |
| AGENTS.md: keep going within scope, commit locally per unit, ask before push/publish; end long-run turns with Goal/Done/Next/Needs you | dotfiles commit `a853b91` | Duplicate | The end-report footer on Stop hooks and the guard's outward-action questions already cover this. |
| Run commands expected to take over 2 minutes in the background with a log file | dotfiles commit `a853b91` | Duplicate | Claude Code's `run_in_background` and `Monitor` do this natively; the sleep guard already steers to them. |
| Pin Node to the patched release when mise/Homebrew still report the vulnerable one | dotfiles commit `63d8a95` | Out of scope | Pin is for one CVE in the author's lockfile; the 4-day cooldown guidance in `dev-env-setup` already explains the trade-off. |
| Claude 2.1.308 filtered system certificates setting | dotfiles commit `c3d8031` | Out of scope | Specific to TLS-inspecting setups; Claude Code handles it by default since 2.1.307. |
| Package managers should skip releases under 24 hours old, but install browser/OS security patches at once | feed item 2026-10-23 | Duplicate | `dev-env-setup` already ships the cooldown standard (mise `minimum_release_age`, Bundler `cooldown`, npm). |
| Verify own work and return screenshots/recordings as evidence | feed item 2026-10-23 | Duplicate | `verify-work.sh` and `but-for-real`. |
| Route subagents by task with a model and effort per use case; avoid defaulting to many parallel subagents | feed items 2026-10-24 | Duplicate | `board` and `agent-brief` already cover brief-per-role dispatch; the superpowers toolkit covers parallel-agent workflows. |
| Daily agent scanning CVE/NVD/GitHub advisories and proposing fixes for your repos | feed item 2026-10-24 | Deferred | Overlaps Dependabot/`dependency-upgrade`; a scheduled advisory sweep could be a `dependency-upgrade` recipe, but needs a concrete data source reachable from cloud sessions. |
| Agent posts progress, screenshots and video to a Slack thread | feed item 2026-10-23 | Out of scope | Needs a Slack connector; not a plugin-level concern. |
| Tell the agent in AGENTS.md to share Tailscale links, not localhost | feed item 2026-10-21 | Duplicate | `expose-service` skill covers sharing dev servers. |
| Disk cleanup by agent, Remotion templates, voice dictation to Cursor, email/account audits, split AI tools by job | feed items 2026-10-23 to 2026-10-24 | Out of scope | Personal productivity; no dev-workflow surface. |
| Mod runtime: `sed -i` now gets the standard Bash prompt; rm/rmdir deny with a rewrite hint in bypass mode; worktrees no longer fetch objects on demand; Monitor on Bedrock/Vertex/Foundry | changelog 2.1.309-2.1.310 | Out of scope | Harness behaviour changes; no change needed in the guard or `worktree-setup`. |
| `claude_code.safety_event` OpenTelemetry event; `@claude review stop`; cloud-session admin roles; self-hosted runner checkout-hook timeout | changelog 2.1.307-2.1.310 | Out of scope | Admin/telemetry features with no plugin surface. |
| Sources unreachable | substack feed, claude.dev RSS, ai-automations-db page | Problem | Egress proxy 403 (organization policy). |

---

## 2026-10-21 (Run 37)

Sources scanned:
- `nateberkopec/dotfiles` — 16 commits 2026-10-15 to 2026-10-21 (`9edc528` to `966571d`); Oct 17 onward is new.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-10-17 to 2026-10-21.
- RSS feed: https://code.claude.com/docs/en/changelog/rss.xml — 2.1.303 to 2.1.306.
- Unreachable (proxy 403): https://upliftai.substack.com/feed, https://claude.dev/rss.xml, https://ai-automations-db.vercel.app/database.

PRs opened this run: none.

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Lint GitHub Actions workflows in hk/CI (jactionlint) | dotfiles commit `966571d` | Duplicate | The dev-env standard already runs actionlint via hk and CI (`github-actions` skill, `hk.pkl`). |
| Mod `tool.check` answers `decider: "person"` and `e.isReadOnly` | changelog 2.1.304 | Deferred | The guard routes its questions through `classic.PreToolUse` + `$.ui.ask`; `decider: "person"` could replace that, but it needs a live-session probe (auto mode, VS Code, timeouts) before the module's guard path changes. Revisit when the guard next needs work. |
| Mod `settings.read` hooks, `plugin skipped your hook` transcript line, docked pane width cap, VS Code mod drawing on gateways | changelog 2.1.304-2.1.305 | Out of scope | New mod surfaces with no current need in the module. |
| `sandbox.allowNestedUserNamespaces`, `/auto-mode-setup`, `/claude-api managed-agents-secure`, Code Review levels, retry-watchdog recheck, `claude -p` login fix in cloud sessions, tool search behind a custom base URL | changelog 2.1.304-2.1.306 | Out of scope | Harness settings, admin features and fixes; nothing to adopt in hooks or skills. |
| Dotfiles: replace dependency factory with an `update-dependencies` repo skill, Bundler 4.0.23, pinned dependency refresh, mise update for bundled certificate fix, patched system CA bundle for Node TLS and eMudhra CA workaround, aube shim loop guard, skip managed-policy VS Code extensions, Herdr named sessions, agent-stuff guidance, Meridian/pi-scrub | dotfiles commits `9edc528`..`966571d` (Oct 15-21) | Out of scope | Personal macOS/Pi dotfiles infrastructure; the CA workaround is a one-off incident response, and the dependency refresh is covered by `dependency-upgrade`. |
| `/show-me` skill: short, token-efficient overview of what an agent changed | feed item 2026-10-18 | Duplicate | `review-queue` and the Stop-time review reminder already summarise a session's changes for review. |
| Trim CLAUDE.md bloat with a preview-before-edit plugin | feed item 2026-10-19 | Duplicate | `dev-env-setup` project-docs guidance and `compress-comments` cover pruning; the user's installed plugins cover the rest. |
| Forbid AI disk cleanups from deleting before a keep/delete plan with sizes is approved | feed item 2026-10-18 | Duplicate | The command guard already asks before destructive commands. |
| One pinned coordinator session dispatching subagents; long agent loops over big migrations with periodic check-ins; coordinator + agent threads in Claude Projects | feed items 2026-10-19, 2026-10-20 | Duplicate | `loop-oversight`, `board` and `agent-brief` cover the pattern, and superpowers covers orchestration. |
| Read traces of failing tests before trusting a public benchmark | feed item 2026-10-21 | Out of scope | Evaluation methodology; no hook or skill surface here. |
| Reusable skills and logged lessons as self-improvement (Harness²) | feed item 2026-10-19 | Duplicate | `weekly-automation-review` and the memory reminder already log and mine lessons. |
| Screenshot-to-agent scheduling; browser-history book lists; home-network scan; video retention analysis; voice annual review; paper summaries into agent memory | feed items 2026-10-17 to 2026-10-21 | Out of scope | Personal productivity; no dev-workflow surface. |
| Sources unreachable | substack feed, claude.dev RSS, ai-automations-db page | Problem | Egress proxy 403 (organization policy). |

---

## 2026-10-17 (Run 36)

Sources scanned:
- `nateberkopec/dotfiles` — 10 commits 2026-10-13 to 2026-10-16 (`ab1aa46` to `50478d9`).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-10-14 to 2026-10-17.
- RSS feed: https://code.claude.com/docs/en/changelog/rss.xml — 2.1.299 to 2.1.302.
- Unreachable (proxy 403): https://upliftai.substack.com/feed, https://claude.dev/rss.xml, https://ai-automations-db.vercel.app/database.

PRs opened this run: none.

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Mod `$.env.set` now resolves `{ deny }` when the write is not made | changelog 2.1.301 | Rejected | Already safe: `classic.Stop` orchestrates only when `DEV_HOOKS_MOD_SESSION` reads back as the session id, so a denied set leaves the command hooks running directly and the module standing down. |
| Mod hook `.catch` runs only when the hook throws or times out; `agent.spawn` can rewrite workflow-agent prompts; `prompt.change` hook; `$.ui.view({ agentId })`; `$.session.identity()` | changelog 2.1.299-2.1.301 | Out of scope | New mod surfaces with no current need; the module has no `.catch` handlers that depend on the old behaviour. |
| Idle compaction, `CLAUDE_CODE_AUTO_MODE_MODEL`, fork subagents on by default, OTel `classifier_verdict`/`permission_mode`, cache-write TTL split, `CLAUDE_CODE_DISABLE_FILE_MENTIONS` | changelog 2.1.299-2.1.302 | Out of scope | Harness settings and telemetry; nothing to adopt in hooks or skills. |
| Dotfiles: return Meridian/pi-scrub to upstream, managed dependency refresh, mise-orchestrated agent-stuff refresh, retire extracted agent resources, Bundler wrapper keeps mise available, mise executable dir, retire Pi SDK overrides, updater runtime env | dotfiles commits `ab1aa46`..`50478d9` (Oct 13-16) | Out of scope | Personal macOS/Pi dotfiles infrastructure. |
| Give agents a tool to log friction points, review the log later | feed item 2026-10-15 | Duplicate | `weekly-automation-review` mines the prompt log and memory for recurring friction; the end-of-session memory reminder covers capture. |
| `/brainstorm` skill: work through fuzzy ideas one question at a time | feed item 2026-10-17 | Duplicate | Overlaps `grill` and the user's superpowers brainstorming skill. |
| Steer agents via interim outputs and tests now that chain-of-thought is less useful | feed item 2026-10-15 | Duplicate | `agent-brief` (PROVE-IT, DONE-WHEN) and `verify-work.sh`. |
| Multiple agents editing a shared memory file with full version history | feed item 2026-10-16 | Deferred | Interesting for audit trails, but memory is git-tracked per repo here and there is no concrete multi-agent surface to change. |
| Tutor agent with prewritten walkthrough.md; agent email progress updates; Grok Bot phone calls; office-computer agent steered from phone; ChatGPT Site intake form and Spaces; agent email address; conference-transcript skimming | feed items 2026-10-14 to 10-17 | Out of scope | Personal productivity or non-Claude-Code tooling; no dev-workflow surface. |
| Sources unreachable | substack feed, claude.dev RSS, ai-automations-db page | Problem | Egress proxy 403 (organization policy). |

---

## 2026-10-13 (Run 35)

Sources scanned:
- `nateberkopec/dotfiles` — 58 commits 2026-10-05 to 2026-10-13 (`25da729` to `3f9de8b`).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-10-04 to 2026-10-13.
- RSS feed: https://code.claude.com/docs/en/changelog/rss.xml — 2.1.290 to 2.1.296.
- Unreachable (proxy 403): https://upliftai.substack.com/feed, https://claude.dev/rss.xml, https://ai-automations-db.vercel.app/database.

PRs opened this run: [dev-hooks#39 guard fails closed via `onFailure: block`](https://github.com/mickzijdel/dev-hooks/pull/39).

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| `onFailure: "block"` on hooks that must fail closed | changelog 2.1.295 | **Implement** | Applied to `dangerous-command-guard.sh` only; PR #39 (opened for judgement). |
| Dotfiles bootstrap/E2E/Homebrew/mise/Spinel/Herdr/OmniWM/Cua/Pi/Meridian/agent-stuff/dependency-updater work | dotfiles commits `25da729`..`3f9de8b` (Oct 9-13) | Out of scope | Personal macOS/Pi dotfiles infrastructure. |
| Matt Pocock `retro`, `pr`, `writing-for-agents` skills | dotfiles commit `7602996` | Duplicate | Retro/PR workflows overlap the user's superpowers toolkit; `agent-brief` covers writing for agents. |
| Log every agent mistake in shared config/tests; runnable "done" checks; explain architecture of changes; manager-style briefs | feed items 2026-10-11, 10-06, 10-05 | Duplicate | `verify-work.sh`, `change-summary-reminder.sh`, `agent-brief`, memory-reminder. |
| Plan human review capacity before scaling agent tasks (kanban piles up in review) | feed item 2026-10-11 | Duplicate | `review-queue` skill. |
| Ask the LLM to build deterministic helper tools (parsers, evaluators) | feed item 2026-10-12 | Duplicate | `script-library` / `save-script-reminder.sh`. |
| Judge agent must agree with human labels on a held-out set | feed item 2026-10-08 | Deferred | Useful for eval work; no hook surface in this plugin. |
| Persona agents, agent inboxes, daily digests, Notion skill library, Excalidraw slides, keynote recaps, prompt stash and other personal-agent items | feed items 2026-10-04 to 10-13 | Out of scope | Personal productivity; no dev-workflow surface. |
| Subagent `autoCompactWindow`, `allow_large` Read option, mod `$.ui.notify`, Button children, hook-name collision note | changelog 2.1.292-2.1.296 | Out of scope | Harness features with nothing to adopt in current hooks/skills. |
| Sources unreachable | substack feed, claude.dev RSS, ai-automations-db page | Problem | Egress proxy 403 (organization policy). |

---

## 2026-10-05 (Run 34)

Sources scanned:
- `nateberkopec/dotfiles` — commits after Run 33's cutoff (`bad57d4`) through `1ae474c` (2026-10-05), ~35 commits.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-10-01 to 2026-10-05.
- RSS feed: https://code.claude.com/docs/en/changelog/rss.xml — 2.1.287 to 2.1.289.
- Unreachable (proxy 403): https://upliftai.substack.com/feed, https://claude.dev/rss.xml, https://ai-automations-db.vercel.app/database.

PRs opened this run: none. Own-idea check: ran `dangerous-command-guard.sh` on commands with an env-var prefix holding an expansion (`TZ="$HOME" rm -rf /`, the 2.1.289 deny-rule fix scenario); the guard blocks them the same as the unprefixed form, so no gap.

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| `handouts` skill: typeset print-ready PDFs (palette, grid, typography, Opus-writer delegation) | dotfiles commit `9e594df` | Out of scope | Tied to the author's printing skill, Meridian provider and `~/Documents/Inbox`; document layout, not dev workflow. |
| Pi `you-should-know` / BTW side-chat extensions, notify readiness, intercom, Exa MCP, Meridian streaming, executor/gh-agent PAT work, model pins | dotfiles commits `2a25c98`, `8e4cf4b`, `ca2ae73`, `5e10884`, `d332f94`, `284e050`, `1ae474c` and related (Oct 2-5) | Out of scope | Personal Pi/Meridian infrastructure; same standing Pi rejections. |
| Mise-managed CodexBar, Ghostty fork command, Time Machine exclusion, dependency refresh, ADR/README ownership docs | dotfiles commits `f90dd21`, `3d8dbe3`, `1516540`, `ce5c795`, `92b844f`, `1989d59` | Out of scope | Personal macOS/dotfiles housekeeping. |
| Claude Code mods, built-in "You should know" side agent, `$.ui.selection()`, asyncRewake missing-script fix | changelog 2.1.287–2.1.289 | Duplicate | Mods are already how `register.tsx` works; "You should know" is built in. Nothing new to adopt. |
| Ask the agent to explain the architecture of its changes before accepting | feed item 2026-10-05 (https://x.com/intellectronica/status/2106986326952194500) | Duplicate | `change-summary-reminder.sh`. |
| Goals/values/guardrails for scheduled agents; manager-style briefs with success criteria | feed items 2026-10-04 (https://x.com/NickADobos/status/2106812623451050069, https://x.com/amirmxt/status/2106809585583432177) | Duplicate | `agent-brief` skill. |
| Hard budget caps on every agent/API account | feed item 2026-10-03 (https://x.com/simonw/status/2106528704902164855) | Out of scope | Provider account setting; no hook surface. |
| Ask coordinator for more frequent progress updates | feed item 2026-10-03 (https://x.com/kr0der/status/2106520125717495882) | Out of scope | Prompting tip. |
| Low-reasoning setting for small tasks | feed item 2026-10-03 (https://x.com/davis7/status/2106513024173703416) | Out of scope | Model-effort tuning is user config. |
| Strong model works, cheap fast model reviews | feed item 2026-10-02 (https://x.com/kr0der/status/2105810228088586486) | Duplicate | `board` and earlier role-pairing rows. |
| Log last 12h of AI sessions to Linear each morning, research overnight | feed item 2026-10-01 (https://x.com/0xSero/status/2105800979287597542) | Duplicate | `weekly-automation-review`. |
| Diagrams/plain-language/interactive HTML instead of prose | feed items 2026-10-02 (https://x.com/championswimmer/status/2106056667276493068, https://x.com/karpathy/status/2105819303471976479) | Out of scope | Prompting tip; artifacts are a Claude feature. |
| Publish a page for AI readers; Granola MCP; ChatGPT daily digest; flight rebooking; CRM overnight job; replace SaaS with rebuilt core; Notion prompt; feedback-channel bug watcher; interview rehearsal | feed items 2026-10-01 to 10-05 (e.g. https://x.com/emollick/status/2106400580881252721, https://x.com/petergyang/status/2106072698564874410, https://x.com/gabrielchua/status/2106111435503980655) | Out of scope | Personal productivity or non-dev workflows. |
| Sources unreachable | substack feed, claude.dev RSS, ai-automations-db page | Problem | Egress proxy 403 (organization policy). |

---

## 2026-10-01 (Run 33)

Sources scanned:
- `nateberkopec/dotfiles` — commits after Run 32's cutoff (`a812e05`) through `bad57d4` (2026-09-30), 8 commits.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-09-29 to 2026-10-01 (feed `lastBuildDate` 2026-10-01T13:10:42Z).

PRs opened this run: none — nothing new cleared the bar (the nearest candidates are all covered by existing skills or are the user's `superpowers` territory).

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Skip sudo-dependent steps / OmniWM / immutable-flag removal / update-completion errors on non-admin macOS; install Homebrew casks individually and report denied installs; explain skipped `duti` associations; invalidate Ghostty path cache | dotfiles commits `3fc780c`, `5b206b2`, `3aee54c`, `854480e`, `a177072`, `809c643` (Sep 29-30) | Out of scope | Personal macOS provisioning for a non-admin machine; no hook or skill surface. |
| Refresh Pi/OpenRouter US model catalogs in the background and before subagent model resolution | dotfiles commits `c04cef6`, `bad57d4` (Sep 30) | Out of scope | Personal Pi router work; same standing Pi/datasafe rejections. |
| Run GPT at high/max reasoning effort but keep Claude on medium | feed item 2026-10-01 (https://x.com/intellectronica/status/2105607557351886868) | Out of scope | Model-effort tuning is user config; same as earlier Opus 5.5 effort items. |
| Pair a stronger orchestrator model with a cheaper fast model for implementation | feed item 2026-09-30 (https://x.com/iannuttall/status/2105213523249004925) | Duplicate | Covered by `board` and the earlier role-pairing item (2026-09-12). |
| Have a cheap local model ingest all files so frontier models query it for context | feed item 2026-09-30 (https://x.com/0xSero/status/2105263233741549579) | Out of scope | Same local-model routing territory as the 2026-08-13 delegate-wave row. |
| End sessions by asking the model to trace what worked, what didn't, and what to improve | feed item 2026-09-30 (https://x.com/amirmxt/status/2105152737159585907) | Duplicate | `weekly-automation-review` (see the 2026-09-10/11 rows). |
| Look at your data before writing AI evals; have a coding agent build a custom annotation app | feed item 2026-09-29 (https://x.com/HamelHusain/status/2104945863084904737) | Out of scope | Evals methodology; the look-at-data-first principle is already `data-before-design`. |
| Do nearly all Claude work inside Projects; 10/80/10 saved-skill workflow; ChatGPT "chief of staff"; browser agent compiling tax records; paperwork chores; Copilot issue forms for ops | feed items 2026-09-29 to 10-01 (https://x.com/bcherny/status/2105448431972217045, .../petergyang/status/2105466622542807168, .../2105374125669884120, https://x.com/kr0der/status/2105466732416811499, https://x.com/itsolelehmann/status/2104957925609578962, https://x.com/github/status/2104769385395069354) | Out of scope | Personal productivity / non-dev workflows; no hook or skill surface. |

---

## 2026-09-29 (Run 32)

Sources scanned:
- `nateberkopec/dotfiles` — commits after Run 31's cutoff (`52755d8`) through `a812e05` (2026-09-29), ~40 commits.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-09-25 to 2026-09-29.

PRs opened this run:
- dev-hooks [#37 feat(dev-hooks): upstream-bug skill](https://github.com/mickzijdel/dev-hooks/pull/37)

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add a skill for reproducing, reporting, and working around upstream bugs with a fork and a `blocked` tracking issue | dotfiles commit `72bc346` ("add fix-upstream skill", Sep 28) | **Implement** | dev-hooks PR #37, generalised as `upstream-bug`. Nothing in this marketplace covers the report/fork/exit-tracking flow. |
| Add `frontend-design` as a global agent skill | dotfiles commit `a46be13` (Sep 28) | Duplicate | Anthropic's own skill, already available to the user; `design-process` and `tailwind` cover the marketplace's angle. |
| Update `skill-creator` to current Anthropic upstream | dotfiles commit `b575508` (Sep 28) | Out of scope | Vendored Anthropic skill; user already has `anthropic-skills:skill-creator`. |
| Slim AGENTS.md CI/lint notes down to a pointer at `hk.pkl` | dotfiles commit `604e83e` (Sep 28) | Duplicate | Already the dev-env standard: hk config is the single source, docs don't restate it. |
| Pi/Meridian/datasafe/ADR 0009 work, Thaw/OmniWM/Ice, Tinycast, caffeinate, Fish update-notice lock, `__pycache__` ignore, npm download cap, dependency-factory fixes, mise pin/lock updates | dotfiles commits `85f6275`, `5d54c8c`, `a812e05`, `951c0fa`, `68da768`, `7e9ad00`, `3d76a1f`, `4c53e31` et al. (Sep 24-29) | Out of scope | Personal macOS/Pi/dotfiles-runner configuration with no hook or skill surface here. |
| After an agent finishes a PR, start a fresh-context agent to cut unneeded code | feed item 2026-09-27 (https://x.com/championswimmer/status/2103926500198101334) | Duplicate | `deslop` already does exactly this in a fresh-context subagent. |
| Write agent skills as specs (output formats, interview flows) rather than step lists | feed item 2026-09-26 (https://x.com/geoffreylitt/status/2103693608729932025) | Deferred | Authoring-style advice; CLAUDE.md's skill-authoring rules already push outcome-oriented, checkable criteria. Revisit if skills drift step-heavy. |
| Validate LLM judges against human labels; log every usefulness issue when reviewing AI output; generate eval data by listing request dimensions | feed items 2026-09-26/27 (https://x.com/HamelHusain/status/2103922583791874164, .../2104305090743992821, .../2103862190188990814) | Out of scope | Evals methodology; logged as out of scope in earlier runs. |
| Run bots stepwise: watch and correct, turn what works into a skill, then schedule as a routine; manager bot only delegates | feed items 2026-09-27/28 (https://x.com/petergyang/status/2104213287353356531, .../2104575614263144794, .../2104288769457394082) | Duplicate | Covered by `weekly-automation-review`, `loop-oversight`, and `board`. |
| Opus 5.5 guidance: define "done", gather context first, medium effort, drop "think step by step" | feed item 2026-09-28 (https://x.com/itsolelehmann/status/2104692885052645576) | Duplicate | Same guidance as the 2026-09-22 item; `agent-brief` encodes the outcome-not-method brief. |
| Point the agent at 3 past examples, references, and skills before starting | feed item 2026-09-28 (https://x.com/trq212/status/2104608785696440510) | Rejected | Prompting tip; no hook/skill surface. |
| Feed a jargon list to voice transcription; Figma MCP keyframes; TikTok drafts via Post Bridge; Copilot issue forms for ops; cross-check agent research across tools | feed items 2026-09-26 to 09-29 | Out of scope | Personal productivity / non-dev workflows. |

---

## 2026-09-25 (Run 31)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 30's cutoff (`f891344`): 32 commits (32 non-merge)
  through `52755d8` (2026-09-25).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after
  Run 30's 2026-09-21T13:06:19Z cutoff through 2026-09-25 (20 items; feed's `lastBuildDate` is
  2026-09-25T13:07:17Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#36 feat(thinking-tools): add needs-spec skill](https://github.com/mickzijdel/dev-hooks/pull/36)

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add a `needs-spec` skill: work a `need-spec`-labeled GitHub issue queue oldest-first, interview the user per issue, write the resolved spec back | dotfiles commit `0e7bbd1` ("Add repository needs-spec skill", Sep 23) | **Implement** | dev-hooks PR #36 — new `thinking-tools` skill. dev-hooks already has `grill` (the same one-question-at-a-time interview mechanism the dotfiles skill leans on via its own "grilling" skill); this closes the gap of orchestrating it against a GitHub issue-label queue, which nothing in this marketplace or the user's `superpowers` toolkit currently does. |
| Restore CI runs on push to `main` in addition to PR/schedule, so merges are verified against the exact merged commit | dotfiles commit `6ab31db` ("Restore post-merge CI runs", Sep 23) | Duplicate | dev-hooks' and rails-toolkit's `ci.yml` already trigger on both `push: branches: [main]`/`[master]` and `pull_request`, so merges are already verified independently of PR branch staleness. |
| Skip global pre-commit lint when hk hooks are configured for a repo | dotfiles commit `dac9c0c` (Sep 25) | Out of scope | Nate's personal global `~/.git-hooks/pre-commit` template avoiding double-linting with per-repo hk. dev-hooks and rails-toolkit have no global pre-commit layer outside hk for this to conflict with. |
| Pin `uv` version for Playwright's `pipx` installation, regenerate `mise.lock` | dotfiles commit `f8a69d0` (Sep 25) | Out of scope | Personal machine `mise` config; neither dev-hooks nor rails-toolkit installs Playwright via `pipx`. |
| Routine dependency bump | dotfiles commit `a3396e6` ("chore: update dependencies", Sep 25) | Out of scope | Mechanical dependency-bot noise, not a policy to adopt. |
| Set Pi's default model to GPT-6 Sol with medium thinking | dotfiles commit `256d976` (Sep 25) | Out of scope | Personal Pi agent model-routing config; same territory as the standing Pi-router rejections in this file. |
| ADR requiring written no-training terms and US-operated inference from every model provider Pi uses, for client-data compliance | dotfiles commit `3cc2d25` (Sep 24) | Out of scope | Pi-scoped freelance/agency compliance policy with a provider-verification table; dev-hooks has no multi-provider routing tool for this to attach to. |
| Fix PR-vs-push CI-scope detection comparing from the wrong base when `main` has advanced | dotfiles commit `7a2fde4` (Sep 24) | Out of scope | Bugfix to Nate's separate `full-integration-test.yml` change-detection tiering — same standing rejection as the rest of that tiering system (Run 29: dev-hooks/rails-toolkit run one `ci.yml` with no integration tier for this to fix). |
| Quiet `mise prune`/`cache prune` output in the `dotf` runner; switch mise's GitHub auth from `gh auth token` to `use_git_credentials` | dotfiles commit `9473f55` (Sep 24) | Out of scope | The pruning half is Nate's own `dotf` bootstrap-runner step (neither repo has an equivalent runner); the credential-source half is a personal auth preference neither repo's `mise.toml` currently sets either way. |
| Add a `compact-at` Pi extension to compact every model at 400k tokens | dotfiles commit `f56c4fe` (Sep 24) | Out of scope | Personal Pi extension; no equivalent long-context-management surface in this marketplace. |
| Isolate `caffeinate` lifecycle test processes | dotfiles commit `21a0c09` (Sep 24) | Out of scope | macOS-specific Pi test-harness fixture; no equivalent tooling here. |
| Move `mise prune`/`cache prune` out of the imperative Ruby Steps and into its own `dotf run` phase | dotfiles commit `6605c88` (Sep 24) | Out of scope | Nate's own `dotf` bootstrap-runner internals; neither repo has an equivalent runner or pruning step. |
| Add `pi-caffeinate` to prevent sleep while Pi is active | dotfiles commit `d709158` (Sep 24) | Out of scope | Personal Pi/macOS extension. |
| Enforce a US inference region for Vercel AI Gateway requests | dotfiles commit `14b2373` (Sep 24) | Out of scope | Downstream enforcement of the ADR 0009 row above; same Pi-scoped compliance policy. |
| Add a `pi-context-view` Pi extension | dotfiles commit `18a0626` (Sep 24) | Out of scope | Personal Pi extension. |
| Fix Meridian local discovery, upgrade to 1.76.1 | dotfiles commit `2a5aecb` (Sep 24) | Out of scope | Personal Meridian/Pi tooling fix; same territory as standing Meridian/Pi rejections. |
| Switch macOS menu-bar launcher from Raycast to Tinycast | dotfiles commit `65e7ff0` (Sep 24) | Out of scope | Personal macOS app choice; no dev-workflow surface. |
| Migrate jdx-authored tools to the Packslip registry | dotfiles commit `5f2e6f5` (Sep 24) | Out of scope | Personal dependency-updater/registry-source migration for Nate's own tool list; no bearing on this repo's `mise.toml`. |
| Add a Meridian provider with managed startup | dotfiles commit `90f6283` (Sep 24) | Out of scope | Personal Meridian/Pi tooling; same territory as standing Meridian/Pi rejections. |
| Skip optional integration-platform jobs when their inputs are unchanged | dotfiles commit `08880a9` (Sep 24) | Out of scope | Part of the separate `full-integration-test.yml` tiering system; same standing rejection as the rest of that tiering (Run 29). |
| Contain dependency-factory failures without snoozing the broken update | dotfiles commit `b5f1f31` (Sep 24) | Out of scope | Dependency-factory tooling; same territory as the standing dependency-factory rejections (Runs 22–27). |
| Harden dependency-factory validation after a prior incident | dotfiles commit `e0e2d2c` (Sep 24) | Out of scope | Dependency-factory tooling; same territory as above. |
| Document reducing Homebrew usage | dotfiles commit `4818aa0` (Sep 23) | Out of scope | Personal macOS provisioning; no dev-workflow surface. |
| Prepare project dependencies before `dotf` activation | dotfiles commit `ff764e4` (Sep 23) | Out of scope | Nate's own `dotf` bootstrap-runner internals. |
| Skip externally managed git hooks in the integration workflow | dotfiles commit `0d17a61` (Sep 23) | Out of scope | Part of the separate `full-integration-test.yml` tiering system; same standing rejection as the rest of that tiering. |
| Manage Ice (menu-bar app) preferences selectively | dotfiles commit `155f48f` (Sep 23) | Out of scope | Personal macOS app config; no dev-workflow surface. |
| Give `pi-ding` coordinated sound identities per event | dotfiles commit `f30ac42` (Sep 23) | Out of scope | Personal Pi extension. |
| Make `toksec` tests independent of subagent depth | dotfiles commit `a4b86ed` (Sep 23) | Out of scope | Personal Pi cost/latency-tracking tool; no equivalent tool in dev-hooks. |
| Check dependency-publishing credentials early and repair safe outputs | dotfiles commit `d2d3fd2` (Sep 23) | Out of scope | Dependency-factory tooling; same territory as the standing dependency-factory rejections. |
| Avoid large filled-in areas in prints to save ink | dotfiles commit `201d564` (Sep 23) | Out of scope | Personal desktop CUPS printing skill; same standing rejection as prior printing-skill entries (Run 28). |
| Route to-dos surfaced by multiple agents (email, CRM, Slack) into one central app, then have a coding agent nag you to act | feed item 2026-09-21 (https://x.com/clairevo/status/2102141999101231589) | Out of scope | Personal task-management workflow; no dev-workflow surface. |
| Connect accounts plus a Drive tax folder and run a monthly "tax advisor" prompt that reconciles finances and lists deadline actions | feed item 2026-09-21 (https://x.com/petergyang/status/2102074547046650216) | Out of scope | Personal finance workflow; no dev-workflow surface. |
| Ask Claude to build an annotated study guide to a dense text, with multiple reading pathways, recordings, and scholarship | feed item 2026-09-21 (https://x.com/emollick/status/2102179283737158019) | Out of scope | Personal education/research use case; no coding-workflow surface. |
| Have ChatGPT scan connected accounts for erroneous charges, then contact support and keep following up until refunded | feed item 2026-09-22 (https://x.com/petergyang/status/2102186174911746151) | Out of scope | Personal finance workflow; different vendor besides. |
| Add "use big pictures and few words" to prompts for visual, skimmable outputs | feed item 2026-09-22 (https://x.com/trq212/status/2102186805034635576) | Out of scope | Prompting tip; no hook/skill surface. |
| Set up an iterate-and-critique loop so Claude generates several design variants, reviews them, and converges on intended tone | feed item 2026-09-22 (https://x.com/trq212/status/2102477340920152162) | Duplicate | `design-process`'s "Define — the critic loop" (bounded critic-subagent rounds) plus its "spread to choose from" regime already cover generating variants, critiquing, and converging. |
| With Opus 5.5, hand over whole tasks with a clear "done", skip "think carefully", ask what it needs after long runs | feed item 2026-09-22 (https://x.com/ClaudeDevs/status/2102491840612380934) | Out of scope | Prompting/usage tips with no concrete hook or skill surface. |
| Ask Claude to model code in Lean or TLA+ to surface concurrency and data-flow bugs | feed item 2026-09-22 (https://x.com/bcherny/status/2102543349102338309) | Out of scope | Formal-verification debugging technique — squarely the common-software-engineering-workflow (debugging) territory the user's `superpowers` plugin already covers. |
| When a website form is broken, have a coding agent pull the page source, find the hidden required field, and submit it | feed item 2026-09-23 (https://x.com/thdxr/status/2102567186028274058) | Out of scope | Personal browser-automation workflow; no dev-workflow surface. |
| On Claude Code v2.1.28+, change Opus 5.5 effort level mid-session without invalidating the prompt cache | feed item 2026-09-23 (https://x.com/addyosmani/status/2102600792238883203) | Out of scope | Describes existing native Claude Code functionality, not a gap in this plugin marketplace — nothing to build. |
| Turn a repeated ops loop with varying forms and portals (e.g. 33 state filings) into an agent | feed item 2026-09-23 (https://x.com/cathrynlavery/status/2102823117026717755) | Out of scope | Personal/business ops-automation workflow; no dev-workflow surface. |
| Anthropic shares the prompts and method it used with Claude to measure, debug, and speed up claude.ai 3x in two weeks | feed item 2026-09-23 (https://x.com/ClaudeDevs/status/2102839691154427983) | Out of scope | Specific to Anthropic's own claude.ai performance project; not a generalizable dev-workflow pattern to extract a skill from. |
| Prompt an agent to delete low-signal unit tests, then add rules to AGENTS.md so future agents prefer E2E tests over filler | feed item 2026-09-24 (https://x.com/RayFernando1337/status/2102927565778522610) | Out of scope | Testing-philosophy/TDD-adjacent guidance — squarely the common-software-engineering-workflow territory the user's `superpowers` plugin already covers. |
| Peter Yang's prompt gets Opus 5.5 to produce polished, non-corporate-looking slides instead of default templates | feed item 2026-09-24 (https://x.com/petergyang/status/2102956775645552645) | Out of scope | Prompting tip; no dev-workflow surface. |
| A guide to where AI context belongs: docs vs. skills vs. memories | feed item 2026-09-24 (https://x.com/geoffreylitt/status/2102957148380750095) | Duplicate | Describes exactly the docs/skills/CLAUDE.md-memory split this marketplace's own structure already embodies; no concrete new gap named. |
| Clone your voice for Gemini TTS by recording 20s plus a consent line, then style output with speech_metadata | feed item 2026-09-24 (https://x.com/_philschmid/status/2103145525721592250) | Out of scope | Different vendor's TTS feature; no coding-workflow surface. |
| Only share AI-generated output (PRs, docs, messages) if you'd be comfortable sharing the prompts that produced it | feed item 2026-09-24 (https://x.com/trq212/status/2103150113103458386) | Out of scope | General AI-usage norm/ethics tip; no concrete hook surface to enforce it. |
| Agents stop cleanup tasks too early on vague asks; give an ambitious measurable goal like "remove 20% of the least used code" | feed item 2026-09-24 (https://x.com/RayFernando1337/status/2103174542554468583) | Out of scope | Prompting technique; no hook/skill surface. |
| Ask Opus to rewrite a message for a specific audience to one-shot repurposed comms content | feed item 2026-09-24 (https://x.com/emollick/status/2103272686570918334) | Out of scope | General prompting tip; the `writing` plugin's `voice-profile`/`humanizer` already handle voice-matching, and audience-repurposing is thin enough on its own to not warrant a new skill. |
| When AI output looks generic, explicitly prompt it to "be more creative" and list the specific flourishes you want added | feed item 2026-09-25 (https://x.com/kr0der/status/2103318979972624805) | Out of scope | Prompting tip; no hook/skill surface. |

---

## 2026-09-21 (Run 30)

Sources scanned:
- `nateberkopec/dotfiles` — no new commits since Run 29's cutoff (`f891344`); `HEAD` is still
  `f891344`.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after
  Run 29's 2026-09-17T13:06:56Z cutoff through 2026-09-21 (20 items; feed's `lastBuildDate` is
  2026-09-21T13:06:19Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#35 feat(design-process): image-mockup seeding as a third Discover
  technique](https://github.com/mickzijdel/dev-hooks/pull/35)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Have an image model mock up the UI design first, then feed that image to your coding agent to build | feed item 2026-09-19 (https://x.com/kr0der/status/2101143240242262039) | **Implement** | dev-hooks PR #35. `design-process`'s two existing Discover techniques both seed *text* direction; an image mockup lets composition/hierarchy be judged as a whole picture instead of assembled from token-by-token descriptions — closes a real gap rather than restating Techniques 1–2. |
| Use `claude plugin eval` to auto-generate tests and check whether a skill or plugin actually improves Claude's answers | feed item 2026-09-21 (https://x.com/addyosmani/status/2101921871092658655) | Deferred | Genuinely no eval suite exists for any skill in this marketplace today, but scoping which skill(s) to eval first and what "improves Claude's answers" means per-skill is a bigger initiative than one digest run should decide unilaterally. Revisit when a specific skill's behavior needs regression protection (e.g. after a rewrite) rather than as a blanket adoption. |
| Save long repeated instructions as slash commands | feed item 2026-09-20 (https://x.com/cathrynlavery/status/2101764166214414715) | Out of scope | Generic Claude Code usage tip (native slash-command feature), not a marketplace skill/hook gap. |
| Cluster ~1750 PRs into themes for 9 cents using a cheap model for pairwise grouping | feed item 2026-09-20 (https://x.com/clairevo/status/2101757771553353832) | Out of scope | One-off personal data-analysis workflow; no generalizable hook/skill surface. |
| GitHub's legal team built a Copilot CLI skill embedding source-document screenshots for lawyer verification | feed item 2026-09-20 (https://x.com/github/status/2101738500093612372) | Out of scope | Copilot CLI (different tool) + legal-review domain; no equivalent surface here. |
| Schedule a daily agent run over GitHub issues and scripts to catch silently broken scrapers | feed item 2026-09-20 (https://x.com/iannuttall/status/2101694380226560452) | Duplicate | Same recurring-scheduled-agent-loop pattern already covered by `commit-digest` + `weekly-automation-review`. |
| Treat an LLM judge like any classifier: validate against human labels, check for overfitting | feed item 2026-09-20 (https://x.com/HamelHusain/status/2101533413010440593) | Out of scope | Evals-methodology reference; this marketplace has no LLM-eval skill for it to extend (same standing rejection as prior Hamel Husain items). |
| Keep a markdown log of ratings paired with a skill that scans new releases weekly and suggests picks | feed item 2026-09-20 (https://x.com/petergyang/status/2101503916743749878) | Duplicate | `commit-digest` already is exactly this pattern (scheduled scan of external sources + markdown log), just aimed at dev-workflow improvements instead of ratings. |
| Write recurring processes once as AI skills so the model loads them only when relevant | feed item 2026-09-19 (https://x.com/cathrynlavery/status/2101401789937705338) | Duplicate | Describes the skills mechanism this entire marketplace already is; no concrete new skill named. |
| Before trusting a viral AI-failure report, check the source, author, and have rival models critique it | feed item 2026-09-19 (https://x.com/emollick/status/2101394716310815143) | Out of scope | Research/media-literacy methodology; no coding-workflow surface. |
| Use a small fast model to bulk-classify saved bookmarks by read-likelihood | feed item 2026-09-19 (https://x.com/iannuttall/status/2101369410447437889) | Out of scope | Personal bookmark-triage workflow; no dev-workflow surface. |
| Cut short-form video fast: iPhone cut, ElevenLabs MCP audio, Figma overlays, CapCut finishing | feed item 2026-09-18 (https://x.com/clairevo/status/2101071468763476105) | Out of scope | Video-editing workflow; no coding-plugin surface. |
| ChatGPT plugins now support connecting multiple accounts per connector | feed item 2026-09-18 (https://x.com/steipete/status/2101027006658076866) | Out of scope | ChatGPT-specific connector feature, different vendor. |
| When reviewing a huge agent trace, hunt for the first upstream failure and surface it for reviewers | feed item 2026-09-18 (https://x.com/HamelHusain/status/2100993257555529902) | Out of scope | Agent-trace debugging methodology — squarely the common-software-engineering-workflow territory the `superpowers` plugin already covers. |
| To automate work, pick a scheduled repetitive task, map it backward from the result, let AI set it up | feed item 2026-09-18 (https://x.com/chasing_next/status/2100980668440436879) | Out of scope | Generic automation-adoption methodology; no concrete hook/skill surface. |
| Map a process's repetitive steps as automation, hand AI only the points where you stop and think | feed item 2026-09-17 (https://x.com/chasing_next/status/2100678175042793908) | Duplicate | Same automation-mapping methodology as the row above, from the same author. |
| Batch-classify thousands of past posts with 8 yes/no questions per post using a cheap model | feed item 2026-09-17 (https://x.com/iannuttall/status/2100668908227162567) | Out of scope | Personal content-performance analysis; no dev-workflow surface. |
| In Claude Projects, brief one orchestrator agent to spin up cheap/expensive specialists for research | feed item 2026-09-17 (https://x.com/emollick/status/2100665801800093959) | Out of scope | Claude Projects (web UI) feature, not a Claude Code CLI/plugin surface; orchestrator/specialist pattern already covered by `board`. |
| Write agent skills in Notion and install them via the skills CLI, no Git repo needed | feed item 2026-09-17 (https://x.com/geoffreylitt/status/2100653157546332408) | Out of scope | Different tool (Notion + standalone skills CLI), not this Claude Code plugin marketplace. |
| Use Claude Projects to fire off a batch of tasks and ask the coordinator for an aggregated status update later | feed item 2026-09-17 (https://x.com/_catwu/status/2100641163120423057) | Out of scope | Claude Projects (web UI) feature; no CLI/plugin equivalent gap. |

---

## 2026-09-17 (Run 29)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 28's cutoff (`496ae58`): 23 commits (23 non-merge)
  through `f891344` (2026-09-17).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after
  Run 28's 2026-09-13T13:05:21Z cutoff through 2026-09-17 (11 items; feed's `lastBuildDate` is
  2026-09-17T13:06:56Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#34 feat(dev-env-setup): v26 — cancel superseded PR CI runs + pin skill
  sources](https://github.com/mickzijdel/dev-hooks/pull/34)
- rails-toolkit [#9 fix: cancel superseded PR CI runs](https://github.com/mickzijdel/rails-toolkit/pull/9)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Cancel superseded pull request CI runs via a `concurrency:` block | dotfiles commit `96b0b84` ("Cancel superseded pull request CI runs", Sep 14) | **Implement** | dev-hooks PR #34 (all five CI templates + this repo's own `ci.yml`, standard bumped to v26) and rails-toolkit PR #9. `cancel-in-progress` gated to the `pull_request` event only, mirroring Nate's guard against canceling a `main`/`master` push mid-run. |
| Pin adapted-skill `source:` front matter to a commit SHA (`blob/<sha>/…`) instead of a mutable `tree/main` link | dotfiles PR `#689` ("Remove code simplifier and pin skill upstream sources", Sep 17) | **Implement** | dev-hooks PR #34. `codebase-design`, `domain-modeling`, and `grill` all cited `mattpocock/skills` via `tree/main`; pinned all four links to that repo's current HEAD commit. The code-simplifier-removal half of the same dotfiles PR doesn't apply — dev-hooks' `code-simplifier` (thinking-tools) is a from-scratch skill, not Nate's, and stays. |
| Remove the `resolving merge conflicts` skill (Matt Pocock is dropping it upstream) | dotfiles commits `eb2990c` (Sep 16) and `1e5bf43` (Sep 17) | Out of scope | dev-hooks never adopted a `resolving-merge-conflicts` skill — merge-conflict resolution is exactly the common-software-engineering-workflow territory the user's `superpowers` plugin already covers, so it was never in scope to remove. |
| Shared user-level hk config (`~/.config/hk/config.pkl`) supplying default `lint`/`test` steps that a project's `hk.pkl` merges into, both driven through `mise run lint`/`mise run test` task indirection | dotfiles commit `1e5bf43` ("Add shared hk defaults", Sep 17) | Deferred | Depends on mise `[tasks]` as a universal frontend, which `dropped-from-nate.md` already declined for this standard (repos call `uv run`/`bin/rails` directly via hk; no `[tasks]` table). Revisit only if that decision itself gets revisited. |
| Filter/discover OpenRouter and Fireworks models to US-only availability for Pi's model router | dotfiles commits `90e4365`, `12de6e4` (Sep 17) | Out of scope | Personal Pi agent model-routing config; same territory as the standing Pi-router rejections in this file. |
| Restore reviewer shell inspection in a Pi subagent profile, working around a pi-subagents upstream bug | dotfiles commit `36f067d` (Sep 17) | Out of scope | Personal Pi subagent workaround for a bug in a tool this repo doesn't use. |
| Add subagent-aware TBHT (time-between-human-turns) measurement to toksec | dotfiles commit `f891344` (Sep 17) | Out of scope | Personal Pi cost/latency-tracking extension; no equivalent tool in dev-hooks. |
| Pin Pitchfork globally | dotfiles commit `37eab1b` (Sep 15) | Out of scope | Pitchfork (multi-process dev manager) was already evaluated and dropped — see `dropped-from-nate.md` ("no multi-process dev setups currently"). |
| Manage Spotlight indexing policy / fix Time Machine LaunchAgent fish resolution / update observed Raycast version / update OmniWM settings for schema 3 | dotfiles commits `b6c89fb`, `18e515a`, `ca5adee`, `0a5db50` (Sep 14–15) | Out of scope | Personal macOS app/window-manager/backup config; no dev-workflow surface. |
| `chore(deps)` dependency-bot commits (update dependencies, snooze Pi registry updates, regenerate mise.lock with native provenance verification) | dotfiles commits `9f76e14`, `ad0cb35`, `4dcdb19` (Sep 13–14) | Out of scope | Mechanical dependency-bot noise specific to Nate's fork/registry setup, not a new policy to adopt. |
| Run full CI daily + on manual dispatch; skip integration runners for tests-only / skill-prose-only changes; run required CI before merge instead of repeating on main; prevent cached context from aborting dependency updates | dotfiles commits `104a60c`, `1cd06fd`, `23a7102`, `1e36c25`, `5b4d95f`, `d8afe3b` (Sep 14) | Out of scope | All tune Nate's separate `full-integration-test.yml` tiering and dependency-update automation. dev-hooks and rails-toolkit run one `ci.yml` with no push/PR duplication and no integration-test tier, so none of these gates has anything to skip or de-duplicate here. |
| Remove unused devcontainer configuration | dotfiles commit `ee66866` (Sep 14) | Out of scope | The dev-env-setup standard's devcontainer support is advisory-only (v19) and neither dev-hooks nor rails-toolkit ships one; nothing to remove. |
| Have your agent write a post-mortem each time you must correct it, then review them weekly to update instructions/skills | feed item 2026-09-13 (https://x.com/dexhorthy/status/2099200185956172103) | Duplicate | This is `weekly-automation-review`'s exact purpose — same territory as the standing "ask what worked/improve, fold into skills" rejections already logged for this feed. |
| Keep a personal context hub (plans, docs, manuals, todo lists) any agent can read | feed item 2026-09-13 (https://x.com/geoffreylitt/status/2099205494892318813) | Out of scope | Personal knowledge-management pattern; no dev-workflow surface in a Claude Code plugin marketplace. |
| Raise/lower reasoning level mid-conversation without invalidating the prompt cache (Astra) | feed item 2026-09-14 (https://x.com/intellectronica/status/2099428121954910361) | Out of scope | Different vendor's model/runtime feature; no Claude Code equivalent gap. |
| Set up a scheduled bot to read long recurring emails and return outcomes | feed item 2026-09-14 (https://x.com/petergyang/status/2099619317864419758) | Out of scope | Personal email-automation use case; no dev-workflow surface. |
| Hamel Husain's AI evals FAQ (48 Q&As): LLM-judge context size, huge traces, sensitive data | feed item 2026-09-15 (https://x.com/HamelHusain/status/2099929381850468675) | Out of scope | Evals-methodology reference; this marketplace has no LLM-eval skill for it to extend. |
| Use a shared collaborative doc as a hub where AI agents post daily tasks and ask for feedback | feed item 2026-09-16 (https://x.com/clairevo/status/2100021873346244842) | Duplicate | Already covered by the `agent-handoff` skill's plan.md multi-session/multi-agent coordination protocol. |
| Ask Claude directly in chat for a presentation/doc/design and export as PowerPoint or Word | feed item 2026-09-16 (https://x.com/bcherny/status/2100260544087535639) | Out of scope | Describes existing native Claude/Artifact export functionality, not a gap in this plugin marketplace. |
| Have Claude Code draft a spec as a shareable doc, gather teammate feedback on it, then implement | feed item 2026-09-16 (https://x.com/trq212/status/2100270818433643000) | Out of scope | Relies on the host's own doc-sharing feature (Artifacts/connectors), not something a plugin skill controls. |
| Drop a CLAUDE.md file in a project folder so agents read setup/context once | feed item 2026-09-16 (https://x.com/cathrynlavery/status/2100314583848366101) | Out of scope | Describes existing native Claude Code functionality (CLAUDE.md itself), nothing to build. |
| Split a recurring production process into reusable, chained AI skills (prep, edit, orchestrate) | feed item 2026-09-16 (https://x.com/petergyang/status/2100328939034128856) | Duplicate | This marketplace's own skill set already is a set of small, chained skills invoking one another (`[[skill-name]]` links throughout); no concrete new skill or gap named. |
| Have a frontier model audit your draft's citations for errors in the cited sources themselves | feed item 2026-09-17 (https://x.com/emollick/status/2100462385924538552) | Out of scope | Academic-writing/research tip; no coding-workflow surface. |

---

## 2026-09-13 (Run 28)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 27's cutoff (`9b155cd`): 10 commits (7 non-merge) through `496ae58` (2026-09-11).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after Run 27's 2026-09-09T13:07:04Z cutoff through 2026-09-13 (12 items; feed's `lastBuildDate` is 2026-09-13T13:05:21Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#33 feat(writing): add first-reader skill](https://github.com/mickzijdel/dev-hooks/pull/33)

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Install Word Count app from a pinned GitHub release | dotfiles commit `113ca3e` (Sep 10) | Out of scope | Personal macOS app-install config (`config/config.yml`); no dev-workflow surface. |
| Run Pi with machine-wide Node via Fish config | dotfiles commit `6acbdc1` (Sep 10) | Out of scope | Personal Pi agent + Fish-shell plumbing; same territory as the standing Pi/Fish rejections in this file. |
| Add a concise-printing skill (lp/lpstat/CUPS workflow, defaults, troubleshooting) | dotfiles commit `c1d1691` (Sep 11) | Out of scope | Desktop CUPS printing is a personal-machine task with no coding-workflow surface; dev-hooks is a Claude Code dev-workflow plugin marketplace, not a general personal-assistant skill set. |
| Remove unused `env-to-fnox`/`ruby-flog-flay-setup`/`teach` skills, inline flog/flay guidance directly into `ruby-projects.md` | dotfiles commit `775da58` (Sep 11) | Out of scope | Nate's own skill-set cleanup. dev-hooks never adopted a separate `ruby-flog-flay-setup` skill (flay guidance already lives inline in `dev-env-setup/references/ruby-projects.md`) or a `teach` skill, and dev-hooks' own `env-to-fnox` skill is still current — nothing to remove or restructure here. |
| Add a pinned Pi OpenAI-guidance extension | dotfiles commit `853f49d` (Sep 11) | Out of scope | Personal Pi agent extension; same territory as the standing Pi rejections in this file. |
| Use the running Fish binary for background dotfiles update checks | dotfiles commit `c53af6f` (Sep 11) | Out of scope | Fish-shell-specific personal dotfiles-runner mechanism; no equivalent in dev-hooks. |
| Switch Pi's implementation/research subagents to the "Sol" model | dotfiles commit `496ae58` (Sep 11) | Out of scope | Personal Pi agent model-routing config; same territory as the standing Pi rejections in this file. |
| Hook DaVinci Resolve to Codex via MCP for automated video b-roll/cut/assembly | feed item 2026-09-13 (https://x.com/itsolelehmann/status/2099117750824165457) | Out of scope | Video-editing workflow; no dev-workflow surface. |
| Free open-source "first-reader" skill: simulate readers of a draft and report where they lose interest, without rewriting | feed item 2026-09-13 (https://x.com/Saboo_Shubham_/status/2098988949805093134) | **Implement** | dev-hooks PR #33 opened — new `first-reader` skill in the `writing` plugin (no source repo was linked in the post, so this is an original implementation of the idea, same pattern as `voice-profile`). |
| Have an agent simulate specific target readers going through a draft passage by passage, reporting where they leaned in or bailed | feed item 2026-09-11 (https://x.com/Saboo_Shubham_/status/2098288972942528942) | Duplicate | Same idea as the `first-reader` row above (earlier post from the same author); both point to PR #33. |
| Pair a bolder model to draft big features, then hand output to a steadier model to simplify/polish/plan | feed item 2026-09-12 (https://x.com/davis7/status/2098896885872509325) | Out of scope | Multi-vendor model-pairing workflow; Claude Code doesn't orchestrate other vendors' models, and the "steadier model simplifies/polishes" half is already this repo's own `code-simplifier`/`simplify` job for a single agent. |
| Give Claude exact verification commands, scale review depth to blast radius, log mistakes into CLAUDE.md or a skill | feed item 2026-09-12 (https://x.com/addyosmani/status/2098662421644853433) | Duplicate | "Exact verification commands" is `but-for-real`/`verify-work.sh`; "scale review depth to blast radius" is exactly `code-review`'s existing low/medium vs. high/xhigh effort tiering (also the substance of Run 27's `addyosmani` row); "log mistakes into a skill" is `weekly-automation-review`'s job. |
| After an agent session, ask what worked, what to improve, and what to do differently, fold the lessons into your skills | feed item 2026-09-11 (https://x.com/amirmxt/status/2098433716229951702) | Duplicate | This is `weekly-automation-review`'s exact purpose (reviews recent activity, recommends automation/skill updates), run on its own weekly cadence rather than manually after each session. |
| For big tasks, hand-write a spec doc the agent can't edit, repeatedly have it re-read the doc to correct understanding and flag disagreements | feed item 2026-09-11 (https://x.com/lucasmeijer/status/2098344261116637241) | Deferred | Real nuance dev-hooks' `agent-brief` skill doesn't fully cover today — `agent-brief` builds a strong one-time brief and a single contract-first echo-back, but not the "persist it as a file and have the agent periodically re-read it mid-task to catch drift" pattern for long-running work. Worth folding into `agent-brief` as a "for long tasks" note, but thin enough on its own (one sentence of new behavior) that it doesn't yet earn a standalone PR. Revisit if this recurs or a concrete drift incident makes the gap tangible. |
| Use Claude Code's `/skill-doctor`, `/skills`, `/doctor`, `/context`, `/usage` to audit which skills you use, their cost, and what eats context | feed item 2026-09-11 (https://x.com/addyosmani/status/2098297991019057363) | Out of scope | Describes existing native Claude Code functionality, not a gap in this plugin marketplace — nothing to build. |
| Prompt Claude to interview you in depth about your life and work, then save the answers to memory | feed item 2026-09-10 (https://x.com/trq212/status/2098157600361861579) | Out of scope | Personal-memory-building use case; no coding-workflow surface. |
| After an agent session, ask it to trace its prompt-to-decision reasoning and what to improve, fold that into a reusable skill prompt | feed item 2026-09-10 (https://x.com/amirmxt/status/2098054955990978842) | Duplicate | Same territory as the "ask what worked/improve" row above — both are `weekly-automation-review`'s job. |
| Use ChatGPT's "Continue in Codex" to hand a planning chat to an agent that acts on it (e.g. building a plan into Google Sheets) | feed item 2026-09-10 (https://x.com/kr0der/status/2097882508230889550) | Out of scope | Different vendor's cross-app handoff feature; no Claude Code equivalent gap to fill. |
| Move routine research/admin to scheduled bots with human-in-the-loop steps; use Composio MCPs for tools lacking native connectors | feed item 2026-09-09 (https://x.com/chasing_next/status/2097799166135316669) | Duplicate | The scheduled-bot pattern is exactly `commit-digest` (this skill) + `weekly-automation-review`; Composio is a specific third-party MCP aggregator product, not a generalizable technique. |

---

## 2026-09-09 (Run 27)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 26's cutoff (`d570418`): 21 commits (11 non-merge) through `9b155cd` (2026-09-07).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after Run 26's 2026-09-05T13:05:58Z cutoff through 2026-09-09 (10 items; feed's `lastBuildDate` is 2026-09-09T13:07:04Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#32 feat(writing): humanizer — add Glued-Phrase Headlines pattern](https://github.com/mickzijdel/dev-hooks/pull/32)

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add mlx command for trying latest mise tools | dotfiles commit `7fb43a4` (Sep 6) | Out of scope | Fish-shell personal mise-tooling helper; no dev-workflow surface. |
| Fix recursive Bash safety startup (`BASH_ENV=''` guard) | dotfiles commit `ad86d3a` (Sep 6) | Deferred | Bugfix to the personal Bash safety-net feature (`e025a13`) already deferred in Run 26 pending a shell-agnostic PreToolUse(Bash) equivalent; doesn't change that assessment. |
| Update Pi scoped models | dotfiles commit `ac88a7b` (Sep 6) | Out of scope | Personal Pi agent extension; same territory as the standing Pi rejections in this file. |
| Update managed dependencies | dotfiles commit `e22038e` (Sep 6) | Out of scope | Routine dependency bump internal to Nate's own dotfiles gem/tool set; nothing generalizable. |
| Regenerate mise.lock with native provenance verification | dotfiles commit `3d15e9d` (Sep 6) | Out of scope | Personal machine lockfile regeneration; no portable pattern. |
| Manage Python with mise and stop installing Cursor | dotfiles commit `f5a1dca` (Sep 7) | Out of scope | Personal machine bootstrap (brew casks, mise tool list); dev-hooks' own `mise.toml` has no editor/Python provisioning to change. |
| Fix dependency factory report validation | dotfiles commit `837e6c9` (Sep 6) | Out of scope | Dependency-factory tooling fix; same territory as the standing dependency-factory rejections in this file (Run 22–26). |
| Simplify dependency reports and collect primary release notes | dotfiles commit `08aeacd` (Sep 6) | Out of scope | Dependency-factory tooling change; same territory as above. |
| Validate queued update bundles and isolate changelog evidence | dotfiles commit `21c0858` (Sep 6) | Out of scope | Dependency-factory tooling change; same territory as above. |
| Configure global Pi model defaults by subagent role | dotfiles commit `040b038` (Sep 7) | Out of scope | Personal Pi agent extension; same territory as the standing Pi rejections. |
| Remove Dropbox installation and setup management | dotfiles commit `12a51c5` (Sep 7) | Out of scope | Personal cloud-storage provisioning; no dev-workflow surface. |
| Anthropic's template for a Claude on-call agent: read alerts/logs, write a SITREP, keep a `lessons.md` log to learn over time | feed item 2026-09-08 (https://x.com/ClaudeDevs/status/2097437571634639035) | Deferred | Genuinely novel pattern from an authoritative source, but no concrete hook trigger here — dev-hooks is a coding-workflow plugin marketplace with no alerts/logs/incident surface to read from. Revisit if an on-call/incident-response request surfaces. |
| Have ChatGPT research a company and build an interview-prep guide from real past questions | feed item 2026-09-08 (https://x.com/iannuttall/status/2097330902292476147) | Out of scope | Personal job-search use case, different vendor; no dev-workflow surface. |
| Prompt an agent to list every "Questions, answered"-style glued-phrase AI copy in your files, then pick which to fix | feed item 2026-09-08 (https://x.com/kr0der/status/2097184155570487780) | **Implement** | dev-hooks PR #32 opened — added as a new "Glued-Phrase Headlines" pattern to `writing`'s `humanizer` skill. |
| Paste a draft paper into GPT-6 Pro for balanced substantive critique | feed item 2026-09-08 (https://x.com/emollick/status/2097125457829269892) | Out of scope | Academic-paper-review use case, different vendor; no dev-workflow surface. |
| Set `context_management.experimental_mode = true` in Codex config so notes persist across context compaction | feed item 2026-09-07 (https://x.com/kr0der/status/2097068138324258956) | Out of scope | Codex-specific config; Claude Code's own context compaction/memory already covers the equivalent need natively. |
| Tier review by blast radius: agents do a ranked bug-finding first pass, humans sign off only on sensitive changes | feed item 2026-09-07 (https://x.com/addyosmani/status/2097027173941141799) | Duplicate | This is exactly the effort-level tiering (`low`/`medium` fewer high-confidence findings vs. `high`→`max` broader coverage) the user's own `code-review` skill already does; per this run's instructions not to duplicate workflows that toolkit covers. |
| After an agent finishes, follow up with "Can you radically simplify the implementation?" | feed item 2026-09-07 (https://x.com/steipete/status/2096888623807488027) | Duplicate | Already covered by thinking-tools' `code-simplifier` skill (and the user's own `simplify` skill). |
| Run an always-on agent that role-plays a new user of your product/site and logs every sharp edge it hits | feed item 2026-09-06 (https://x.com/lucasmeijer/status/2096519088763781586) | Out of scope | Product-specific ops-monitoring use case; no dev-workflow hook surface in a plugin marketplace repo. |
| Host AI-generated interactive apps on a lightweight service like Netlify instead of relying on ChatGPT | feed item 2026-09-06 (https://x.com/emollick/status/2096436667863236812) | Out of scope | Hosting-choice tip for a different vendor's generated apps; no dev-workflow surface. |
| Local agents leave memory notes in markdown files, so use clean environments when comparing model outputs across people | feed item 2026-09-05 (https://x.com/emollick/status/2096332111389356334) | Rejected | Vague research-methodology caveat about cross-person model comparisons; no concrete hook/skill surface, and dev-hooks' own `memory-reminder.sh` already scopes memory files per-project rather than per-comparison. |

---

## 2026-09-05 (Run 26)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 25's cutoff (`5450ec2`): 25 commits (20 non-merge) through `d570418` (2026-09-05).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after Run 25's 2026-09-01T06:37Z cutoff through 2026-09-05 (18 items; feed's `lastBuildDate` is 2026-09-05T13:05:58Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#31 feat: dev-env standard v26 — contain Claude Code worktrees for vulture](https://github.com/mickzijdel/dev-hooks/pull/31)

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Apply Socket Firewall (`sfw`)-wrapped `pip`/`uv`/`cargo` and Aube shims to non-interactive Bash via a `BASH_ENV` script, not just Fish | dotfiles commit `e025a13` (Sep 5) | Deferred | The "revisit if a shell-agnostic wrapper appears" condition from the Run 2 Socket Firewall deferral is now met, but this is still personal shell-rc environment plumbing (a `~/.config/bash/safety.bash` sourced via `BASH_ENV`), not a Claude Code hook surface — a plugin can't install into a user's shell startup. The closer fit would be a PreToolUse(Bash) hook that transparently routes `pip install`/`cargo install`/`uv add` through `sfw` when it's on PATH; parking as a candidate rather than implementing sight-unseen, since it would add a dependency on an external, not-widely-installed tool for a case dev-hooks has had no user report of. Revisit if a concrete request for supply-chain-guarded installs during agent sessions surfaces. |
| Prioritize Aube shims in Fish PATH | dotfiles commit `6e57493` (Sep 5) | Out of scope | Fish-shell + personal Aube tool-manager plumbing; same territory as the standing Aube/Fish rejections (Runs 3, this run's `4bbae24`-adjacent entries). |
| Allow active Time Machine backups to continue on battery | dotfiles commit `89b4ca3` (Sep 4) | Out of scope | macOS Time Machine personal backup config; same territory as the standing Time Machine rejections (Run 2 and others in this file). |
| Skip Time Machine agent in CI bootstrap | dotfiles commit `ab6e69a` (Sep 4) | Out of scope | Same Time Machine territory as above. |
| Automate AC-only Time Machine backups | dotfiles commit `a061abb` (Sep 4) | Out of scope | Same Time Machine territory as above. |
| Refresh Time Machine exclusions before validation | dotfiles commit `c212a9e` (Sep 4) | Out of scope | Same Time Machine territory as above. |
| Exclude developer caches from Time Machine | dotfiles commit `7b3030c` (Sep 3) | Out of scope | Same Time Machine territory as above. |
| Configure Dock autohide and position | dotfiles commit `b9e059a` (Sep 3) | Out of scope | Personal macOS Dock preference; no dev-workflow surface. |
| Verify mise lock provenance on each native platform via a two-runner Lock Provenance GitHub Actions workflow | dotfiles commit `7822e0c` (Sep 4) | Out of scope | Follow-on tuning of Nate's own AI-driven "dependency factory" GitHub Actions pipeline (`tools/ci/dependency_factory.rb`, `.github/dependency-updater.md`); same territory as the standing dependency-factory rejections in this file (Run 22-adjacent entries) — no portable surface for a Claude Code plugin, and adopting it whole would mean porting an entire bespoke CI framework dev-hooks doesn't have. |
| Make OmniWM settings compatible with 0.6.4 | dotfiles commit `a6ef98b` (Sep 3) | Out of scope | Personal macOS window-manager configuration; same territory as the standing OmniWM rejections in this file. |
| Route Fireworks through US endpoint | dotfiles commit `5e7b6cb` (Sep 3) | Out of scope | Personal Pi agent provider-routing config; same territory as the standing Pi/Fireworks/OpenRouter rejections in this file. |
| Route OpenRouter through US endpoint | dotfiles commit `c74cc2c` (Sep 3) | Out of scope | Same Pi personal-agent territory as above. |
| Upgrade Aube from its new repository | dotfiles commit `7ac8a33` (Sep 3) | Deferred | Aube adoption is already deferred (Run 3 and others in this file); changing where it's installed from doesn't change that assessment. |
| Update managed dependencies | dotfiles commit `0102b19` (Sep 2) | Out of scope | Routine dependency bump internal to Nate's own dotfiles gem/tool set; nothing generalizable. |
| Fix dependency report verification after lock updates | dotfiles commit `37cc6c9` (Sep 2) | Out of scope | Dependency-factory tooling fix; same territory as `7822e0c` above. |
| Make dependency factory coverage a property of code, not the model | dotfiles commit `4a7fe42` (Sep 1) | Out of scope | Dependency-factory tooling change; same territory as above. |
| Look up open dependency PRs before the agent starts | dotfiles commit `4bbae24` (Sep 1) | Out of scope | Dependency-factory tooling change; same territory as above. |
| Fail dependency factory runs that end without a PR outcome | dotfiles commit `9921bde` (Sep 1) | Out of scope | Dependency-factory tooling change; same territory as above. |
| Remove the staged-line-addition "large-files" lint (>100 added lines nudges to simplify) from the dev-env-setup standard | dotfiles commit `efe5a36` (Sep 2) | Out of scope | Not applicable here: dev-hooks never adopted this specific check (it was dropped at v1 per `dropped-from-nate.md`'s "no `[tasks]` frontends" note, since it was itself a `mise run lint:large-files` task). dev-hooks' own `check-added-large-files` is an unrelated hk builtin that blocks large binary/byte-size files, not a staged-line-count nudge — nothing to remove. |
| Give a coding agent an "accountable owner" prompt: audit the repo and agent instructions, fix friction, verify end-to-end, report honestly | feed item 2026-09-05 (https://x.com/boringmarketer/status/2096220825401622701) | Duplicate | Auditing the repo + instructions for friction is `weekly-automation-review`'s job; verifying end-to-end and reporting honestly instead of hand-waving is exactly `but-for-real` + `verify-work.sh`. No new surface. |
| In GPT-6 Astra, start a thread on low reasoning effort and raise it mid-conversation only when needed | feed item 2026-09-05 (https://x.com/intellectronica/status/2096147298514575613) | Out of scope | OpenAI GPT-6 Astra-specific reasoning-effort UX; no Claude Code equivalent gap. |
| Pick Astra's thinking level by behavior: low/med for quick edits, high/xhigh for self-verification, ultra for one-shot hard problems | feed item 2026-09-05 (https://x.com/davis7/status/2096046433573261603) | Out of scope | Same OpenAI Astra-specific territory as above. |
| Ask Codex/ChatGPT to add "Sign-in with ChatGPT" to a Site to restrict access to specific emails | feed item 2026-09-04 (https://x.com/gabrielchua/status/2095731762580410838) | Out of scope | ChatGPT Sites product feature; no Claude Code equivalent. |
| Check Google Search Console's "Generative AI features" section to see how often your site is cited in AI answers | feed item 2026-09-03 (https://x.com/kr0der/status/2095658197067731040) | Out of scope | SEO/marketing tooling tip; no dev-workflow hook surface. |
| Brief long-running agents like an outside team: state the goal, how much leeway they have, what to test, when to check in, and what good looks like | feed item 2026-09-03 (https://x.com/emollick/status/2095645030941630763) | Duplicate | This is the `agent-brief` skill's GOAL/WHY/DONE-WHEN/DON'T/AUTONOMY/PROVE-IT skeleton restated as a tweet; no new surface. |
| Have an agent build a personal wiki from your emails, writings and calendar, then run twice-daily briefings cross-referenced against it | feed item 2026-09-03 (https://x.com/emollick/status/2095606622055760159) | Out of scope | Personal/business context-management workflow; no dev-workflow hook surface. |
| Hand a surprising vendor bill to an agent to audit for unjustified charges and draft a refund request | feed item 2026-09-03 (https://x.com/intellectronica/status/2095518216818938365) | Out of scope | Personal-finance use case; no dev-workflow surface. |
| Use Anthropic's official de-flavoring prompt ("Please remove all mannered prose") to strip AI-sounding style from Claude drafts | feed item 2026-09-03 (https://x.com/addyosmani/status/2095402662963646748) | Duplicate | This is exactly what the `writing` plugin's `humanizer` skill already does. |
| Check Google Search Console's "Generative AI features" report (re-post) | feed item 2026-09-03 (https://x.com/kr0der/status/2095371398143422545) | Duplicate | Same GSC-AI-citations tip as the row above, re-posted. |
| Check Google Search Console's "Generative AI features" report, AI Overviews vs. clicks (re-post) | feed item 2026-09-02 (https://x.com/kr0der/status/2095279104434282633) | Duplicate | Same GSC-AI-citations tip, re-posted again. |
| Keep one local folder of skills, commands, and MCP configs and symlink it into every AI tool so updates stay in sync | feed item 2026-09-02 (https://x.com/amirmxt/status/2095231054223376491) | Out of scope | Personal cross-tool dotfiles-symlink management pattern; dev-hooks is the plugin content itself, not a personal config-symlinking scheme, so there's no hook/skill surface to add. |
| While an agent works on something interesting, tell it to keep a running note documenting the process so you can write it up later | feed item 2026-09-02 (https://x.com/iannuttall/status/2095190192231428596) | Out of scope | Prompting/workflow tip with no concrete hook trigger. |
| Paste a cold-outreach guide into Claude with the Gmail MCP to research recipients and draft personalized emails | feed item 2026-09-02 (https://x.com/kr0der/status/2095009070323507567) | Out of scope | Marketing/outreach workflow; no dev-workflow surface. |
| Run a prompt-audit on existing Claude skills after model upgrades to strip redundant rules and reduce drift | feed item 2026-09-02 (https://x.com/petergyang/status/2094987791566622971) | Duplicate | This session's own `skill-creator` skill already covers "optimize a skill's description for better triggering accuracy" and measuring/improving existing skills; no gap for dev-hooks to fill. |
| Enable Gemini's agentic video processing for long videos to cut tokens/costs | feed item 2026-09-01 (https://x.com/_philschmid/status/2094840645617619036) | Out of scope | Gemini-specific media-processing feature; different vendor, not a dev-workflow gap. |
| Ask the model to grill you with clarifying questions before it acts, even if you'd accept its default plan | feed item 2026-09-01 (https://x.com/lucasmeijer/status/2094783294915117566) | Out of scope | Prompting-discipline tip with no concrete hook trigger (can't force pre-action clarifying questions from a hook). |
| End-to-end Meta ads workflow via Claude Code: browser-use setup, quiz funnel LP, CAPI events, broad targeting | feed item 2026-09-01 (https://x.com/boringmarketer/status/2094776379090878718) | Out of scope | Marketing/ads workflow; no dev-workflow surface. |

---

## 2026-09-01 (Run 25)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 24's cutoff (`a0a5b6a`): 1 commit through `5450ec2` (2026-08-31).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after Run 24's 2026-08-29 13:04Z cutoff through 2026-09-01 (15 items; feed's most recent entry is 2026-09-01T06:37Z).

PRs opened this run: none.

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Restrict Pi Fireworks-provider models to US-region routers | dotfiles commit `5450ec2` (Aug 31) | Out of scope | Personal Pi agent extension config; same territory as the standing Pi-extension rejections (Runs 3–4, 22–24). |
| Run a "chief of staff" agent that watches Slack/email/WhatsApp, turns commitments into tasks, and pre-drafts the work | feed item 2026-09-01 (https://x.com/intellectronica/status/2094676079596433453) | Out of scope | Personal ops-automation assistant; same territory as prior "chief of staff"/inbox-triage rejections (this file, `petergyang` "chief of staff" row and the "Marie Kondo bot" row) — no dev-workflow hook surface. |
| Use Notion as a persistent "persona brain" for Claude — feed it voice memos/links and teach it company jargon so context compounds across chats | feed item 2026-08-31 (https://x.com/clairevo/status/2094558546524561505) | Out of scope | Personal/business context-management workflow tied to a specific third-party note-taking tool; same territory as prior "single source of truth brief doc" and portable-`~/.agents`-folder rejections — no dev-workflow hook surface. |
| Claude's repo memory uses a `MEMORY.md` index linking to markdown files with YAML frontmatter (name/description/type) | feed item 2026-08-31 (https://x.com/kr0der/status/2094553070239940700) | Duplicate | dev-hooks already has this exact shape: `memory-reminder.sh` captures structured per-project memory files, and `weekly-automation-review` reads that memory index weekly to promote recurring patterns into skills/hooks — no gap to fill. |
| Give agents a persistent wiki of learned skills/notes — boosts task performance more than scaling model size | feed item 2026-08-31 (https://x.com/Saboo_Shubham_/status/2094517968046874786) | Duplicate | This is exactly what the skills marketplace + `memory-reminder.sh`/`weekly-automation-review` already are — a growing, curated wiki of learned patterns promoted from real usage. No concrete new surface named. |
| Have a monitoring bot detect changes on flaky external sites daily and dispatch fixes to a background agent that opens+merges PRs | feed item 2026-08-31 (https://x.com/iannuttall/status/2094412406352986463) | Out of scope | Personal site-monitoring/ops automation tied to a specific vendor's (Cursor) background-agent product; no portable dev-hooks surface (and auto-merging agent-authored PRs conflicts with this repo's own human-review-required posture). |
| To build judgment using AI agents: form a hypothesis before prompting, read the diffs, predict failures, occasionally solve manually | feed item 2026-08-31 (https://x.com/addyosmani/status/2094314241662574915) | Rejected | Usage-discipline tip with no programmatic hook trigger; same territory as prior habit/methodology-tip rejections, and covered by the user's own superpowers debugging workflow per this run's instructions not to duplicate that. |
| ChatGPT Sites: deploy small internal apps with auth, whitelisting, storage/DB, secrets, and analytics | feed item 2026-08-31 (https://x.com/gabrielchua/status/2094299645182656632) | Out of scope | OpenAI-ecosystem-specific product feature; no Claude Code equivalent. |
| Watch for Codex admitting it skipped steps without redoing them; explicitly prompt it to complete the missed action | feed item 2026-08-31 (https://x.com/dexhorthy/status/2094225904327438603) | Out of scope | Codex-specific failure mode, and the post itself notes Claude doesn't share it; nothing to port. |
| Simon Willison's walkthrough of ChatGPT Work's connectors/admin controls | feed item 2026-08-31 (https://x.com/simonw/status/2094214737957691854) | Out of scope | OpenAI-product reading-list content; same territory as prior ChatGPT Work rejections. |
| Add explicit "do not preserve backward compatibility, remove obsolete paths, no fallbacks" instructions to AGENTS.md | feed item 2026-08-30 (https://x.com/_philschmid/status/2094152154382528996) | Duplicate | Already the harness's own default behavior for this session (no-backward-compat-hacks, no unnecessary fallbacks) independent of any project CLAUDE.md, so restating it here would be a no-op per this repo's own "does this change behaviour vs. default" test; also same CLAUDE.md-style-directive territory as the standing `cathrynlavery`/`kr0der` "operating philosophy" deferrals in this file. |
| Pair Confetti with Codex for audible/visual alerts when a long-running task finishes | feed item 2026-08-30 (https://x.com/gabrielchua/status/2093962523695558946) | Out of scope | Codex-specific tool pairing; no Claude Code equivalent gap. |
| Ask Codex to create/rename chat sections and route new chats into them | feed item 2026-08-30 (https://x.com/gabrielchua/status/2093930538365300752) | Out of scope | Codex/ChatGPT-desktop-specific UI feature; same territory as the standing chat-organization rejections. |
| Customize and reorder chat sections in ChatGPT/Codex desktop | feed item 2026-08-30 (https://x.com/gabrielchua/status/2093884215473713198) | Duplicate | Same chat-sidebar-organization territory as the row above and the standing "custom sidebar sections" rejection (Run 24). |
| Use Gemini to draft complaint letters citing specific laws | feed item 2026-08-29 (https://x.com/badlogicgames/status/2093842323251601671) | Out of scope | Personal consumer-advocacy use case for a different vendor's model; no dev-workflow surface. |
| Codex can set its own recurring timers to poll for external events during long tasks | feed item 2026-08-29 (https://x.com/lucasmeijer/status/2093719033665188348) | Out of scope | Codex-specific product feature; Claude Code's own `ScheduleWakeup`/cron-agent scheduling already covers the equivalent need natively. |

---

## 2026-08-29 (Run 24)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 23's cutoff (`9b7e394`): 9 commits through `a0a5b6a` (2026-08-28).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items after Run 23's 2026-08-25 13:19Z cutoff through 2026-08-29 (17 items; feed's `lastBuildDate` is 2026-08-29T13:04Z, so this is a complete window).

PRs opened this run: none.

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Preinstall Playwright + Chromium headless shell via mise (`pipx`/`pipx:playwright`), and teach the bundled `webapp-testing` skill to discover the managed CLI before installing anything | dotfiles commit `09fc6fa` (Aug 28) | Duplicate | Browser-driven testing is already covered outside dev-hooks by the user's own toolkit (the `run` skill / superpowers-adjacent workflows) per this run's explicit instruction not to duplicate common software-engineering workflows those already cover; dev-hooks itself has no browser-testing surface to preinstall a browser for. |
| Clear the git hook environment (`unset $(git rev-parse --local-env-vars)`) before running the test suite from a pre-commit hook | dotfiles commit `8a7f251` (Aug 28) | Deferred | Real footgun in general (a hook-run test suite that shells out to `git` can see a stale/locked index via inherited `GIT_INDEX_FILE`/`GIT_DIR`), but doesn't reproduce today: the only pytest hk runs pre-commit (`dev-env-version-sync`, gated to `tests/test_dev_env_templates.py`) does pure file-content assertions and never invokes `git`. Revisit if an hk step ever runs the full suite (which does exercise `hook_helpers.py`'s `git()` via `authored_scripts()`/`scan_script_dirs()`) as a pre-commit check. |
| Remove Pi todos extension, via a dotfiles-internal migration file | dotfiles commit `a0a5b6a` (Aug 28) | Out of scope | Personal Pi agent extension + Nate's own dotfiles migration mechanism; same territory as prior Pi-extension rejections (Runs 3–4, 22–23). |
| Add Pi fast mode extension | dotfiles commit `b12ea64` (Aug 28) | Out of scope | Personal Pi agent extension; same territory as above. |
| Pin pi-btw extension to a CI-available version | dotfiles commit `9d76c53` (Aug 28) | Out of scope | Personal Pi agent extension; same territory as above. |
| Make Pi conversation titles describe the next outcome | dotfiles commit `cf24900` (Aug 28) | Out of scope | Personal Pi agent extension; same territory as above. |
| Remove unused `SystemAdapter` wrappers (`readlink`, `cp_r`, `chdir`) | dotfiles commit `eb72df4` (Aug 28) | Out of scope | Dead-code cleanup internal to Nate's own Ruby `dotfiles` gem; no portable pattern to port (dev-hooks' own dead-code gate is `vulture`, already in place). |
| Remove dotf convergence announcement | dotfiles commit `4e9ec40` (Aug 28) | Out of scope | Specific to Nate's `dotf` CLI runner; dev-hooks has no equivalent runner. |
| Fix Fish shell dotfiles-update notice | dotfiles commit `517111a` (Aug 28) | Out of scope | Fish-shell- and `dotf`-runner-specific; same territory as Run 23's "nonblocking dotfiles needs a run notice" rejection. |
| For big features: write a research/product outline, let agents draft overnight, then break into 3–9 small PRs reviewed one at a time | feed item 2026-08-25 (https://x.com/dexhorthy/status/2092244659057909765) | Deferred | Same territory as Run 4's petergyang "detailed specs, visual HTML plans, isolated parallel agents" entry — useful methodology but no concrete hook/skill trigger; partially already covered by `board` (parallel review) and `worktree-setup` (isolated agents). |
| Build a Claude/ChatGPT skill that ingests docs and drafts structured briefs from trusted clinical-trial APIs | feed item 2026-08-25 (https://x.com/petergyang/status/2092249012913258946) | Out of scope | Health-domain-specific data pipeline; no generalizable dev-workflow surface. |
| `$visualize` command in ChatGPT Work/Codex to turn any answer into a diagram | feed item 2026-08-25 (https://x.com/Dimillian/status/2092249828092789165) | Out of scope | ChatGPT/Codex-specific product feature from a different vendor. |
| Maintain a single-source-of-truth brief doc (people, next actions, glossary, update log) kept current by an AI skill | feed item 2026-08-25 (https://x.com/petergyang/status/2092311110871617915) | Out of scope | Personal/project-management document-keeping; same territory as Run 2's "Chief of Threads" and "long-lived thread per feature" rejections — no dev-workflow hook surface. |
| Maintain only `AGENTS.md` and auto-symlink `CLAUDE.md` to it via a launchd fswatch agent | feed item 2026-08-25 (https://x.com/iannuttall/status/2092341967606763711) | Out of scope | macOS-launchd-specific personal machine automation; dev-hooks' own `CLAUDE.md` files are project instructions maintained directly, not synced from an `AGENTS.md` counterpart. |
| Give an agent read-only access to Honeycomb, Stripe, and a DB, and let it compose tools via code to spot fraud patterns | feed item 2026-08-26 (https://x.com/thdxr/status/2092605540895506684) | Out of scope | Personal ops-automation tool composition; no dev-workflow hook surface. |
| Use Codex automations (not just cron-prompts) for recurring work where the goal repeats but steps vary | feed item 2026-08-26 (https://x.com/gabrielchua/status/2092638166071292052) | Out of scope | Codex-specific product feature from a different vendor. |
| Use ChatGPT/Grok's secure password/API-key entry flow so credentials go to a sandbox, not the model | feed item 2026-08-26 (https://x.com/altryne/status/2092656649882447958) | Out of scope | Different vendor's product feature; no Claude Code equivalent to adopt. |
| GLM-5.3's `/btw` command for parallel evaluation tracks | feed item 2026-08-27 (https://x.com/ivanfioravanti/status/2092853117452759441) | Out of scope | GLM-specific product feature. |
| Gemini video prompting tags (`<FIRST_FRAME>`, `<IMAGE_REF_0>`) | feed item 2026-08-27 (https://x.com/_philschmid/status/2093012878211072183) | Out of scope | Video-generation prompting technique; unrelated to a coding-workflow plugin. |
| For long agent tasks, have the model author an independent, executable completion standard upfront, rather than relying on self-validation | feed item 2026-08-27 (https://x.com/alvinsng/status/2093079488716480541) | Deferred | Distinct from existing self-verification coverage (`but-for-real`, `verify-work.sh` check *after* the fact) and from `agent-brief` (which specs a brief for a *dispatched* subagent, not a solo agent's own upfront done-criteria). Interesting but no concrete hook trigger yet — revisit if a Stop-hook-shaped way to check work against a pre-declared standard emerges. |
| Run Peter Yang's `/no-ai-slop` skill in reverse to intentionally generate maximally sloppy AI text | feed item 2026-08-27 (https://x.com/petergyang/status/2093132262602920002) | Out of scope | Joke/novelty use of another author's skill; not a workflow improvement. |
| Multi-Gmail-account support in ChatGPT plugins | feed item 2026-08-27 (https://x.com/gabrielchua/status/2093244887739367718) | Out of scope | ChatGPT-specific product feature; no Claude Code equivalent. |
| Give a chatbot a SaaS tool's API docs plus an API key to control that tool conversationally | feed item 2026-08-28 (https://x.com/iannuttall/status/2093256242009366715) | Out of scope | Generic integration pattern with no concrete dev-workflow hook/skill surface. |
| In Claude Code desktop app, `/resume` picks up any CLI-started session with full context | feed item 2026-08-28 (https://x.com/ClaudeDevs/status/2093368017304371503) | Out of scope | Product-feature usage tip, not a hook/skill gap; nothing to build. |
| Custom sidebar sections in ChatGPT/Codex desktop | feed item 2026-08-28 (https://x.com/Dimillian/status/2093433378859049055) | Out of scope | ChatGPT/Codex-specific product feature. |
| Connect multiple Gmail accounts to ChatGPT plugins | feed item 2026-08-28 (https://x.com/romainhuet/status/2093450846499655755) | Duplicate | Same as the "multi-Gmail-account" row above (same day, same territory, different author). |
| "Copy as Markdown" in Codex/ChatGPT desktop app | feed item 2026-08-29 (https://x.com/gabrielchua/status/2093499211530817638) | Out of scope | ChatGPT/Codex-specific product feature. |

---

## 2026-08-25 (Run 23)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 22's cutoff (`113aa47`): 27 commits through `9b7e394` (2026-08-23 to 2026-08-25).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-08-21 (after Run 22's 2026-08-21 13:19Z cutoff) through 2026-08-25 (19 items; feed's `lastBuildDate` is 2026-08-25T13:19Z, so this is a complete window).

PRs opened this run: none.

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Continued tuning of the Codex/"Luna" GitHub Actions dependency-factory bot: network access fix, patch hardening, timing, release-note sourcing | dotfiles commits `2f3c9f6`, `856e4ad`, `7bde408`, `528e679`, `b07da8d` (Aug 23–24) | Out of scope | Same territory as Run 22's rejection — Nate's personal Codex/Copilot GitHub Actions workflow for a different vendor's coding agent; no portable surface for a Claude Code plugin, and `dependency-upgrade`'s existing "don't auto-run from a hook" guardrail still applies. |
| Bump `cloc` mise backend to a version-templated `asset_pattern` and raise npm `fetch-retries` from 0 to 1 | dotfiles commit `b47019c` ("Make mise bootstrap more resilient", Aug 24) | Out of scope | Tuning of Nate's own `mise.lock`/`.npmrc` tool pins; dev-hooks' `dev-env-setup` standard doesn't manage a `cloc` mise backend, and a single retry bump isn't a generalizable pattern. |
| Update pinned development dependency versions | dotfiles commit `15fe4f6` (Aug 24) | Out of scope | Routine version bump in Nate's own lockfile; no generalizable change. |
| Remove unused developer CLIs from the machine | dotfiles commit `d9b21ea` (Aug 24) | Out of scope | Personal machine cleanup; no dev-workflow hook surface. |
| Add an interactive Pi `dotf` runner and scope it to the current project | dotfiles commits `bf89821`, `1823784` (Aug 24) | Out of scope | Same territory as prior Pi-personal-agent rejections (Runs 3–4); dev-hooks has no `dotf`-style runner or Pi agent equivalent. |
| Enable Touch ID for `sudo` | dotfiles commit `f2354ed` (Aug 24) | Out of scope | Personal macOS system configuration; no bearing on a Claude Code plugin. |
| Add a "BB" skill-sync task, then revert it in the same window | dotfiles commits `31d1585`, `bf83180` (Aug 24) | Out of scope | Net-zero on Nate's own repo (added and reverted within hours); syncs a personal tool ("BB") this repo has no equivalent of. |
| Fix Spotlight battery convergence and manage local config drift | dotfiles commit `6470389` (Aug 24) | Out of scope | Personal macOS configuration-management fix; no dev-workflow hook surface. |
| Remove immutable file protections from dotfiles-managed files | dotfiles commit `fe9308a` (Aug 24) | Out of scope | Personal macOS `chflags`-style file-protection change; no equivalent mechanism here. |
| Add a nonblocking "dotfiles needs a run" notice via a fish prompt hook that background-fetches a ref and compares SHAs | dotfiles commit `e6c8ff5` (Aug 24) | Out of scope | Fish-shell- and `dotf`-runner-specific, same territory as Run 4's "reinstall stale dotfiles hk hook" rejection — dev-hooks isn't a dotfiles runner and has no equivalent background-update-check surface. |
| Update `print-label` tool to 0.3.0 | dotfiles commit `9036434` (Aug 24) | Out of scope | Personal label-printer CLI version bump; no relevance. |
| Migrate the `try` launcher to a native, absolute-path release binary and remove the stale shim | dotfiles commits `11152ba`, `3dc647c`, `e6f432a` (Aug 24) | Out of scope | Personal CLI-tool packaging migration (`try`); no dev-workflow hook surface. |
| Simplify OmniWM keyboard shortcuts and configure per-monitor widths | dotfiles commits `012031e`, `e282b1c` (Aug 24) | Out of scope | Personal macOS window-manager configuration, same territory as Run 22's AeroSpace→OmniWM rejection. |
| Drop a stale non-APT installer reference from the dotfiles' own Ubuntu install guide | dotfiles commit `1f6c5ca` (Aug 24) | Out of scope | Specific to Nate's dotfiles install docs; `install.sh`/coding-onboarding's own installer doesn't share this reference. |
| For coding agents, try the "medium" reasoning tier instead of high/max for faster, cleaner completions | feed item 2026-08-21 (https://x.com/championswimmer/status/2090875404374655126) | Rejected | Same territory as Run 2's "~50% of queries need no reasoning" rejection — model/reasoning-tier selection is user-controlled Claude Code config, not a hook/skill surface. |
| `/eli5` prompt: explain a topic as an HTML artifact with big pictures and few words | feed item 2026-08-21 (https://x.com/trq212/status/2090884854590382515) | Out of scope | Personal-learning prompting pattern, same territory as Run 2's `/teach` rejection; no dev-workflow hook surface. |
| Have Claude/agent record an end-to-end demo video of an app for App Store Connect submission | feed item 2026-08-21 (https://x.com/kr0der/status/2090930449602564300) | Out of scope | iOS App Store submission workflow is too platform-specific to generalize into this plugin. |
| For hands-off agent runs: set up remote control, cap features at 1–2k LOC with forced refactors, and have the agent record a video proving completion | feed item 2026-08-22 (https://x.com/0xSero/status/2091069853805195322) | Deferred | The "video proof of completion" half overlaps with the still-unmerged `pr-screenshots` skill's evidence-for-review concept (dev-hooks PR #22); worth revisiting as a distinct "recorded walkthrough" mode once that skill lands, but not implementing on top of an unreviewed PR now. The LOC-capping/forced-refactor half is agent-scoping methodology with no concrete hook trigger. |
| Use the free "Error Discovery" skill (`ai-evals-course/error-discovery-skill`) to turn real AI failures into reusable evals | feed item 2026-08-22 (https://x.com/petergyang/status/2091159638704378199) | Out of scope | Checked the source repo directly: it's a 7-skill toolkit (audit, error-discovery, synthetic data, judge-prompt writing, RAG eval, annotation UI) for teams building evals for *their own* AI product features — a different vertical from dev-hooks' coding-agent-workflow hooks/skills, not a coding-workflow gap. |
| Skip ELI5; ask the LLM to explain a topic by drawing on things you already know | feed item 2026-08-22 (https://x.com/emollick/status/2091182096605696341) | Out of scope | Same personal-learning-prompting territory as the `/eli5` row above; no hook surface. |
| Have Codex/Claude Code auto-fill forms from your email inbox for low-risk admin tasks | feed item 2026-08-22 (https://x.com/emollick/status/2091207070951395337) | Out of scope | Personal admin-task automation, same territory as prior "Marie Kondo bot"/ops-task rejections (Run 22). |
| Point Claude/Codex at `~/.claude`, `~/.codex` etc. to generate token-usage heatmaps and per-repo attention charts | feed item 2026-08-22 (https://x.com/0xSero/status/2091300022423887986) | Deferred | Verified this is a crowded space — several standalone tools already do exactly this (`token-dashboard`, `tokenmeter`, `claude-token-tracker`, `vscode-claude-status`). dev-hooks' own observability need (which hooks fire, how often) is already served by `DEV_HOOKS_FIRE_LOG`/`hook-fires.jsonl` plus `weekly-automation-review`'s Retire pass; a session-cost dashboard is a different, already-well-served concern. Revisit only if a concrete gap in the existing fire-log tooling shows up. |
| Audit third-party Google account access via `myaccount.google.com/permissions`, driving the browser with Codex/Claude Code | feed item 2026-08-23 (https://x.com/petergyang/status/2091331251211059468) | Out of scope | Personal security-hygiene task; no dev-workflow hook surface. |
| Build evals by reviewing real outputs yourself and having agents group/distill your feedback into rubric criteria (not invent it) | feed item 2026-08-23 (https://x.com/petergyang/status/2091529690041491820) | Out of scope | Eval-authoring methodology tip with no concrete hook/skill surface; same territory as prior methodology-tip rejections (Run 4). |
| Treat negative AI-capability research claims skeptically; positive threshold-crossing findings hold up better | feed item 2026-08-23 (https://x.com/emollick/status/2091562657623265727) | Out of scope | Research-citation methodology; no dev-workflow surface. |
| Stack $20 plans across Cursor, Codex, Claude, and Gemini for better coverage than one $100 plan | feed item 2026-08-23 (https://x.com/championswimmer/status/2091573886186058097) | Out of scope | Personal tool/cost-selection preference; not a repo-level surface. |
| For AI evals, use Claude for top-down criteria from the task spec but write bottom-up criteria yourself from sample outputs | feed item 2026-08-23 (https://x.com/petergyang/status/2091586298779955512) | Duplicate | Same eval-authoring methodology as the "Build evals by reviewing real outputs yourself" row above (same author, same day). |
| Boost agent accuracy by sampling ~5 responses and having the same LLM rank them to pick a winner | feed item 2026-08-24 (https://x.com/Saboo_Shubham_/status/2091713863368802322) | Duplicate | Self-consistency/best-of-N verification, already covered by `[[board]]`'s panel critique and `verify-work.sh`'s independent verification — same territory as Run 4's and Run 21's self-verification/pushback rejections. |
| Point AI agents at irregular, draining one-off tasks (medical bills, credit disputes, tedious forms) instead of only recurring automations | feed item 2026-08-24 (https://x.com/emollick/status/2091893964311855222) | Out of scope | Personal task-automation pattern; no dev-workflow hook surface. |
| Use Codex/coding agents to parse large arXiv corpora (e.g. 500K papers) for meta-research questions | feed item 2026-08-24 (https://x.com/xeophon/status/2091901827704877492) | Out of scope | Academic research methodology, same territory as Run 4's arXiv-dataset rejection. |
| Try routine tasks on smaller/faster models (Gemini Flash, DeepSeek, Qwen) before defaulting to a frontier model | feed item 2026-08-24 (https://x.com/intellectronica/status/2091945643325710733) | Rejected | Model-selection tip, user-controlled via Claude Code config; same territory as Run 2's reasoning-budget rejection. |
| Heavy AI use in applications/papers is detectable via rhyming ideas across submissions — edit for original substance, not just language | feed item 2026-08-24 (https://x.com/emollick/status/2091947166545674368) | Out of scope | Different axis from the `writing` plugin's `humanizer` skill (which addresses AI-sounding phrasing, not idea-level originality/detection); no concrete hook or skill surface for the latter. |
| Design loop: use GPT image for mockups, force shadcn, delegate to Opus as UI expert and Codex for adversarial review, run in a long loop against a reference | feed item 2026-08-25 (https://x.com/boringmarketer/status/2092224218381316533) | Out of scope | Specific external-tool design pipeline (GPT-image + shadcn + a different vendor's model); no Claude Code plugin surface to generalize into. |

---

## 2026-08-21 (Run 22)

Sources scanned:
- `nateberkopec/dotfiles` — commits since Run 20/21's cutoff (`5d5ca95`): 14 commits through `113aa47` (2026-08-20 to 2026-08-21).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-08-17 (after Run 21's 2026-08-16 cutoff) through 2026-08-21 (20 items; feed's `lastBuildDate` is 2026-08-21T13:19Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#29 feat(dev-hooks): dependency-upgrade major pass checks for security advisories](https://github.com/mickzijdel/dev-hooks/pull/29)

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Lock-driven "dependency software factory": scheduled GitHub Actions workflow where an AI agent opens one PR per run for all eligible dependency updates, description always leads with security impact per candidate ("relevant CVEs/advisories, or explicitly none found"), supports snooze via PR comments | dotfiles commit `1c95511` ("Add lock-driven dependency software factory", Aug 21) | **Implement** (partial) | dev-hooks PR #29 opened, but scoped narrowly: `dependency-upgrade`'s major pass already `WebFetch`es changelogs, so it now also states the security-advisory status explicitly (found or "none found") rather than adopting the full scheduled-Actions-bot mechanism, which is specific to Nate's personal machine (Bundler/npm/Pi locks, Homebrew, VS Code extensions, macOS releases) and conflicts with `dependency-upgrade`'s existing "don't auto-run from a hook, this writes commit-tracked changes" guardrail. |
| Codex/Copilot model tuning for the dependency-factory workflow: which model runs the batch, threat-detection model choice, retrying failed updates instead of dropping them | dotfiles commits `28a8918`, `6c63417`, `c2e8e3e`, `8249ed7`, `113aa47` (Aug 21) | Out of scope | Follow-on tuning of the same GitHub Actions + Codex/Copilot workflow above; model-selection config for a different vendor's coding agent, no portable surface for a Claude Code plugin. |
| Let `mise` continue instead of failing hard when its own self-update step errors | dotfiles commit `4bf91f9` ("Continue when mise self-update fails", Aug 20) | Out of scope | Downstream of Run 20's "let mise self-manage and self-update" rejection — dev-hooks' `dev-env-setup` standard doesn't have an equivalent personal-machine mise-binary self-updater to extend. |
| Sync Matt Pocock skills with upstream: `grill-me` phrasing tweak ("Call the Skill tool with grilling" vs "Run a `/grilling` session"), new `domain-modeling` skill with `ADR-FORMAT.md`/`CONTEXT-FORMAT.md`, and `agents/openai.yaml` interop files added to each skill | dotfiles commit `a044644` (Aug 20) | Duplicate | dev-hooks already vendors and has further adapted both: `grill` merges three upstream `grill-me`/`grilling`/`grill-with-docs` skills with its own trigger description, and `domain-modeling` already splits ADR-recording out into its own `[[adr]]` skill rather than folding `ADR-FORMAT.md` inline. The new `agents/openai.yaml` per-skill files are an OpenAI-agent-interop convention with no Claude Code equivalent. |
| Remove the `humanizer` skill | dotfiles commit `d34a785` (Aug 20) | Out of scope | dev-hooks' `writing` plugin has its own independently-authored `humanizer` skill, never vendored from or attributed to Nate's dotfiles; no shared code path for this removal to inform. |
| Sync Anthropic `webapp-testing` skill's LICENSE copyright line | dotfiles commit `182d01a` (Aug 20) | Out of scope | dev-hooks doesn't vendor a `webapp-testing` skill. |
| Replace AeroSpace with a mise-managed OmniWM window manager; restore pre-migration OmniWM settings and hotkeys | dotfiles commits `ce42ded`, `3cace33`, `fddf431` (Aug 21) | Out of scope | Personal macOS window-manager configuration; no dev-workflow hook surface. |
| Read the Exa API key from an environment variable instead of hardcoding it in Pi's web-providers config | dotfiles commit `ce537ca` (Aug 21) | Out of scope | Same territory as Run 2's Exa/Parallel web-provider rejection — Nate's personal Pi home-automation agent config, not a Claude Code plugin surface. |
| Log all AI-analysis prompts and run multiverse-style variations to test robustness, treating prompts like code/data | feed item 2026-08-17 (https://x.com/emollick/status/2089351996016918825) | Out of scope | Data-analysis/research methodology; no dev-workflow hook or skill surface. |
| Riley Brown's content workflow: pull transcripts/hooks from top videos with Codex, remix thumbnails via Paper, make the video before packaging title/thumbnail | feed item 2026-08-17 (https://x.com/petergyang/status/2089355318514049473) | Out of scope | Content-creator workflow; no dev-workflow surface. |
| Don't hand-edit AI skill files — when the agent underperforms, tell it to update its own skill, then test the change in a fresh chat and judge by outcomes | feed item 2026-08-17 (https://x.com/petergyang/status/2089385622402445791) | Deferred | Reasonable authoring workflow, but CLAUDE.md's existing "Authoring skills" checklist already governs how skills here get written/edited; a "test in a fresh session, judge by outcome" line could be added there, but it's a process reminder rather than a concrete gap, and no hook can enforce it. Revisit if skill-authoring drift becomes a recurring problem worth a checklist addition. |
| Verify AI outputs by opening a fresh chat window, ideally a different model or platform, to catch errors the original context missed | feed item 2026-08-17 (https://x.com/chasing_next/status/2089425302707736988) | Rejected | Usage-pattern tip with no hook trigger — same territory as prior "fresh agent" rejections; `verify-work.sh` and `[[board]]` already cover independent-perspective verification inside this plugin's actual surface. |
| Autonomous weekly CRO loop via MCP: pull traffic, check A/B statistical power, post one decision to Slack, gate ship on human confirmation | feed item 2026-08-18 (https://x.com/amirmxt/status/2089529537218437368) | Out of scope | Marketing/CRO-specific automation requiring analytics + Slack SaaS integration; no dev-workflow surface. |
| "Marie Kondo" bot: audit email/Drive/paid subscriptions and propose a top-10 cleanup list per category, approval required before acting | feed item 2026-08-18 (https://x.com/petergyang/status/2089724101070086482) | Out of scope | Personal digital-declutter task; no dev-workflow surface. |
| In agent-generated outline docs, include `/show-me`-style file trees and diagrams per phase so plans are reviewable at a glance | feed item 2026-08-18 (https://x.com/dexhorthy/status/2089759040352272393) | Out of scope | Planning-methodology tip, same territory as prior "detailed specs"/"visual HTML plans" rejections (Run 3); no concrete hook or skill surface beyond what `[[agent-brief]]`/`[[grill]]` already offer. |
| Curated, expert-authored "anti-slop" agent skills that lint AI-generated code for framework-specific mistakes | feed item 2026-08-18 (https://x.com/kr0der/status/2089842028385534184) | Deferred | No specific repo or skill named to evaluate or vendor from; the underlying goal (catching framework-specific slop) is already served here by stack-specific skills (`rails-audit`, `repo-review`'s code-smells reference). Revisit if a concrete, licensable skill set is named. |
| Add a Claude/Codex hook that writes a session checkpoint (what shipped, proof, open items) for daily/weekly worklog reports | feed item 2026-08-18 (https://x.com/cathrynlavery/status/2089856611926085946) | Duplicate | `change-summary-reminder.sh` already nudges a plain-language per-file "what changed" account at Stop; persisting that to a cross-session worklog file would be new, but overlaps enough with the existing verbalize-before-stopping pattern (plus `memory-reminder`/`plan-reminder`'s own state files) that it isn't a clean gap. Revisit if a concrete "durable worklog" need shows up independent of this. |
| Set a weekly automation to scrape a coding agent's own "what's new"/changelog page and ask it which new features apply to your work | feed item 2026-08-19 (https://x.com/gabrielchua/status/2089961627940700230) | Deferred | Interesting extension of `commit-digest`'s own model (tracked repos + feeds) to the coding agent's own release notes as a source — own-idea territory. Not implemented this run to keep the PR scoped; revisit as a `commit-digest` source-type addition (a "changelog" entry alongside `COMMIT_DIGEST_REPOS`/`COMMIT_DIGEST_FEEDS`) if it recurs. |
| Concrete list of ops tasks to offload to a browser-agent: closing books, inbox/LinkedIn triage, security questionnaires, vendor research, cancellations | feed item 2026-08-19 (https://x.com/clairevo/status/2090147110201291006) | Out of scope | Personal/ops task automation; no dev-workflow surface. |
| ChatGPT can now read, draft, and send iMessages, and answer questions about who you talk to most or what you forgot to follow up on | feed item 2026-08-20 (https://x.com/romainhuet/status/2090587684272021760) | Out of scope | ChatGPT-iOS-specific feature; no equivalent surface. |
| Use a lead coding agent to spawn specialized sub-agents (backend, auth, PRs) that coordinate with each other while you review threads | feed item 2026-08-20 (https://x.com/RayFernando1337/status/2090588423350616494) | Duplicate | This is the platform's native `Task`/`Workflow` multi-agent orchestration, already available; no dev-hooks/skill gap. |
| When an API/MCP integration hits rate limits, have your coding agent log into the service via Chrome and drive the web UI to run reports instead | feed item 2026-08-21 (https://x.com/iannuttall/status/2090775675724869964) | Out of scope | Per-service browser-automation fallback with no generalizable hook surface; would need bespoke handling per rate-limited integration. |
| Add a manager-agent loop that pushes back on worker agents ("are you sure? try again") to squeeze better output out of them | feed item 2026-08-20 (https://x.com/petergyang/status/2090564541499498919) | Duplicate | `[[board]]`'s adversarial-critique panel and `verify-work.sh`'s independent verification already cover pushback-before-accepting; same territory as the prior "reduce sycophancy with a fresh evaluator" rejections. |
| Set up recurring bots to email daily analytics digests, weekly Search Console reports, and daily outreach prospect lists per channel | feed item 2026-08-20 (https://x.com/kr0der/status/2090545415473246560) | Out of scope | Same Search Console/analytics-SaaS territory as Run 21's rejection; requires credentialed external integrations outside this plugin's dependency-free hook philosophy. |
| Claude Code's auto-mode routing rules can be configured in plain English via a separate classifier model | feed item 2026-08-20 (https://x.com/bcherny/status/2090323068627677200) | Out of scope | Native Claude Code platform configuration, not a dev-hooks gap. |
| Set Claude Code's output style to Concise (via `/config` or `settings.json`) so it leads with the result and skips filler | feed items 2026-08-20 (https://x.com/bcherny/status/2090301021499388254, https://x.com/ClaudeDevs/status/2090245922685063634) | Rejected | User-level output-style preference, not a repo-level hook/skill surface; same territory as prior usage/config-tip rejections. |
| To build reusable Claude Skills, just ask Claude to create one — it iterates with tests and feedback | feed item 2026-08-20 (https://x.com/emollick/status/2090293321142874168) | Duplicate | This is exactly the platform's `skill-creator` skill (create, edit, and eval skills interactively); no gap. |

---

## 2026-08-17 (Run 21)

Sources scanned:
- `nateberkopec/dotfiles` — no new commits since Run 20's cutoff (`5d5ca95`); HEAD is still `5d5ca95`.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-08-13 (after Run 20's 13:30Z cutoff) through 2026-08-16 (20 items not already logged in Run 20; feed's `lastBuildDate` is 2026-08-17T13:17Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#28 feat(dev-hooks): flag hidden Unicode-steganography prompt injection on Read](https://github.com/mickzijdel/dev-hooks/pull/28)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Beware hidden prompt-injection text (e.g. white 3pt font) in documents fed to LLMs — inspect untrusted files before summarizing | feed item 2026-08-14 (https://x.com/itsolelehmann/status/2088364714699190574) | **Implement** | dev-hooks PR #28 opened — but scoped to a reliable signal rather than the tip's own CSS-visibility heuristic: a new `PostToolUse(Read)` hook flags Unicode Tag characters (`U+E0000`-`U+E007F`, the "ASCII smuggling" range) and long zero-width-character runs, both of which have no legitimate use in real documents. Skipped the `font-size:0`/color-on-color detection the tip described — that needs style computation raw-byte scanning can't do reliably, and would false-positive on legitimate hidden UI markup. |
| Set up a dedicated Slack channel where Claude runs daily maintenance routines (crash-fuzz, dedupe, dead-code, etc.) that open PRs for human review | feed item 2026-08-13 (https://x.com/bcherny/status/2088014489438621990) | Duplicate | Same recurring-maintenance-PR pattern as `commit-digest` (external repos) and `weekly-automation-review` (local repo); the "crash-fuzz" specific isn't covered, but it needs a project-specific fuzzer setup, not a portable hook. Same territory as prior "portfolio of recurring AI loops" rejections (Run 2). |
| Concrete list of 10 AI automations for a local business: call analysis, ad attribution, bookkeeping, SOPs with screenshots, daily insight reports, and more | feed item 2026-08-13 (https://x.com/boringmarketer/status/2087917170101567579) | Out of scope | Local-business/marketing automation ideas; no dev-workflow surface. |
| Delegate tedious reimbursement claims to ChatGPT: pull receipts/info from Gmail and Photos, then fill and submit the form | feed item 2026-08-14 (https://x.com/intellectronica/status/2088158551256522810) | Out of scope | Personal admin task; no dev-workflow surface. |
| Use overnight autoresearch loops (e.g. `/goal`/`/loop`) to build a structured wiki of contacts/resources while you sleep | feed item 2026-08-14 (https://x.com/0xSero/status/2088217374566547912) | Out of scope | Personal research-automation use case; the `/loop` mechanism itself is already a native platform capability, not a dev-hooks gap. |
| Schedule headless agents (`codex exec`, `claude -p`) as cron-like tasks on macOS to run research/scripts/data updates unattended | feed item 2026-08-14 (https://x.com/iannuttall/status/2088238061435908522) | Duplicate | `commit-digest` and `weekly-automation-review` already demonstrate this exact pattern (a recurring remote agent via `CronCreate`); no new surface. |
| For LLM classification tasks, use a model cascade: label ~500 records with a big model, route easy cases to a cheap model via a confidence threshold | feed item 2026-08-14 (https://x.com/HamelHusain/status/2088316719601447163) | Out of scope | ML/data-labeling technique; no dev-workflow hook or skill surface. |
| Set up scheduled AI bots to monitor Search Console weekly for trends/new query ideas and to auto-triage Sentry errors into PRs | feed item 2026-08-14 (https://x.com/kr0der/status/2088324830252920956) | Out of scope | Both halves need external SaaS integration (Search Console API, Sentry API) with credential management — outside the dependency-free hook philosophy this plugin follows. Revisit only if a lightweight, credential-free Sentry webhook pattern emerges. |
| In the ChatGPT iOS app, use Work mode for searching docs/Slack/analytics/logs and Remote mode for code execution against your actual computer | feed item 2026-08-14 (https://x.com/Dimillian/status/2088330743130779700) | Out of scope | ChatGPT-iOS-specific UI feature. |
| In Claude Code, run `/compact` before stepping away so the summary uses your still-cached prompt instead of paying to re-summarize later | feed item 2026-08-15 (https://x.com/Saboo_Shubham_/status/2088611763533344845) | Rejected | Usage/cost tip with no hook trigger — a hook can't detect "you're about to step away" (same reasoning as prior "queue steering messages" rejection, Run 2). |
| For YouTube thumbnails, use Codex to scrape 100 top-performing thumbnails in your niche, then mix/match with your own photos | feed item 2026-08-15 (https://x.com/petergyang/status/2088626815166464507) | Out of scope | Content-creator workflow; no dev-workflow surface. |
| Use Hermes to record a browser action once and generate a reusable static API for your agent to call | feed item 2026-08-15 (https://x.com/Saboo_Shubham_/status/2088687210900115712) | Out of scope | Third-party standalone tool (Hermes); not a dev-hooks gap, same territory as the prior `/human-review` rejection (Run 19). |
| Set up a weekly Grok/agent bot to scan Search Console and suggest new content/pages/metadata to update | feed item 2026-08-15 (https://x.com/kr0der/status/2088702967994356089) | Out of scope | SEO/content-marketing automation; same territory as the Search Console half of the `kr0der` row above. |
| Use a browser-control agent (e.g. opencode) to automate tedious web tasks like filing airline seat-upgrade reimbursements | feed item 2026-08-15 (https://x.com/thdxr/status/2088732993842016386) | Out of scope | Personal task automation; no dev-workflow surface. |
| To move work between remote and local Codex agents, ask the remote agent for a handoff prompt (or a GitHub repo) to resume locally | feed item 2026-08-16 (https://x.com/Dimillian/status/2088909914399707490) | Duplicate | Same shared-coordination goal as the existing `agent-handoff` skill's `plan.md` protocol (dev-hooks PR #8), already logged as duplicate for near-identical suggestions in Runs 19/20. |
| Add a hook script that auto-replies "tldr" when your coding agent's response exceeds 3 paragraphs, to curb verbose agent-speak | feed item 2026-08-16 (https://x.com/iannuttall/status/2088992974680084630) | Rejected | No reliable programmatic signal separates justified length (a security review, a migration plan) from padding — a length-only trigger risks truncating exactly the responses that need the detail. Response tone/length is already governed by system-level instructions, not something this plugin's hooks reach into. |
| Use Codex `/side` chat with a visualise skill to spin up an ad-hoc SQLite browser instead of installing a dedicated DB tool | feed item 2026-08-16 (https://x.com/Dimillian/status/2089037692751274188) | Out of scope | Codex-specific UI feature. |
| Audit a codebase by having a strong orchestrator inventory subsystems and dispatch fresh read-only sub-agents per area | feed item 2026-08-16 (https://x.com/addyosmani/status/2089061734825017354) | Duplicate | This is exactly the platform's own "Understand" workflow pattern (parallel readers over subsystems → structured map, available via the `Workflow` tool); no dev-hooks/skill gap. |
| Walk and talk ideas into Wispr Flow for 10 min, then ask AI for an Excalidraw diagram to get 80% of a usable draft | feed item 2026-08-16 (https://x.com/petergyang/status/2089068517979283639) | Out of scope | Personal ideation/note-taking workflow; no dev-workflow surface. |
| Have Codex drive your Chrome to export X bookmarks (or any siloed data) to a local file, then surface highlights | feed item 2026-08-16 (https://x.com/emollick/status/2089100618648404216) | Out of scope | Personal browser-automation task; no dev-workflow surface. |

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

---

## 2026-08-13 (Run 20)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-08-07 (Run 19's cutoff, `98afa49`): 6 commits through `5d5ca95`.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-08-09 (after the Run 19 cutoff, 13:21Z) through 2026-08-13 (19 items not already logged in Run 19; feed's `lastBuildDate` is 2026-08-13T13:30Z, so this is a complete window).

PRs opened this run:
- dev-hooks [#26 feat(thinking-tools): add wait-what skill](https://github.com/mickzijdel/dev-hooks/pull/26)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add Matt Pocock's `wait-what` skill: manually re-pitch the last message in plain, ASD-STE100-style English | dotfiles commit `0fb276e` ("Add Matt Pocock's wait-what skill", Aug 10) | **Implement** | dev-hooks PR #26 opened. Direct extension of the existing pattern (`grill`, `domain-modeling`, `codebase-design` already vendored from `mattpocock/skills` with per-skill `license:`/`source:` attribution); `disable-model-invocation: true` carried over since re-pitching only makes sense on explicit ask. |
| Let `mise` self-manage/self-update its own binary with a 3-day release-age cooldown, via a new `bin/dotf` helper | dotfiles commit `5d5ca95` ("Let mise self-manage and self-update", Aug 10) | Out of scope | Part of Nate's personal machine-bootstrap runner (`bin/dotf`/`bin/bootstrap`); dev-hooks' `dev-env-setup` standard governs *project* mise config (tool versions, cooldown on `mise upgrade`), not a personal-machine mise-binary installer/updater. No equivalent runner exists here to extend. |
| Set `AUBE_DISABLE_TARBALL_STREAM=1` for CI download resilience | dotfiles commit `ae6ca12` (Aug 10) | Deferred | Downstream of the standing `aube` deferral (Runs 3/13 etc.) — dev-hooks hasn't adopted aube, so this CI env var has nothing to attach to. Revisit alongside the aube decision if it's ever reopened. |
| Filter woodblock wallpaper selection to museum accounts, move selection logic to Ruby | dotfiles commit `373596a` (Aug 10) | Out of scope | Personal macOS wallpaper-rotation tool; no dev-workflow surface. |
| Configure Pi subagent (`oracle`/`advisor`/`worker`) thinking levels | dotfiles commit `ca1ef78` (Aug 10) | Out of scope | Nate's personal `pi`-agent config; same territory as prior Pi-tooling rejections (Runs 3/13/14/16–19). |
| Add conversation-aware terminal titles as a Pi agent extension | dotfiles commit `ef578c4` (Aug 10) | Out of scope | Pi-agent-specific TypeScript extension; no Claude Code equivalent surface. |
| Cut Claude/Codex token costs ~95% with an Agents.md "delegate-wave" skill routing read/discovery/edit work to a cheaper local model via `pi` | feed item 2026-08-13 (https://x.com/0xSero/status/2087844279624323159) | Out of scope | The routing mechanism is `pi`-specific (local-model delegation); Claude Code's equivalent — subagent model overrides (`Agent`/`Task` tools' `model` param, the built-in `Explore` agent for read/discovery work) — already exists natively and needs no new skill to unlock. |
| Give multiple agents a shared notes/memory store to "check the notes and pick up where we left off" across sessions/models | feed item 2026-08-13 (https://x.com/iannuttall/status/2087825738342998239) | Duplicate | Same shared-coordination goal as the existing `agent-handoff` skill's `plan.md` protocol (dev-hooks PR #8). |
| Name Claude Code sessions (`claude --name backend`) so parallel agents can DM each other | feed item 2026-08-13 (https://x.com/bcherny/status/2087752313700319456) | Out of scope | Built-in Claude Code platform capability, not a hook/skill gap — same category as Run 19's `ClaudeDevs` agent-messaging entry. |
| Hamel Husain's condensed notes from 13 AI engineering sessions (retrieval, evals, post-training) | feed item 2026-08-12 (https://x.com/HamelHusain/status/2087679097468334120) | Out of scope | External reading-list content aggregator; no dev-workflow hook/skill surface. |
| Add a global AGENTS.md instruction so the coding agent auto-moves its session into any git worktree it creates | feed item 2026-08-12 (https://x.com/thdxr/status/2087649518498062656) | Duplicate | This session's own toolset already ships `EnterWorktree`/`ExitWorktree` as first-class Claude Code tools; no CLAUDE.md workaround needed. |
| OpenCode: prefix side-requests with "in the background do…" to spin up a subagent | feed item 2026-08-11 (https://x.com/thdxr/status/2087348700624412836) | Out of scope | OpenCode-specific UI convention; no Claude Code equivalent (same as prior OpenCode rejections). |
| Catch modern LLM bugs via adversarial code review, e.g. Claude's `/code-review` | feed item 2026-08-11 (https://x.com/bcherny/status/2087284684103537011) | Out of scope | References the user's own `/code-review`-family tooling, which prior runs have treated as out of this marketplace's scope. |
| Diagram Design skill for Claude Code: 29 editorial diagram types as self-contained HTML+SVG | feed item 2026-08-11 (https://x.com/cathrynlavery/status/2087277922658955564) | Duplicate | Already covered by the platform's own `artifact-diagramming` skill; not a dev-hooks gap. |
| Schedule recurring reports (funnel, support summary, sprint review) directly into Slack | feed item 2026-08-11 (https://x.com/amirmxt/status/2087241281898520987) | Out of scope | Personal/product reporting automation; no dev-workflow hook surface. |
| Weighted 100-pt rubric to score local service business opportunities for AI-fed arbitrage ranking | feed item 2026-08-11 (https://x.com/boringmarketer/status/2087178571873693744) | Out of scope | Business/marketing methodology; no bearing on dev-workflow tooling. |
| Concrete Claude uses for non-engineers: proposal/onboarding pipeline, voice guide, inbox rebuild | feed item 2026-08-10 (https://x.com/clairevo/status/2086879791685476862) | Out of scope | Personal/business workflow examples, not a coding-onboarding gap (that plugin teaches non-coders to code, not general Claude usage). |
| Keep a portable `~/.agents` folder (`/skills`, `/commands`, `/scripts`, `/prompts`) so an AI workspace survives machine changes | feed item 2026-08-10 (https://x.com/cathrynlavery/status/2086876997339509030) | Out of scope | Personal dotfiles-organization pattern; dev-hooks already ships/distributes its skills via the marketplace + `install.sh`, so there's no analogous "sync my personal skills folder" gap here. |
| Periodically run `/doctor` (or ask Codex to audit) to prune unused skills, MCPs, and context bloat | feed item 2026-08-10 (https://x.com/addyosmani/status/2086871426653356066) | Duplicate | Same "automation is a one-way ratchet unless something also removes it" territory already encoded in `weekly-automation-review`'s Retire pass — that skill's scope is this repo's own hooks, `/doctor`'s is skills/MCPs generally, but the underlying discipline is already present. |
| Claude Code connectors (e.g. Supabase) bias every project's answers — disconnect unused ones | feed item 2026-08-10 (https://x.com/kr0der/status/2086829179199431000) | Rejected | Genuinely useful hygiene tip, but connector state is per-user/global Claude Code config, not something a repo-scoped hook can detect or act on. |
| Building agents that work: map the real workflow first, tools over prompt-stuffing, start with one job, strongest model until proven, convert failures to evals | feed item 2026-08-10 (https://x.com/petergyang/status/2086824976800436676) | Duplicate | Same territory as Run 19's identical `petergyang` entry (context-trimming, tools-to-fetch-context, few-core-use-cases). |
| Cloudflare Email Routing for unlimited free disposable aliases on a custom domain | feed item 2026-08-10 (https://x.com/kr0der/status/2086789409131884667) | Out of scope | Personal email-management trick; no dev-workflow surface. |
| Record family history interviews with Granola, compile into a physical keepsake book | feed item 2026-08-10 (https://x.com/petergyang/status/2086660536528420998) | Out of scope | Personal/family use case; no dev-workflow surface. |
| Wire an app's feedback form to a free Discord webhook with zero backend setup | feed item 2026-08-10 (https://x.com/kr0der/status/2086622312913322383) | Out of scope | Product-feature suggestion, not a dev-workflow hook/skill; same territory as prior "wire X into Y" product tips. |
| For voice prompting, don't bother speaking cleanly — models handle messy, rambling speech fine | feed item 2026-08-09 (https://x.com/thdxr/status/2086523544754593854) | Out of scope | Prompting/voice-input habit; no hook surface. |

No Rails-specific suggestions surfaced this run — nothing routed to `rails-toolkit`.

---

## 2026-08-09 (Run 19)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-08-05 (Run 18's cutoff, `167e11e`): 1 commit through `98afa49`.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-08-05 through 2026-08-09 (20 items not already logged in Run 18; feed's `lastBuildDate` is 2026-08-09T13:21Z, so this is a complete window).

PRs opened this run: none — every source this run evaluated as Out of scope, Duplicate, Rejected, or Deferred.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Count thinking and tool-call tokens (not just text deltas) in the `toksec` token-rate meter | dotfiles commit `98afa49` ("Count thinking and tool-call tokens in toksec", Aug 7) | Out of scope | Nate's personal TypeScript `pi`-agent extension for token-rate metering; dev-hooks has no equivalent tool/extension surface (same territory as prior Pi-tooling rejections in Runs 3/13/14/16–18). |
| Produce a detailed HTML report for code/PR reviews and point agents at specific sections to update as issues are fixed | feed item 2026-08-09 (https://x.com/ivanfioravanti/status/2086387010462191666) | Duplicate | Overlaps both the user's own `code-review`-family tooling (out of this marketplace's scope per this run's instructions) and the standalone `human-review` tool logged below — no gap for dev-hooks itself. |
| When an agent over-delegates to sub-agents and misses details, tell the top model to stop delegating and inspect the work itself | feed item 2026-08-09 (https://x.com/emollick/status/2086338988520927368) | Rejected | Prompting/oversight habit with no concrete hook trigger — "missed details" isn't something a hook can detect programmatically. |
| Codex desktop: press ⌘+⌘ from any app to invoke computer-use on the current screen | feed item 2026-08-08 (https://x.com/romainhuet/status/2086124616486187458) | Out of scope | Codex-desktop-specific UI shortcut; no Claude Code equivalent. |
| Use ChatGPT's `/visualize` to build interactive inline demos/prototypes in the response | feed item 2026-08-08 (https://x.com/maddiedreese/status/2086114954105827485) | Out of scope | ChatGPT-specific UI feature. |
| Build better agents by trimming context, giving them tools to fetch what they need, and nailing a few core use cases over broad coverage | feed item 2026-08-08 (https://x.com/petergyang/status/2086093833880895515) | Duplicate | Already the stated approach in this repo's own skill-authoring guidance (progressive disclosure via `references/*.md`, trigger-focused descriptions, no-op-per-sentence pruning) — no new surface to add. |
| Claude Code sessions can now message each other with summaries, handing off work without re-explaining context | feed item 2026-08-07 (https://x.com/ClaudeDevs/status/2085817074816070014) | Duplicate | Platform-capability note (the agent-to-agent messaging tool itself), not a dev-hooks gap; the existing `agent-handoff` skill (open PR #8) already covers the shared multi-session coordination goal via `plan.md`. |
| Deep research workflow: draft the prompt in Claude Code, run it in parallel across ChatGPT/Gemini/Claude/Perplexity, then synthesize | feed item 2026-08-07 (https://x.com/chasing_next/status/2085765660928569533) | Out of scope | Multi-provider personal research workflow; no hook surface. |
| ChatGPT mobile: long-press the send button to adjust reasoning effort per message | feed item 2026-08-07 (https://x.com/simonw/status/2085749476275450219) | Out of scope | ChatGPT-mobile-specific UI feature. |
| Put an explicit operating philosophy (e.g. "less is more", "settled is settled", "default to removing") in CLAUDE.md/AGENTS.md so agents follow team norms | feed item 2026-08-07 (https://x.com/cathrynlavery/status/2085730428053524849) | Deferred | Same territory as Run 3's "objectives + verification, not steps" entry — useful CLAUDE.md-writing guidance for `dev-env-setup`'s project-docs section, but no concrete hook surface and too thin alone for its own PR. Revisit together if the project-docs section gets a broader pass. |
| Run a second parallel chat with a reasoning model to interrogate its thinking trace and pivot on new leads | feed item 2026-08-07 (https://x.com/ivanfioravanti/status/2085728727380484417) | Out of scope | Prompting technique; no hook surface. |
| Add "report only in ASD-STE100 Simplified Technical English" to AGENTS.md/CLAUDE.md for clearer, less flowery output | feed item 2026-08-07 (https://x.com/kr0der/status/2085600601212408140) | Deferred | Same CLAUDE.md style-directive territory as the `cathrynlavery` row above; bundle the two if that project-docs section is ever revisited. |
| Comment `@codex security review` on a GitHub PR to have Codex analyze the diff for security issues | feed item 2026-08-07 (https://x.com/Dimillian/status/2085544985353748739) | Out of scope | Codex-bot-specific GitHub integration; dev-hooks' own `review-reminder.sh` + CI already cover local self-review, and this is a hosted product feature rather than a hook pattern. |
| Use ChatGPT's `/visualize` in a pinned thread to turn ongoing context into visual summaries | feed item 2026-08-06 (https://x.com/Dimillian/status/2085492396750524482) | Out of scope | Same ChatGPT-specific feature as the `maddiedreese` row above. |
| Use X/Twitter folders as a swipe file — save posts, feed them to AI as expert context on demand | feed item 2026-08-06 (https://x.com/chasing_next/status/2085434220533715101) | Out of scope | Personal research habit; no dev-workflow surface. |
| Chain a Codex heartbeat task to a ChatGPT Scheduled Task for free usage-limit push notifications at 20/5/1% | feed item 2026-08-06 (https://x.com/maddiedreese/status/2085409979381792844) | Out of scope | OpenAI-ecosystem-specific product chaining; no portable pattern for Claude Code hooks. |
| Paste a messy Slack/bug thread into an agent and have it split issues into separate sessions/tabs with initial prompts each | feed item 2026-08-06 (https://x.com/thdxr/status/2085238230442533175) | Out of scope | Multi-session-spawning workflow habit; creating sessions/tabs is a host-app capability, not something a bash hook or skill can drive. |
| Chain Codex → ChatGPT Work scheduled task to get free native push notifications for any monitored event | feed item 2026-08-05 (https://x.com/maddiedreese/status/2085123717148152051) | Duplicate | Same OpenAI-ecosystem chaining pattern as the row above. |
| Reliable agent coding workflow: research with subagents, plan by asking many questions, implement, review with subagents | feed item 2026-08-05 (https://x.com/davis7/status/2085113373805687241) | Duplicate | Generic plan→implement→review loop; covered by the user's own superpowers plugin (planning/TDD workflows) plus `board`'s parallel-subagent-review pattern here. |
| Install the `/human-review` Claude/Codex skill: open Markdown/HTML in a visual editor, leave inline comments like a Google Doc, batch feedback back to the agent | feed item 2026-08-05 (https://x.com/petergyang/status/2085055745410945126) | Out of scope | Verified via web search — this is a complete standalone open-source tool (`github.com/petergyang/human-review`) that runs its own local server. It isn't a gap in dev-hooks and doesn't fit the plugin suite's dependency-free, self-contained hook philosophy; users who want it can install it directly. |
| Use a meeting notetaker transcript as agent context to start work immediately after a meeting | feed item 2026-08-05 (https://x.com/itsolelehmann/status/2085046104811589987) | Out of scope | Personal meeting-workflow habit; no dev-workflow hook surface. |

---

## 2026-08-05 (Run 18)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-08-01 (Run 17's cutoff, `485b302`): 13 commits through `167e11e`.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-08-01 through 2026-08-04 (20 items not already logged in Run 17; feed's `lastBuildDate` is 2026-08-05T13:33Z, so this is a complete window).

PRs opened this run: none — every source this run evaluated as Out of scope or Duplicate.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add a `researcher` agent definition (`.agents/researcher.md`) for autonomous web research with a supervisor-coordination protocol | dotfiles commit `167e11e` ("Fix researcher web provider tools", Aug 5) | Out of scope | Uses a custom multi-agent supervisor format (`tools: read, write, web_search, web_contents, intercom`, `contact_supervisor`) that doesn't match Claude Code's own subagent conventions (`Read`/`WebSearch`/`WebFetch`, `.claude/agents/*.md`); no portable pattern for this marketplace. |
| Remove a large batch of unused personal skills (tdd, triage, prototype, research, to-spec, to-tickets, implement, improve-codebase-architecture, codebase-design, domain-modeling, ask-matt, code-review, readability) | dotfiles commit `e01679e` ("Remove unused skills and stale references", Aug 4) | Out of scope | A removal, not an addition — this repo's own `codebase-design`/`domain-modeling`/`readability` skills are independently maintained and trigger-focused (see Run 16's identical reasoning); upstream dropping their copies doesn't change that. |
| Move macOS launchctl/login-item state into declarative `mise` config | dotfiles commit `5bd4bd5` ("Move macOS state into mise", Aug 4) | Out of scope | Personal machine-provisioning internals; same category already rejected in Runs 3/13/14/16/17. |
| Show the sudo banner only immediately before an authentication prompt | dotfiles commit `34c11b0` ("Show sudo banner only before authentication prompts", Aug 4) | Out of scope | UX fix to Nate's own Ruby bootstrap-step framework (`sudoable.rb`); dev-hooks has no analogous interactive-sudo mechanism. |
| Ignore Pi subagent artifacts globally via `.gitignore` | dotfiles commit `f3064e1` ("Ignore pi subagent artifacts globally", Aug 4) | Out of scope | Personal Pi home-automation agent tooling; not applicable outside Nate's environment. |
| Remove `setup` and `wayfinder` personal skills | dotfiles commit `5e6dc53` ("Remove setup and wayfinder skills", Aug 4) | Out of scope | Removal of Nate's own personal skills with no dev-hooks equivalent. |
| Simplify Fish `mise-tasks.fish` lint-family flag mapping (string-replace normalization instead of a second switch) | dotfiles commit `5d0d8bc` ("Simplify mise task flag mapping", Aug 4) | Out of scope | Internal refactor of Nate's Fish-shell `dev-env-setup` checker; this repo's checker is bash, tested via pytest — no Fish dependency exists to simplify (same reasoning as Run 16). |
| Prune redundant macOS step helpers (`install_fonts_step.rb`, `protect_files_step.rb`) | dotfiles commit `979b850` ("Prune redundant macOS step helpers", Aug 4) | Out of scope | Personal bootstrap-framework internals. |
| Centralize platform-restriction checks into a `PlatformRestrictable` module | dotfiles commit `054d463` ("Centralize platform restriction checks", Aug 4) | Out of scope | Ruby refactor internal to Nate's personal bootstrap framework; no bash-hook analog. |
| Deduplicate fake command results in test support code | dotfiles commit `7d95185` ("Deduplicate fake command results", Aug 4) | Out of scope | Test-helper refactor internal to Nate's personal bootstrap framework's test suite. |
| Simplify Fish-lookup logic in the CI integration-test runner | dotfiles commit `8403c99` ("Simplify integration Fish lookup", Aug 4) | Out of scope | CI script tweak specific to Nate's dotfiles integration tests. |
| Migration to remove retired `asdf`, `thefuck`, and Gemini CLI tooling | dotfiles commit `cb42f1c` ("Remove asdf, thefuck, and Gemini CLI", Aug 3) | Out of scope | Personal machine-tool cleanup; none of `asdf`/`thefuck`/Gemini CLI are referenced anywhere in `dev-env-setup`. |
| Update managed package versions (mise config, Pi agent settings) | dotfiles commit `5e18e78` ("Update managed package versions", Aug 3) | Duplicate | Same reasoning as Runs 14/16's identical entries — routine personal pin bump, no generalizable pattern beyond `dependency-upgrade`'s existing cooldown. |
| Use the GitHub Copilot app's microphone icon to dictate prompts by voice | feed item 2026-08-04 (https://x.com/github/status/2084770837098565883) | Out of scope | Copilot-specific UI feature; no Claude Code equivalent. |
| Organize Codex/ChatGPT work via project folders, pinned long-term threads, renaming, and automated archival | feed item 2026-08-04 (https://x.com/0xSero/status/2084761630416785513) | Out of scope | Chat-management habit specific to Codex/ChatGPT's UI; same territory as many prior chat-organization rejections (no hook/skill surface). |
| Break AI sycophancy by injecting a critic persona or spinning up a fresh, history-free agent for adversarial review | feed item 2026-08-04 (https://x.com/petergyang/status/2084693382346285372) | Duplicate | `board` convenes independent adversarial critics as real parallel subagents specifically to defeat agreement/sycophancy bias — exactly this pattern. |
| Use Codex for data science: parallel threads building dashboards/decks/model comparisons while steering midway | feed item 2026-08-04 (https://x.com/gabrielchua/status/2084678247183241567) | Out of scope | Codex-specific workflow; no Claude Code equivalent surfaced. |
| Ask ChatGPT/Claude to reflect across all past threads and produce an HTML report of self-insights | feed item 2026-08-04 (https://x.com/petergyang/status/2084665842512588907) | Out of scope | Personal reflection/analytics use case; no dev-workflow hook surface. |
| Use Codex/Claude Code to fix nagging OS-level issues (drivers, startup programs, game incompatibilities) | feed item 2026-08-04 (https://x.com/emollick/status/2084485221286563938) | Out of scope | General usage tip with no concrete hook or skill trigger. |
| When a long chat degrades, ask the model to write a markdown work-so-far summary, then start fresh with that file as context | feed item 2026-08-03 (https://x.com/emollick/status/2084411397169893801) | Duplicate | `agent-brief` already covers writing a goal/context handoff brief for a fresh session; Claude Code's own automatic context summarization (noted in this session's system prompt) covers the rest. |
| Claude Connectors (Gmail, Calendar, Slack) are usable by Claude Code and Artifacts, not just chat | feed item 2026-08-03 (https://x.com/trq212/status/2084387303959740449) | Out of scope | Platform-capability note, not an actionable skill/hook gap in this marketplace. |
| Wire a dedicated search API (Exa, Parallel) into agent workflows instead of relying on built-in web search | feed item 2026-08-03 (https://x.com/championswimmer/status/2084357787274891502) | Out of scope | Search-provider/infra configuration choice outside dev-hooks' hook surface; same territory as Run 2's Parallel.ai entry. |
| Reduce "you're absolutely right" sycophancy by having a fresh, context-free agent independently evaluate the first agent's work | feed item 2026-08-03 (https://x.com/petergyang/status/2084289426012897433) | Duplicate | Same as the `petergyang` sycophancy row above — `board`'s independent-critic pattern. |
| Pin daily/monthly/1–10yr planning threads in Codex/ChatGPT so it keeps nudging you toward your own goals | feed item 2026-08-03 (https://x.com/NickADobos/status/2084133447988351019) | Out of scope | Personal goal-tracking habit; no dev-workflow hook surface. |
| Generate AI SVG illustrations for blog posts with CSS that adapts them to dark/light mode automatically | feed item 2026-08-02 (https://x.com/championswimmer/status/2084041885740371977) | Out of scope | Same reasoning as Run 17's design-exploration entry — no plugin in this marketplace targets visual-design generation. |
| Add a custom "deslopify" command to strip clichéd LLM phrasing from drafts | feed item 2026-08-02 (https://x.com/HamelHusain/status/2083996240094900501) | Duplicate | `humanizer` already covers this near-exhaustively (established against the near-identical `/no-ai-slop` entry two runs ago) — a superset of what's described. |
| Config tweak so Codex's multiple-choice tool works outside plan mode | feed item 2026-08-02 (https://x.com/steipete/status/2083981164772245985) | Out of scope | Codex-specific configuration; no Claude Code equivalent. |
| Enable Codex's multiple-choice tool outside plan mode for interactive clarifying prompts throughout sessions | feed item 2026-08-02 (https://x.com/davis7/status/2083955357953446205) | Duplicate | Same as the `steipete` row above — identical Codex-specific config tip. |
| Delegate tedious GUI chores (router/modem admin pages) to Codex's computer-use agent | feed item 2026-08-02 (https://x.com/lucasmeijer/status/2083860922104184840) | Out of scope | Computer-use-specific delegation; no equivalent tool surfaced in this marketplace. |
| Organize AI chats by separating main threads (doing the work) from side threads (metawork) | feed item 2026-08-02 (https://x.com/gabrielchua/status/2083845118998585578) | Out of scope | Chat-management habit; no implementable hook/skill surface. |
| When working with agents, start with the bigger/stronger model, then step down to smaller models once the approach is nailed | feed item 2026-08-02 (https://x.com/intellectronica/status/2083833023775072302) | Out of scope | Model-selection/cost tip; model and reasoning-budget selection is already user-controlled via Claude Code config (same reasoning as Run 2's "50% of queries need no reasoning" entry). |
| Use a council of top LLMs (GPT-5.6, Kimi K3, GLM 5.2) to brainstorm solutions, then have one implement and test | feed item 2026-08-02 (https://x.com/ivanfioravanti/status/2083804205119054212) | Duplicate | Same multi-perspective-critique territory as `board`, substituting external model providers for simulated advisor personas. |
| With Codex on long tasks, interrupt early to reformulate a detailed plan rather than letting it run off-course | feed item 2026-08-01 (https://x.com/Dimillian/status/2083604174395015183) | Out of scope | Codex-specific workflow habit; no concrete hook trigger. |

---

## 2026-08-01 (Run 17)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-07-29 (Run 16's cutoff, `7049c14`): 8 commits through `485b302`.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-07-29 through 2026-08-01 (13 items not already logged in Run 16; feed's `lastBuildDate` is 2026-08-01T13:30Z, so this is a complete window).

PRs opened this run: none — every source this run evaluated as Out of scope, Deferred, or Duplicate.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Personal macOS/Debian machine-provisioning bootstrap: finish converging `dotf run` onto `mise` (quieter bootstrap output, drop unused Codespaces probe/repository injection/LaunchCtl generality/Debian non-APT helper, flatten runner result aggregation) across 8 commits | dotfiles commits `bced80b`, `36a41ca`, `8c1e9ec`, `509a5e3`, `977f491`, `e9998af`, `e98c109`, `485b302` | Out of scope | Continuation of Nate's personal `dotf`/mise machine-provisioning runner, same category already rejected in Runs 3/13/14/16; dev-hooks and rails-toolkit have no equivalent machine-provisioning surface. |
| With cheaper models, run always-on automations monitoring email, Slack, Linear, and analytics MCPs | feed item 2026-08-01 (https://x.com/kr0der/status/2083474384002617810) | Out of scope | Personal inbox/Slack/Linear monitoring automation; same territory as prior Codex/ChatGPT inbox-triage rejections (Runs 15/16) — no dev-workflow hook surface. |
| Build a personal AI wardrobe from camera-roll photos | feed item 2026-07-31 (https://x.com/itsolelehmann/status/2083327115995615469) | Out of scope | Personal/consumer use case; no bearing on dev-workflow hooks. |
| Create a Claude skill that generates multiple design/layout explorations side-by-side for inline notes and feedback | feed item 2026-07-31 (https://x.com/amirmxt/status/2083190128596365535) | Deferred | Plausible skill idea, but none of this marketplace's four plugins (dev-hooks, coding-onboarding, thinking-tools, writing) target visual design generation/comparison; no natural home. Revisit if a design-focused plugin is ever added. |
| Use a small local model (Gemma on Cerebras) to OCR/scan receipts for bookkeeping | feed item 2026-07-31 (https://x.com/0xSero/status/2083001174639399307) | Out of scope | Personal bookkeeping automation; no dev-workflow surface. |
| Build a reusable "company brain" for agents: scrape site + Perplexity market context into numbered context files | feed item 2026-07-30 (https://x.com/amirmxt/status/2082966266000638437) | Out of scope | Marketing/product-context tooling; no dev-workflow surface. |
| Pair Codex with a Teenage Engineering walky-talky and Stream Deck for voice/shortcut control | feed item 2026-07-30 (https://x.com/emollick/status/2082924870497681712) | Out of scope | Hardware-specific personal control interface; no generalizable hook or skill surface. |
| Don't build an AI "factory" upfront — stack small tested automations, find the bottleneck, automate it, repeat | feed item 2026-07-30 (https://x.com/dexhorthy/status/2082895696181817767) | Out of scope | Methodology tip with no concrete hook trigger; same category as prior methodology-tip rejections. |
| Bake stable knowledge into a model adapter; keep per-request/verbatim content in RAG/context to save KV cache | feed item 2026-07-30 (https://x.com/EyalToledano/status/2082837247393415596) | Out of scope | Model fine-tuning/serving technique; not something a Claude Code plugin marketplace builds. |
| Turn customer research (reports, transcripts, surveys) into an AI persona panel Claude skill to consult on daily decisions | feed item 2026-07-29 (https://x.com/chasing_next/status/2082571636520415258) | Duplicate | `board`'s buyer-persona variant (simulated target-customer personas reviewing decisions) already covers this; same reasoning as Run 16's `chasing_next` customer-panel entry. |
| Avoid generic "purple slop" AI designs by first creating a `design.md` style guide sourced from Mobbin's MCP or designmd.sh | feed item 2026-07-29 (https://x.com/petergyang/status/2082519030859264086) | Out of scope | Frontend visual-design generation guidance; no plugin in this marketplace targets UI/design generation. |
| Ask a reasoning model to deliberately "over-analyze" a topic to surface non-obvious insights | feed item 2026-07-29 (https://x.com/simonw/status/2082487009642479972) | Out of scope | Prompting technique; no concrete hook/skill surface. |
| Do heavy upfront planning (problem definition, `design.md`, HTML spec, flows) before launching coding agents | feed item 2026-07-29 (https://x.com/petergyang/status/2082473770741272747) | Out of scope | Planning methodology already covered by the user's separately-installed superpowers plugin toolkit (per this run's instructions, not duplicated here). |
| Pair ChatGPT Voice with Codex to operate a computer hands-free via dictation | feed item 2026-07-29 (https://x.com/Dimillian/status/2082465475729019037) | Out of scope | ChatGPT/Codex-specific; no Claude Code equivalent. |

---

## 2026-07-29 (Run 16)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-07-25 (Run 15's cutoff, `c8380fa`): 48 commits through `7049c14`. Three (`d0c0b43`, `5771457`, `4bb3823`) reappeared in the `c8380fa..HEAD` range due to merge-commit topology but were already logged in Run 14/15 — not re-logged (dedup).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-07-25 through 2026-07-29 (20 items; feed's `lastBuildDate` is 2026-07-29T13:34Z, so this is a complete window).

PRs opened this run (all dev-hooks; no Rails-specific items surfaced, so no PR to `rails-toolkit`):
- dev-hooks [#25 feat: add automated .env→fnox migration script for Bitwarden Secrets Manager](https://github.com/mickzijdel/dev-hooks/pull/25)
- dev-hooks [#24 feat: flag stale docs in docs-context SessionStart hook](https://github.com/mickzijdel/dev-hooks/pull/24)
- dev-hooks [#23 feat: precise per-skill attribution for Matt Pocock skills](https://github.com/mickzijdel/dev-hooks/pull/23)

Note: PRs #24 and #25 both bump `plugins/dev-hooks/.claude-plugin/plugin.json` from the same base and will conflict on that one line when merged in sequence — expected given independent parallel PRs; resolve by taking the higher version (minor, from #25) on merge.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Restructure oversized skill `SKILL.md` files into progressive-disclosure `references/*.md` (deep-research, dev-env-setup, humanizer, readability, skill-creator, teach, prototype, to-spec, triage, writing-great-skills, env-to-fnox, github-readme, domain-modeling, codebase-design) | dotfiles commit `8052ed3` ("Harden and streamline agent skills", Jul 27) | Deferred | `dev-env-setup` is the only overlapping skill; it already delegates the bulk of its content to `references/standard.md` (445 lines) and `references/upgrade-guide.md` (891 lines) — the 489-line `SKILL.md` remaining is the compliance checklist every invocation needs, not niche material. Splitting it further risks breaking the machine-checked `DEV_ENV_VERSION` test chain (`tests/test_dev_env_templates.py`) for uncertain benefit. The other restructured skills (deep-research, humanizer, readability, skill-creator, teach, prototype, to-spec, triage, writing-great-skills) either don't exist in this repo or are already terser than Nate's pre-restructure originals thanks to this repo's own trigger-focused skill-authoring rules. |
| Add an automated `.env`→secrets-manager migration script (`migrate_env_to_fnox.rb`) alongside the manual `env-to-fnox` skill walkthrough | dotfiles commit `8052ed3` (1Password-flavored) | **Implement** | dev-hooks PR #25 opened. Ported to a Python CLI targeting this repo's default Bitwarden Secrets Manager provider (`bws`) rather than 1Password, with tests mocking the `bws`/`fnox` CLI calls. |
| Add precise per-skill `license:`/`source:` frontmatter (plus a copied upstream `LICENSE.txt`) to skills adapted from a third-party repo | dotfiles commit `b5557e2` ("Attribute Matt Pocock skills", Jul 27) | **Implement** | dev-hooks PR #23 opened. Added to `codebase-design`, `domain-modeling`, and `grill` (thinking-tools) — this repo previously only credited Matt Pocock's `mattpocock/skills` (MIT) at the README level; now each skill file states its own source and license precisely, matching upstream's new convention. |
| Revert an over-condensed rewrite of Matt-Pocock-derived skills back to closer-to-upstream wording | dotfiles commit `400e151` ("Restore upstream Matt Pocock skill content", Jul 28) | Duplicate | No-op here: this repo's `codebase-design`/`domain-modeling` were independently written to its own trigger-focused SKILL.md conventions (see CLAUDE.md's "Authoring skills" section), not derived from Nate's condensed-then-reverted version — nothing to revert. The durable part of this pair of commits (source/license frontmatter) is captured by the row above. |
| Skip Fish-shell dev-env checker tests when `fish` isn't installed | dotfiles commit `2239a46` (Jul 27) | Out of scope | Nate's `dev-env-setup` checkers are Fish scripts tested via Minitest; this repo's checker (`dev_env_check.sh`) is bash, tested via pytest subprocess calls — no Fish dependency exists to skip. |
| Personal macOS/Debian machine-provisioning bootstrap: converge `dotf run` onto declarative `mise` (defaults, casks, Homebrew formulae, Debian desktop apps, yknotify runtime assets, launchd declarations, CI mise-config trimming) across 32 commits | dotfiles commits `f175cb5`, `93de57c`, `a7c0518`, `bb70bb1`, `964b526`, `6b3a0b7`, `d2b8201`, `6fa4154`, `fe51140`, `ed42d3a`, `48087a7`, `0e3c331`, `ef1e14c`, `9cbd0ab`, `b3f5a5b`, `9b11eaf`, `56687e4`, `88ecf77`, `26a0f38`, `260daf1`, `291a1a2`, `545fe6f`, `2222fbe`, `1251880`, `6f951fd`, `0da1b02`, `7d106c2`, `895c353`, `72643b5`, `f0d3cea`, `b483f44`, `33846dc` | Out of scope | Same category already rejected in Runs 3/13/14: Nate's personal machine-provisioning runner (`bin/dotf`) and its mise-bootstrap internals; dev-hooks and rails-toolkit have no equivalent machine-provisioning surface. |
| Update pinned package versions (mise config, agent settings) | dotfiles commit `bba60b6` (Jul 27) | Duplicate | Same reasoning as Run 14's identical entry — routine personal pin bump, no generalizable pattern beyond `dependency-upgrade`'s existing cooldown. |
| Build a Claude "customer panel" skill for blunt feedback on copy/UI/positioning drafts before shipping | feed item 2026-07-28 (https://x.com/chasing_next/status/2082188412204060894) | Duplicate | `board`'s buyer-persona variant (5 target-customer personas reviewing copy for conversion blockers) already covers this exactly. |
| For agent-written docs, add YAML frontmatter (sources, verified-by, stale_after date, status) to make trust checkable | feed item 2026-07-28 (https://x.com/Saboo_Shubham_/status/2081934852023320750) | **Implement** | dev-hooks PR #24 opened. Extended `docs-context.sh` (the SessionStart hook that indexes `docs/`) to parse opt-in `stale_after`/`status` frontmatter fields and flag stale/deprecated docs in the emitted index. `sources`/`verified-by` weren't generalized — no concrete surface yet for verifying or displaying provenance; revisit if that need sharpens. |
| Add a line to AGENTS.md telling your coding agent to auto-open upstream PRs whenever it fixes a bug in an open-source dependency | feed item 2026-07-27 (https://x.com/cathrynlavery/status/2081875453204476041) | Deferred | Concrete and appealing, but no reliable hook trigger: detecting "this edit fixed a bug in a vendored/upstream dependency" versus an ordinary local patch or config tweak isn't something a hook can distinguish without high false-positive risk. Revisit if a concrete detection mechanism (e.g. edits under a known vendor/gem path plus a fix-shaped commit message) proves reliable enough. |
| Start mornings with an AI briefing ending in 5 task suggestions, then delegate most to parallel agents in separate panes | feed item 2026-07-27 (https://x.com/peterhartree/status/2081878623376822647) | Out of scope | Personal daily-briefing workflow; the user already has a `morning` skill outside this marketplace for this, and delegating to parallel agents is already `board`/`dispatching-parallel-agents` territory. |
| Set ChatGPT Work to scan Gmail/Slack each morning and surface what needs attention | feed item 2026-07-29 (https://x.com/gabrielchua/status/2082387341499645968) | Out of scope | ChatGPT Work-specific inbox triage; no Claude Code equivalent, no dev-workflow surface. |
| Simon Willison's walkthrough for wiring custom MCP servers into the regular ChatGPT and Claude chat UIs | feed item 2026-07-29 (https://x.com/simonw/status/2082324003231060151) | Out of scope | Informational product-usage walkthrough; no concrete skill/hook gap identified. |
| Get background parallel compute in Claude Code by pointing it at a setup URL so it spawns parallel sub-agents | feed item 2026-07-29 (https://x.com/kr0der/status/2082290097777774889) | Out of scope | Claude Code product-feature usage tip (session-start-hook / setup URL pattern); not something this plugin marketplace builds. |
| Use ChatGPT Voice to talk through a project's feel and desired next features, then draft the implementation prompt | feed item 2026-07-28 (https://x.com/Dimillian/status/2082115700143882343) | Out of scope | ChatGPT-Voice-specific; same territory as prior runs' repeated ChatGPT Voice entries. |
| Use Codex remotely from your phone with computer-use for multi-step tasks | feed item 2026-07-27 (https://x.com/petergyang/status/2081775399097549083) | Out of scope | Codex Computer Use, mobile-specific; no Claude Code equivalent. |
| Ask Codex to review your past 30 days of sessions and suggest reusable skills/workflows | feed item 2026-07-27 (https://x.com/petergyang/status/2081767492184387765) | Duplicate | Covered by `weekly-automation-review`. |
| Use the ChatGPT/Codex Chrome extension to set up Gmail filters from your inbox | feed item 2026-07-27 (https://x.com/gabrielchua/status/2081562747503071677) | Out of scope | ChatGPT/Codex browser-extension feature; not dev-workflow. |
| Use Claude or Codex to generate HTML mockups fast, then validate with users before writing real code | feed item 2026-07-26 (https://x.com/dexhorthy/status/2081475392599175619) | Out of scope | Planning/prototyping technique already in the territory the user said is covered by their existing superpowers toolkit. |
| Don't cram entire projects into one long AI chat thread — start fresh conversations | feed item 2026-07-26 (https://x.com/cathrynlavery/status/2081470243223031931) | Out of scope | Usage-pattern tip; no implementable hook or skill surface. |
| Set Codex on a 9am/1pm/5pm heartbeat to scan email/Slack/Linear and surface priorities | feed item 2026-07-26 (https://x.com/petergyang/status/2081462078758592947) | Out of scope | Codex-specific scheduled inbox triage; not dev-workflow tooling. |
| Codex chief-of-staff patterns: mine past Slack for a "talk like me" skill, set verifiable goals for long projects | feed item 2026-07-26 (https://x.com/petergyang/status/2081382827548148091) | Out of scope | Codex-specific personal-assistant patterns; no dev-workflow surface. |
| Delegate GUI chores like navigating Google Cloud Console to Codex's computer-use agent | feed item 2026-07-26 (https://x.com/lucasmeijer/status/2081339691345805461) | Out of scope | Codex Computer Use-specific; no Claude Code equivalent. |
| Have Codex send Slack DMs when long-running tasks finish | feed item 2026-07-26 (https://x.com/gabrielchua/status/2081233480638406685) | Out of scope | Codex-specific notification integration; this repo/session already has its own PushNotification mechanism outside this marketplace. |
| Andrew Ng's open-source AI coworker runs in Slack with 25+ integrations across GPT/Claude/Gemini/Ollama | feed item 2026-07-26 (https://x.com/Saboo_Shubham_/status/2081207952082714654) | Out of scope | Third-party Slack-bot product; not a dev-workflow hook/skill. |
| Prototype AI features with users before building; keep one shared source-of-truth context per team, split always-on vs task-specific context | feed item 2026-07-25 (https://x.com/dexhorthy/status/2081066448546419187) | Out of scope | Team/product-process methodology; no concrete hook trigger. |
| Codex work patterns worth stealing: chief-of-staff across Slack/email, turn past sessions into reusable skills, build learning sites | feed item 2026-07-25 (https://x.com/petergyang/status/2081029209993154980) | Duplicate | Codex-specific delivery of already-covered patterns (`weekly-automation-review` for sessions-into-skills; the rest Codex/Slack-specific with no Claude Code equivalent). |

---

## 2026-07-25 (Run 15)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-07-21 (Run 14's cutoff, `c8380fa`): none new. `5771457`/`4bb3823` are merge commits wrapping `d0c0b43`/`c8380fa` themselves (already reviewed in Run 14) and carry no separate content — confirmed via `git show --stat` on both.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-07-21 through 2026-07-24 (24 items; feed's `lastBuildDate` is 2026-07-25T13:31Z, so this is a complete window). Two items dated 2026-07-21 (karpathy 16:53, Dimillian 15:26 "ChatGPT cloud tasks") were not captured by Run 14 despite falling inside its stated window — logged now since the dedup rule is per-suggestion-text, not per-date.

PRs opened this run:
- dev-hooks [#22 feat(dev-hooks): add pr-screenshots skill](https://github.com/mickzijdel/dev-hooks/pull/22) — inspired by feed item 2026-07-23 (geoffreylitt)

No Rails-specific items surfaced this run, so no PR to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Ask your coding agent to attach annotated screenshots to PRs so reviewers can see UI changes at a glance | feed item 2026-07-23 (https://x.com/geoffreylitt/status/2080433142456864773) | **Implement** | dev-hooks PR #22 opened. New `pr-screenshots` skill: capture before/after screenshots of affected screens with whatever already renders the app, crop and annotate the changed region, attach to the PR description rather than chat-only. No existing skill covered this — `repo-review` explicitly excludes single-PR review, and `review-reminder.sh` only nudges toward running a correctness review. |
| Grab the open-source `/no-ai-slop` Claude skill to strip 20+ recurring AI cliché patterns (binary contrasts, throat-clearing openers, fake-profound endings) from edited writing | feed item 2026-07-22 (https://x.com/petergyang/status/2079943830024188105) | Duplicate | `writing` plugin's `humanizer` skill already covers this near-exhaustively — 24 numbered patterns including the exact "not just X, it's Y" negative-parallelism construction, em-dash overuse, and generic-positive-conclusion endings. A superset of what's described. |
| When a coding agent gets stuck, ask it to write a handoff .md summarizing failed attempts, then reference that file in a fresh chat to reset context | feed item 2026-07-24 (https://x.com/ivanfioravanti/status/2080527462216147241) | Duplicate | Same mechanism as the existing `agent-handoff` skill (Run 4) — plan.md/handoff-note format for resetting a fresh session with prior context. |
| In Codex Code Review, add repeated reviewer nitpicks as rules in AGENTS.md so the agent enforces them automatically | feed item 2026-07-21 (https://x.com/Dimillian/status/2079650471250116631) | Duplicate | The recurring-feedback-to-persisted-rule pipeline already exists here, just via a different path: `memory-reminder.sh` captures recurring corrections into per-project memory files (deliberately never editing CLAUDE.md directly, to keep such edits a reviewed, deliberate act), and `weekly-automation-review` reads those memory indexes weekly and promotes real recurring patterns into skills/hooks/rules. Auto-writing AGENTS.md straight from review comments would bypass that deliberate-review step by design. |
| Use a 25/50/25 writing workflow: draft manually, then use AI (with an anti-slop skill) to edit the middle, then manually polish the end | feed item 2026-07-22 (https://x.com/petergyang/status/2079989966298616039) | Out of scope | Personal writing-process preference; the "anti-slop skill" piece is already `humanizer` (see the `/no-ai-slop` row above). No additional hook/skill surface — a specific manual/AI/manual split isn't something a skill can enforce. |
| Treat every agent-written codebase as brownfield from day one — invest in structure early because yolo-prompting breaks down within weeks | feed item 2026-07-21 (https://x.com/dexhorthy/status/2079658750441586838) | Deferred | Genuinely not stated anywhere in this repo — `codebase-design` is scoped narrowly to interface/seam depth (explicitly not whole-repo audits) and `domain-modeling` to glossary maintenance; neither carries this "invest early" motivating principle, and grep for "brownfield"/"yolo" is empty repo-wide. But the tip itself is a philosophy, not a concrete mechanism — bolting it onto `codebase-design`'s narrow scope would dilute it. Revisit if a concrete early-structure practice (not just the framing) surfaces. |
| Comparison of five ways AI coding tools handle codebase context (prompts, indexing, repos, MCP, long-context) with tradeoffs for picking one | feed item 2026-07-21 (https://x.com/Sourcegraph/status/2079709820589056079) | Out of scope | Informational comparison thread, not a single actionable pattern; no concrete gap identified. |
| Search across your past Claude/agent sessions in a project to recall prior context | feed item 2026-07-24 (https://x.com/lucasmeijer/status/2080761379007471980) | Out of scope | Built-in product-feature usage tip; no hook/skill surface to add. |
| Use Cloudflare Access to gate `/admin/*` routes of small AI-built tools behind Google login while keeping the rest public | feed item 2026-07-24 (https://x.com/thdxr/status/2080723541490573601) | Out of scope | Infra/hosting configuration choice for a deployed app; outside this repo's dev-workflow-hooks/skills domain. |
| If you draft in markdown but collaborate in Google Docs/Word/Notion, have an agent maintain a linked doc and keep both in sync | feed item 2026-07-24 (https://x.com/intellectronica/status/2080693046157693357) | Out of scope | Personal document-sync workflow; no dev-workflow hook surface. |
| Use ChatGPT Voice on desktop as a planning partner: start with a fuzzy idea and let it ask sharp questions to sharpen it | feed item 2026-07-24 (https://x.com/steipete/status/2080690608105255057) | Duplicate | Same territory as `board`/`premortem`/`grill` — sharpening a fuzzy idea via structured questioning already has three skill surfaces here; ChatGPT-Voice-specific delivery doesn't add a new one. |
| Run ChatGPT Voice alongside Codex to ramble ideas, check task/PR status, spawn parallel worktrees, refine prompts, and generate concepts hands-free | feed item 2026-07-24 (https://x.com/Dimillian/status/2080662531102716371) | Out of scope | ChatGPT Voice + Codex-specific workflow; not Claude Code. |
| Co-write documents by leaving ChatGPT Voice on alongside your editor — dictate, critique, and ask for edits in real time | feed item 2026-07-24 (https://x.com/intellectronica/status/2080616187399184539) | Out of scope | ChatGPT-Voice-specific writing workflow; no hook/skill surface. |
| For app UI work: generate a target design image in ChatGPT, then use /goal with the image attached to make the code match | feed item 2026-07-23 (https://x.com/petergyang/status/2080340987516539256) | Out of scope | Product-feature usage tip (`/goal` + image input); no skill/hook to add on top. |
| Pair Codex Computer Use with WhatsApp to auto-push daily summaries, to-dos, or meeting notes into your chats and channels | feed item 2026-07-23 (https://x.com/gabrielchua/status/2080300469298041267) | Out of scope | Codex Computer Use + WhatsApp integration; not Claude Code, not dev-workflow. |
| Ramble your thoughts to an agent via voice, then have it summarize what it heard back to you before it acts — catches misinterpretations early | feed item 2026-07-23 (https://x.com/Saboo_Shubham_/status/2080170745934786650) | Out of scope | Prompting technique (echo-back before acting); no hook can force this mid-conversation. |
| Concrete Codex computer-use tasks worth trying: finding front-end bugs, synthetic browser persona research, LinkedIn inbox cleanup, and travel shopping | feed item 2026-07-23 (https://x.com/clairevo/status/2080128077229862996) | Out of scope | Codex Computer Use task ideas, several personal/consumer; no dev-workflow hook surface. |
| When Claude hits usage limits mid-task, screenshot the chat into Codex to resume where it left off without losing context | feed item 2026-07-23 (https://x.com/kr0der/status/2080126510149853432) | Out of scope | Cross-product (Claude → Codex) workaround for a usage-limit wall; not something this plugin builds. |
| Use voice mode to ramble stream-of-consciousness at an LLM for 10 minutes; it reconstructs your intent better than typing | feed item 2026-07-21 (https://x.com/karpathy/status/2079610838143623371) | Out of scope | Prompting/input-modality tip; no hook surface. |
| Kick off ChatGPT cloud tasks from desktop/mobile with configured plugins to run long-running work in the background | feed item 2026-07-21 (https://x.com/Dimillian/status/2079588844450480416) | Out of scope | ChatGPT product-feature usage tip; Claude Code's own remote/background execution already covers the equivalent need natively. |

---

## 2026-07-21 (Run 14)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-07-17 (Run 13's cutoff, `38db688`): `cdf057d` (Jul 20), `16e29af` (Jul 21), `22babb5` (Jul 21), `d0c0b43` (Jul 21), `c8380fa` (Jul 21). (`cd1699d`/`38db688`, dated Jul 16/17, were already reviewed in Run 13 — not re-logged.)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-07-17 through 2026-07-21 (20 items; feed's `lastBuildDate` is 2026-07-21T13:32Z, so this is a complete window). Items dated 2026-07-14 through 2026-07-16 were already reviewed in Run 13 — not re-logged.

PRs opened this run:
- dev-hooks [#21 thinking-tools: self-rate — recommend an independent grader for subjective calls](https://github.com/mickzijdel/dev-hooks/pull/21) — inspired by feed item 2026-07-20 (petergyang)

No Rails-specific items surfaced this run, so no PR to `rails-toolkit`.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| For subjective outputs, use a separate verification agent with a rubric to review the work — avoids self-preferential bias when a model grades its own output | feed item 2026-07-20 (https://x.com/petergyang/status/2079257646939742542) | **Implement** | dev-hooks PR #21 opened. Added a "When self-scoring isn't enough" section to `self-rate`: dispatch a separate subagent as the grader for genuinely subjective/high-stakes calls, rather than always self-scoring. |
| Allow Heroku installation with Aube | dotfiles commit `c8380fa` (Jul 21) | Out of scope | One-line personal mise pin change (`claude = "2.1.211"` bump alongside Heroku/Aube install allowance) specific to Nate's machine config; no equivalent surface here. |
| Remove model specification from agent settings | dotfiles commit `d0c0b43` (Jul 21) | Out of scope | Personal `~/.pi/agent/settings.json` tweak; not applicable outside Nate's own pi-agent config. |
| Fix Pi package version reconciliation (compare exact npm pins against installed node_modules manifests, wait for settings sync before reconciling) | dotfiles commit `22babb5` (Jul 21) | Out of scope | Bug fix internal to Nate's `dotf` CLI's Pi-package-install step; dev-hooks/rails-toolkit have no equivalent package-reconciliation runner. |
| Update pi enabled models and reconcile settings (model roster refresh, retry/theme schema reconciliation) | dotfiles commit `16e29af` (Jul 21) | Out of scope | Personal model-roster and settings-schema housekeeping for Nate's own `~/.pi` config. |
| Update pinned package versions (mise config, agent settings, CI workflow versions) | dotfiles commit `cdf057d` (Jul 20) | Out of scope | Routine personal pin bumps across Nate's own dotfiles; no generalizable pattern beyond what `dependency-upgrade`'s cooldown already encodes. |
| Use Claude's `find-skills` skill to search for and install expert-built skills before doing a task | feed item 2026-07-21 (https://x.com/itsolelehmann/status/2079391997639720989) | Out of scope | Usage tip for a built-in Claude Code feature; nothing to build. |
| Prompt template: ask a smart LLM to teach a topic 3blue1brown-style, personalizing to your background | feed item 2026-07-21 (https://x.com/geoffreylitt/status/2079366818221740529) | Out of scope | General learning-prompt template; unrelated to this marketplace's dev-workflow domain. |
| AI social-post workflow: scan company data, interview yourself via AI panel, train voice, run an editorial council loop, convert feedback into reusable skills | feed item 2026-07-20 (https://x.com/clairevo/status/2079248971625844819) | Out of scope | Social-content production pipeline; too specific/complex a workflow to generalize into this repo's `writing` plugin. |
| Before building, ask Claude to inspect the codebase/plan and surface blind spots and unknown unknowns | feed item 2026-07-20 (https://x.com/petergyang/status/2079209983984677210) | Duplicate | This is exactly `premortem`'s use case (surface failure modes/hidden assumptions before committing to a plan). |
| Default your coding agent to create new git worktrees off the latest remote main so parallel runs stay isolated and current | feed item 2026-07-20 (https://x.com/dexhorthy/status/2079016387876692098) | Rejected | `worktree-setup` deliberately does the opposite (`git config worktree.baseref head`) — branching from local HEAD, not origin, because local `main` often leads/lags origin and a worktree off origin silently drops local commits. Already a considered tradeoff, not a gap. |
| Use Claude Cowork to manage your calendar with a prompt that caps meeting hours, dedupes conflicts, learns decline patterns | feed item 2026-07-20 (https://x.com/_catwu/status/2079011428380602526) | Out of scope | Product-feature usage idea, not a hook/skill this marketplace builds. |
| Keep agent memory as a plain folder of markdown files — improves automatically with each model release, no migration needed | feed item 2026-07-19 (https://x.com/steipete/status/2078914010871992443) | Duplicate | Already this repo's own convention (`CLAUDE.md`, skill markdown, `domain-modeling`'s `CONTEXT.md`). |
| Have your browser-controlling agent record network traffic to a HAR file, then read it back to debug or reverse-engineer API calls | feed item 2026-07-19 (https://x.com/steipete/status/2078907212731400488) | Duplicate | `api-scraping`'s HAR-capture step already covers this end-to-end. |
| Don't glaze over an agent's plan; use HTML artifacts to plan/learn, set up /loop and /goal for long agent runs | feed item 2026-07-19 (https://x.com/petergyang/status/2078846124828545179) | Duplicate | `loop-oversight` already covers the long-running-agent cadence; the HTML-artifact-for-planning piece is a vague preference with no concrete gap identified. |
| Instead of driving a browser repeatedly, record network requests to a HAR file and derive a reusable API client | feed item 2026-07-19 (https://x.com/thdxr/status/2078727284865827140) | Duplicate | Same as above — `api-scraping` already covers HAR capture through client generation. |
| In Claude Code, block the deep-research skill via a settings.json deny list to avoid burning usage | feed item 2026-07-19 (https://x.com/kr0der/status/2078703381766631692) | Out of scope | A user's own personal settings.json tuning for a different (global) skill's cost; not something this plugin marketplace packages. |
| Before building a feature with AI, write the customer-facing launch blog post first to surface edge cases | feed item 2026-07-18 (https://x.com/dexhorthy/status/2078592010852982977) | Out of scope | Planning technique already in the territory the user said is covered by their existing planning/TDD toolkit (superpowers). |
| In Codex, fan out subtasks into separate threads and tag other threads by name to orchestrate work | feed item 2026-07-18 (https://x.com/HamelHusain/status/2078567781621219377) | Duplicate | Same territory as prior runs' "parallel agent pattern" entries — already the `Workflow` tool / `dispatching-parallel-agents`. |
| To actually learn from AI output, ask Claude to generate an HTML report of changes and quiz you on it to expose knowledge gaps | feed item 2026-07-18 (https://x.com/petergyang/status/2078502566095474807) | Deferred | Interesting personal-learning workflow, but narrow and no concrete skill gap identified yet — revisit if a specific need for this surfaces. |
| Have your AI agent ask multiple clarifying questions in one pass so you can voice-ramble answers down the list | feed item 2026-07-17 (https://x.com/dexhorthy/status/2078223341652189423) | Rejected | Contradicts `grill`'s deliberate one-question-at-a-time design — each answer reshapes what's worth asking next, so batching questions upfront breaks the dependency ordering the skill is built around. |
| Treat agent memory as a curated file library: grow and prune a garden of reusable prompts rather than one giant rulebook | feed item 2026-07-17 (https://x.com/NickADobos/status/2078159728975429646) | Duplicate | `script-library` (save/genericize/prune tools) plus `weekly-automation-review`'s retire pass already do exactly this curation. |
| Point an agent at your own setup: mine Claude Code/Codex sessions daily for recurring friction and stage fixes to tools, skills, memory, context | feed item 2026-07-17 (https://x.com/cathrynlavery/status/2078153739740012809) | Duplicate | `weekly-automation-review` already mines the cross-repo prompt log and memory indexes for recurring friction (weekly cadence rather than daily, same mechanism). |
| Ask Codex to review past sessions, archive one-off queries, and reorganize projects to keep your workspace tidy | feed item 2026-07-17 (https://x.com/Dimillian/status/2078134928282182021) | Out of scope | Codex-specific workspace/session reorganization feature; no equivalent surface in this repo. |
| Set a daily Codex scheduled task to triage your inbox: action items, unsubscribe candidates, meeting briefs | feed item 2026-07-17 (https://x.com/petergyang/status/2078125090659811585) | Out of scope | Product-feature usage idea (inbox triage), not dev-workflow tooling. |

---

## 2026-07-17 (Run 13)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-07-09 (Run 12's cutoff, `96f24de`): `cd1699d` (Jul 16), `13e6984` (merge, no separate content), `38db688` (Jul 17).
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-07-13 (after 08:26, Run 12's cutoff) through 2026-07-16 (20 items; feed's `lastBuildDate` is 2026-07-17T13:32Z, so this is a complete window)

PRs opened this run: none — nothing this cycle cleared the relevance/novelty bar for `dev-hooks`, `thinking-tools`, or `rails-toolkit`. No Rails-specific items surfaced either.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Rewrite `dotf outdated`'s Pi-upgrade prompt to embed the actual outdated-package rows as a markdown table; switch the npm "latest version" lookup to `npm view <pkg> time versions --json` with a 3-day publish-date cutoff (skip versions published too recently) | dotfiles commit `38db688` (Jul 17) | Out of scope | Same territory as Runs 11/12's "dotf outdated" entries — Nate's Ruby dotfiles runner (`bin/dotf`) internals; dev-hooks has no equivalent runner. The 3-day publish cooldown is the same generalizable pattern already adopted as mise's `minimum_release_age` (Run 3, dev-env-setup v11) for mise-managed tools. |
| Remove the `dotf upgrade` command; converge upgrades into `dotf run` via new `ClearMiseCacheStep`/`InstallPiPackagesStep`/`PruneMiseStep` step classes, and rewrite the Homebrew step to actually upgrade outdated managed packages instead of just posting a notice | dotfiles commit `cd1699d` (Jul 16) | Out of scope | Same reasoning — `bin/dotf` runner internals and its Ruby step-class dependency graph are specific to Nate's dotfiles bootstrap; dev-hooks and rails-toolkit have no equivalent machine-provisioning runner. |
| Route tasks across coding agents by strength: Codex for computer use/grunt work, Fable for planning/copy, Pi for quick edits | feed item 2026-07-16 (https://x.com/davis7/status/2077905227874013263) | Out of scope | Cross-product agent routing; user/runtime tool choice, no hook surface. |
| Skim just ~10 lines of an agent's reasoning trace or diff mid-run to catch wrong directions early | feed item 2026-07-16 (https://x.com/davis7/status/2077892926911475943) | Out of scope | Interactive monitoring technique; no hook can inject a mid-run "peek and steer" trigger. |
| Treat agent code like pottery: let it draft, then reshape by pasting a bad function back, explaining why it sucks, and citing docs to consult | feed item 2026-07-16 (https://x.com/davis7/status/2077892444121935974) | Out of scope | Prompting technique; no hook/skill surface. |
| After a large refactor, ask the coding agent to exhaustively exercise every config/keybinding to surface regressions | feed item 2026-07-16 (https://x.com/thdxr/status/2077853471483498800) | Duplicate | Same mission as the existing `verify` skill (drive the affected flow end-to-end in the real app) and dev-hooks' `verify-work.sh` hook. |
| Audit LLM API usage for prompt-caching opportunities — teams have found ~$10k/month in savings from a same-day fix | feed item 2026-07-16 (https://x.com/pontusab/status/2077776933761294379) | Out of scope | API cost-optimization tip; no dev-workflow hook surface for this plugin marketplace. |
| Export ChatGPT and Claude data via Settings, then prompt an LLM to organize/analyze accumulated AI history | feed item 2026-07-15 (https://x.com/cathrynlavery/status/2077524086444658996) | Out of scope | Personal data-export workflow; not dev. |
| Iterative game-building workflow: concept art → chat refinement → pitch/vertical slice → prompt-play-prompt loop | feed item 2026-07-15 (https://x.com/Dimillian/status/2077463568031854793) | Out of scope | Game-design workflow; no overlap with this plugin marketplace's scope. |
| Encode domain knowledge into CLAUDE.md, REVIEW.md, and skills files so agents (and new contributors) can work in the codebase with zero extra context | feed item 2026-07-15 (https://x.com/bcherny/status/2077460395279692197) | Deferred | This repo's own `CLAUDE.md` conventions plus the `domain-modeling`/`codebase-design` `CONTEXT.md`/`CONTEXT-MAP.md` glossary convention already serve this purpose. A separate `REVIEW.md` would fragment where project conventions live without a concrete missing surface identified. Revisit if a specific review-standards gap (distinct from general CLAUDE.md conventions) turns up. |
| Brainstorm on a walk in ChatGPT voice mode, then @-attach that voice thread into Codex/desktop as a plan | feed item 2026-07-15 (https://x.com/NickADobos/status/2077456792788090956) | Out of scope | Personal voice-brainstorming workflow tied to ChatGPT/Codex; not Claude Code. |
| When you need a small utility, have an AI agent spec, build, and install it for you rather than hunting for existing software | feed item 2026-07-15 (https://x.com/emollick/status/2077431952253112621) | Out of scope | Generic agent-usage tip; no hook/skill surface. |
| Use an open-source Diagram Design Claude Code skill to generate 27 diagram types as branded HTML, skipping Figma | feed item 2026-07-15 (https://x.com/cathrynlavery/status/2077235288389079200) | Deferred | Genuinely novel gap — no diagram-generation skill exists anywhere in this repo (only a Mermaid-syntax reference doc in `github-readme`). But the tweet doesn't name a locatable source repo to review or vendor from, and building a 27-diagram-type generator blind is too large a scope for this cycle. Revisit if the specific referenced skill can be found and evaluated. |
| Chain coding agents as subagents: one model researches/plans, another implements, a third reviews for simplicity and correctness | feed item 2026-07-14 (https://x.com/davis7/status/2077157941371949285) | Duplicate | Same territory as Run 12's "parallel agent pattern"/"multi-model pipeline" entries — already the `Workflow` tool's pipeline pattern plus `board`/`code-review` for the review stage. |
| Get an AI agent to "watch" a video by extracting screenshots at intervals and feeding them in for analysis | feed item 2026-07-14 (https://x.com/kr0der/status/2077136198162891122) | Out of scope | Personal content-consumption workflow; not dev. |
| In Codex, have it research first and then call `set_goal` (instead of `/goal` upfront) for better task framing | feed items 2026-07-14 (https://x.com/Dimillian/status/2077110043451814066, https://x.com/steipete/status/2076897109060849970 — same tip, two posts) | Out of scope | Codex-specific command; no Claude Code equivalent. |
| Concrete list of AI projects execs can build to learn: morning briefings, meeting-note processors, calendar optimizer, Slack triage, me-as-a-skill | feed item 2026-07-14 (https://x.com/clairevo/status/2077094651010449544) | Out of scope | Personal/business learning list; no dev-workflow hook surface. |
| Use "stress test" as a prompt to have coding agents probe edge cases and weaknesses in your code or plan | feed item 2026-07-14 (https://x.com/steipete/status/2076886451455992249) | Duplicate | Already covered by `board`'s adversarial-critique triggers ("poke holes in this", "be brutal") for plans, and `code-review`/`security-review` for code. |
| Use Codex/ChatGPT for life admin: dedupe and tag photo libraries, build approval webapps, convert notes to playlists, format docs | feed item 2026-07-13 (https://x.com/clairevo/status/2076802367626924500) | Out of scope | Personal life-admin automation; not dev. |
| Create a dedicated "issues" channel where GitHub issues (and even social posts) go, then have an agent reproduce and fix them | feed item 2026-07-13 (https://x.com/thdxr/status/2076734201760493709) | Deferred | Genuinely novel — no skill in this repo reads GitHub Issues or automates reproduce→PR. But the "dedicated channel" piece assumes chat-platform infra (Slack/Discord) this marketplace doesn't provide. A channel-free "read issue → reproduce → fix → PR" Claude Code skill is a real candidate; revisit as a scoped `issue-fix` skill idea if a concrete need arises. |
| Use a main agent to split work, launch focused sub-agents in parallel, and verify their outputs (screenshots, tests) before review | feed item 2026-07-13 (https://x.com/petergyang/status/2076677615583379921) | Duplicate | Same `Workflow`-tool pipeline/parallel pattern already covered by prior "parallel agent pattern" entries (Runs 11, 12) plus the `verify` skill for output verification. |

---

## 2026-07-13 (Run 12)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-07-09 (Run 11's cutoff, `96f24de`): none new. `96f24de` remains the tip of `main`.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-07-09 through 2026-07-13 (20 items; feed's `lastBuildDate` is 2026-07-13T13:42Z, so this is a complete window)

PRs opened this run: none — nothing this cycle cleared the relevance/novelty bar for `dev-hooks`, `thinking-tools`, or `rails-toolkit`. No Rails-specific items surfaced either.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| When models upgrade, audit and remove old skills/prompts that force subagent use or over-advertise capability | feed item 2026-07-12 (https://x.com/dexhorthy/status/2076381087203475772) | Duplicate | Same territory as the `checkup` skill proposed in Run 11 (dev-hooks PR #19) — the user closed that PR without merging, so this repeat of the same "prune stale skills automatically" idea doesn't change that decision. |
| After any AI coding task, run a follow-up prompt in the same context asking it to review its own work, referencing any user redirects along the way | feed item 2026-07-11 (https://x.com/lucasmeijer/status/2076066050148299234) | Duplicate | `review-reminder.sh` already nudges toward a review pass after edits, and `but-for-real` already forces re-verification before a done/fixed claim. Same-context vs. fresh-agent review is a judgement call already covered by those two. |
| Parallel agent pattern: one master agent spins up multiple sub-agents on the same task with separate approaches, then merges the best result | feed item 2026-07-11 (https://x.com/petergyang/status/2075943229430833234) | Duplicate | This is exactly the `Workflow` tool's judge-panel / parallel() pattern already available at the harness level (and what `board`/`grill` already apply to critique specifically) — not a gap in this plugin's skill set. |
| Multi-model pipeline: a planner model drafts the plan, an explorer deepens it, a stronger closer finalizes | feed item 2026-07-10 (https://x.com/xeophon/status/2075468440874143767) | Out of scope | Model-selection strategy is user/runtime config (the `Workflow` tool's per-agent `model` override already supports it); no hook or skill surface to add. |
| GitHub found rewriting Copilot's review instructions — not adding tools — was what improved code review quality | feed item 2026-07-10 (https://x.com/github/status/2075629694792409356) | Deferred | Interesting validation of prompt-engineering-over-tooling, and arguably relevant to how `review-reminder.sh`/`board`/`grill` phrase their own instructions, but there's no concrete rewrite identified yet — revisit if a specific wording weakness in one of those surfaces turns up. |
| Build a custom Claude skill (e.g. `/apple-design`) by distilling knowledge from a favorite video/doc source | feed item 2026-07-10 (https://x.com/RayFernando1337/status/2075726264082788863) | Duplicate | Generic "how to author a skill" advice already covered by this repo's own "Authoring skills" section in `CLAUDE.md`; not a new skill or hook to add. |
| Route high-volume, well-defined prompts (classification, title-gen, repeatable markdown workflows) to a cheaper/faster model | feed item 2026-07-09 (https://x.com/davis7/status/2075301275479224589) | Out of scope | Model/cost selection is user-controlled Claude Code config, not something a hook enforces (same reasoning as prior "reasoning budget"/"model selection" entries in Runs 2 and 10). |
| Build an AI-native workflow: numbered context folders per project, persona skills, template library | feed item 2026-07-09 (https://x.com/amirmxt/status/2075253183618732138) | Out of scope | Personal project-organization convention, not a Claude Code plugin concern; no concrete hook/skill surface. |
| Feed a full book/long PDF to Codex for a 30-minute automated proofreading pass | feed item 2026-07-09 (https://x.com/emollick/status/2075294040971464959) | Out of scope | Codex-specific; no Claude Code equivalent, and not a dev-workflow surface. |
| Shopping research via Codex + a Chrome tool skill looped over listings | feed item 2026-07-10 (https://x.com/0xSero/status/2075544637930893622) | Out of scope | Personal/consumer research workflow tied to Codex; not dev. |
| Set up a dedicated AI "house/life manager" agent that researches options and pauses for approval | feed item 2026-07-10 (https://x.com/cathrynlavery/status/2075680629791023504) | Out of scope | Personal task management; same territory as prior "house manager"/personal-assistant entries, already ruled out repeatedly. |
| For research over many files, try NotebookLM instead of ChatGPT Work | feed item 2026-07-10 (https://x.com/emollick/status/2075695604575903767) | Out of scope | Tool-comparison tip for a different product; no Claude Code or dev-workflow surface. |
| In ChatGPT, `@study` invokes a tutor-like study mode | feed item 2026-07-11 (https://x.com/emollick/status/2075741472712728924) | Out of scope | ChatGPT-specific feature; not Claude. |
| GPT-5.6 prompting tips: state instructions once, concrete tone descriptions, set verbosity globally | feed item 2026-07-11 (https://x.com/itsolelehmann/status/2075952515762257969) | Out of scope | Different model family; prompting tips with no hook/skill surface for this plugin. |
| Install a Codex plugin inside Claude Code to delegate code reviews or subtasks to Codex | feed item 2026-07-12 (https://x.com/Saboo_Shubham_/status/2076131184145494349) | Out of scope | Cross-agent delegation tool, not something this plugin marketplace would build or need. |
| ChatGPT Work runs on an always-on cloud computer with connectors so tasks continue when you're away | feed item 2026-07-12 (https://x.com/Dimillian/status/2076254387131797640) | Out of scope | ChatGPT product feature; Claude Code's own remote/background execution already covers the equivalent need natively (not a plugin concern). |
| Ask Codex to ping you when blocked so you can walk away and only return when input is needed | feed item 2026-07-12 (https://x.com/gabrielchua/status/2076300026612269105) | Out of scope | Codex-specific; Claude Code's own notification/remote-control support already covers this natively, no hook surface needed. |
| Import Wispr Flow's learned dictionary from its local SQLite DB into Codex for custom vocabulary | feed item 2026-07-12 (https://x.com/steipete/status/2076359405000646770) | Out of scope | Codex + Wispr Flow specific integration; not applicable. |
| The open-source `/last30days` skill pulls recent content from X, Reddit, YouTube, arXiv for personal research digests | feed item 2026-07-12 (https://x.com/Saboo_Shubham_/status/2076380344631398606) | Out of scope | Personal research/content-aggregation skill, not a dev-workflow tool; no overlap with this plugin's scope. |
| Delegate tedious support-chat negotiations to Codex + a Chrome tool that can patiently handle in-site chat | feed item 2026-07-13 (https://x.com/intellectronica/status/2076584134735241413) | Out of scope | Consumer support-chat automation via Codex; not dev, not Claude. |

---

## 2026-07-10 (Run 11)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-06-25 (Run 8's cutoff): `4727046` (Jun 26), `1b74072`/`cb18267`/`e94d464` (Jul 8), `96f24de` (Jul 9). `891f37e`/`3c62c4a`/`ca779db` are merge commits for the above with no separate content.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-07-05 (the three not already logged in Run 10) through 2026-07-08 (23 items; feed's `lastBuildDate` is 2026-07-09, no items after Jul 8 present)

PRs opened this run:
- dev-hooks [#18 feat(thinking-tools): add diagnosing-bugs skill](https://github.com/mickzijdel/dev-hooks/pull/18) — inspired by dotfiles commit `e94d464` (Matt Pocock skills)
- dev-hooks [#19 feat(thinking-tools): add checkup skill](https://github.com/mickzijdel/dev-hooks/pull/19) — inspired by feed item 2026-07-08 (bcherny)
- rails-toolkit [#8 feat: add rails-search skill](https://github.com/mickzijdel/rails-toolkit/pull/8) — own idea (gap: search only mentioned tangentially in rails-audit/rails-performance)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add Matt Pocock's `diagnosing-bugs` skill: build a tight red/green feedback loop before hypothesising about a hard/flaky/perf-regression bug | dotfiles commit `e94d464` (Jul 8) | **Implement** | dev-hooks PR #18 opened. Six-phase discipline: feedback loop, reproduce+minimise, ranked falsifiable hypotheses, instrument, fix+regression test at a seam, cleanup+post-mortem. Dropped the upstream handoff to `/improve-codebase-architecture` (part of Pocock's separate ticket-tracker framework) in favor of our own `codebase-design` skill. |
| In Claude Code, run `/checkup` to prune unused skills/MCPs, dedupe CLAUDE.md files, disable slow hooks, and pre-approve safe commands | feed item 2026-07-08 (https://x.com/bcherny/status/2074997570317779038) | **Implement** | dev-hooks PR #19 opened. New `checkup` skill: transcript tool_use walk (never a bare-name grep) to classify skills/MCPs/hooks as used/idle/noisy, plus CLAUDE.md dedup/contradiction check. Hands the pre-approve-commands piece to the existing `fewer-permission-prompts` skill rather than reimplementing it. The subtracting complement to `weekly-automation-review`. |
| Add `rails-search` skill (own idea) | own idea | **Implement** | rails-toolkit PR #8 opened. pg_search full-text + ranking, pg_trgm trigram fuzzy/autocomplete, multi-model search, N+1/tenant-safe queries, background reindexing, escalation ladder to Meilisearch/Elasticsearch/Algolia, testing against real Postgres. |
| Add domain-modeling and codebase-design skills (CONTEXT.md glossary, deep-modules vocabulary) | dotfiles commit `e94d464` (Jul 8) | Duplicate | Already vendored directly from `mattpocock/skills` in dev-hooks PR (thinking-tools 1.3.0, 2026-07-02) as `domain-modeling` and `codebase-design`, before this dotfiles commit landed. Same upstream source, already in. |
| Add grill-me/grill-with-docs/grilling skills: relentless one-question-at-a-time interview to sharpen a plan or design | dotfiles commit `1b74072` (Jul 8) | Duplicate | Same mechanism already vendored as `grill` in thinking-tools 1.3.0 (2026-07-02), directly from `mattpocock/skills`. |
| Add `handoff` skill: compact a conversation into a markdown file for a fresh session to pick up | dotfiles commit `e94d464` (Jul 8) | Duplicate | Same purpose as the existing `agent-handoff` skill (added Run 4) — plan.md-based session/multi-agent coordination. |
| Add `ask-matt`, `code-review`, `implement`, `to-spec`, `to-tickets`, `tdd`, `prototype`, `triage`, `wayfinder` skills (Matt Pocock's full idea→ship workflow) | dotfiles commit `e94d464` (Jul 8) | Out of scope | These compose into Pocock's own opinionated issue-tracker/spec/tickets workflow (`/setup-matt-pocock-skills` precondition, `docs/agents/issue-tracker.md`) — a different shape of tool than this repo's independent, narrowly-scoped skills. Adopting one piece (e.g. `code-review`'s Standards+Spec two-axis review) without the surrounding ticket/spec framework it assumes would ship a half-working feature. Revisit individual pieces if a concrete, framework-independent gap is identified. |
| Route npm family commands through aube shims | dotfiles commit `4727046` (Jun 26) | Out of scope | Fish-shell-specific personal config layered on `aube`, a tool dev-hooks has repeatedly deferred adopting (Runs 2, 3, 4, 6) in favor of mise's existing provenance checks. |
| Pin mise tools with broken latest installs | dotfiles commit `cb18267` (Jul 8) | Out of scope | Nate's personal `mise.toml` pins working around specific broken tool releases in his own environment; not a generalizable pattern. |
| Add `dotf outdated` command for pinned tool upgrades | dotfiles commit `96f24de` (Jul 9) | Out of scope | Nate's Ruby dotfiles runner CLI (`bin/dotf`) internals; dev-hooks has no equivalent runner, and mise's own `mise outdated` already covers the same need for mise-managed tools. |
| Use Claude Code to source job candidates: describe the role, find 100 with links/pitches, output an artifact | feed item 2026-07-05 (https://x.com/_catwu/status/2073806626965049686) | Out of scope | Recruiting/hiring workflow; no dev-workflow hook surface. |
| Enable always-on remote control for Claude Code via `remoteControlAtStartup: true` in `~/.claude/settings.json` | feed item 2026-07-05 (https://x.com/HamelHusain/status/2073807874036543728) | Out of scope | A standalone Claude Code convenience setting with no interaction with any existing dev-hooks hook (unlike the `autoMemoryEnabled` note in Run 4, which was implemented specifically because it conflicted with `memory-reminder.sh`). User/runtime config, not a plugin concern. |
| Claude/Fable prompting: delete old verbose instructions, give the hardest problem, ask for proof before "done", use a second fresh agent to review | feed item 2026-07-05 (https://x.com/itsolelehmann/status/2073838079899537774) | Duplicate | "Ask for proof before done" -> `but-for-real`/`verify-work.sh`; "second fresh agent review" -> `review-reminder.sh`/`board`. |
| AI code review routing: read critical code (auth/money) yourself, decompose big PRs, verify with tests/evals, never let the writing agent also review its own work | feed item 2026-07-06 (https://x.com/altryne/status/2073950674543600019) | Duplicate | "Never let the writing agent review itself" is exactly why `review-reminder.sh` nudges toward `/code-review`/`board`/a fresh subagent rather than self-review; PR decomposition and critical-path reading are user judgement calls with no hook surface. |
| Prototype UI faster than code: screenshot current UI, ask an image-gen model for variants, turn the chosen mock into a working prototype | feed item 2026-07-06 (https://x.com/petergyang/status/2074135084324774312) | Out of scope | Image-gen-driven UI design workflow; no dev-workflow hook surface. |
| Push AI models with maximally ambitious asks first to find their ceiling, then dial back | feed item 2026-07-06 (https://x.com/emollick/status/2074137233607590328) | Out of scope | Prompting tip; no hook surface. |
| In Codex desktop, double-tap a shortcut to send an "Appshot" capturing the frontmost window as context | feed item 2026-07-06 (https://x.com/gabrielchua/status/2074158639791948273) | Out of scope | Codex (ChatGPT) desktop-specific feature; no Claude Code equivalent. |
| Five copy-paste prompts for a top-tier model: high-leverage tasks, business assessment, pre-ship bug hunt, project planning, refactor your AI skills library | feed item 2026-07-06 (https://x.com/petergyang/status/2074206798631071796) | Out of scope | Generic prompting-tips listicle; "pre-ship bug hunt" already covered by `review-reminder.sh`/`but-for-real`, the rest have no hook surface. |
| For AI evals: don't ask the model to "find issues" — build a review UI, annotate traces into a failure taxonomy, re-review periodically | feed item 2026-07-06 (https://x.com/HamelHusain/status/2074242605634949306) | Out of scope | LLM evaluation methodology; no dev-workflow hook surface (same reasoning as prior eval-methodology entries). |
| Prompt template to audit agent session logs across machines via SSH/jq, extract recurring failures, surface the single highest-leverage fix | feed item 2026-07-07 (https://x.com/cathrynlavery/status/2074289056452878656) | Duplicate | Same mission as `weekly-automation-review` (recurring-failure review, one prioritized recommendation); the cross-machine SSH aggregation is an infra detail, not a different mechanism. |
| Walk-driven development: dictate a long audio note on a walk, have an agent turn it into docs/tasks | feed item 2026-07-07 (https://x.com/geoffreylitt/status/2074501584596226505) | Out of scope | Personal workflow tied to voice dictation; no dev-workflow hook surface. |
| For long-running Codex tasks, screenshot the current state and feed it back to keep the agent oriented | feed item 2026-07-07 (https://x.com/gabrielchua/status/2074505580207862185) | Out of scope | Codex-specific; no Claude Code equivalent. |
| Use an AI agent as chief of staff: consolidate calendar meetings into focus blocks weekly | feed item 2026-07-07 (https://x.com/petergyang/status/2074527669883162829) | Out of scope | Personal calendar management; not dev. |
| Pre-research restaurants near you so you can query by time/distance/diet later | feed item 2026-07-07 (https://x.com/NickADobos/status/2074561088495260091) | Out of scope | Personal/consumer workflow; not dev. |
| Give a coding agent persistent browser/Gmail/Drive tools plus a long-running goal to grind through tax prep | feed item 2026-07-08 (https://x.com/0xSero/status/2074803793804292301) | Out of scope | Personal task automation; not dev. |
| Improve agents by capturing user corrections as labeled examples fed back into context/memory, more valuable than synthetic tests | feed item 2026-07-08 (https://x.com/Saboo_Shubham_/status/2074899257652597051) | Deferred | Genuinely adjacent to `memory-reminder.sh`, but reliably detecting "the user just corrected the agent" from a hook (vs. any other follow-up message) has no clean trigger — a false-positive-prone heuristic would poison memory with non-corrections. Revisit if a concrete, low-false-positive detection signal emerges. |
| Draft essays by brain-dumping into ChatGPT Voice on a walk, then have it structure a first draft | feed item 2026-07-08 (https://x.com/steipete/status/2074923306596389234) | Out of scope | Personal writing workflow tied to ChatGPT Voice; not dev, and not Claude. |
| Use Pinokio to run local open-source AI models as a cheap alternative to paid APIs | feed item 2026-07-08 (https://x.com/emollick/status/2074930119173460007) | Out of scope | Local-LLM hosting tool; no bearing on a Claude Code plugin. |
| Build a custom agent harness (e.g. Claude SDK) for a repeat task like bug triage to stop the micromanaging-chat treadmill | feed item 2026-07-08 (https://x.com/clairevo/status/2074935469381722154) | Duplicate | Exactly the `commit-digest`/`weekly-automation-review` pattern (a custom harness for a repeat task, run on a schedule) already in place — this very run is an instance of it. |

---

## 2026-07-05 (Run 10)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-06-25: none new (most recent commits on `main` are `0eddfc2`/`54757ec`/`270dfe8` from Jun 25, already reviewed in Run 8)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-06-30 to 2026-07-05 (16 items; window is 7 days back from 2026-07-05, several items in the Jun 28–Jul 01 overlap with Run 9's stated window were re-checked but turned out already logged verbatim, so only genuinely new items are rowed below)

PRs opened this run:
- dev-hooks [#14 feat(dev-hooks): add change-summary-reminder Stop hook](https://github.com/mickzijdel/dev-hooks/pull/14) — inspired by feed item 2026-07-04 (thdxr)
- rails-toolkit [#7 feat: add rails-i18n skill](https://github.com/mickzijdel/rails-toolkit/pull/7) — own idea (gap: no dedicated I18n guide despite passing mentions in `rails-mailers`/`rails-testing`)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| After a big agent change, ask for a per-file summary of edits instead of reading the diff — anomalies pop out and 1-2 follow-up prompts fix them | feed item 2026-07-04 (https://x.com/thdxr/status/2073238046296924466) | **Implement** | dev-hooks PR #14 opened. New Stop hook `change-summary-reminder.sh`: nudges a plain-language per-file summary once per session when ≥3 files changed, distinct from `big-change-reminder.sh` (diff size) and `review-reminder.sh` (run-a-review). |
| Add `rails-i18n` skill (own idea) | own idea | **Implement** | rails-toolkit PR #7 opened. Locale organization, lazy lookup, pluralization, number/date/currency formatting, per-request locale selection, fallbacks, `i18n-tasks`, translation-coverage testing. |
| Combine the X MCP with Claude Live Artifacts to build a self-refreshing custom analytics dashboard | feed item 2026-06-30 (https://x.com/kr0der/status/2071850725311697264) | Out of scope | X/Twitter-specific MCP + personal analytics dashboard; no dev-workflow hook surface. |
| Run a 'premortem' with Claude: tell it the plan already failed 6 months from now and ask how it died, to surface hidden risks | feed item 2026-06-30 (https://x.com/itsolelehmann/status/2071879321535619222) | Duplicate | Exactly the mechanism of the existing `premortem` skill (thinking-tools): assert the failure as fact, work backwards. |
| Route all inbound info (feeds, articles, YouTube, news, X, LinkedIn) through an agent that auto-summarizes into a single inbox | feed item 2026-06-30 (https://x.com/intellectronica/status/2071938033440763985) | Out of scope | Personal information-management workflow; no dev-workflow hook surface. |
| Have coding agents write Notion explainer docs with embedded HTML widgets in a shared space | feed item 2026-07-01 (https://x.com/geoffreylitt/status/2072405278901850508) | Out of scope | Notion-specific integration; no Claude Code plugin surface. |
| Point Codex at a conference's session list to download, transcribe, and summarize talks | feed item 2026-07-01 (https://x.com/steipete/status/2072433013624033282) | Out of scope | Codex-specific, narrow personal-research workflow. |
| On long agent runs, explicitly instruct the model to report in plain language or it drifts into weird internal cadence | feed item 2026-07-02 (https://x.com/emollick/status/2072543365124481045) | Duplicate | Same author/idea as the Run 4 entry ("Ask Claude to report in plain English..."), already decided Out of scope — prompting tip with no hook surface. |
| Connect Granola to Claude Code via MCP to turn meeting transcripts into action dashboards | feed item 2026-07-02 (https://x.com/itsolelehmann/status/2072628018275627368) | Out of scope | Granola-specific meeting-notes product; no dev-workflow hook surface. |
| Karpathy's reader3 workflow: read a chapter yourself, feed it to an LLM for explanation/Q&A, save notes to a wiki | feed item 2026-07-02 (https://x.com/itsolelehmann/status/2072678166402048478) | Deferred | Same personal-learning territory as the Run 2 "`/teach` skill" entry (also Deferred); still no dev-workflow trigger event to hang a skill on. |
| Tell the coding agent to pick a lower-power model in a subagent for appropriate tasks using its own judgment | feed item 2026-07-03 (https://x.com/simonw/status/2073117641020215566) | Out of scope | Model-selection/cost tip; reasoning-budget and model choice are user/runtime config, not something a hook enforces (same reasoning as the Run 2 "reasoning budget" Rejected entry). |
| Bypass bad social APIs by having Codex generate video clips with ffmpeg and drive Meta Business Suite/TikTok UIs via browser use | feed item 2026-07-03 (https://x.com/petergyang/status/2073115061355532429) | Out of scope | Social-media marketing automation; not dev. |
| When Codex produces poor UI, prompt it to 'use imagegen to re-imagine this design and implement that' | feed item 2026-07-04 (https://x.com/steipete/status/2073277317464682723) | Out of scope | UI-design prompting technique tied to Codex/imagegen; same territory as the Run 5 "avoid AI design slop" Out-of-scope entry. |
| In Claude Code, drag a chat from the sidebar into the main view to create a split-pane | feed item 2026-07-04 (https://x.com/kr0der/status/2073396616191672484) | Out of scope | Built-in Claude Code UI feature tip; nothing to change in this plugin repo. |
| Run Claude as a final pre-release reviewer on your work | feed item 2026-07-05 (https://x.com/simonw/status/2073574214280544746) | Duplicate | Covered by `review-reminder.sh` + `board` + the `/code-review` and `/security-review` skills. |
| Use AI to audit non-code work: try prompts like 'write the eulogy for my business as if it died in 2028' | feed item 2026-07-05 (https://x.com/cathrynlavery/status/2073621820113334643) | Duplicate | Same premortem-by-another-framing as the `itsolelehmann` row above; both are the existing `premortem` skill's mechanism. |
| Nine prompt moves for Claude: blindspot pass, ask for options, throwaway drafts, interview-me, show-don't-explain, plan-first, decision notes, self-quiz, teach-to-judge | feed item 2026-07-05 (https://x.com/itsolelehmann/status/2073740677175996453) | Duplicate | A listicle whose individual moves are already covered piecemeal: blindspot pass → `board`/`premortem`; plan-first → `plan-reminder.sh`; decision notes → `adr`; self-quiz/teach-to-judge → `self-rate` + `quiz-me` (added Run 8). No single novel gap large enough for its own skill. |

---

## 2026-07-01 (Run 9)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-06-25: none new (most recent commits on `main`, `0eddfc2`/`54757ec`/`270dfe8` from Jun 25, already reviewed in Run 8)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-06-29 to 2026-07-01 (7 items)

PRs opened this run:
- rails-toolkit [#6 feat: add rails-mailers skill](https://github.com/mickzijdel/rails-toolkit/pull/6) — own idea (gap: no dedicated ActionMailer guide despite deep coverage of jobs/API/migrations)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add `rails-mailers` skill (own idea) | own idea | **Implement** | rails-toolkit PR #6 opened. Shallow mailers triggered from commit hooks, multipart+i18n templates, previews, `letter_opener` local delivery, delivery-job error handling (reusing `rails-jobs` Pattern 7), bounce/complaint suppression, and mailer testing patterns. |
| Chain agent slash-commands (`/ultracode` → `/deep-research` → one-shot implementation → `/code-review` → PR) to build small personal tools | feed item 2026-06-30 (https://x.com/nibzard/status/2072070854825963782) | Duplicate | Composes existing Claude Code skills already present in this session's toolset (`deep-research`, `code-review`); no new hook/skill capability to add. |
| Ship agent PRs from a single Slack message by layering CI, lint, security scans, e2e tests, and an automated QA bot that records GIFs of itself testing | feed item 2026-06-30 (https://x.com/alvinsng/status/2072078751010316372) | Deferred | The CI/lint/test-before-ship half is already covered by `verify-work.sh` + `but-for-real`; the GIF-recording QA bot needs browser-recording infra beyond a shell hook's scope, and the Slack trigger is environment-specific. Revisit if a lightweight "attach visual proof of testing" pattern emerges for `verify-work.sh`. |
| Five concrete agent workflows: inspect codebase, monitor Slack for customer signal, prep meetings, pressure-test decisions, build throwaway agents for messy ops | feed item 2026-06-29 (https://x.com/petergyang/status/2071690793899974773) | Duplicate / Out of scope | "Pressure-test decisions" is covered by `premortem` + `board`; Slack monitoring, meeting prep, and throwaway ops agents are business/personal workflows with no dev-hook surface. |
| When going AI-first, layer small autonomous agent loops (triage, PR review, comment-to-commit) onto your existing process incrementally rather than rebuilding from scratch | feed item 2026-06-29 (https://x.com/dexhorthy/status/2071649145077874983) | Duplicate | `weekly-automation-review` already recommends 1–2 incremental automation opportunities per run rather than a wholesale rebuild. |
| Build a personal 4-part model benchmark (notes→PRD, prototypes, bug hunting, persona) to decide whether to adopt a new LLM instead of vibe-checking | feed item 2026-06-30 (https://x.com/clairevo/status/2072101101021847962) | Out of scope | About evaluating and switching underlying LLM providers/models; this plugin suite is Claude Code-specific tooling, not a multi-model evaluation harness. |
| Prep talks by recording a draft video, then have Claude Code convert it to a Notion page with slides+transcript and attach reviewer feedback as inline comments | feed item 2026-07-01 (https://x.com/geoffreylitt/status/2072110805089435973) | Out of scope | Personal talk-prep/Notion workflow; no dev-workflow hook surface. |
| Use Riverside's Claude MCP integration to record, transcript-edit, auto-clip, draft a newsletter, and schedule social posts in one agentic workflow | feed item 2026-06-30 (https://x.com/itsolelehmann/status/2072031800134943078) | Out of scope | Podcast/media production and social-scheduling workflow; not dev. |

---

## 2026-06-29 (Run 8)

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-06-25: `0eddfc2` (merge #457), `54757ec`, `270dfe8` (all Jun 25)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-06-26 to 2026-06-29 (16 items)

PRs opened this run:
- dev-hooks [#13 feat(thinking-tools): add quiz-me skill](https://github.com/mickzijdel/dev-hooks/pull/13) — inspired by geoffreylitt feed item 2026-06-28
- rails-toolkit [#5 feat: add rails-logging skill](https://github.com/mickzijdel/rails-toolkit/pull/5) — own idea (gap: no dedicated observability/logging guide)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Have coding agents quiz developers on their code changes | feed item 2026-06-28 (https://x.com/geoffreylitt/status/2071319131144790064) | **Implement** | dev-hooks PR #13 opened. Added `quiz-me` to thinking-tools: surveys diff, constructs 4–6 targeted questions (recall/reasoning/implication/trace/edge-case), presents one at a time, scores and explains each answer, ends with a comprehension rating. |
| Add `rails-logging` skill (own idea) | own idea | **Implement** | rails-toolkit PR #5 opened. No dedicated observability guide existed; `rails-performance` covers ETags/fragment caching but not Lograge, tagged logging, Sentry integration, health check endpoints, or log rotation. |
| Speed up system package checks (bulk `brew list`) | dotfiles commit `270dfe8` (Jun 25) | Out of scope | macOS Homebrew-specific optimization; dev-hooks uses mise for all tool management. |
| Merge PR #457 (bulk system package checks) | dotfiles commit `0eddfc2` (Jun 25) | Out of scope | Merge commit for `270dfe8`; same reasoning. |
| Pin fish version in integration tests (redux) | dotfiles commit `54757ec` (Jun 25) | Duplicate | Same commit message as `ecec1d4` already logged in Run 7; fish-specific regardless. |
| Notion + Cursor task decomposition into a Notion board | feed item 2026-06-26 (https://x.com/geoffreylitt/status/2070621331838918802) | Out of scope | Notion-specific integration; no Claude Code plugin surface. |
| Configure agents to push status updates rather than being polled | feed item 2026-06-26 (https://x.com/intellectronica/status/2070458678575346008) | Deferred | Interesting inversion (push vs poll) but no concrete hook trigger. `commit-digest` + `weekly-automation-review` already use PushNotification for agent-initiated updates. Revisit if a generalized "agent pushes to X" sink pattern emerges. |
| Browser agents complete vendor signup flows | feed item 2026-06-26 (https://x.com/thdxr/status/2071367699955945704) | Out of scope | Browser automation for account creation; no dev-workflow hook surface. |
| Agents auto-update changelogs from PRs, monitor Sentry errors, review code, test workflows | feed item 2026-06-26 (https://x.com/amirmxt/status/2070326611715461391) | Deferred | Four-part tip; Sentry monitoring addressed in rails-logging PR #5. Auto-changelog from PRs has no hook trigger (Stop hooks don't see merged PRs). Code review covered by `review-reminder.sh`; workflow testing by `verify-work.sh`. |
| Browser trip research (flight/hotel scraping) | feed item 2026-06-26 (https://x.com/petergyang/status/2070353698140958818) | Out of scope | Personal travel planning; no dev-workflow surface. |
| GitHub Copilot code review now reads AGENTS.md | feed item 2026-06-27 (https://x.com/github/status/2070980235873694138) | Deferred | dev-env-setup already documents the AGENTS.md/CLAUDE.md symlink convention; worth noting Copilot reads AGENTS.md in the skill when it's next touched, but too small for its own PR now. |
| Health data automation digest via MCP server | feed item 2026-06-27 (https://x.com/petergyang/status/2070906940352520477) | Out of scope | Personal health/wearable data workflow; not dev. |
| Run an agent team via Telegram with scheduled tasks and escalation | feed item 2026-06-28 (https://x.com/Saboo_Shubham_/status/2071293463447097625) | Out of scope | Telegram-specific agent orchestration; no Claude Code equivalent. |
| PMs grant agents read-only repository access to track PRs | feed item 2026-06-28 (https://x.com/petergyang/status/2071292628302434361) | Out of scope | Workflow/role tip for managers; no hook surface. |
| Use Codex desktop for remote agent work (syncs sessions across devices) | feed item 2026-06-28 (https://x.com/HamelHusain/status/2071266938375016515) | Out of scope | Codex (ChatGPT) desktop feature; no Claude Code equivalent. |
| Unified agent notification aggregator (centralized dashboard) | feed item 2026-06-28 (https://x.com/intellectronica/status/2071175551440875582) | Out of scope | Personal dashboard concept; no hook/skill surface in a code-workflow plugin. |
| Binary pass/fail LLM eval judges instead of numeric scales | feed item 2026-06-28 (https://x.com/HamelHusain/status/2071049082723020900) | Out of scope | LLM evaluation methodology; no dev-workflow hook surface. |

---

## 2026-06-25 (Run 7)

Sources scanned:
- `nateberkopec/dotfiles` — commits 2026-06-18 to 2026-06-25: `31a9810` (merge), `0a15edd`, `798875a` (merge), `08a905c`, `ecec1d4`, `2d21bb6`, `eddeeda`, `ddac100` (merge), `9f2cedd` (merge), `c92dc1d`, `a669b5f`, `0524b66` (merge), `bca6e90`, `b75e646` (merge), `e78c087` (merge), `8ac49b7` (merge), `d1c1fc9` (merge), `68f88d6`, `cc2f46b`, `8be6615`, `8835cdb`, `efbb3e2`, `03bc379`, `dd469f7` (merge), `fa6b927`, `4d203e3` (merge), `fcadb4d` (merge), `59e7c25`, `c17c16a`, `dd9f6ff` (merge), `e64ae06` (merge), `09dd7c4` (merge), `6f08a99`, `b01bd96` (merge), `32d8898` (merge)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-06-21 to 2026-06-25 (21 items; includes 2 Jun 21 items not captured in Run 6)

PRs opened this run:
- dev-hooks [#12 feat(thinking-tools): add adr skill](https://github.com/mickzijdel/dev-hooks/pull/12) — inspired by nateberkopec/dotfiles commit `bca6e90` ("Add ADRs for project philosophy")
- rails-toolkit [#4 feat: add rails-migrations skill](https://github.com/mickzijdel/rails-toolkit/pull/4) — own idea (gap: toolkit covers performance/DB performance but had no dedicated safe migration guide)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add ADRs for project philosophy | dotfiles commit `bca6e90` (Jun 22) | **Implement** | dev-hooks PR #12 opened. Added `adr` skill to thinking-tools: Nygard format (Context / Decision / Consequences), storage in `docs/decisions/`, CLAUDE.md integration tip, composition with `board` / `premortem` / `agent-handoff`. |
| Add `rails-migrations` skill (own idea) | own idea | **Implement** | rails-toolkit PR #4 opened. `rails-core` rule 5 covers the nullable-column multi-step; added full treatment: `strong_migrations`, concurrent indexes, `ignored_columns` column removal, dual-write column rename, `in_batches` backfills, column type changes, reversibility. |
| Update CLAUDE.md | dotfiles commit `c92dc1d` (Jun 22) | Out of scope | Personal dotfiles Claude config; no generalizable hook surface. |
| Remove beautiful mermaid skill | dotfiles commit `a669b5f` (Jun 22) | Out of scope | dev-hooks does not include this skill; no change needed. |
| Run aube migration with aube on PATH | dotfiles commit `68f88d6` (Jun 22) | Deferred | aube adoption deferred in Runs 2, 3, 4; changing the invocation path doesn't change the feature assessment. |
| Limit brew upgrades to managed formulae | dotfiles commit `cc2f46b` (Jun 22) | Out of scope | macOS Homebrew-specific; dev-hooks uses mise. |
| Raise on migration command failures | dotfiles commit `8be6615` (Jun 22) | Out of scope | Nate's dotfiles runner framework; not related to Rails migrations or dev-hooks hooks. |
| Skip migrations on fresh machines | dotfiles commit `8835cdb` (Jun 22) | Out of scope | Nate's dotfiles runner; same as above. |
| Skip system packages when installed | dotfiles commit `efbb3e2` (Jun 22) | Out of scope | System package management outside dev-env-setup scope. |
| Add CI no-op convergence test | dotfiles commit `03bc379` (Jun 22) | Deferred | Verifying that `dev_env_check.sh` is idempotent (running twice produces no changes) is sound, but adding a full convergence run to CI requires provisioning a dev environment inside CI — more infrastructure than this skill adds alone. Revisit if a lightweight check-mode emerges for `dev_env_check.sh`. |
| Refactor duplicated launchctl checks | dotfiles commit `fa6b927` (Jun 22) | Out of scope | macOS launchctl-specific helper refactoring. |
| Route runner validation through collect_errors | dotfiles commit `c17c16a` (Jun 22) | Out of scope | Nate's Ruby dotfiles runner internals. |
| Extract shared CommandHelpers and PlatformRestrictable modules | dotfiles commit `6f08a99` (Jun 22) | Out of scope | Nate's Ruby dotfiles runner internals. |
| dotf-lockfile | dotfiles commit `b01bd96` (Jun 22) | Duplicate | dev-hooks uses `mise.lock` for pinned tool checksums/Cosign/SLSA — same goal. |
| find-fish-path memoization | dotfiles commit `32d8898` (Jun 22) | Out of scope | Fish shell-specific. |
| dotf-upgrade-mise-updates | dotfiles commit `09dd7c4` (Jun 22) | Out of scope | Nate's dotfiles runner handling of `mise` upgrades; not applicable. |
| shared-config-injection | dotfiles commit `dd9f6ff` (Jun 22) | Out of scope | Nate's Ruby dotfiles runner internals. |
| Pin fish to 4.7.1 | dotfiles commit `0a15edd` (Jun 25) | Out of scope | Fish shell-specific. |
| Pin fish version in integration tests | dotfiles commit `ecec1d4` (Jun 25) | Out of scope | Fish shell-specific. |
| Skip macOS update notice step in CI | dotfiles commit `08a905c` (Jun 25) | Out of scope | macOS-specific CI tweak. |
| Allow GPG signing fingerprints in secret scan | dotfiles commit `2d21bb6` (Jun 25) | Out of scope | Personal GPG fingerprint allowlist for gitleaks; dev-hooks' `.gitleaks.toml` template does not include personal signing keys. |
| Update Git signing key | dotfiles commit `eddeeda` (Jun 25) | Out of scope | Personal Git config. |
| Agents can self-poison context via stray words written into your repo; watch for terms the agent keeps reintroducing and blocklist them | feed item 2026-06-25 (https://x.com/nibzard/status/2070065202091966671) | Deferred | Genuine risk in hook-heavy repos where agents write to CLAUDE.md and skill files. No concrete hook surface — a hook can't enumerate reintroduced terms without project-specific blocklists. Revisit if a PostToolUse(Write/Edit) pattern emerges that can check for placeholder or meta-instruction text leaking into production files. |
| Use Codex with the Chrome tool and a /goal command to triage and clean out your LinkedIn inbox automatically | feed item 2026-06-24 (https://x.com/clairevo/status/2069843321032466720) | Out of scope | LinkedIn/Codex-specific; no dev-workflow hook surface. |
| Run open-weights GLM 5.2 as your default in Claude Code and Cursor via OpenRouter for near-Opus quality at a fraction of the cost | feed item 2026-06-24 (https://x.com/clairevo/status/2069828122640548204) | Rejected | About replacing Claude with non-Claude models inside Claude Code; outside the scope of a Claude Code plugin. |
| Three reusable AI workflows: nightly Obsidian web-clipper digest, weekly cron security/codebase audits, and scraped "domain expert" skills for new tools | feed item 2026-06-24 (https://x.com/chasing_next/status/2069823113202684309) | Deferred | Security audits covered by dev-env-setup CI templates + `rails-audit`; weekly reviews by `commit-digest` + `weekly-automation-review`. The "scraped domain expert skills" technique (building skills from a tool's own docs automatically) is interesting but meta-applies to how this plugin is built rather than being a skill in it. Revisit if a concrete target emerges. |
| Gemini 3.5 Flash computer use can audit a docs page by navigating it, running its code snippets, and returning an issues report | feed item 2026-06-24 (https://x.com/_philschmid/status/2069819170477293863) | Out of scope | Gemini-specific feature; no Claude Code equivalent. |
| Eight concrete ways to use Claude-in-Slack as a teammate | feed item 2026-06-24 (https://x.com/itsolelehmann/status/2069704768138744200) | Out of scope | Slack integration patterns; no dev-workflow hook surface. |
| Build org-specific Claude skills (e.g., a /treasury skill) to automate domain workflows | feed item 2026-06-23 (https://x.com/emollick/status/2069486790075908261) | Out of scope | The concept is exactly what dev-hooks already does; no new hook surface. |
| Stop iterating on one-off prompts; build a reusable artifact (rubric, checklist, PRD template) and version-control edits based on eval results | feed item 2026-06-23 (https://x.com/Saboo_Shubham_/status/2069473303992115607) | Deferred | Sound prompt-engineering principle; no concrete hook trigger (can't fire on "iterate on a prompt"). Revisit if a "skill eval" pattern emerges. |
| Use ChatGPT/Claude browser & computer-use plugins for real-world chores like taxes, legal paperwork, shopping, and ticket buying | feed item 2026-06-23 (https://x.com/0xSero/status/2069472414736765107) | Out of scope | Consumer task automation; no dev-workflow hook surface. |
| A reusable sales-call workflow: auto-transcribe with Tactiq, then run a structured prompt extracting pains, objections, fit, and follow-ups | feed item 2026-06-23 (https://x.com/chasing_next/status/2069454029420397047) | Out of scope | Sales/CRM workflow; not dev. |
| Disable Claude Code's runaway deep-research skill by adding Skill(skill:deep-research) to the deny list in ~/.claude/settings.json | feed item 2026-06-23 (https://x.com/kr0der/status/2069392784919015557) | Out of scope | Meta-tip about managing Claude Code skill permissions via settings.json; already supported by Claude Code's built-in allowlist system. No plugin hook surface. |
| Store AI agent context docs (plans, research) outside your git repo so they survive branch switches and stay easy to share/archive | feed item 2026-06-22 (https://x.com/dexhorthy/status/2069143768901791934) | Deferred | Interesting complement to `plan.md`-in-repo, but contradicts the current agent-handoff pattern (plan.md lives in the repo so it's part of the git context Claude reads). Revisit if a persistent out-of-repo context store (e.g. `~/.claude/project-context/`) becomes a first-class Claude Code feature. |
| Install Gemini's official 'skills' package in Claude Code/Cursor/Codex to give agents up-to-date API rules and auto-migrate apps with one prompt | feed item 2026-06-22 (https://x.com/_philschmid/status/2069137029359645007) | Out of scope | Gemini-specific skills package; not applicable to a Claude Code plugin. |
| For agentic work on huge codebases, use a goal/loop pattern with a verifier to kill false positives | feed item 2026-06-22 (https://x.com/clairevo/status/2069129613427831169) | Duplicate | Covered by `but-for-real` + `verify-work.sh`. |
| Generate videos in Codex/Claude Code by installing HyperFrames, gathering assets, and writing a frame.md | feed item 2026-06-22 (https://x.com/petergyang/status/2069074216406954034) | Out of scope | Video generation workflow; not dev. |
| Use Codex's /side thread to check progress, get summaries of done/blocked work, then push refined instructions back to the main thread | feed item 2026-06-22 (https://x.com/gabrielchua/status/2069063939908841626) | Out of scope | Codex (ChatGPT desktop) feature; no Claude Code equivalent. |
| OpenAI's moderation endpoint is free for both text and images — useful for adding content safety checks to AI features at no cost | feed item 2026-06-22 (https://x.com/kr0der/status/2068997679229927848) | Out of scope | OpenAI-specific API; no bearing on a dev-workflow hooks plugin. |
| For agentic video/visual generation, have the LLM output HTML/CSS/JS as the substrate — LLMs lack visual intelligence but express aesthetics natively in code | feed item 2026-06-21 (https://x.com/petergyang/status/2068755908319236338) | Out of scope | Visual/design methodology; no dev-workflow hook surface. |
| For non-code knowledge work in agentic tools, prompt to preserve process artifacts (alternatives, failed attempts, learning loops), not just final deliverables | feed item 2026-06-21 (https://x.com/emollick/status/2068729258176819253) | Deferred | Principle complements `memory-reminder.sh` (captures structured memories) and `agent-handoff` (plan.md coordination). A concrete extension would be adding guidance to capture failed attempts in the memory format. Revisit if a specific "capture-what-didn't-work" event pattern is identified. |

---

## 2026-06-21 (Run 6)

Sources scanned:
- `nateberkopec/dotfiles` — commits 2026-06-18 to 2026-06-21: `bf75247`, `4f9464f`, `baba474`, `e8cca35`, `6f0a951`, `fa7a72d`, `6678423`, `a468864`, `13d1dcf`, `77c479a`, `bce944f`, `4daad56`, `a44493f`, `09af58d`, `fac3b04`, `920b98a`, `1fb8f31`, `8fc04ef`, `9ad0c0d`, `897e500`, `2516a51`, `777ecd5`, `094b0dd`, `041aca7`, `ca5138d` (all since Run 5; heavy activity around `mise system`, fish, GitHub Actions pinning, aqua)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-06-18 to 2026-06-21 (17 items)

PRs opened this run:
- dev-hooks [#11 feat(thinking-tools): add grill-me adversarial code review skill](https://github.com/mickzijdel/dev-hooks/pull/11)
- rails-toolkit [#3 feat: add rails-action-mailer skill](https://github.com/mickzijdel/rails-toolkit/pull/3) — own idea (gap: `rails-jobs` references mailers; no dedicated guide existed)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Matt Pocock's `/grill-me` skill: parallel adversarial subagents attack code for bugs, edge cases, and security holes, then a chairman synthesises | feed item 2026-06-21 (https://x.com/ivanfioravanti/status/2068592504023461967) | **Implement** | dev-hooks PR #11 opened. Added `grill-me` skill to thinking-tools: Bug Hunter / Security Auditor / Edge-Case Seeker / Performance Skeptic panel, distinct from `code-simplifier` (style) and `board` (idea critique). |
| Add `rails-action-mailer` skill (own idea) | own idea | **Implement** | rails-toolkit PR #3 opened. `rails-jobs` already references `ExportMailer.completed(self).deliver_later` and `AccountMailer.invitation(self)` without a companion guide. Added 9 patterns: shallow mailers, `deliver_later` everywhere, multi-part templates, `ApplicationMailer` defaults, URL generation, previews, testing, storage-URL attachments, SMTP credentials. |
| Fix `mise system` package commands | dotfiles commits `bf75247`/`4f9464f` (Jun 21) | Out of scope | macOS `mise system` command bugs; dev-env-setup standard focuses on project-level tool management, not system packages. |
| Fix fish path lookup when `mise fish` is missing | dotfiles commits `baba474`/`e8cca35` (Jun 20) | Out of scope | fish shell-specific; dev-hooks targets bash/zsh. |
| Move CLI packages to aqua | dotfiles commit `fa7a72d` (Jun 20) | Deferred | aqua is a provenance-checking tool manager; dev-env-setup standard uses mise for all tool pinning and already achieves the same provenance goals via `mise.lock` + Cosign/SLSA (v11+). Same reasoning as the aube deferred entries in Runs 2 and 3. |
| Install fish with mise on macOS | dotfiles commits `6678423`/`a468864` (Jun 20) | Out of scope | fish shell-specific. |
| Skip fish check without fish in non-admin CI / Keep non-admin integration lightweight | dotfiles commits `13d1dcf`/`bce944f`/`4daad56` (Jun 20) | Out of scope | Nate's non-admin CI variant; dev-hooks CI has no such mode. |
| Teach dev env audit to pin GitHub Actions | dotfiles commits `77c479a`/`a44493f` (Jun 20) | Deferred | dev-env-setup already has `check_action_refs.sh` (a separate compliance script that `git ls-remote`s every `uses:` pin) plus the `ci-action-ref-reminder` hook. Integrating pinning into `dev_env_check.sh`'s compliance output would be nice but duplicates existing coverage. Revisit if the checker grows a machine-readable report format. |
| Pin GitHub Actions to SHAs | dotfiles commit `920b98a` (Jun 20) | Duplicate | Same theme as `a44493f`; both already covered by `check_action_refs.sh` + `ci-action-ref-reminder`. |
| Retry Homebrew bundle installs | dotfiles commit `09af58d` (Jun 20) | Out of scope | macOS Homebrew-specific; dev-hooks uses mise. |
| Simplify large file check (replace Ruby script with awk one-liner) | dotfiles commits `fac3b04`/`9ad0c0d` (Jun 20) | Out of scope | dev-hooks already uses the `check-added-large-files` hk builtin, which is already simpler than Nate's old approach. No change needed. |
| Fallback when `mise system` is unavailable | dotfiles commit `1fb8f31` (Jun 20) | Out of scope | macOS `mise system` fallback; same as `4f9464f`. |
| Use `mise system` for system package installs | dotfiles commits `8fc04ef`/`897e500` (Jun 20) | Out of scope | System-package management is outside dev-env-setup's scope. |
| Extract home file set resolution | dotfiles commit `2516a51` (Jun 20) | Out of scope | Refactoring of Nate's dotfiles runner internals. |
| Route web providers back to Exa | dotfiles commits `777ecd5`/`041aca7` (Jun 20) | Out of scope | Pi agent web provider config; not applicable. |
| Remove missing repo intent doc reference | dotfiles commits `094b0dd`/`ca5138d` (Jun 20) | Out of scope | Documentation cleanup in Nate's dotfiles skill; not applicable. |
| Use cron jobs to trigger Codex `/goal` commands for automated recurring tasks | feed item 2026-06-21 (https://x.com/intellectronica/status/2068644098970644925) | Duplicate | Covered by `commit-digest` + `weekly-automation-review` as scheduled recurring agents. |
| Auto-generate feature documentation from repositories with Cognition's DeepWiki | feed item 2026-06-21 (https://x.com/kr0der/status/2068556522888761685) | Out of scope | Cognition/DeepWiki-specific tool; no Claude Code equivalent hook/skill surface. |
| Feed older academic papers to frontier models to identify errors and extend arguments | feed item 2026-06-21 (https://x.com/emollick/status/2068507998343885284) | Out of scope | Academic research methodology; no dev-workflow surface. |
| Use Visual Plan skills to make Claude produce structured agent-native plans before coding | feed item 2026-06-20 (https://x.com/Saboo_Shubham_/status/2068349529855078619) | Duplicate | Covered by `board` (adversarial planning critique) + `plan-reminder` hook (keeps plan.md current). |
| Configure global AGENTS.md to automatically spawn and manage Codex subagents | feed item 2026-06-20 (https://x.com/intellectronica/status/2068321664903823458) | Out of scope | Codex/ChatGPT-specific; no Claude Code equivalent. |
| Add "Use sub agents as needed" to prompts to parallelise workstreams | feed item 2026-06-20 (https://x.com/Dimillian/status/2068228064572588056) | Out of scope | Prompting tip; no hook surface. |
| Use Codex browser and computer-use capabilities to build web UI automation workflows | feed item 2026-06-20 (https://x.com/petergyang/status/2068175172960690266) | Out of scope | Codex-specific; no Claude Code equivalent. |
| Transfer Codex environment between machines by copying the home folder | feed item 2026-06-19 (https://x.com/Dimillian/status/2068066242997477567) | Out of scope | Codex/ChatGPT home-folder migration; no Claude Code equivalent. |
| Structure agent work as loops reading current/desired state for incremental changes | feed item 2026-06-19 (https://x.com/dexhorthy/status/2067973141289414862) | Out of scope | Methodology tip; no concrete hook surface. |
| Codex Record-and-Replay converts manual task execution into reusable automation | feed item 2026-06-19 (https://x.com/0xSero/status/2067852273955328373) | Out of scope | Codex feature; no Claude Code equivalent. |
| Demonstrate recurring tasks once and convert to repeatable Codex skills | feed item 2026-06-19 (https://x.com/gabrielchua/status/2067769585739378808) | Duplicate | Covered by `commit-digest` + `weekly-automation-review`. |
| Capture meeting notes in Notion, convert to specs, hand to coding agent | feed item 2026-06-18 (https://x.com/geoffreylitt/status/2067705198630355105) | Out of scope | Notion-specific integration; no dev-workflow hook surface. |
| Share Claude Code Artifacts for visual explanations and diagrams | feed item 2026-06-18 (https://x.com/bcherny/status/2067700226669060207) | Out of scope | Use pattern; no hook/skill surface. |
| Build personalized advisor skills using SKILL.md + plan.md + learnings.md + eval.md | feed item 2026-06-18 (https://x.com/petergyang/status/2067612053293191515) | Deferred | Interesting 4-file pattern for accumulating learnings across sessions; too personal/coaching-oriented for a dev-workflow hook trigger. Revisit if a dev-events-triggered "session learnings" file pattern emerges (e.g. a Stop hook that captures learnings into learnings.md). |
| Maintain one persistent orchestrator thread per project, spawn subthreads for tasks | feed item 2026-06-18 (https://x.com/Dimillian/status/2067584223691579462) | Duplicate | Covered by `board` + `agent-handoff` skills. |
| Create subagents to mine past chat conversations and extract reusable workflows | feed item 2026-06-18 (https://x.com/davis7/status/2067496813406609755) | Duplicate | Covered by `weekly-automation-review` + `prompt-log.sh`. |

---

## 2026-06-17 (Run 5)

Sources scanned:
- `nateberkopec/dotfiles` — commits 2026-06-13 to 2026-06-17: none found (all commits through Jun 13 already reviewed in Run 4)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-06-12 to 2026-06-17 (20 items)

PRs opened this run:
- dev-hooks [#10 feat: docs-context SessionStart hook — index project docs/ for Claude](https://github.com/mickzijdel/dev-hooks/pull/10)
- rails-toolkit [#2 feat: add rails-api skill](https://github.com/mickzijdel/rails-toolkit/pull/2) — own idea (gap in rails-toolkit skill set)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Have Codex run a docs-list script at chat start to pull YAML-frontmatter docs from /docs as context, and write new ones as it works | feed item 2026-06-15 (https://x.com/kr0der/status/2066649703312421322) | **Implement** | dev-hooks PR #10 opened. Translated to a SessionStart hook (`docs-context.sh`) that scans `docs/` for Markdown files and emits a title index into `additionalContext`. |
| Add rails-api skill (own idea) | own idea | **Implement** | rails-toolkit PR #2 opened. The toolkit had no dedicated JSON API guide; added `Api::BaseController` setup, namespace versioning, Jbuilder/Blueprinter, rack-cors, pagy, standardized errors, auth guidance, and a pre-ship checklist. |
| Useful Codex prompt pattern: ask it to review recent commits/changes and document what worked well into an analysis | feed item 2026-06-13 (https://x.com/boringmarketer/status/2065799449473868101) | Deferred | `commit-digest` (this skill) already covers external-repo commit review; `weekly-automation-review` covers local session history. Not enough novel surface for a separate skill. |
| Agents can hit specs but produce poorly-designed code; invest in program design (architecture, abstractions) via memory/agents.md | feed item 2026-06-17 (https://x.com/dexhorthy/status/2067086534927683710) | Deferred | The principle is sound, but "invest in program design" is too broad for a hook trigger. The `memory-reminder.sh` + CLAUDE.md already capture architectural decisions. Revisit if a concrete triggerable pattern emerges (e.g. a new-file hook that checks for missing ADRs). |
| Block 2 hours weekly to review your AI coding agent's session history and update agents.md | feed item 2026-06-14 (https://x.com/0xSero/status/2066251897464406398) | Duplicate | Covered by `weekly-automation-review` skill. |
| Point Codex at its own session logs (JSONL + SQLite) to analyze your prompting patterns and surface workflow friction | feed item 2026-06-15 (https://x.com/maddiedreese/status/2066325751729922355) | Duplicate | `prompt-log.sh` captures Claude Code prompts to JSONL; `weekly-automation-review` clusters them. Claude Code doesn't have a SQLite session log but the same outcome is achieved. |
| Feed an AI model deep context on your work/life, then ask: what am I missing, what should I stop, where am I lying to myself | feed item 2026-06-12 (https://x.com/petergyang/status/2065446074228290007) | Out of scope | Personal reflection/life coaching; no dev-workflow hook surface. |
| Wire an AI agent into analytics, call transcripts, ads, and invoicing, then schedule via GitHub Actions to close the marketing feedback loop | feed item 2026-06-12 (https://x.com/boringmarketer/status/2065452521984757970) | Out of scope | Marketing/analytics workflow; no dev-workflow hook surface. |
| To avoid AI design slop: feed it a positive reference site, a negative reference, and crank thinking to max | feed item 2026-06-12 (https://x.com/itsolelehmann/status/2065453971477836072) | Out of scope | UI design methodology; no hook surface. |
| Enable Codex Browser Developer Mode (CDP access) to let Codex inspect live page state | feed item 2026-06-14 (https://x.com/maddiedreese/status/2065995021330051363) | Out of scope | Codex (ChatGPT desktop) specific; no Claude Code equivalent. |
| Curated list of free agentic tools: Compound Engineering, Printing Press, last30days | feed item 2026-06-15 (https://x.com/petergyang/status/2066309730138726752) | Out of scope | Tool recommendations list; no hook/skill surface. |
| Ask your agent 'what does business success look like, and how can we measure it?' for better feedback loops | feed item 2026-06-15 (https://x.com/dexhorthy/status/2066319076432179357) | Out of scope | Business strategy prompt technique; no dev-workflow hook. |
| Don't read agents' full plans—ask targeted questions like 'what files will you touch?' and 'what's most likely to break?' | feed item 2026-06-15 (https://x.com/petergyang/status/2066528666511987059) | Out of scope | Prompting tip; no hook surface (can't intercept human review of agent plans). |
| Record a bug-bash/meeting, have an agent turn it into tasks, assign easy fixes to coding agents over the weekend | feed item 2026-06-15 (https://x.com/geoffreylitt/status/2066571560794611942) | Out of scope | Meeting-to-tasks workflow; no dev-workflow hook surface. |
| For LLM-assisted media editing: ask for a range of options, give reference files, iterate by picking the best | feed item 2026-06-15 (https://x.com/0xSero/status/2066623331244343472) | Out of scope | Media editing workflow; not dev. |
| Use Codex to spawn scheduled sub-chats (9am/9pm pings) that auto-run recurring analysis tasks | feed item 2026-06-15 (https://x.com/kr0der/status/2066627059812905120) | Out of scope | Codex-specific scheduling; Claude Code has no equivalent scheduled sub-chat API. |
| Stop having agents click through websites; pipe site contents into a CLI your agent can run | feed item 2026-06-16 (https://x.com/petergyang/status/2066710220945096804) | Out of scope | General agent ergonomics tip; no hook surface. |
| Use Cursor or similar harnesses to run adversarial reviews across GPT, Claude, and Composer in the same loop | feed item 2026-06-16 (https://x.com/petergyang/status/2066919332500951271) | Out of scope | Cursor-specific multi-LLM workflow; no Claude Code hook. |
| Use Claude Code with ffmpeg and Wispr to auto-sort, transcribe, trim, and rename raw video clips | feed item 2026-06-16 (https://x.com/itsolelehmann/status/2066945778665292096) | Out of scope | Media/video workflow; not dev. |
| Set up Bing Webmaster Tools for your site to improve visibility in ChatGPT results | feed item 2026-06-16 (https://x.com/chasing_next/status/2067001470566986219) | Out of scope | SEO/marketing; no dev-workflow. |
| In Codex CLI v0.140.0, run /usage to see a token activity graph | feed item 2026-06-17 (https://x.com/Dimillian/status/2067213206934687806) | Out of scope | Codex (ChatGPT) CLI specific; not Claude Code. |

---

## 2026-06-13 (Run 4)

Sources scanned:
- `nateberkopec/dotfiles` — commits 2026-06-09 through 2026-06-13: `facd980` (merge), `d6887f6`, `b9e01cf`, `0b3219d` (merge), `cd611a9`, `609e48c`
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — new items 2026-06-10 to 2026-06-11, plus three June 9 items not captured in previous runs (`alexalbert__`, `bcherny` self-verification, `dexhorthy` queue-model)

PRs opened this run:
- rails-toolkit [#1 feat: add Content Security Policy to rails-security](https://github.com/mickzijdel/rails-toolkit/pull/1) — completes the Run 3 blocked implement
- dev-hooks [#8 feat: add agent-handoff skill + autoMemoryEnabled doc note](https://github.com/mickzijdel/dev-hooks/pull/8)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Document `autoMemoryEnabled: false` in memory-reminder README note | dotfiles commit `609e48c` ("Disable Claude Code auto memory", Jun 10) | **Implement** | Bundled into dev-hooks PR #8. `memory-reminder.sh` already owns structured memory capture; auto-memory running concurrently produces redundant entries. |
| New `agent-handoff` skill for plan.md multi-session/multi-agent coordination | feed item 2026-06-10 (https://x.com/NickADobos/status/2064640830980374897) | **Implement** | dev-hooks PR #8 opened. `plan-reminder.sh` already exists; this skill documents the plan.md format and handoff protocol. |
| Install aube from jdx repo | dotfiles commit `b9e01cf` (Jun 12) | Deferred | aube adoption already deferred in Run 3; changing the install source doesn't change the feature assessment. |
| Reinstall stale dotfiles hk hook | dotfiles commit `d6887f6` (Jun 12) | Out of scope | Specific to Nate's dotfiles runner setup mechanism. |
| Remove jq-based deny-rm-rf PreToolUse hook | dotfiles commit `cd611a9` (Jun 10) | Out of scope | dev-hooks' `dangerous-command-guard.sh` already uses a better `ask`-not-`deny` approach for `rm -rf` paths; Nate removing his simpler hook doesn't change this. |
| Sourcegraph's 5 repeatable agent-run failure patterns in large codebases | feed item 2026-06-11 (https://x.com/Sourcegraph/status/2065212260637868389) | Problem | Source unreachable (403). Could not evaluate content. |
| Use Linear's Slack/agent integration for ticket management via chat | feed item 2026-06-11 (https://x.com/forgebitz/status/2065159504371622384) | Out of scope | Linear-specific project management; no dev-workflow hook surface. |
| Portfolio of recurring AI loops: morning brief, codebase sweeps, Sentry watchers | feed item 2026-06-11 (https://x.com/NickADobos/status/2065136188697280887) | Deferred | `commit-digest` + `weekly-automation-review` already cover the recurring-agent-loop pattern. A dedicated codebase-sweep skill remains possible but would largely duplicate `verify-work.sh` + the weekly review skills. |
| Analyze research paper datasets with multiple LLMs to surface mislabeled data | feed item 2026-06-11 (https://x.com/xeophon/status/2065128113344835821) | Out of scope | Academic research methodology; no dev-workflow surface. |
| Codex loop waking every 5 minutes for hands-off background upkeep | feed item 2026-06-11 (https://x.com/RayFernando1337/status/2065081065304453156) | Duplicate | Covered by `commit-digest` (external repos on a schedule) and `weekly-automation-review` (local repo). |
| Codex orchestrator loop + triage/autoreview skills for autonomous PR landing | feed item 2026-06-11 (https://x.com/steipete/status/2064998499780084154) | Duplicate | Same as above; PR triage/review covered by `review-reminder.sh` + `board`. |
| OpenCode `references` config for cross-repo agent context | feed item 2026-06-10 (https://x.com/thdxr/status/2064785435239276761) | Out of scope | OpenCode-specific configuration; no Claude Code equivalent. |
| Build personal house manager agent via Telegram/iMessage | feed item 2026-06-10 (https://x.com/cathrynlavery/status/2064749512371876287) | Out of scope | Personal task management; no dev-workflow surface. |
| Queue 5–7 short steering messages during long agent refactor sessions | feed item 2026-06-10 (https://x.com/dexhorthy/status/2064747631885398231) | Out of scope | Prompting technique; no hook surface (can't fire mid-session based on elapsed length). |
| Export Xcode Agent Skills with `xcrun agent skills export` | feed item 2026-06-10 (https://x.com/ivanfioravanti/status/2064724124270838097) | Out of scope | Xcode/iOS-specific; no overlap with this plugin. |
| Ask Claude to report in plain English on long multi-agent runs to avoid internal jargon | feed item 2026-06-10 (https://x.com/emollick/status/2064542441848422611) | Out of scope | Prompting tip; no hook surface. |
| Fable 5 tips: bigger tasks, high/xhigh effort, rewrite stale CLAUDE.md, objectives+verification not steps | feed item 2026-06-09 (https://x.com/alexalbert__/status/2064467657483829441) | Deferred | "Objectives + verification not steps" is useful for CLAUDE.md writing guidance in dev-env-setup, but no concrete hook surface and too small for its own PR now. Revisit when touching the project-docs section of dev-env-setup. |
| Self-verification loops in prompts for long-running agent stability | feed item 2026-06-09 (https://x.com/bcherny/status/2064426115255730578) | Duplicate | Covered by `but-for-real` + `verify-work.sh`. Different post from Run 1's Duplicate entry (`bcherny` "Five tips") but same substance. |
| Model agent workflows as queues/backlogs/processing nodes for incremental automation | feed item 2026-06-09 (https://x.com/dexhorthy/status/2064344668079579364) | Out of scope | Methodology tip; no concrete hook or skill surface. |

---

## 2026-06-09 (Run 3)

Sources scanned:
- `nateberkopec/dotfiles` — commits from before the 7-day window (May 30–June 1): `d2a00c5`, `9eadd66`, `837cb02`, `60afa1f`, `d47fa8a`, `1e7827f`, `7487651`, `425afcf`, `3f43c89`, `dab8552`, `6559bca`, `bb155de`, `b921367`, `a47f0d6`, `04db2c8`, `0ef0cb2`, `b50a9b8`, `afc320d`, `bc31bb1`, `f4c1ae8`, `5fed8f4`. All 7-day-window items (June 2–9) already logged in Runs 1 and 2. Outside-window commits evaluated as own-idea candidates.
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — no new items since Run 2.

PRs opened this run:
- [#6 feat: dev-env standard v11 — mise upgrade cooldown + fix template version drift](https://github.com/mickzijdel/dev-hooks/pull/6)
- rails-toolkit CSP section: **could not push** — GitHub integration lacked write access to rails-toolkit in this session; full content ready to apply.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add `minimum_release_age = "4d"` to mise.toml `[settings]` | dotfiles commit `d2a00c5` ("Set mise minimum release age", May 30) | **Implement** | Extends the existing 4-day supply-chain cooldown to `mise upgrade`. PR #6 opened. |
| Use `aube` as npm package manager for mise tools (`npm.package_manager = "aube"`) | dotfiles commits `bc31bb1`, `b50a9b8`, `afc320d` (May 31) | Deferred | Provenance-checking goal is already largely served by `minimum_release_age` (now v11) + `mise.lock` checksums/Cosign/SLSA. `npm.package_manager` is a mise experimental setting not yet stable. Revisit if it matures. |
| Enable aube paranoid mode | dotfiles commit `a47f0d6` (May 31) | Deferred | Downstream of the aube adoption row above; same reasoning applies. |
| Add Content Security Policy section to `rails-security` skill | Own idea (gap: Rails has built-in `config.content_security_policy` since 5.2 but rails-toolkit skill didn't cover it) | **Implement** (blocked) | Wrote full section: initializer with nonce for Importmap, report-only rollout, common mistakes. Could not push — GitHub integration lacked write access to rails-toolkit in this session. |
| Fix template version drift (DEV_ENV_VERSION `"9"` in templates vs VERSION `10`) | Own observation | **Implement** | Bundled into PR #6. |
| Remove qmd from dotfiles | dotfiles commit `9eadd66` (June 1) | Out of scope | Personal quarto/qumd tooling; no bearing on dev-workflow hooks. |
| Avoid opening apps during dotf run / Skip file associations in CI | dotfiles commits `7487651`, `60afa1f` (May 31) | Out of scope | Specific to Nate's macOS dotfiles runner; no hook surface in dev-hooks. |
| Update Pi todos extension from upstream | dotfiles commit `1e7827f` (May 31) | Out of scope | Pi personal agent tool; not applicable. |
| Fix Pi OpenRouter env var reference | dotfiles commit `3f43c89` (May 31) | Out of scope | Pi personal agent tool; not applicable. |
| Pin pi to a provenance-preserving release | dotfiles commit `6559bca` (May 31) | Out of scope | Pi personal agent; release-pinning strategy for pi has no generalizable surface. |
| Run migrations during dotf run | dotfiles commit `5fed8f4` (May 31) | Out of scope | Specific to Nate's `dotf run` automation workflow; dev-hooks has no equivalent runner. |

---

## 2026-06-09 (Run 2)

Sources scanned:
- `nateberkopec/dotfiles` — last 7 days (commits `cfdeb74`, `2181091`, `b5905c0`, `42c9454`, plus merge commits `e058fd5`, `d46633d`, `09af2cc`)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-06-08 to 2026-06-09 (new since Run 1)

PRs opened this run: none

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add Anthropic code-simplifier skill | dotfiles commit `cfdeb74` ("Add Anthropic code simplifier skill") | Duplicate | Already present in dev-hooks as `skills/code-simplifier/SKILL.md`, with credit to Nate's dotfiles. |
| Configure Parallel.ai as primary web-search/answer/research provider | dotfiles commit `2181091` ("Configure Parallel web providers") | Out of scope | Personal Pi home-automation agent config (`~/.pi/agent/web-providers.json`); no bearing on dev-workflow hooks or Claude Code plugin. |
| Track macOS Time Machine settings declaratively in dotfiles (24h interval, cache exclusions) | dotfiles commit `b5905c0` ("Track Time Machine settings") | Out of scope | macOS-specific personal backup config; too environment-specific to generalise into a dev-env-setup skill. |
| Wrap npm/yarn/pnpm/pip/uv/cargo installs through Socket Firewall for supply-chain security | dotfiles commit `42c9454` ("Integrate Socket firewall defaults") | Deferred | Socket Firewall (`sfw`) is a legitimate supply-chain security tool, but the implementation is Fish-shell-specific; dev-hooks targets bash/zsh users too. Revisit if a shell-agnostic wrapper or mise plugin appears. Also worth evaluating Socket's Bundler integration for rails-toolkit separately. |
| Build a `/teach` skill: maintain local learning notes, personalise lessons based on gaps | ai-productivity-digest item (2026-06-09), https://x.com/itsolelehmann/status/2064315451631681634 | Deferred | Novel idea with no existing skill equivalent, but the concept is personal-learning oriented rather than dev-workflow oriented; no clear hook trigger. Revisit if a concrete pairing with a dev event (e.g. post-review lesson) emerges. |
| Build interactive dashboards / morning briefings as live Claude artifacts that auto-refresh | ai-productivity-digest item (2026-06-09), https://x.com/kr0der/status/2064285631405265334 | Out of scope | Personal productivity dashboard concept; no dev-workflow hook surface. |
| Implement a pinned "Chief of Threads" meta-thread to organise and rename Claude conversations | ai-productivity-digest item (2026-06-09), https://x.com/Dimillian/status/2064263176611348657 | Out of scope | Claude conversation management pattern; no hook/skill surface in a code-workflow plugin. |
| Maintain one long-lived conversation thread per feature rather than creating separate chats | ai-productivity-digest item (2026-06-09), https://x.com/kr0der/status/2064241837762863546 | Out of scope | Usage-pattern tip; no implementable hook or skill surface. |
| ~50% of queries need no reasoning; medium reasoning matches full quality at lower cost | ai-productivity-digest item (2026-06-09), https://x.com/0xSero/status/2064205966061515266 | Rejected | Prompt-cost tip with no concrete hook/skill surface; model and reasoning-budget selection is user-controlled via Claude Code config. |
| Deploy agent loops for routine commit reviews, message triage, and task delegation | ai-productivity-digest item (2026-06-08), https://x.com/kr0der/status/2063844734418960427 | Duplicate | Already covered by `weekly-automation-review` (local repo history review) and `commit-digest` (external repo scanning) skills. |

---

## 2026-06-09

Sources scanned:
- `nateberkopec/dotfiles` — last 4 days (commits `af41383`, `9703294`, merge commits `464f40e`, `514e4cf`)
- Atom feed: https://epoch-research.github.io/ai-productivity-digest/feed.xml — items 2026-06-07 to 2026-06-09

PRs opened this run: [#3 feat: add commit-digest skill](https://github.com/mickzijdel/dev-hooks/pull/3)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Add `BUNDLE_COOLDOWN: "3"` to `.bundle/config` for faster Ruby dev loops | dotfiles commit `af41383` ("3 day bundler cooldown") | Duplicate | `dev-env-setup` skill already covers this in full (§ "Ruby: Bundler cooldown") with `cooldown: 4` in the Gemfile source declaration and the equivalent `BUNDLE_COOLDOWN: "4"` global; the 3 vs 4 day delta follows the official RubyGems blog recommendation already cited there. |
| Remove auto-setting `GEM_HOST_API_KEY` from fnox config | dotfiles commit `9703294` ("Don't always set gemhost") | Out of scope | Specific to Nate's 1Password + RubyGems publisher workflow; dev-hooks uses Bitwarden Secrets Manager and has no gem-publishing flow. |
| Agentic workflow: invest in detailed specs, use visual HTML plans for inline feedback, run isolated parallel agents, have an agent pre-review PRs | ai-productivity-digest item (2026-06-08), https://x.com/petergyang/status/2063988122720055772 | Deferred | Too methodology-level to implement as a hook or skill without a concrete trigger. The parallel-agent and pre-review-PR parts are already partially covered by `board` and `review-reminder`. Revisit if a specific missing piece becomes clear. |
| Five tips for running Claude Opus autonomously for hours: auto-mode permissions, dynamic subagent workflows, /goal or /loop, Claude Code in cloud, self-verification tools | ai-productivity-digest item (2026-06-07), https://x.com/bcherny/status/2063792263067754658 | Duplicate / Out of scope | Auto-mode permissions → `fewer-permission-prompts` skill; subagent workflows → `board`; /loop → `weekly-automation-review`; self-verification → `verify-work.sh` + `but-for-real`. All angles already covered. |
| Geoffrey Litt's personal agent for groceries, family budget, and move logistics — template for personal agent design | ai-productivity-digest item (2026-06-07), https://x.com/geoffreylitt/status/2063791754369765794 | Out of scope | Household/personal-task management; no bearing on dev workflow hooks. |
| When prompting, instruct the model to ask clarifying questions one at a time | ai-productivity-digest item (2026-06-07), https://x.com/davis7/status/2063746062532395208 | Rejected | Prompting tip with no concrete hook/skill surface; too minor to warrant a standalone skill, and the existing skills (`premortem`, `board`) already surface ambiguities before committing. |

---

## 2026-11-01

Sources scanned:
- `nateberkopec/dotfiles` — 7 days (about 25 commits, `4fd7030` back to `cd141b1`)
- Feeds: ai-productivity-digest (14 items), Claude Code changelog (2.1.309–2.1.316). Unreachable: upliftai Substack, claude.dev RSS.
- Pages: ai-automations-db.vercel.app/database unreachable.

PRs opened this run: none

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Refuse HEAD moves by agents in a shared checkout via a `reference-transaction` git hook, pushing sessions to `git worktree add` | dotfiles commit `dbec4e1` (#1018) | Deferred | Good idea (parallel sessions moving each other's branch), but keyed to Paseo's `PASEO_AGENT_ID` and a personal path. Revisit as an opt-in `worktree-setup` add-on keyed to `CLAUDE_CODE_*` session env. |
| Autonomy rule: push the branch right away, never the default branch, open PRs only when asked | dotfiles commit `4b83a94` (#1025) | Duplicate | Matches the existing push/PR rules in the cloud-session guidance and the `ci-watch` hook. |
| Run the fresh-install E2E on PRs that touch its inputs | dotfiles commit `8d15e86` (#1028) | Out of scope | Specific to dotfiles bootstrap CI. |
| Plain-English SECURITY.md for the laptop; loopback-only OrbStack ports; disable AirPlay receiver and firewall signed auto-allow | dotfiles commits `c94ea9d`, `4fd7030`, `20eaef6` | Out of scope | Personal macOS hardening. |
| Migrate Pi to Meridian; mise/Pi add-on upgrades; Paseo, `dotf` and homelab changes | dotfiles commits `9199813`, `ef8dee1`, `4c3cc3b`, `84faa25`, `14631e9`, `9ec7381` and the other Paseo/`dotf` commits | Out of scope | Personal agent and machine config. |
| LLM graders: use pass/fail, run many times, aggregate, not numeric scales | digest item https://x.com/intellectronica/status/2116480671300341954 | Duplicate | Covered by the independent-grader work on branch `claude/self-rate-independent-grader`. |
| Disable Claude Code's built-in deep research skill so "research" doesn't spawn ~100 subagents | digest item https://x.com/kr0der/status/2116531135824158984 | Rejected | One-line user setting, not a hook or skill; `loop-oversight` already covers unbounded fan-out. |
| Plugin that has Codex review every plan read-only; Gemini subagent for second opinions | digest items https://x.com/cathrynlavery/status/2116540974427951112, https://x.com/thdxr/status/2116364728666821022 | Duplicate | `board` provides independent critique; cross-vendor models are user-specific tooling. |
| Agent harness has 8 parts (loop, sandbox, subagents, context, memory, guardrails, verification, tracing) | digest item https://x.com/Saboo_Shubham_/status/2116013734359703554 | Rejected | Evaluation framing, no implementable surface. |
| Remaining digest items (Google Docs split, dictation, read-only connectors, Gmail spend scan, reconnect calendar block, Remotion kit, Codex task renaming, design.md from a theme, output overload) | digest items 2026-10-31 | Out of scope | Personal productivity or non-dev tips. `design.md` from a theme overlaps `design-process`. |
| `permissions.blockWritesOutsideWorkingDirectories`, `CLAUDE_CODE_SUBAGENT_EFFORT`, `CLAUDE_CODE_DISABLE_ULTRATHINK`, hook concurrency cap (24/session) | Claude Code changelog 2.1.314, 2.1.316, 2.1.312 | Deferred | Worth a mention in `fewer-permission-prompts`/`update-config` guidance, but those are Anthropic-owned skills here; nothing for dev-hooks to change. The 24-hook cap applies to prompt/agent hooks only, and dev-hooks uses command hooks. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

---

## 2026-11-05

Sources scanned:
- `nateberkopec/dotfiles` — commits since 2026-11-01 (`5c89ca6` to `9eb8ab9`)
- Feeds: ai-productivity-digest (items 2026-11-02 to 2026-11-04), Claude Code changelog (2.1.317, 2.1.318). Unreachable: upliftai Substack, claude.dev RSS.
- Pages: ai-automations-db.vercel.app/database unreachable.

PRs opened this run: [dev-hooks#43 pip row in the machine-wide cooldown table](https://github.com/mickzijdel/dev-hooks/pull/43)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Enforce the release-age gate in pip (`pip.conf` `uploaded-prior-to = P3D`) and uv (`uv.toml`) instead of Socket Firewall wrappers | dotfiles commit `3cf692f` (#1046) | Implement | Opened dev-hooks#43: the global-guard table had no pip row. |
| Add an `AI-assisted` trailer to every agent commit via a global `commit-msg` hook | dotfiles commit `43fc9c1` (#1054) | Out of scope | Keyed to Pi's `PI_MODEL`; Claude Code already appends its own attribution lines. |
| Reach GitHub over HTTPS with the keychain credential instead of `gh` | dotfiles commits `34531c8`, `63f908f` | Out of scope | Personal macOS credential setup. |
| Forget mise configs in idle repos before pruning; activity-recall MCP; Pi/Paseo/Meridian model and provider changes | dotfiles commits `d9816e4`, `88538ca`, `ba8f343`, `2297070`, `55a16bd`, `5c89ca6`, `c669749`, `3774f68`, `cd441d6`, `0f24264` | Out of scope | Personal agent and machine config. |
| Have the agent audit its own routines in a report-only stage | digest item https://x.com/chasing_next/status/2117697521967681992 | Duplicate | `weekly-automation-review` already does a report-only pass. |
| Build security and codebase audit skills and run them weekly | digest item https://x.com/chasing_next/status/2118087640469934267 | Duplicate | `repo-review` and `personal-security` cover this; scheduling is `commit-digest` / `weekly-automation-review`. |
| Give agents good CI, preview deploys and keyless dev setups so they self-validate | digest item https://x.com/davis7/status/2117069521144172599 | Duplicate | `dev-env-setup` and `github-actions` encode this; the CI-watch hook closes the loop. |
| Interview me and flag blind spots before writing a structured prompt | digest item https://x.com/chasing_next/status/2118027988549910994 | Duplicate | `grill` and `brief-back`. |
| Classifier that loads only relevant skills and MCP tools per prompt | digest item https://x.com/championswimmer/status/2117377892187299903 | Rejected | Harness-level concern; no hook surface. |
| Dispatch agent work from chat bots on a phone; agents handing tasks to each other | digest items https://x.com/davis7/status/2117067466388197643, https://x.com/cathrynlavery/status/2118063604037513536 | Out of scope | Personal infrastructure. |
| Test voice features with generated speech as fake Chrome mic input | digest item https://x.com/_philschmid/status/2118039309534072849 | Deferred | Niche; revisit if a browser-testing skill appears. |
| Remaining digest items (meeting transcripts to agents, phone agent for bills, support reply bank, domain/trademark checks, OCR benchmarks, academic review, Exa Monitors, video editing, Figma PM skills repo) | digest items 2026-11-02 to 2026-11-04 | Out of scope | Personal productivity or non-dev. |
| Changelog 2.1.317/2.1.318: `onFailure: "block"` for SDK hook callbacks; email-address-to-network check; `$.model.fork` effort option; removed Read "unchanged" stub | Claude Code changelog | Deferred | Nothing in dev-hooks to change today. The email-address check overlaps `private-email-guard.sh`, so worth a look if it double-asks. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

---

## 2026-11-09

Sources scanned:
- `nateberkopec/dotfiles` — 7 days (18 commits, `8894693` back to `55a16bd`)
- Feeds: ai-productivity-digest (items 2026-11-05 to 2026-11-09), Claude Code changelog (2.1.319). Unreachable: upliftai Substack, claude.dev RSS.
- Pages: ai-automations-db.vercel.app/database unreachable.

PRs opened this run: none (no rails-toolkit candidates either)

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Dotfiles commits since 2026-11-05: Aube npm-workspace recursion guard, OrbStack CLI alignment, Meridian removal, Daybreak model sync, dependency refresh, Claude Code Pi fork pins | dotfiles commits `4dcc721`, `ad854ba`, `beabee0`, `e3ce8f5`, `8ebbb8a`, `8894693`, `5279353`, `3774f68` | Out of scope | Personal machine, Pi and package-manager config. |
| Hide long AI-generated write-ups behind a collapsed `<details><summary>` so readers see a short summary first | digest item https://x.com/simonw/status/2119650353142747181 | Deferred | `upstream-bug` already uses `<details>` for reproductions; a general PR-body rule is marginal beside the end-report rule. Revisit if long PR bodies keep showing up in review. |
| Second model reviews finished output and loops until it approves; plan with a long-context agent, review with a fresh one | digest items 2026-11-08/09 (Opus-review loop, fresh-agent review) | Duplicate | `board`, `self-rate` independent grader and `superpowers:requesting-code-review`. |
| Strong model orchestrates cheap subagents, demands proof of work not summaries | digest item https://x.com/thdxr/status/2118755687274532893 | Duplicate | `agent-brief` and `loop-oversight` already ask for evidence over summaries. |
| Autocompact around 400k on 1M-context models; cap subagent nesting at three levels | digest item https://x.com/dexhorthy/status/2119165267368698188 | Rejected | User setting, no hook or skill surface. |
| Distill a good iteration into a reusable skill; set Concise output style; "put it on my clipboard" | digest items 2026-11-05 to 2026-11-07 | Duplicate / Out of scope | Skill capture is `skill-candidate-reminder`/`script-library`; the rest are one-line user settings. |
| Start evals from ~100 real traces; a workday of logging missing access/context for agents | digest items 2026-11-06 | Deferred | Overlaps `weekly-automation-review`; no concrete surface yet. |
| Remaining digest items (research library in Markdown, newsletter unsubscribe scans, meeting transcripts, voice-note drafting, conditional reminders, Resend email reports, team AI onboarding) | digest items 2026-11-05 to 2026-11-09 | Out of scope | Personal productivity or non-dev. |
| Changelog 2.1.319: `permissions.denyInsteadOfPrompting`, MCP tasks backgrounded, `CLAUDE_CODE_DISABLE_FEATURE_FLAGS`, auto-mode change when telemetry or flags are off | Claude Code changelog | Deferred | `denyInsteadOfPrompting` suits unattended scheduled runs like this one, but it is a user setting. The auto-mode change may affect the guard's `$.ui.ask` path under gateways; recheck if guard dialogs misbehave. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

## 2026-11-13

Sources scanned:
- `nateberkopec/dotfiles`: 7 days (8 commits new since the 2026-11-09 run, `3dce8db` to `603d41f`)
- Feeds: ai-productivity-digest (items 2026-11-09 to 2026-11-13), Claude Code changelog (2.1.321 to 2.1.323). Unreachable: upliftai Substack, claude.dev RSS.
- Pages: ai-automations-db.vercel.app/database unreachable.

PRs opened this run: https://github.com/mickzijdel/dev-hooks/pull/46 (pin Claude Code 2.1.323 so `plugin validate --strict` type-checks the mods). No rails-toolkit candidates.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| hk steps write output to `.git/hk/<step>.log` and print only the last 40 lines on failure (`tailOnFailure`), so a failing test step doesn't flood agent context | dotfiles commit `06e9ef0` | Deferred | In the dev-env templates only `hk.ruby.pkl` has a test step, and `bin/rails test` failure output is already compact. Tailing would hide failures past line 40. Not worth a standard bump until a stack's hook output proves noisy. |
| Move the slow lint and test hk steps from pre-commit to pre-push, so pre-commit fits hk's new hook timeout (~10 s) | dotfiles commit `1793e40` (and `e06678f` dropping global hk hooks) | Deferred | The dev-env standard deliberately gates every commit, and agents commit as they go. Revisit if hk's hook timeout is adopted, or if commit latency becomes a complaint. |
| Dev-env templates still amend the hk 1.46.0 Pkl schema while upstream is on hk 2.11.1 | dotfiles hk.pkl (`06e9ef0` context) | Deferred | A breaking major version; it belongs in a dependency-upgrade / dev-env standard bump with its own migration notes, not a digest drive-by. |
| Global git hooks as config-based `hook.<name>.command` entries, so a repo's own `core.hooksPath` no longer disables them | dotfiles commit `e06678f` | Out of scope | Personal global git config; dev-hooks ships per-repo hk and Claude Code hooks. |
| Remaining dotfiles commits: Chrome outside Homebrew, Fable 5.2 in Pi/Paseo, aube under an overridden HOME, the gh-agent Executor pointer, the ZDR requirement in ADR 9 | dotfiles commits `603d41f`, `3dce8db`, `54ba07a`, `052df10`, `37d3e3e` | Out of scope | Personal machine, Pi and provider-policy config. |
| `engines["claude-code"]` in plugin.json: plugins outside their stated version range are not installed or loaded | Claude Code changelog 2.1.323 | Deferred | dev-hooks degrades on CLIs without mods by design, so a floor would block those installs. It could fit asks (mod-only, 2.1.310+), but how pre-2.1.323 CLIs treat the key is unverified. Noted in PR #46. |
| Other 2.1.321–2.1.323 items: Code Mode, long-hook heartbeat in `-p`, mods' own tool calls raise no prompt, `isPromptCovered` pane prop, unknown model IDs assumed 1M context, Bash allow-rule `*` warning | Claude Code changelog | Deferred | No action needed now. `isPromptCovered` could let the status pane and the asks pane hide when a dialog covers the prompt; revisit if overlap is reported. |
| Scheduled daily agent that scans for new vulnerabilities affecting your tools | digest item https://x.com/kr0der/status/2120883750825538045 | Duplicate | `personal-security` ("am I affected by" a CVE) plus `/schedule`. |
| Run an agent in a disposable container with one folder mounted read-only | digest item https://x.com/ivanfioravanti/status/2120654460003160455 | Deferred | Possible `personal-security` vetting recipe; no repeated need seen yet. |
| Ask the AI to simplify and remove failed attempts after it writes something | digest item https://x.com/RayFernando1337/status/2120940203095343343 | Duplicate | `deslop`, `code-simplifier`, `compress-comments`. |
| Primary model spawns subagents on a different model for tricky problems / simplification; cheap subagents do the bulk, expensive model reviews | digest items https://x.com/thdxr/status/2120222008093151392, https://x.com/thdxr/status/2119892078310064554 | Duplicate | `agent-brief` and `loop-oversight` cover model choice per dispatch. |
| With each new model, have it read the whole project, fix what's clearly broken, list the rest | digest item https://x.com/alexalbert__/status/2119884951550386671 | Duplicate | `repo-review`. |
| Retune skipped AI reports: cut filler, lead with stats, end with ranked recommendations | digest item https://x.com/chasing_next/status/2120182946598699458 | Duplicate | End-report rule and `readability`. |
| Hard open questions: marshal data, test hypotheses, pressure-test against critics | digest item https://x.com/emollick/status/2120359214157603139 | Duplicate | `board`, `premortem`, `deep-research`. |
| Remaining digest items (bank-statement subscription audit, Claude Meetings context, side-project learning path, automation mapping with spend caps, voice research docs, household second brain, expert-approach dataset reports, Slop Evader, ChatGPT org claiming, clickable mockups by voice, Fable 5.2 tips, recurring-decision agent) | digest items 2026-11-09 to 2026-11-13 | Out of scope / Duplicate | Personal productivity or non-dev; already-logged items (Markdown research library, `<details>`, second-model review loop) skipped by dedup. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

## 2026-11-21

Sources scanned:
- `nateberkopec/dotfiles`: 27 commits since the 2026-11-13 run (`318a6eb` to `cfa24af`)
- Feeds: Claude Code changelog (2.1.325 to 2.1.330). Unreachable: ai-productivity-digest (proxy 403 this run), upliftai Substack, claude.dev RSS.
- Pages: ai-automations-db.vercel.app/database unreachable.

PRs opened this run: https://github.com/mickzijdel/dev-hooks/pull/49 (loop-oversight: unattended runs stall on skills that declare `allowed-tools`; repo-review follows `/code-review`'s new scope). No rails-toolkit candidates.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Secret scan with `gitleaks git` (history) plus `gitleaks git --pre-commit --staged` instead of `gitleaks dir`, so ignored scratch files can't block commits | dotfiles commit `e20b232` | Duplicate | The dev-env CI templates already run `gitleaks git`, and hk's gitleaks builtin scans only staged changes. |
| Always pass an explicit `timeout` on shell tool calls (a harness hook defaults them to 10 s) | dotfiles commits `318a6eb`, `e017c5c` | Out of scope | Depends on Nate's own timeout hook. Claude Code's Bash tool already has a default timeout. |
| Disable Claude Code auto-memory with `CLAUDE_CODE_DISABLE_AUTO_MEMORY`, since `--setting-sources ""` ignores `autoMemoryEnabled` | dotfiles commit `b0bb68b` | Out of scope | Personal setting; dev-hooks relies on memory capture. |
| Stop GPG-signing by default and drop `--no-gpg-sign` agent instructions | dotfiles commit `3a83bfd` | Out of scope | Personal git config. |
| Remaining dotfiles commits: Homebrew in noninteractive shells, aube trust age, 1Password homelab SSH, vendor-signed app installs, Spotlight/Time Machine exclusions, woodblock wallpapers, Pi model picks, inference-provider policy, llm CLI removal, Wispr Flow to Hex, eMudhra CA, dependency refreshes, ADR 0008 | dotfiles commits `fb3bc30`, `746f9e4`, `64ce074`, `db72f3f`, `98babdf`, `cfa24af`, `2ebd7a4`, `0b0f4ce`, `da6e35d`, `d3a85ba`, `b59bd24`, `a8c478d`, `ab9687e`, `cdbaa4f`, `556ea2e`, `c6da637`, `7993486`, `ef6ad45`, `608998f`, `a40fe47` | Out of scope | Personal macOS, Pi and package-manager config. |
| Mod `Text` gains `maxLines` and `wrap="clip"`; `Box` gains `overflowX="scroll"` | Claude Code changelog 2.1.326 | Deferred | Could cap long report values in the session-status and asks panes. Nobody has reported overflow yet, and it would raise the mods' version floor. |
| A hook's `"decision": "block"` now holds in more cases | Claude Code changelog 2.1.326 | Deferred | dev-hooks prints `block` only from Stop hooks, where blocking is the point. Recheck if a PostToolUse hook starts blocking. |
| Stop hooks list a Monitor as `monitor` in `background_tasks` | Claude Code changelog 2.1.329 | Rejected | `recordBackground` keeps every running or pending task whatever its type, so nothing changes. |
| Saved scheduled tasks from earlier versions need scheduling again in new signed-in sessions | Claude Code changelog 2.1.329 | Deferred | Affects the user's own routines (this digest, automation-review), not the plugin. Worth checking that both still fire. |
| easel built-in chart mod | Claude Code changelog 2.1.330 | Deferred | Overlaps `practical-charts` only loosely. Revisit if its charts get posted outside Claude. |
| Prompt hooks accept model aliases; `"onFailure": "block"` for mcp_tool hooks; Code Mode hook changes; self-hosted runner and VS Code items | Claude Code changelog 2.1.325 to 2.1.330 | Out of scope | dev-hooks ships no prompt or mcp_tool hooks, and the rest is host or admin config. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy 403 | Problem | Blocked by network policy this run (reachable on 2026-11-13). |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

## 2026-11-25

Sources scanned:
- `nateberkopec/dotfiles`: no commits since the 2026-11-21 run (latest is still `cfa24af`)
- Feeds: Claude Code changelog (2.1.331 and 2.1.332). Unreachable: ai-productivity-digest, upliftai Substack, claude.dev RSS.
- Pages: ai-automations-db.vercel.app/database unreachable.

PRs opened this run: https://github.com/mickzijdel/dev-hooks/pull/50. It registers dangerous-command-guard and dcg-guard on the new PreSkillShellCommand event, so a skill's injected `` !`cmd` `` is guarded too, and it moves the CI CLI pin to 2.1.332. No rails-toolkit candidates.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Plugin manifests' `optionalDependencies`, e.g. coding-onboarding pulling in thinking-tools and dev-hooks, or dev-hooks pulling in thinking-tools for the end report its hooks ask for | Claude Code changelog 2.1.331 | Deferred | Deciding what a beginner's install brings along is a product call. It also raises the Claude Code floor for every install. Worth raising once the 2.1.332 pin (PR #50) has settled. |
| SDK and `claude -p` mid-turn messages now count as the user's from Opus 4.8 on; relayed text should be marked `isSynthetic: true` | Claude Code changelog 2.1.332 | Deferred | Could change what `reminder_prompt_typed` and the status pane's `typedFrom` treat as typed. Recheck the next time a false "typed" fire shows up in the fire log. |
| `CLAUDE_CODE_OAUTH_TOKEN` can start with `sk-ant-oat02-` | Claude Code changelog 2.1.332 | Duplicate | `reminder_redact_secrets` already masks any `sk-ant-` value, whatever the suffix. |
| `/schedule` and `/loop` now say "cloud scheduled task" instead of "routine" | Claude Code changelog 2.1.332 | Deferred | loop-oversight's description still says "a /schedule routine". It's a small trigger-wording change; make it when that description is next edited, along with a trigger probe. |
| `computer-use` becomes a reserved skill name on Macs | Claude Code changelog 2.1.332 | Rejected | None of the five plugins ships a skill with that name. |
| A mod's PromptHint hook gets less text when the footer has a right-hand label | Claude Code changelog 2.1.332 | Rejected | Neither mod registers a PromptHint hook. |
| PermissionDenied `retry: true` wording; managed marketplaces auto-update from Nov 30; skills from MCP servers; "Always deliver" for held messages; OTel, provider model aliases, self-hosted runner, gateway, voice and VS Code items | Claude Code changelog 2.1.331, 2.1.332 | Out of scope | dev-hooks has no PermissionDenied hooks, and the rest is host, admin or provider config. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy | Problem | Blocked by network policy. |

## 2026-11-29

Sources scanned (7-day window):
- `nateberkopec/dotfiles`: 3 commits (`aae1573`, `ca059d1`, `1e921c5`).
- `benthamite/dotfiles`: 20 commits (`4b034ae`..`aa2dd43`). This is the first run to log it since it joined the default list on 2026-11-22.
- Feeds: the Claude Code changelog has nothing past 2.1.332, which the 2026-11-25 run logged. Unreachable: ai-productivity-digest, upliftai Substack, claude.dev RSS.
- Pages: ai-automations-db.vercel.app/database unreachable.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/51: dependency-upgrade checks what the cooldown let through, from benthamite `3d935c3`.
- https://github.com/mickzijdel/dev-hooks/pull/52: the personal-security audit marks each row seen or told and adds a practices interview, from benthamite `68c2211` and `1e8e6e6`.

No rails-toolkit candidates.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| A security-audit skill checks upstream for a newer version of itself at the start of a run and asks before updating (`skill-update.py`) | benthamite commit `4a9adb4` | Rejected | Plugin skills update through the marketplace. A skill fetching itself would bypass that and the version pin. |
| Retire packages the usage log hasn't seen loaded in 60 days, since every package is one more upstream to trust | benthamite commit `5c84cb4` | Duplicate | automation-review's Retire pass already does this for hooks and skills from the fire log. The same reasoning for an app's own dependencies is a repo-review or deslop call, not a new tool. |
| A secret-leak ledger: an ad-hoc `uiautomator dump \| grep text=` printed a prefilled Wi-Fi password field, so use the masking helper for every screen read | benthamite commit `4b034ae` | Duplicate | `redact-tool-output.sh` masks credential-shaped values in every tool result. A Wi-Fi passphrase has no shape to match, and dev-hooks has no Android screen-read helper to route reads through. |
| Accept multi-line secrets (backup codes) when storing a clipboard value to 1Password | benthamite commit `f007313` | Out of scope | Personal 1Password helper. env-to-fnox has no clipboard store. |
| Read brew's plain `linkage` report, not the `--test` CI gate, which now exits 1 on undeclared dependencies | benthamite commit `aeda054` | Out of scope | macOS Homebrew update script. No dev-hooks hook or skill runs `brew linkage`. |
| XProtect reads file names on a command line as host names and kills the process tree | benthamite commit `37b9986` | Out of scope | macOS- and Emacs-specific incident note. |
| A Protean message wait ends on the next message whatever it says, so register a wait again only when a reply is still awaited | benthamite commit `7691b63` | Out of scope | Personal agent-messaging service. |
| Emacs package fixes (protean-extras, modus-themes-extras, org-extras, files-extras recover-all-files, nov clone source), the agent.el status history, freeze-incident notes, Epoch account removal, the Time Machine/XProtect context stubs | benthamite commits `aa2dd43`, `6e8d3d9`, `02b2dbb`, `5584222`, `b81afbf`, `41ae73e`, `26f1533`, `73276ce`, `838dc80`, `cbbb64a` | Out of scope | Personal Emacs and account configuration. |
| Add the Antigravity CLI (`agy`) via mise and share skills with it; install Splash through mise; OmniWM settings schema 5 | nateberkopec commits `aae1573`, `ca059d1`, `1e921c5` | Out of scope | Personal tool installs and window-manager config. Sharing skills with another agent CLI is a dotfiles concern, not a plugin one. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy | Problem | Blocked by network policy. |

## 2026-12-01

Sources scanned (7-day window; most of it was already logged on 2026-11-29):
- `nateberkopec/dotfiles`: 5 new commits (`0b86ae6`, `dfdad7d`, `433e615`, `811acf5`, `9ea626b`).
- `benthamite/dotfiles`: no commits since `aa2dd43` (logged 2026-11-29).
- Feeds: Claude Code changelog 2.1.333 is new. ai-productivity-digest, upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/53: backlogs the 2.1.333 mod APIs (`$.store`/`$.fs` compare-and-set, `lasts: "transcript"`, `isByPerson`/`consent`, `session.end` with reason `unload`, the Ask render site, `waitUntil`) in plans/off-topic-improvements.md.

No rails-toolkit candidates.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Ship a root REVIEW.md, which local /code-review now follows | Claude Code changelog 2.1.333 | Deferred | /code-review already checks CLAUDE.md's rules, and those carry this repo's review checks. A REVIEW.md would duplicate them until there's a rule meant only for review. A dev-env-setup template is worth considering if a review-only rule ever comes up. |
| Stop one running agent of a workflow while the others continue; `$.model.stream`, `$.http.stream`, `$.tool.register` traits, `ui.key`, CommandRow, Placeholder render site, toast keys, OTel `plugin_event` | Claude Code changelog 2.1.333 | Out of scope | New capabilities, but none fixes a known gap in dev-hooks or asks. Revisit when a feature needs one. |
| `claude plugin validate` Runs list and `--json` names | Claude Code changelog 2.1.333 | Deferred | Could feed `test_mods.py`, but only once CI's pinned CLI reaches 2.1.333. |
| Dependency lock refresh, Thaw bundle ID, Executor sign-in origin, removing Executor/gh-agent/pitchfork and Paseo | nateberkopec commits `0b86ae6`, `dfdad7d`, `433e615`, `811acf5`, `9ea626b` | Out of scope | Personal tool installs and app config. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy | Problem | Blocked by network policy. |

## 2026-12-05

Sources scanned (7-day window; entries already logged on 2026-11-29 and 2026-12-01 are not repeated):
- `nateberkopec/dotfiles`: 3 new commits (`8ba1a77`, `f800dc1`, `4497e87`).
- `benthamite/dotfiles`: no commits since `aa2dd43` (logged 2026-11-29).
- Feeds: Claude Code changelog 2.1.334–2.1.337 are new. ai-productivity-digest, upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/rails-toolkit/pull/15: moves the hook scripts out of `bin/`, which claude.ai refuses and `validate --strict` fails on from 2.1.336.
- https://github.com/mickzijdel/dev-hooks/pull/55: `background: false` on the five conversational thinking-tools skills (2.1.337's "Run in background" for skills).
- https://github.com/mickzijdel/dev-hooks/pull/56: dev-env-setup stops steering plugin repos to `bin/` (2.1.336).

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Use `source` and `via` on the mod `session.stop` event to tell a Stop the module never saw (sent past it by `cc-plugin-sec-default`) without the `turn.start` mark-clearing workaround | Claude Code changelog 2.1.335 | Deferred | Could simplify the Stop takeover, but it can only be tested on a team-organization machine, where this module's `classic.Stop` never runs. Probe what `session.stop` reports there first. |
| Record interrupted turns from the new `Interrupt` hook event in the status pane, so an interrupted turn's missing end report isn't read as "nothing to do" | Claude Code changelog 2.1.335 | Deferred | Worth doing if the pane misreads an interrupted turn. No report of that yet. |
| Let `private-email-guard` treat MCP servers marked `built_in` (Claude Desktop's own, some of which run commands) differently from user-installed ones | Claude Code changelog 2.1.337 | Rejected | An address sent to a built-in server leaves the machine just the same. The guard asks by destination, not by who installed the server. |
| `$.process.open` for a long-lived child process; `on()` inside `session.start`; `view.isScrolledBack`; `overflowY="scroll"` panes; picture-card Buttons; clickable paths in mod Markdown | Claude Code changelog 2.1.335–2.1.337 | Out of scope | New mod capabilities, but none fixes a known gap in dev-hooks or asks. The CI watch's `$.clock.after` polling could move to a held `gh run watch` process, but polling works and survives without one. |
| Folder-level REVIEW.md files for /code-review | Claude Code changelog 2.1.334 | Duplicate | Same call as the root REVIEW.md, deferred on 2026-12-01: CLAUDE.md already carries the review rules. |
| `claude -p` now exits 1 when auto mode could not check an action (`CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR=1` opts out) | Claude Code changelog 2.1.337 | Rejected | The headless trigger probe in CLAUDE.md doesn't run in auto mode, and its exit code is already documented as meaningless. |
| Hooks that reach out of their plugin folder with `../` fail in cloud sessions that load a repository's `.claude/skills` plugins | Claude Code changelog 2.1.335 | Rejected | Checked: every `../` in dev-hooks and writing hooks resolves inside the plugin's own folder. |
| Move macOS E2E to hosted runners, skip launchd bootstrap with no GUI session; Neovim replacing VS Code; Syncthing via mise | nateberkopec commits `8ba1a77`, `f800dc1`, `4497e87` | Out of scope | Personal macOS machine setup and editor config. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy | Problem | Blocked by network policy. |

## 2026-12-09

Sources scanned (7-day window; entries already logged on 2026-12-05 are not repeated):
- `nateberkopec/dotfiles`: 2 new commits (`c6bf71b`, `2ffadf8`).
- `benthamite/dotfiles`: 97 commits dated 2026-12-03 to 12-07. They were pushed after the 2026-12-05 run, which saw none past `aa2dd43`.
- Feeds: Claude Code changelog 2.1.339 and 2.1.340 are new. ai-productivity-digest, the upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/59: dangerous-command-guard blocks `pytest | tail && git commit` (benthamite `8ea15e5`, masked_failure).
- https://github.com/mickzijdel/dev-hooks/pull/60 (stacked on #59): dangerous-command-guard refuses a whole-tree `git add -A`/`commit -a`/`stash` that would take changes this session didn't make (benthamite `171694a` commit-own, `8ea15e5` shared_checkout_git).
- https://github.com/mickzijdel/dev-hooks/pull/61: brief-back's Your move parks asks that block nothing (benthamite `149f602`).

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Port `bin/commit-own` itself: commit named files or hunks through a private index, refuse when HEAD moved, run hooks on exactly what is committed | benthamite commit `171694a` | Deferred | PR #60 gets most of the benefit with a guard that points Claude at explicit paths. Revisit if hunk-level commits in a file two sessions both edited turn out to matter. |
| `stale-path-sweep`: after a rename or move, list what still points at the old path outside the repo (shell rc files, launchd plists, symlinks, agent configs, local state) | benthamite commit `25b3985` | Deferred | A good done-check for a move, but 565 lines aimed at macOS and Emacs locations. A candidate for the script library if moves here start leaving stale references. |
| Secret guard: judge inline interpreter code (`python3 -c`, `node -e`) and each `~/.ssh` path on its own; parse jq filters over 1Password items | benthamite commit `df3b239` | Deferred | dangerous-command-guard reads heredocs fed to a shell but not `python3 -c "print(open('.env').read())"`. Worth a test-first check next run. |
| Guard denial messages name the word or key that matched and say that no part of a compound command ran; inline Python that provably runs nothing is not read as a command | benthamite commit `8ea15e5` | Duplicate | The quote-aware segmenter already skips text a command only carries. Every deny names the matched command. |
| Session learnings: at most two candidates per session, each tagged with a mechanism slug, clustered by session count, plus a weekly digest and a review skill | benthamite commit `2d9628d` | Deferred | The clustering idea could help the skill-candidate queue that automation-review reads (8,859 uncollated candidates is the failure it fixes). Revisit if that queue grows unread. |
| Remind agents of automation and repair notes when they write a launchd plist, a scheduled workflow or wrangler crons (`Result.advice`, additionalContext without an allow) | benthamite commit `a6e9ce9` | Rejected | It points at personal context notes. github-actions and loop-oversight already cover scheduled work. |
| Recurring-failures principle (cause stays open until a monitor shows it gone), repair principle and one watchdog standard for automations, alerting channel rules | benthamite commits `8c79ff7`, `04e506f`, `1e19552`, `31d90f4` | Duplicate | one-fix and loop-oversight cover the generic part. The rest is a personal alerting setup. |
| `Docs-none: <reason>` commit trailer that waives a doc-update requirement; commit-msg blocks when pre-commit's record is missing | benthamite commits `da00ecd`, `241f4c0` | Out of scope | Built on their own git-hook dispatcher and Elisp doc gate. |
| Deny reads of paths named in a local, untracked private-names file | benthamite commit `a788f5e` | Rejected | Claude Code's own `permissions.deny` Read rules in local settings already do this. |
| Global instructions: a zsh/BSD shell-pitfalls section; gated-actions reference for decision lists | benthamite commits `9e4fd1c`, `8e76a71` | Out of scope | zsh and macOS specifics, and a personal list of gated actions. The pipe-masks-status pitfall became PR #59. |
| security-audit: self-custody crypto wallets, news-themed lures, smart TVs in the device inventory, infosec.diy | benthamite commits `8417793`, `278d961`, `23cd6de` | Deferred | Possible rows for personal-security's audit. Check against its checklist next run. |
| Emacs freeze incidents, timers, minibuffer dialogs, Org/eat forks, elisp json bytes, emacsclient limits, batch-test load path | benthamite commits `1494ff6`, `2df857b`, `995d997`, `2c51765`, `0580fe4`, `6000400` and about 30 more | Out of scope | Emacs configuration. |
| Personal tools: pomodoro NFC break lock, auto-subtitle, order-salads, phone ActivityWatch sync, Time Machine stall gate, rootclaim skill, gdoc/Slack routing, GitHub authorization grants, auto-mode allow rules, Codex reviewer effort | benthamite commits `06f8f2f`, `80f5d74`, `e8f4a3c`, `1eb0043`, `afc374d`, `b47f38f`, `45ba66c`, `a01d98d`, `54964ce` and others | Out of scope | Personal machine and account setup. |
| Deterministic `dotf run` step results; drop the local Splash tool | nateberkopec commits `c6bf71b`, `2ffadf8` | Out of scope | Personal dotfiles installer. |
| Use the new `messages`, `tools` and `from` options of `$.model.complete` in the asks mod | Claude Code changelog 2.1.339 | Deferred | `addTopic` makes one short call with no follow-up, so a cached prefix buys nothing yet. |
| Mod code now runs without a JIT: measure the dev-hooks module's per-tool-call work (status pane `changePane`, facts queue) | Claude Code changelog 2.1.339 | Deferred | No slowness reported. Profile only if tool calls start to feel slow. |
| Warning for hooks that edit tool input once auto mode's built-in safety check ends | Claude Code changelog 2.1.339 | Rejected | Checked: no dev-hooks, writing or thinking-tools hook returns `updatedInput`. |
| Accept-edits mode asks before every `mv`; 64 KB frontmatter limit; Windows backslash handling; auto mode blocks flagged MCP browser actions; plugins load in open sessions without a reload | Claude Code changelog 2.1.339–2.1.340 | Out of scope | Harness behaviour that needs no change here: no skill's frontmatter is near 64 KB and no hook depends on `mv`. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy | Problem | Blocked by network policy. |

## 2026-12-13

Sources scanned (7-day window; commits the 2026-12-09 run logged are not repeated):
- `nateberkopec/dotfiles`: 4 commits (`cae72c0`, `71b5340`, `7150b91`, `f6aa7eb`).
- `benthamite/dotfiles`: 122 commits dated 2026-12-08 to 12-12, about 40 of them the removal of Epoch-specific config.
- Feeds: Claude Code changelog 2.1.341, 2.1.345 and 2.1.346 are new. ai-productivity-digest, the upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/64: every skill description's "Not for …" / "Skip …" sentence moved inside the listing's first 200 characters, with a test (benthamite `386a1bf`).
- https://github.com/mickzijdel/dev-hooks/pull/65: CLAUDE.md rule against instructions written for an older model, a skill-wording test, and review-reminder's message without "IMPORTANT" (benthamite `80bd92b`, `662e2da`).

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Re-check PR #56 and rails-toolkit PR #15: `claude plugin validate --strict` no longer fails on files in a plugin's `bin/` folder (now a note) | Claude Code changelog 2.1.346 | Deferred | Both PRs were opened because 2.1.336 made `--strict` fail on `bin/`. #56 quotes that claude.ai refuses such plugins, which 2.1.346 doesn't say changed, so they may still be worth merging; decide on that ground, not the validate failure. |
| Refuse `git commit --no-verify`, which skips the repo's own pre-commit hooks | benthamite commit `dadfa38` | Deferred | Real gap: hk's checks, guard-smoke included, are skipped. dangerous-command-guard holds only the catastrophic few by design, so this belongs in dcg's rule packs or an opt-in `ask`; worth a PR if a session is ever seen doing it. |
| Refuse a whole-tree `git restore .` / `git checkout -- .` | benthamite commit `477456b` | Duplicate | dcg's core git pack (run by `dcg-guard.sh` when dcg is installed) denies these; dangerous-command-guard leaves them to it by design. Open PR #60 covers the shared-checkout `add -A`/`commit -a`/`stash` side. |
| Judge a Monitor tool's command as a Bash command | benthamite commit `8cdfe59` | Duplicate | Their own commit notes Claude Code already sends Monitor commands to a `Bash` matcher; dev-hooks' guards match `Bash`. |
| End every guard denial with where the rules are written; guard false-positive fixes (`find` after `-iname`, `ps` from `pgrep`, `command -v` with several names, Python heredocs that run nothing, globs in search roots) | benthamite commits `c24aa7d`, `e47e21c`, `08332b8`, `2d91937`, `1c5a711`, `d3bc542` | Out of scope | Fixes to their own agent-guard's policies, which dev-hooks' guards don't share. dev-hooks denials already name the opt-out variable. |
| Refuse `sed` on a saved tool result unless it prints numbered lines; refuse command text with two dollar signs before a bracket | benthamite commits `8f7e546`, `61bb765` | Rejected | Narrow fixes for mistakes their sessions made; no sign of either here. |
| Exposure watch: a scheduled check of what personal data is exposed online, with collectors, a catalogue and a review procedure; agent commits to exposure-bearing paths say what they expose | benthamite commits `3e40d4f`, `654b22b`, `1230813`, `2a43595`, `c51f65b` | Deferred | Could become a personal-security audit section. The plan moved to private notes (`07240a0`), so wait until the shape is public. |
| Route agent edits of the main dotfiles checkout through a worktree, and a helper that gives an agent its own worktree and lands it on master | benthamite commits `226d8a6`, `d47e8ca` | Deferred | Shared-checkout safety again. Open PR #60 and worktree-setup cover part; a general "edit a shared checkout only through a worktree" guard needs a way to tell a shared checkout from a solo one. |
| Global instructions: say when subagents pay, keep self-checks in the main session; parked decisions listed in full and numbered; ask all foreseeable questions in one list | benthamite commits `8c37485`, `57d8efa`, `02adca7` | Duplicate | PR #65's rule covers the subagent and re-check point; #63 (merged) lists decisions in full; brief-back already asks its questions in one batch. |
| Alerting: report a scheduled job's failure only once it has lasted an hour, immediately for failures that cannot persist; settled notifications leave the inbox | benthamite commits `8cddf77`, `4902a6e`, `2eb9851`, `e62491d`, `fca0242` | Deferred | A sound rule for loop-oversight's failure reporting. That skill has no alerting section yet; add one with the 2026-12-09 recurring-failures row if loops start paging. |
| Move a live session's log to another project directory through a helper session | benthamite commits `852b6f1`, `45cd08b` | Out of scope | Depends on their Emacs-driven session tooling. |
| request-review: context that Codex writes again is bookkeeping, not a user turn | benthamite commit `848daf9` | Out of scope | Codex-specific transcript handling. |
| Epoch offboarding (~40 commits), Slack/Google/calendar credentials, gdoc comment-thread guard, Codex hook releases, skill-inventory regeneration, overnight-todos retirement, secret-index, repair.md responder, Emacs | benthamite commits `3010cc7`, `b39f00b`, `f5b6965`, `1731148`, `36e71e4`, `a493a01`, `d260278` and the rest dated 12-08 to 12-12 | Out of scope | Personal environment. |
| Pi agent upgrades, December dependency pins, Google AI Ultra in the no-training ADR | nateberkopec commits `f6aa7eb`, `7150b91`, `71b5340`, `cae72c0` | Out of scope | Personal toolchain and provider policy. Nothing Rails-specific for rails-toolkit. |
| Auto mode now checks Claude's edits to scripts that PreToolUse and PermissionRequest hooks run; ignores approvals from hooks of skills, commands and agents | Claude Code changelog 2.1.345, 2.1.346 | Rejected | Checked: no dev-hooks hook emits `allow`, and hook scripts live in the plugin cache, not the project. |
| Stop and tool hooks receive `model` and `context_window.context_window_size` | Claude Code changelog 2.1.345 | Deferred | Could let verify-work or the status pane size their output to the window; no need seen yet. |
| Resume failed or stopped workflows (`p` in /workflows); background MCP results over 50,000 characters saved to a file; `claude -p` exits 1 when a skill can't build its prompt; sandbox and gateway changes | Claude Code changelog 2.1.341–2.1.346 | Out of scope | No dev-hooks surface depends on them. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy | Problem | Blocked by network policy. |

## 2026-12-17

Sources scanned (7-day window; commits the 2026-12-13 run logged are not repeated):
- `nateberkopec/dotfiles`: 12 new commits dated 2026-12-14 to 12-16 (`403396c` to `45c76ea`).
- `benthamite/dotfiles`: no commits after `07240a0` (2026-12-12), which the 2026-12-13 run already logged.
- Feeds: Claude Code changelog 2.1.347 to 2.1.351 are new (2.1.350 and 2.1.351 are bug fixes only). ai-productivity-digest, the upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/69: dev-env standard v32 pins `jdx/mise-action` v5.6.0. v5.4.0 runs only the mise binary it verified (jdx/mise-action#753); before that fix, a planted `mise` on the shims path ran instead. Source: nateberkopec `45c76ea`.

No rails-toolkit PR this run. Nothing in the window was Rails-specific: nateberkopec's `Gemfile.lock` bump is for the dotfiles installer's own tooling.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| memory-reminder and `MEMORY_DIR_RE` (and its mirror in `nudge-outcomes.ts`) read `~/.claude/projects` only, ignoring `CLAUDE_CONFIG_DIR` | Claude Code changelog 2.1.347 (`CLAUDE_CONFIG_DIR` breaking change), own check | Deferred | When `CLAUDE_CONFIG_DIR` is set, gate 1 finds no memory dirs and the hook stays silent. That fails safe. Fixing only gate 1 would make the hook fire even after memory was saved, because the regex can't see writes under another config dir, so the gate and the regex must change together. No sign that Mick sets `CLAUDE_CONFIG_DIR` (it's unset in cloud sessions). `plugin-scope-reminder.sh` and the asks mod already handle the variable. |
| A PostToolUse hook gets little or no output from a command whose `sleep` sends it to the background: the CI watch (`tool.call` on Bash) and `ci-watch-reminder.sh` read the push output | Claude Code changelog 2.1.349 | Deferred | Only a `git push … && sleep N` chain that outlives the Bash timeout loses its output. The watch then stays silent and fails nothing. Revisit if a watch goes missing after such a chain. |
| UserPromptSubmit hooks now receive the prompt's attachments (images, documents, image paths) | Claude Code changelog 2.1.348 | Deferred | `prompt-log.sh` could record an attachment count for automation-review. `reminder_prompt_typed` reads `.prompt`, which this doesn't change. No need seen yet. |
| Mods: `ui.offer` fires before a prompt suggestion is generated, so a mod can decline it | Claude Code changelog 2.1.348 | Deferred | The asks pane or status pane could decline a suggestion while an ask is pending. No complaint about suggestions yet. |
| Auto memory: MEMORY.md is no longer given to Claude as instructions to follow exactly | Claude Code changelog 2.1.348 | Rejected | Checked: memory-reminder already points at the memory rules in CLAUDE.md and uses MEMORY.md only as an index. |
| Claude Code refuses an `rm` of home, the whole disk or a top-level system folder, even from a script (macOS, Linux, WSL) | Claude Code changelog 2.1.347–2.1.348 | Rejected | This overlaps dangerous-command-guard's rm-root rule but doesn't replace it. The built-in check is off on self-hosted runners and with a temporary config folder, and only partly on in Git Bash. Keep the guard's rule. |
| `$N` written after one or two capitals stays literal in skills and commands; `!` shell lines with piped arguments are left for Claude in `claude -p` | Claude Code changelog 2.1.347, 2.1.348 | Rejected | Checked: no skill in this repo uses `$N` after capitals or `!` shell injection. |
| Dev-env templates still amend the hk 1.46/1.47 Pkl schema; upstream now uses hk 2.16.0 | nateberkopec commit `45c76ea` | Duplicate | Deferred on an earlier run: a breaking major that needs its own standard bump. |
| Modern git defaults: `merge.conflictStyle=zdiff3`, `rerere`, `rebase.updateRefs`/`autoStash`, `fetch.prune` | nateberkopec commit `bf2fe02` | Out of scope | Personal global gitconfig. dev-hooks ships per-repo tooling, not machine git config. |
| Fish completions for mise-managed CLIs, faster shell startup, fzf/bat/eza previews, zero-plugin Neovim picker and LSP, Ghostty 1.4, OmniWM luau migration, Thaw, Cua Driver removal, Spinel on latest, mid-December pins | nateberkopec commits `311d8a1`, `cc4ca1a`, `de3664b`, `dce16db`, `d968ad6`, `3b73938`, `8d4514d`, `403396c`, `a3946f2`, `844d4b7`, `45c76ea` | Out of scope | Personal machine and editor config. |
| MCP event subscriptions, the Claude Platform built-in plugin, `CLAUDE_CODE_WEB_SEARCH_MODEL`, 64 concurrent subagents, sandbox network-prompt and startup-file changes, git status/diff/log asking first, xargs no longer covered by Bash allow rules, `/eval-builder`, `/code-review` hiding nits, plan mode asking more, self-hosted runner and VS Code changes | Claude Code changelog 2.1.347–2.1.349 | Out of scope | Harness behaviour. None of it needs a change in these plugins. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy | Problem | Blocked by network policy. |

## 2026-12-21

Sources scanned (7-day window; commits and releases the 2026-12-17 run logged are not repeated):
- `nateberkopec/dotfiles`: 1 new commit, `2610d1a` (2026-12-21).
- `benthamite/dotfiles`: no commits after `07240a0` (2026-12-12).
- Feeds: Claude Code changelog 2.1.352 and 2.1.353 are new. ai-productivity-digest, the upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/70: the CI watch now watches HEAD when a push's result comes back empty. Claude Code moves long or sleeping commands to the background, and their hooks then get no output. Source: Claude Code changelog 2.1.352 (and 2.1.349, deferred on 2026-12-17). Not verified live.

No rails-toolkit PR this run. Nothing in the window was Rails-specific.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Install a CLI through mise's `aqua:` backend rather than `npm:`, so the lock checksum-verifies it | nateberkopec commit `2610d1a` | Duplicate | The dev-env standard already prefers aqua-backed tools (standard.md, `dropped-from-nate.md`). |
| `admin_user?` migration helper; Codex CLI 0.179.0 | nateberkopec commit `2610d1a` | Out of scope | Personal machine setup. |
| Deny/ask permission rules on one parameter of an MCP tool, e.g. `mcp__github__create_pull_request(repo:acme*)` | Claude Code changelog 2.1.352 | Rejected | private-email-guard decides per call from the addresses and the destination. A static rule can't do that, and it already asks for MCP calls. |
| Mods: `$.mcp.call(..., { asApp: true })` reaches app-only MCP tools | Claude Code changelog 2.1.353 | Deferred | Neither mod calls MCP tools yet. |
| `claude -p --output-format json` gains `earlier_results` | Claude Code changelog 2.1.353 | Rejected | The trigger probe reads stream-json, and its turn cap starts no background work. |
| mcp_tool hooks now block their action when the server connection is lost unless `"onFailure": "continue"` | Claude Code changelog 2.1.353 | Rejected | Checked: no plugin here configures an mcp_tool hook. |
| Startup warning when `CLAUDE_CONFIG_DIR` starts with `~` | Claude Code changelog 2.1.352 | Duplicate | Same root as the 2026-12-17 deferred `CLAUDE_CONFIG_DIR` item. |
| `with-network-secrets` for cloud setup scripts; native installs stay on their version when a channel moves back | Claude Code changelog 2.1.353 | Out of scope | Harness and environment behaviour. coding-onboarding's `install.sh` installs latest and isn't affected. |
| `/code-review --stack`, `pluginRedirects`, `sandbox.network.allowLocalPorts`, `OTEL_LOG_TOOL_NAMES`, MCP skills GA, auto mode showing deny rules, folder-trust dialog, `disableAllHooks` precedence, UI and accessibility items, self-hosted runner, VS Code, Claude Tag and web items | Claude Code changelog 2.1.352–2.1.353 | Out of scope | Harness behaviour. None of it needs a change in these plugins. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

## 2026-12-25

Sources scanned (7-day window; commits and releases the 2026-12-21 run logged are not repeated):
- `nateberkopec/dotfiles`: no commits after `2610d1a` (2026-12-21), which the 2026-12-21 run already logged.
- `benthamite/dotfiles`: no commits after `07240a0` (2026-12-12).
- Feeds: Claude Code changelog 2.1.354 to 2.1.358 are new (2.1.355 to 2.1.357 say only "bug fixes and reliability improvements"). ai-productivity-digest, the upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/72: a guard that asks before an MCP call is given a secrets file. Claude Code asks only before the first file to each connector, and never for Google Drive, Gmail or Microsoft 365. Source: Claude Code changelog 2.1.354 and the connector docs. Checked live against a dummy MCP server, not a real connector.

No rails-toolkit PR this run. Nothing in the window was Rails-specific.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| memory-reminder warns when MEMORY.md is over its 200-line or 25KB load limit | Claude Code changelog 2.1.354 | Rejected | Claude Code already does it: per the memory docs, a write that takes the index near or over the limit tells Claude to shorten it, and 2.1.354 adds a start-up warning. |
| `sandbox.filesystem.ask`: paths sandboxed commands can't open until approved | Claude Code changelog 2.1.354 | Deferred | Could become a personal-security audit row for private folders. It covers sandboxed commands only, not Claude's file tools, and that audit has no sandbox section yet. |
| private-email-guard can't see an address inside a file sent to a connector | Claude Code changelog 2.1.354 | Deferred | Reading every uploaded file would ask about most documents. PR #72 covers secrets files only. |
| `connector-downloads` folder under `~/.claude/projects` for files saved from connectors | Claude Code changelog 2.1.354 | Rejected | `MEMORY_DIR_RE` matches memory folders only, so a saved file doesn't count as a memory. |
| Opus 5.6 and Sonnet 5.6 become the defaults, and effort starts at medium | Claude Code changelog 2.1.354 | Rejected | Checked: neither repo names a model version. design-process's critic uses the `opus` alias and moves to 5.6 by itself. automation-review already runs its Retire pass on a major model release. |
| SubagentStop change from 2.1.353 reverted; mcp_tool hooks retry instead of blocking; thinking set through `CLAUDE_CODE_EXTRA_BODY` errors on Sonnet 5.6 | Claude Code changelog 2.1.354 | Rejected | Checked: no plugin here uses any of them. |
| Notice when a resumed conversation is still open elsewhere | Claude Code changelog 2.1.354 | Out of scope | Built-in behaviour. It covers one conversation open twice, not several sessions sharing a checkout (open PR #60). |
| Auto mode checks an `rm` in Git Bash whose target isn't written out | Claude Code changelog 2.1.358 | Out of scope | Windows auto-mode behaviour. |
| Bedrock, Vertex, Foundry and gateway model changes, effort shortcuts, fullscreen and image items, self-hosted runner, VS Code, Code Review spend limits, managed settings | Claude Code changelog 2.1.354 | Out of scope | Harness behaviour. None of it needs a change in these plugins. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

## 2026-12-29

Sources scanned (7-day window; commits and releases the 2026-12-25 run logged are not repeated):
- `nateberkopec/dotfiles`: no commits after `2610d1a` (2026-12-21).
- `benthamite/dotfiles`: no commits after `07240a0` (2026-12-12).
- Feeds: Claude Code changelog has nothing after 2.1.358 (2026-12-24), which the 2026-12-25 run already logged. ai-productivity-digest, the upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run:
- https://github.com/mickzijdel/dev-hooks/pull/74: `scripts/land_prs.py` merges several open PRs into one branch and settles their version bumps. Own idea, not from a tracked source: all 17 open PRs (besides this log) conflict with `main`, 11 of them only on the version lines.

No rails-toolkit PR this run. Nothing in the window was Rails-specific.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Nothing new to skip: no reachable source had a new item | all reachable sources | n/a | PR opened this run: https://github.com/mickzijdel/dev-hooks/pull/74 |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. The GitHub repo behind it (`epoch-research/ai-productivity-digest`) isn't reachable from the session either. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |

## 2027-01-01

Sources scanned (releases and commits earlier runs logged are not repeated):
- `nateberkopec/dotfiles`: no commits after `2610d1a` (2026-12-21).
- `benthamite/dotfiles`: no commits after `07240a0` (2026-12-12).
- Feeds: Claude Code changelog has nothing after 2.1.358 (2026-12-24). ai-productivity-digest, the upliftai Substack and claude.dev RSS could not be reached.
- Pages: ai-automations-db.vercel.app/database could not be reached.

PRs opened this run: none, in either repo. No reachable source had a new item, and 18 dev-hooks PRs besides this log are already waiting for review.

| Suggestion | Source | Decision | Reasoning |
|---|---|---|---|
| Nothing skipped on 2027-01-01: no reachable source had a new item | all reachable sources | n/a | No PRs opened this run. |
| Feed https://epoch-research.github.io/ai-productivity-digest/feed.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://upliftai.substack.com/feed | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Feed https://claude.dev/rss.xml | fetch failed: proxy 403 | Problem | Blocked by network policy. |
| Page https://ai-automations-db.vercel.app/database | fetch failed: proxy 403 | Problem | Blocked by network policy. |
