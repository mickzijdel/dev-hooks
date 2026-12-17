// Which lines of a brief are the person's Waiting on section: read by waitingLines (brief.ts)
// in waiting-cases.test.ts and by hook_helpers.waiting_section in
// tests/test_status_pane_parity.py, which parses the JSON array below. Keep it plain JSON.
// `asks`, when given: whether the section holds an ask (parseWaiting non-empty; Python
// waiting_has_asks).
export const WAITING_CASES: { name: string; text: string; lines: string[] | null; asks?: boolean }[] = [
  {
    "name": "a lone Nothing item that asks something is an ask",
    "text": "## Waiting on Mick\n- Nothing merges until you approve the PR — approve?",
    "lines": ["- Nothing merges until you approve the PR — approve?"],
    "asks": true
  },
  {
    "name": "a lone None sentence with a question is an ask",
    "text": "## Waiting on Mick\nNone of the tests cover the migration; add them before merge?",
    "lines": ["None of the tests cover the migration; add them before merge?"],
    "asks": true
  },
  {
    "name": "a short lone None says nothing waits",
    "text": "## Waiting on Mick\n- None — all done.",
    "lines": ["- None — all done."],
    "asks": false
  },
  {
    "name": "a numbered ask that opens with Nothing is an ask",
    "text": "## Waiting on Mick\n1. Nothing merges until you approve the PR. Approve?",
    "lines": ["1. Nothing merges until you approve the PR. Approve?"],
    "asks": true
  },
  {
    "name": "a numbered first ask that opens with a key word is an ask",
    "text": "## Waiting on Mick\n1. Recommendation: ship Friday. Agree?\n2. Undo: revert last deploy on prod?",
    "lines": ["1. Recommendation: ship Friday. Agree?", "2. Undo: revert last deploy on prod?"],
    "asks": true
  },
  {
    "name": "an unnumbered key line before any ask is passed over",
    "text": "## Waiting on Mick\n- Recommend: Yes.",
    "lines": ["- Recommend: Yes."],
    "asks": false
  },
  {
    "name": "a checked item is done, not an ask",
    "text": "## Waiting on Mick\n- [x] Merged the PR\n  - Recommend: yes",
    "lines": ["- [x] Merged the PR", "  - Recommend: yes"],
    "asks": false
  },
  {
    "name": "an unchecked item beside a checked one is an ask",
    "text": "## Waiting on Mick\n- [x] Merged the PR\n- [ ] Push main?",
    "lines": ["- [x] Merged the PR", "- [ ] Push main?"],
    "asks": true
  },
  {
    "name": "two sections with the person's own heading are both read",
    "text": "## Waiting on Mick\n1. a?\n## Path\n- now: x\n## Waiting on Mick\n1. b?",
    "lines": ["1. a?", "1. b?"],
    "asks": true
  },
  {
    "name": "another person's section first: the person's own wins",
    "text": "## Waiting on Brian\n1. Brian reply\n## Waiting on Mick\n- none",
    "lines": ["- none"]
  },
  {
    "name": "the Coming up heading names the person",
    "text": "## Coming up for Ana\n- none\n## Waiting on Bob\n1. x\n## Waiting on Ana\n1. y",
    "lines": ["1. y"]
  },
  {
    "name": "one Waiting on heading, whatever the name",
    "text": "## Path\n- now: a\n## Waiting on Bob\n1. x",
    "lines": ["1. x"]
  },
  {
    "name": "several, none the person's: all of them",
    "text": "## Waiting on Bob\n1. x\n## Waiting on Sue\n1. y",
    "lines": ["1. x", "1. y"]
  },
  {
    "name": "no Waiting on heading",
    "text": "## Path\n- now: a",
    "lines": null
  },
  {
    "name": "a shell comment in a fence is no heading",
    "text": "## Waiting on Mick\n1. Run:\n```\n# c\n```\n2. Merge?\n## Path\n- now: x",
    "lines": ["1. Run:", "```", "# c", "```", "2. Merge?"]
  },
  {
    "name": "a fence opened and closed on one line does not toggle",
    "text": "## Waiting on Mick\n```bash ls```\n## Path\n- now: x",
    "lines": ["```bash ls```"]
  }
]
