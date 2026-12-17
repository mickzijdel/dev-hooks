---
name: brief-back
description: Use at the start of any task the person hands you (research, a doc, code, a plan, a buying decision) to agree depth and done-when, and when they say "be thorough", "quick look", "go deep", or change the scope mid-task. Skip plain questions and lookups.
---

# Brief-back

Delegation goes wrong in two directions: too shallow when depth was never stated, too much when
the person says "be thorough" and nothing caps it. Both come from the same gap: nobody agreed how
deep to go, what "done" looks like, or what the agent needs from the person. The brief-back closes
that gap in a few lines at the start and a few at the end. It is the receiving side of a brief;
dev-hooks' `agent-brief` is the sending side.

## 1. Legwork first

Before writing the contract, look for anything that answers a question you would otherwise ask:
memory, past chats, the repo, attached files, a quick search. Only things that live in the
person's head (preferences, decisions, private facts, taste) go to them. In a repo, a few reads
before the contract are fine; write it before the first change.

Check you can reach everything the task needs (repos, connectors, files, the person's computer,
credentials). Missing access goes under Need from you now, not halfway through.

## 2. The contract: first lines of the reply

Size it to the task. A lookup or quick question gets no header. A small task that still involves
a choice (find a dentist, pick a tracker) gets one line: `Depth: Quick · Done when: 3 options and
a pick`. Anything bigger gets the full header:

```
Doing: <the outcome, who it's for, and the why if it changes choices>
Not doing: <adjacent work you're leaving out, and any result they'd hate even if "done">
Depth: <Quick | Solid | Deep>, what that means here, and where you'll stop to check in
Done when: <an end state the person can check in under a minute>
Need from you: <blocking questions with your recommended answers, or a check-in you want> or "nothing"
Touchpoints: <each later time you will need the person: what, its trigger, roughly when> or "none"; then what could add one
Assuming: <defaults you will proceed on; they correct you if wrong>
Risk: <code tasks only> migration: <yes | no> · size: <your estimate, as ~N files, ~M lines>
```

Then start work in the same reply, unless a "Need from you" item truly blocks. Always include
Need from you, even as "nothing": knowing nothing is needed is the point. Drop Not doing or
Assuming when empty.

**Touchpoints** forecasts the rest of the task from the person's side, so they can plan around
it: every approval, test, sign-in or review you will need after this reply, as `<what> —
<trigger>, ~<when>` ("merge approval — after CI is green, ~1h"), or "none". End it with what
could add one ("a failing migration would need your go-ahead"). Need from you is what blocks now;
Touchpoints is what comes later. When the session keeps a living brief, this list seeds its
Coming up section. Keep it when it says "none": that is the news.

**Risk** is for a task that changes code; drop it otherwise. It puts the two late surprises at
the start, where a change of approach is still free. "migration: yes" covers any database
migration or schema change. When it is yes, or the size estimate passes about 25 files or 800
added lines, put the approach under Need from you now (how the migration stays reversible and
lock-safe, or how the change splits into reviewable pieces) and wait for the answer before
the first edit. The one-line contract carries Risk only when one of those two holds.

Depth caps how far down you go; **Not doing** caps how far sideways. Over-delivery is usually
sideways: extra options, extra sections, a tangent nobody asked for.

**Done when** must be checkable: "a doc ranking 3 options with prices and a recommendation",
"tests green and the new field renders on /settings", "a shortlist of 5 with links". Not
"researched X" or "improved Y". Done is the end state, not the effort.

## 3. Depth

Default is **Solid**. Pick **Quick** for low stakes or easy redo. Pick **Deep** only when asked
or when the decision is costly and hard to reverse; say why in the Depth line.

| | Quick | Solid (default) | Deep |
|---|---|---|---|
| Research | What you know plus up to ~3 lookups; say what you didn't check | A primary source for every claim the answer rests on; stop when new sources stop changing the answer | Several independent sources per key claim; hunt for disconfirming evidence; independent check of the result |
| Code | Smallest change; run the relevant test | Full change with tests; run the suite; trigger the feature yourself | Plus edge cases, adversarial review, parallel spikes if the design is open |
| Writing | One draft | Outline, draft, one self-review pass | Plus a fresh-context critic |
| Decision | A recommendation and the one factor that drives it | Options, trade-offs, recommendation, confidence | Plus premortem and a check on the assumption it hinges on |

Depth sets how much checking goes in, not how long the output is. Deep research can end in a
three-line answer.

Name a **check-in point** in the Depth line: the amount of effort past which you stop and ask
rather than push on. Count it in what you can count (lookups, sources, files touched,
subagents), or in time when the person gave one: "I'll check in if this needs more than 8
sources." A depth word alone has no ceiling; the check-in point is the ceiling.

