# asks

A Claude Code mod that answers one question: **what are my sessions waiting on me for?**

A pane, in any session, lists the ask of every local session that runs this plugin. It opens
by itself in the desktop app and VS Code; `/asks` opens it anywhere. It shows one ask in full, with the context to decide, and lets you answer with one key
or in your own words. The answer goes to the session that asked.

Part of the [dev-hooks marketplace](../../README.md). It ships no skills and no command hooks,
only the mod, so it needs a Claude Code with mods and does nothing on one without. Its tests
run on 2.1.323, the version this repo's CI pins, and on 2.1.310.

## Installation

```bash
/plugin marketplace add mickzijdel/dev-hooks
/plugin install asks@dev-hooks
```

Install it once; every local session then loads it, and each session's ask reaches the pane.

## Usage

```console
$ claude
> /asks
```

The pane opens beside the conversation; in the desktop app and VS Code it is already open when
a session starts (set `ASKS_PANE=false` in your settings' `env` to open it only with `/asks`).
Click in it once so the keys work, then answer the
ask in view: `y` or `n` for a go-ahead, a digit for a choice, `r` to answer in words.

## What an ask is

At the end of each turn the mod reads, with plain code, the `## Waiting on Mick` section of the
session's brief file: the `brief-<topic>.md` (or `brief.md`) in its scratchpad or the `.claude/briefs/*.md` file it last
wrote with Write or Edit. One numbered line is one ask; its sub-bullets carry the
recommendation, the options, what it blocks and how to undo it:

```markdown
## Waiting on Mick
1. Merge the branch into main?
  - Recommend: Yes. Tests pass and the reviewer found nothing.
  - Undo: easy, revert the merge commit.
2. Choose where the plugin lives.
  - Option 1: dev-hooks — every machine gets it.
  - Option 2: micks-80k-skills — work laptop only.
  - Recommend: Option 1. Nothing in it is 80k-specific.
  - Blocks: the install step.
```

- `- none` under the heading closes the session's ask, and so does a lone short unnumbered item
  that opens with "none" or "nothing" and has no question mark ("None — all done."). A checked
  `- [x]` item is done and is not an ask. The same list at the next turn's end keeps the ask as
  it was (its subject line, its place, a "Not now").
- Whose section: the one named in the brief's `## Coming up for <name>` heading; else the only
  `## Waiting on …` heading; else `Waiting on Mick`, `me` or `you`; else all of them merged. Two
  sections with the chosen heading are both read.
- One ask is one memo; two or more are a batch, answered item by item. A choice inside a batch
  can only be answered yes or no; its options show as text.
- A prompt you type in the session closes its ask until that turn ends; then the brief is read
  again, so an ask it still lists comes back (with dev-hooks installed, a turn that acted on
  your reply is told to update the brief). The session ending closes it too. An ask you answered
  in the pane or with Seen stays closed until the session next writes its brief; after that
  write, an ask the brief still lists is open again.
- Two sessions that write the same `.claude/briefs/<topic>.md` both show its asks.
- An open `AskUserQuestion` dialog is listed too, to be answered in its own session.
- A session started before the brief carried its asks still ends its reply with a
  `**Your move:**` block (and `**Changed:**`, `**Undo:**` lines above a "Details (skippable)"
  line). When its brief has no `## Waiting on Mick` heading, or it has no brief, the mod reads
  that block instead, as it used to: no block leaves an earlier ask open, and a move of
  "Nothing" closes it.

The ask decides the shape of the memo:

| The move | Kind | You answer with |
|----------|------|-----------------|
| A yes-or-no question (`…?` that does not open with which, what, how… or offer "A or B"), or a `**Recommend:**` of yes or no | GO-AHEAD | `y` Yes, `n` No |
| A numbered list with a recommendation or a word such as "choose" | CHOOSE | `1`–`9` |
| A batch: a first sentence that names it ("Three asks; yes to all clears them.") and a numbered list, one ask per item | ASKS | `1`–`9` flip an item between Yes and No, `s` Send, `a` Yes to all |
| A command in backticks to run | DO | `c` copy, `d` Done |
| A pull request link, or a `**Review:**` line | REVIEW | `o` open, `e` Seen |
| Anything else | ANSWER | `r` answer in words, `e` Seen |

Each ask of a batch starts at the session's recommendation: Yes, or No when the item says
"recommend no" (`**Recommend:** No.` on its own line counts too). Send answers them all at once
as `1. Yes 2. No 3. Yes`; an item's own labelled lines stay with that item.

`**Kind:**` (go-ahead, choose, do, review, reply, batch) overrides the guess. Write an option as
`label — consequence` and the pane shows the consequence under the label. `**Blocks:**` is
drawn in coral, and sorts the ask first until its estimate arrives; `**Risk:**`, `**Undo:**`, `**Changed:**`,
`**Not checked:**` and any other labelled line become fact rows under the answers; a long fact is
drawn at full width under its label. These labels belong to the old reply block: from the brief,
an ask carries only Recommend, Option N, Blocks and Undo, so no `Kind`, `Risk` or other fact
row shows.

## What the pane does

- **One memo, then a list.** The ask whose answer starts the most agent work comes first, then
  the oldest: an ask with an estimate above zero shows it ("Your answer starts about 40 min of
  agent work"). An ask with no estimate goes first when it states what it blocks, else it
  counts as starting no work. The memo
  stays on the ask you are reading: a more urgent ask that arrives waits under "Also waiting".
- **Session names open the session.** In the desktop app a session's name on an ask is a link: a
  press opens that session (macOS only).
- **Keys.** Each button shows its key; they work once the pane has the focus (click in it).
  `r` opens a field for another answer, `j`/`k` move between asks, `u` follows up on your last
  answer, `p` sends a new prompt to any session. While a field is open no button has a key.
- **Not now.** `l` sets the ask in view aside when you can't act on it yet. It sends nothing, leaves the
  count, and waits under "Set aside": click it there to open it, and `l` again brings it back. The
  session's next ask replaces it.
- **A receipt.** After an answer the pane shows what was sent and the stated way to undo it,
  then moves to the next ask.
- **Coming up for you.** Under the asks, every live session whose brief file has a `## Path` or a
  `## Coming up for Mick` section gets a block: its name, the step it is on ("step 3 of 5"), and
  each item it expects to need you for, soonest first (`now` in coral, then rough times such as
  `~2h` or `tomorrow`, then times it cannot read). A session with nothing coming up is one muted
  line. The brief is the file a session last wrote with Write or Edit as `brief-<topic>.md` (or `brief.md`) in its
  scratchpad or any `.md` in a repo's `.claude/briefs/`, the same rule the dev-hooks session-status
  pane uses. Its items are written `- <when>: <what> — <trigger>`, or `- none`.

## What it runs, sends and stores

- **Sends as you.** A button sends a fixed text (`Yes, go ahead.`, `No.`, `done`,
  `Option N: <label>`) or the words you typed, followed by the session's own question so a late
  answer cannot be misread. It is submitted as your own prompt.
- **Between sessions.** Each session's copy of the mod keeps its ask, its presence and the
  messages for it in the plugin's store, one JSON file under your Claude Code config folder
  that every session reads. A session picks its messages up every 3 seconds. A message nobody
  picks up within 2 minutes is dropped and its ask put back, and the pane says "Not delivered".
- **Briefs.** The store keeps the path of each session's brief, never its text. Only a session
  whose Asks pane is on screen reads them, from disk, at most every 15 seconds, and only the briefs of
  the sessions still running.
- **One model call per ask.** A Haiku call, on the session's own connection, writes a subject
  line of at most nine words from the ask, and estimates the minutes of agent work an answer
  starts, from the ask and the end of the reply it came from. The estimate is a guess that only
  orders the list. Button labels and sent texts never come from a model.
- **Programs.** `grep` searches your Claude Code `projects` folder for this session's
  transcript, to read the title the app gave the session; it runs when a session starts and
  at the end of each turn. `open <url>` (`xdg-open` where there is no `open`) runs when you
  press Open on a review. `open claude://code/continue?session=<id>` runs when you press a
  session's name; the id is the desktop app's own for that session, read from the session's
  environment and kept only when it has the app's form.

## Safety rules in the code

- A press answers only the ask that has been the memo for at least 0.6 seconds, so a double
  press cannot answer a question you did not read.
- Only a yes-or-no question, or a stated yes-or-no recommendation, gets a Yes button. An
  open question ("Which database?", "A or B?") and an instruction get an answer field.
- A numbered list of steps is not treated as a choice; its lines stay in view.
- Answers are never sent to an ask that changed underneath: the memo is pinned.

## Development

The pure half (`hooks/parse.ts`, `hooks/describe.ts`) reads replies; `hooks/register.tsx`
holds every `$` call and the drawing. The state contract is `types/index.d.ts`. Tests are
`tests/*.test.ts(x)`, run by `claude plugin test plugins/asks` (and by `tests/test_mods.py`).

## License

MIT, as the rest of the [dev-hooks marketplace](../../LICENSE).
