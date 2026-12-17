# writing

A Claude Code plugin of writing/content skills, plus hooks that audit READMEs, nudge you to
apply your voice profile before writing, and check prose against that profile on write.

Part of the [dev-hooks marketplace](../../README.md), alongside `dev-hooks`,
`coding-onboarding`, and `thinking-tools`.

## Skills

| Skill | Use when |
|-------|----------|
| `github-readme` | Creating/revising a GitHub README — section order, onboarding flow, runnable quickstart, plus an audit script and advanced GFM features. |
| `humanizer` | Removing tells of AI-generated writing — em-dash overuse, rule-of-three, promotional tone, etc. (based on Wikipedia's "Signs of AI writing"). |
| `readability` | Making web copy scannable — inverted pyramid, plain language, plus Flesch-Kincaid/vocabulary audit scripts. |
| `voice-profile` | Matching a person's writing voice — apply a profile of their own rules (Do/Don't/banned words/before-after), build one from their samples, or fall back to baseline expository discipline. Bundles a `voice_audit.py` banned-word scanner. |
| `first-reader` | Simulating a specific target reader passage by passage through a draft to find where they'd lean in or bail — an attention/engagement check that `readability` and `humanizer` can't catch on their own. Report only; never rewrites. |

> `github-readme` and `readability` are adapted **verbatim** from
> [Nate Berkopec's dotfiles](https://github.com/nateberkopec/dotfiles), and `humanizer` is
> adapted from the same source (credit to Nate; each `SKILL.md` links back to its source).
> `humanizer`'s examples are reworked to add no facts the input lacks, and it is based on
> [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
> (WikiProject AI Cleanup), plus one original pattern (Glued-Phrase Headlines) not from either
> source. `voice-profile` and `first-reader` are original to this plugin.

## Hooks

| Hook | Fires on | Opt out |
|------|----------|---------|
| `readme-reminder` | A `Write`/`Edit`/`MultiEdit` of a `README*` (any case/extension) — runs the `github-readme` audit script on the file and feeds the results back, with a nudge to use the `github-readme` skill. Advisory only; never blocks the write. | `WRITING_README=false` |
| `voice-intent-reminder` | A `UserPromptSubmit` whose prompt reads as a writing/copy task **when a voice profile is discoverable** — nudges Claude to apply the `voice-profile` skill *before* drafting, so your voice is baked into the first draft. Reads only what you typed: a subagent's report, IDE context, a pasted block or a forwarded side-agent note's quoted lines never trip it. Fires once per session; silent without a profile. | `WRITING_VOICE=false` |
| `voice-prewrite-reminder` | A `PreToolUse` on `Write`/`Edit`/`MultiEdit` of a prose file **when a voice profile is discoverable** — injects the profile's location *before the write lands*, so the voice is in the first draft instead of being patched in afterwards. This is the hook that catches prose work the prompt never announced. Advisory: no permission decision, so the write proceeds normally. Fires once per session. | `WRITING_VOICE=false` |
| `voice-reminder` | A `Write`/`Edit`/`MultiEdit` of a prose file **when a voice profile is discoverable** — scans it with `voice_audit.py` and nudges toward the `voice-profile` skill if banned words appear. A narrow signal (prose can be badly off-voice without tripping one), hence the other three. Silent without a profile or on clean prose; never blocks. | `WRITING_VOICE=false` |
| `voice-stop-reminder` | A `Stop` after the session wrote prose files but never invoked the `voice-profile` skill — blocks the stop and sends Claude back to apply the profile. The only voice hook that *checks* rather than suggests, and the last point before you read the draft. Both signals come from walking the transcript's tool-use blocks, so it works outside git. Re-asks when more prose is written, capped at 3 nudges so it cannot loop. | `WRITING_VOICE=false` |

## Install

```bash
/plugin marketplace add mickzijdel/dev-hooks
/plugin install writing@dev-hooks
```

## Usage

Invoke a skill by name, or let the hooks nudge you automatically as you write prose and
READMEs:

```console
$ claude
> /writing:humanizer      strip AI tells from a draft
> /writing:readability    make web copy scannable
> /writing:voice-profile  match a saved writing voice
> /writing:first-reader   simulate a reader to find where they'd bail
```

## Notes

- The `github-readme`, `readability`, and `voice-profile` skills bundle optional Python audit
  scripts (`scripts/*.py`, self-contained via [uv](https://docs.astral.sh/uv/) + PEP 723 inline
  metadata — run with `uv run scripts/<name>.py`); they only run when you invoke the skill
  and ask for the audit.
- **The four voice hooks are one system, layered by when they can act.**
  `voice-intent-reminder` fires on a writing-flavoured *prompt*; `voice-prewrite-reminder`
  fires on the prose *file about to be written* (covering the work whose prompt said nothing
  about writing); `voice-reminder` scans what landed for banned words; and
  `voice-stop-reminder` refuses to end the turn if the session wrote prose and never invoked
  the skill. The first three are advisory — they inject context and nothing checks afterwards
  — which is why the last one exists. Its message ends by asking Claude, when the voice pass
  changed the state, to update the session brief and close again in plain prose (what is
  different now, each action still waiting on you), since that reply is the last thing you
  read, or with one line when it changed nothing; dev-hooks' Stop hooks carry the same footer, and a `claude -p` run gets none, nor does a
  `claude` started from another session's shell.
- All four share one profile discovery order (`$WRITING_VOICE_PROFILE`, then
  `<repo>/.claude/voice_profile.md`, then `~/.claude/voice_profile.md`; first hit wins), one
  prose-file list, and one `WRITING_VOICE=false` switch, out of
  `hooks/scripts/lib/voice-common.sh`. Point `WRITING_VOICE_AUDIT_SCRIPT` at another scanner
  to override `voice_audit.py`'s path.
- **Prose files** are documents (`.md`, `.mdx`, `.markdown`, `.rmd`, `.qmd`, `.tex`, `.txt`,
  `.rst`, `.org`, `.adoc`, `.asciidoc`, `.textile`) *and* markup/templating
  (`.html`, `.htm`, `.xhtml`, `.erb`, `.haml`, `.slim`, `.liquid`, `.njk`, `.hbs`,
  `.mustache`, `.ejs`, `.jinja`, `.jinja2`, `.j2`) — webcopy, marketing pages and Rails views
  carry the sentences a reader actually reads.
- The `readme-reminder` hook also runs `github-readme`'s audit automatically: on every
  README write it shells out to `skills/github-readme/scripts/github_readme_audit.py` with
  `python3` (the script is stdlib-only, so no `uv` needed). If that script can't be found or
  `python3` is missing it falls back to a once-per-session nudge. Point
  `WRITING_README_AUDIT_SCRIPT` at another checker to override the path; set
  `WRITING_README=false` to silence the hook entirely.
- The audit skips its License rule for a README that carries `<!-- readme-audit: private -->`,
  the marker for a small private personal repo (snippets, dotfiles, config).

## License

[MIT](../../LICENSE)