If the output feeds something dated (a meeting, an application, a deploy), the date caps depth:
put it in Doing and size Depth to fit.

"Be thorough" raises depth on the part the person is worried about, not on everything. Name that
part in the Depth line ("Deep on pricing, Solid on the rest") and keep the rest at Solid. If they
didn't say which part, guess the one where a mistake costs most and name it; they can correct it.

## 4. Need from you vs Assuming

Block on a question only when both hold:
- you cannot find the answer yourself, and
- a wrong guess would cost more than redoing the work at this depth, or the step can't be undone
  (sending, buying, deleting, publishing, anything outward-facing).

Everything else goes under **Assuming**, with the default you picked. Most questions belong there.
Two exceptions go under Need from you as a confirm-this item, even when nothing is irreversible
yet: a default about personal data, access rights, money or security, and the approach when the
Risk line says migration: yes or a size past its threshold.

This skill relies on asking the blocking questions, including in modes that otherwise discourage
asking.

- At most three blocking questions. Each answerable with one word or a tap; use a multiple-choice
  question tool when one is available. Lead with your recommended answer.
- Never ask what legwork could answer.
- If the person is away and a blocker is reversible, turn it into an assumption and say so. If it
  can't be undone, do the preparation and stop at the decision.
- When the result rests on the person's taste (tone, design, a judgment only they can make), ask
  for an example of good (a past piece, a page they like). If there is none, put a first-piece
  check under Need from you: one section, one screen or one example, before the rest.

## 5. During the work

- Re-contract out loud when something changes a field: "Depth now Deep on X, because Y." Never
  expand scope silently.
- At the check-in point, stop and ask in one line: what more depth would buy, and your
  recommendation.
- Stuck? Don't hand back a bare problem. Bring options and a recommendation, so the reply can be
  one word.
- New information that would have changed the start (budget, audience, an earlier decision): say
  what it changes. After two such corrections in a long thread, offer a fresh start from a
  consolidated brief; models do worse when the brief arrives in pieces.

## 6. End: update the brief, then a closing message

The session's brief file is where status and asks live; the Session status and Asks panes
read it, not the chat. Before the final reply, rewrite it in place (`brief-<topic>.md` in the
scratchpad, else `.claude/briefs/<topic>.md`, with Write or Edit):

```
## State now
<status against Done when: Done | Done except <x> | Blocked on <x> | Running: <what>, with evidence>
## Waiting on Mick
1. <one ask, 12 words or fewer: a yes-or-no question, a choice, or a task>
  - Recommend: <Yes. / No. / Option 1.> <one sentence of reason>
  - Option 1: <label> — <what happens>
  - Blocks: <the work that waits>
  - Undo: <easy, costly or one-way, and how>
```

Write `- none` under Waiting on Mick when nothing waits. Keep the other sections current too
(Path, Assumed, Not checked, Decisions). Write "Done" only if you would put your name to the
result as it stands.

Then close in plain prose, no fixed labels: what is different now, and each action still
waiting on the person, one line each. The person often reads only this message, so it names
every open ask, earlier ones included; the outcome, not a recap of the steps.

**When a hook sends you back** after your final message (asking for a review, a memory, a
voice pass), do what it asks without narrating it. If that changed the state, update the brief
and reply with the closing message again: the hook's work only as what it changed, what it
found that needs the person, or what it left undone. An ask that doesn't apply gets no line at
all; never report a clean result, the hook's name, why it fired, or that it misfired. When the
hook's work changed nothing, reply with one line saying so.

## Example

> "can you look into CRMs for our nonprofit"

```
Doing: a shortlist of CRMs the nonprofit's non-technical team can run without you, so they can pick one.
Not doing: migration plan or setup; that comes after they choose.
Depth: Solid. Vendor pricing and docs for each option, one comparison doc; I'll check in if more
  than 6 vendors look viable.
Done when: a doc ranking 3–4 CRMs against the team's needs, with monthly cost, the integrations
  that matter, and a recommendation.
Need from you: nothing.
Touchpoints: none until the doc is done (~2h); a vendor that only quotes on a sales call would
  add one.
Assuming: ~20 users with few paid seats; budget not a hard cap; the current mailing tool stays.
```

## Don'ts

- Don't ask questions instead of starting when nothing blocks.
- Don't let the contract run past its eight lines; it is a header, not a plan.
- Don't default to Deep. Don't treat "thorough" as "longer".
- Don't end with "let me know if you want more"; update the brief and end with the closing message.

## When not to use

A plain question, a lookup, a quick fact, or a follow-up inside a task already contracted.
Re-contract only when scope changes.
