# thinking-tools

A Claude Code plugin of on-demand "thinking tools" you invoke as slash commands (or that
Claude reaches for when the trigger fits): critique, decision, verification, and automation
workflows distilled from the `#ai-productivity-digest` tips. Ships two advisory hooks that
nudge Claude to reach for the tools proactively rather than only when asked.

Part of the [dev-hooks marketplace](../../README.md), alongside `dev-hooks`,
`coding-onboarding`, and `writing`.

## Skills

| Skill | Use when |
|-------|----------|
| `but-for-real` | About to claim something is done/fixed/working — forces re-reading the real code, running it, and separating verified from assumed. |
| `the-algorithm` | Before the first edit of a change that is not fully specified — runs Musk's five steps in strict order (question every requirement with its owner and the case against it, delete, simplify, accelerate, automate last) and shows them as a short block before building. |
| `premortem` | Before committing to a non-trivial plan, or before presenting one or a batch of decisions for a yes — imagines it already failed and works backward to failure modes, hidden assumptions, and a revised plan. |
| `ea-mindset` | A problem with real stakes (a decision, plan, priority call, proposal, budget, or a conclusion from data) — 16 effective-altruism questions Claude runs on its own reasoning without being asked: the decision and what would change your mind, base rates, counterfactual and opportunity cost, denominator, missing options, heavy tails, marginal vs average, Goodhart, noise, a Fermi check, the strongest case against, calibrated confidence, crucial considerations, scope. Reports only what changed the answer. Hands data work to `question-the-numbers`. |
| `question-the-numbers` | Analysing data or drawing a conclusion from numbers (a metric, an experiment, a before-and-after, an impact estimate) — the decision and a private prior before looking, raw-row checks before the answer, checks that fire only when their trigger applies (counterfactual, denominator, non-response, confounding, incomplete periods, noise, winner's curse, heavy tails, marginal vs average, Goodhart), and an answer that leads with the corrected number. |
| `board` | You want hard, independent critique — convenes a panel of real parallel advisor subagents, then a chairman synthesizes. |
| `self-rate` | Before returning uncertain work — scores it on a calibrated scale, then tightens overclaims to match. For a subjective or high-stakes call (voice, tone, taste) it hands the grading to a separate subagent that sees only the work and the rubric. |
| `code-simplifier` | After modifying code or during refactoring — simplifies and refines for clarity, consistency, and maintainability while preserving all functionality; focuses on recently changed sections unless directed otherwise. |
| `automation-review` | Daily (weekday) cadence — reviews recent activity and recommends at most 1–2 repetitive tasks to automate, counting repeats over a rolling 7 days but reporting only what is new since the last report; runs as a local scheduled task, since a remote run can't see `~/.claude`. It reads the cross-repo prompt log (`~/.claude/automation-review/prompts.jsonl`, written by the `dev-hooks` `prompt-log` hook) and every repo's memory index to spot what you keep asking for, and judges Stop hooks by their acted-on rate from the `dev-hooks` mod's `stop-nudges.json`; triages the skill-candidate queue that `dev-hooks`' `skill-candidate-reminder` fills (amend first, a new skill only once it shows it triggers) and diagnoses each `/retro`; a retire verdict also needs a probe of what the hook actually does, never a count alone. Also runs any project-registered sub-review in `~/.claude/automation-review/subreviews/*.md` as its own separate report. |
| `commit-digest` | Weekly cadence — reviews recent commits in tracked external repos (+ optional Atom/RSS feeds and curated web pages, by default the [AI automations database](https://ai-automations-db.vercel.app/database)), pulls applicable improvements in as separate PRs, and logs every skipped suggestion to the `claude/skipped-log` branch with dedup and a per-run PR comment. Companion to `automation-review`, which reviews the local repo's own activity. |
| `retro` | You type `/retro [#tag] <what went wrong>` to flag a session that went badly. `dev-hooks`' prompt log records the line with its session and folder, so nothing is written and nothing diagnosed in the moment; `automation-review` diagnoses it from the transcript later. User-invoked only, so it costs nothing in the skill listing. |
| `adr` | When you've made (or are about to make) a significant architectural decision — captures why in a lightweight Markdown document so future contributors don't re-litigate it. |
| `grill` | A plan or design is still fuzzy — interviews you relentlessly, one question at a time with a recommendation attached, walking the decision tree in dependency order until every branch is resolved. |
| `domain-modeling` | Pinning down project terminology — builds and sharpens a `CONTEXT.md` ubiquitous-language glossary (with `_Avoid_` synonym lists), challenging vague or conflicting terms as they come up. |
| `codebase-design` | Designing or restructuring a module's interface — the deep-modules vocabulary (module, interface, depth, seam, adapter, leverage, locality), the deletion test, and a design-it-twice parallel-subagent pattern. |
| `improve-codebase-architecture` | You type `/improve-codebase-architecture` — scans the codebase (recently changed areas first) for shallow modules worth deepening, shows the candidates as an HTML report with before/after diagrams, then grills through the one you pick using `codebase-design`, `grill` and `domain-modeling`. Runs only when typed. |
| `wait-what` | You seem lost after Claude's last answer ("wait what", "huh?", "I don't follow") — Claude re-pitches it on its own: a little context first, then a shorter version in ASD-STE100 Simplified Technical English at about a 10th-grade reading level. |
| `brief-back` | Someone hands you a task — plays the brief back as a contract sized to it (Doing, Not doing, Depth with a check-in point, Done when, Need from you, Touchpoints: every later time the person will be needed, its trigger and rough time, or "none", Assuming, and for code a Risk line: migration yes or no and a size estimate, which become a question at the start when the answer is yes or large), works to that depth, and ends by updating the session's brief file (State now against Done when, and Waiting on Mick: every action left for them, or `- none`), then a closing message in plain prose that stands alone for someone coming back to the session. A hook that sends Claude back gets that closing message again when its work changed the state, not a reply about the hook. Quick/Solid/Deep make "how thorough" one word. The receiving side of dev-hooks' `agent-brief`. |
| `thinking-toolbox` | Choosing what to work on, deciding, stuck, overcommitted, or reviewing how you work — flags the one of [Adam Jones's 38 thinking tools](https://adamjones.me/blog/thinking-tools-to-be-more-effective-at-anything/) that fits, then guides you through its steps one at a time. |

`grill`, `domain-modeling`, `codebase-design`, `improve-codebase-architecture`, and `wait-what` are adapted from
[mattpocock/skills](https://github.com/mattpocock/skills) (MIT). Each skill's frontmatter
carries its precise upstream `source:` and `license:`; the shared license text lives at
[`skills/matt-pocock-skills-LICENSE.txt`](skills/matt-pocock-skills-LICENSE.txt).

## Hooks

These skills are model-invocable, but Claude tends to wait for an explicit ask. An advisory
hook pushes it to reach for them on its own. It injects context only and blocks nothing.

| Hook | Fires on | Opt out |
|------|----------|---------|
| `thinking-tools-reminder` | `SessionStart` — reminds Claude to reach for these tools proactively at the moments they fit (handed a task → `brief-back`; before the first edit of an open-ended change → `the-algorithm`; before committing to a plan or presenting one for a yes → `premortem`; before claiming done → `but-for-real`; when a plan/draft needs hard critique → `board`; …). | `THINKING_TOOLS=false` |

## Install

```bash
/plugin marketplace add mickzijdel/dev-hooks
/plugin install thinking-tools@dev-hooks
```

## Usage

Invoke a tool as a slash command, or just describe the situation and Claude reaches for the
matching one:

```console
$ claude
> /thinking-tools:board       convene the advisor panel on a plan or draft
> /thinking-tools:premortem   stress-test a decision before committing
> /thinking-tools:but-for-real  force a real verification before claiming done
```

## License

[MIT](../../LICENSE)
