// Which lines of a brief are the person's Waiting on section: read by waitingLines (brief.ts)
// in waiting-cases.test.ts and by hook_helpers.waiting_section in
// tests/test_status_pane_parity.py, which parses the JSON array below. Keep it plain JSON.
export const WAITING_CASES: { name: string; text: string; lines: string[] | null }[] = [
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
