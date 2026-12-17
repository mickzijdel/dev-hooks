import { expect, test } from 'claude-code/testing'

import { parseWaiting } from '../hooks/brief'
import { describe } from '../hooks/describe'
import { briefMove, moveChoice, parseAsk, questionText, sessionName, statesMove, titleFrom, topicFrom } from '../hooks/parse'

test('the model answers with a subject and the minutes of work; a missing number leaves the minutes out', async () => {
  expect(topicFrom('Which login fix to ship.\n45\n')).toEqual({ topic: 'Which login fix to ship', work: 45 })
  expect(topicFrom('Line 1: Rehearsal import\nLine 2: about 90 minutes')).toEqual({ topic: 'Rehearsal import', work: 90 })
  expect(topicFrom('Which login fix to ship.')).toEqual({ topic: 'Which login fix to ship' })
  expect(topicFrom('Rehearsal import\nIt depends on 2 things')).toEqual({ topic: 'Rehearsal import' })
  expect(topicFrom('Here are the two lines:\nRehearsal import\n0')).toEqual({ topic: 'Rehearsal import', work: 0 })
  // A number that is not a bare count of minutes is not read as one.
  for (const second of ['2 hours', '1.5 hours', '1,200', '90-120', '123456'])
    expect(topicFrom(`Rehearsal import\n${second}`)).toEqual({ topic: 'Rehearsal import' })
  expect(topicFrom('Rehearsal import\n9999').work).toBe(1440)
})

const REPLY = [
  '**Your move:** Choose a route. I recommend route 1.',
  '1. Do the first thing.',
  '2. Do the second thing.',
  '',
  '**Changed:** Nothing. Research only.',
  '',
  '**Risk:** The plugin sees every tool call.',
  '',
  'Details (skippable)',
  '',
  '**Your move:** this one is below the line and must not be read.',
].join('\n')

test('reads the move, the change and the context above the details line', async () => {
  const ask = parseAsk(REPLY)
  expect(ask?.move).toBe('Choose a route. I recommend route 1.\n1. Do the first thing.\n2. Do the second thing.')
  expect(ask?.changed).toBe('Nothing. Research only.')
  expect(ask?.context).toBe('**Risk:** The plugin sees every tool call.')
})

test('a move of nothing, or no move, is no ask', async () => {
  expect(parseAsk('**Your move:** Nothing.\n\n**Changed:** One file.')).toBe(null)
  expect(parseAsk('**Your move:** nothing\n')).toBe(null)
  expect(parseAsk('Here is the answer to your question.')).toBe(null)
})

test('a move with no change line keeps the whole move', async () => {
  expect(parseAsk('**Your move:** Run the tests.')?.move).toBe('Run the tests.')
})

test('a move with a numbered list gives its intro, options and recommended numbers', async () => {
  const move = [
    'Choose what to try. I recommend 1 and 2 together.',
    '1. Run `claude agents`.',
    '   It lists all sessions.',
    '2. Let me read the source.',
    '3. Optional: examine the other tool.',
  ].join('\n')
  const choice = moveChoice(move)
  expect(choice.intro).toBe('Choose what to try. I recommend 1 and 2 together.')
  expect(choice.options.map(o => o.text)).toEqual([
    'Run `claude agents`. It lists all sessions.',
    'Let me read the source.',
    'Optional: examine the other tool.',
  ])
  expect(choice.recommended).toEqual([1, 2])
})

test('a move that only starts with "none" is still an ask', async () => {
  expect(parseAsk('**Your move:** None of the tests pass. Decide what to drop.')?.move).toBe(
    'None of the tests pass. Decide what to drop.',
  )
  expect(parseAsk('**Your move:** None.')).toBe(null)
  expect(parseAsk('**Your move:** Nothing is required yet.')).toBe(null)
})

test('options are numbered by position, and only numbers right after "recommend" count', async () => {
  const restarted = moveChoice('Pick one. I recommend 2, not the 1 from yesterday.\n1. First\n2. Second\n2. Third')
  expect(restarted.options.map(o => o.number)).toEqual([1, 2, 3])
  expect(restarted.recommended).toEqual([2])
  expect(moveChoice('Choose. I do not recommend this before 3 pm.\n1. A\n2. B\n3. C').recommended).toEqual([])
})

test('text after the list is not part of the last option', async () => {
  const choice = moveChoice('Choose a route.\n1. Copy the table.\n2. Rename the table.\n\nI recommend 2. Tell me if neither fits.')
  expect(choice.options.map(o => o.text)).toEqual(['Copy the table.', 'Rename the table.'])
  expect(choice.intro).toBe('Choose a route.\nI recommend 2. Tell me if neither fits.')
  expect(choice.recommended).toEqual([2])
})

test('the move label counts only at the start of a line, not quoted inside a sentence', async () => {
  expect(parseAsk('The pane reads the **Your move:** block of each reply.')).toBe(null)
  expect(statesMove('The pane reads the **Your move:** block of each reply.')).toBe(false)
  expect(parseAsk('Done.\n\n**Your move:** Ship it?')?.move).toBe('Ship it?')
})

test('a move with no list has no options', async () => {
  const choice = moveChoice('Decide on the settings line (recommended: yes).')
  expect(choice.intro).toBe('Decide on the settings line (recommended: yes).')
  expect(choice.options).toEqual([])
  expect(choice.recommended).toEqual([])
})

test('a session name leaves out reminders and tags, and is cut short', async () => {
  const first = '<system-reminder>\nThe user started this session without a folder.\n</system-reminder>\nI want a UI for asks'
  expect(sessionName(first, 60)).toBe('I want a UI for asks')
  expect(sessionName('<command-name>/asks</command-name>', 60)).toBe('')
  expect(sessionName('a'.repeat(70), 60)).toBe(`${'a'.repeat(60)}…`)
})

test('the title is the last one the transcript holds', async () => {
  expect(titleFrom('"customTitle":"Old"\n"customTitle":"Claude Code \\"asks\\" UI"\n')).toBe('Claude Code "asks" UI')
  expect(titleFrom('')).toBe('')
  expect(titleFrom('not json')).toBe('')
})

test('the context leaves out the brief link', async () => {
  const reply = '**Your move:** Do it.\n\n**Changed:** One file.\n\n**Risk:** None.\n\nBrief: [brief.md](brief.md)'
  expect(parseAsk(reply)?.context).toBe('**Risk:** None.')
})

const WAITING = [
  '## State now',
  'Built the parser.',
  '## Waiting on Mick',
  '1. Merge the branch into main?',
  '  - Recommend: Yes. Tests pass and the reviewer found nothing.',
  '  - Undo: easy, revert the merge commit.',
  '2. Choose where the plugin lives.',
  '    * **Option 1:** dev-hooks — every machine gets it.',
  '    * Option 2: micks-80k-skills - work laptop only.',
  '    * **Recommend:** Option 1. Nothing in it is 80k-specific.',
  '    * Blocks: the install step.',
  '3. Run `gh auth login` in a terminal.',
  '## Assumed',
  '- none',
].join('\n')

test('the brief lists its asks under Waiting on Mick: a yes-or-no question, a choice and a task', async () => {
  const asks = parseWaiting(WAITING)
  expect(asks).toEqual([
    {
      text: 'Merge the branch into main?',
      options: [],
      recommend: 'Yes. Tests pass and the reviewer found nothing.',
      undo: 'easy, revert the merge commit.',
      notes: [],
    },
    {
      text: 'Choose where the plugin lives.',
      options: [
        { number: 1, label: 'dev-hooks', what: 'every machine gets it.' },
        { number: 2, label: 'micks-80k-skills', what: 'work laptop only.' },
      ],
      recommend: 'Option 1. Nothing in it is 80k-specific.',
      blocks: 'the install step.',
      notes: [],
    },
    { text: 'Run `gh auth login` in a terminal.', options: [], notes: [] },
  ])
  expect(parseWaiting('## Waiting on Mick\n- none\n')).toEqual([])
  // No such section: the caller falls back to the reply's old Your move block.
  expect(parseWaiting('## Path\n- now: x\n')).toBe(null)
})

test('Waiting on Mick read loosely: a shell comment in a fence, an indented list, numbered options, "Nothing …" asks', async () => {
  const fenced = '## Waiting on Mick\n1. Run this:\n  ```bash\n  # go to the repo\n  cd /x\n  ```\n2. Merge?\n## Path\n- now: x'
  expect(parseWaiting(fenced)?.map(a => [a.text, a.notes.length])).toEqual([['Run this:', 4], ['Merge?', 0]])
  expect(parseWaiting('## Waiting on Mick\n 1. Merge?\n 2. Push?')?.map(a => a.text)).toEqual(['Merge?', 'Push?'])
  const numbered = parseWaiting('## Waiting on Mick\n1. Choose host.\n   1. dev-hooks — x\n   2. asks — y\n2. Merge?')
  expect(numbered?.map(a => [a.text, a.options.map(o => o.label)])).toEqual([['Choose host.', ['dev-hooks', 'asks']], ['Merge?', []]])
  // A "Nothing …" item beside other asks is an ask; only a lone one says nothing waits.
  expect(parseWaiting('## Waiting on Mick (2)\n- Nothing else blocks, but approve the deploy?\n- Push?')?.map(a => a.text)).toEqual([
    'Nothing else blocks, but approve the deploy?',
    'Push?',
  ])
})

test('emphasis goes outside inline code only, so a command keeps its ** and __', async () => {
  const command = "Run `rg -g '**/*.md' && python -m __main__` then **say done**."
  expect(parseWaiting(`## Waiting on Mick\n1. ${command}`)?.[0]?.text).toBe(
    "Run `rg -g '**/*.md' && python -m __main__` then say done.",
  )
})

test('nothing waits: a lone short none/nothing item, a key before any ask, a checked item', async () => {
  for (const only of ['None — all done.', '- nothing waits on you', '* None.'])
    expect(parseWaiting(`## Waiting on Mick\n${only}`)).toEqual([])
  expect(
    parseWaiting('## Waiting on Mick\n- Recommend: Yes.\n- [ ] Merge?\n- [x] Push?\n  - Recommend: yes')?.map(a => a.text),
  ).toEqual(['Merge?'])
  // A lone none/nothing item that asks something, or runs long, is an ask.
  for (const only of [
    '- Nothing merges until you approve the PR — approve?',
    'None of the tests cover the migration; add them before merge?',
    '- Nothing has been deployed to production yet, so the flag is safe',
  ])
    expect(parseWaiting(`## Waiting on Mick\n${only}`)?.length).toBe(1)
})

test('a batch punctuates prose lines only: not a fence, a line in it, or one ending in a colon', async () => {
  const asks = parseWaiting('## Waiting on Mick\n1. Run this:\n  ```\n  ls\n  ```\n2. Merge')!
  expect(briefMove(asks)?.move).toBe(
    ['2 asks; answer each by number.', '1. Run this:', '   ```', '   ls', '   ```', '2. Merge.'].join('\n'),
  )
})

test('one brief ask is drawn as the memo drew a reply’s move; two or more are a batch', async () => {
  const [yes, choice, task] = parseWaiting(WAITING)!
  const go = describe(briefMove([yes!])!)
  expect([go.kind, go.question, go.recommend]).toEqual(['go-ahead', 'Merge the branch into main?', 'Yes. Tests pass and the reviewer found nothing.'])
  expect(go.facts).toEqual([{ key: 'UNDO', value: 'easy, revert the merge commit.' }])
  const pick = describe(briefMove([choice!])!)
  expect([pick.kind, pick.recommended, pick.blocks]).toEqual(['choose', [1], 'the install step.'])
  expect(pick.options.map(o => o.label)).toEqual(['dev-hooks', 'micks-80k-skills'])
  const doIt = describe(briefMove([task!])!)
  expect([doIt.kind, doIt.command]).toEqual(['do', 'gh auth login'])
  const batch = describe(briefMove([yes!, { ...task!, recommend: 'No. Not yet.' }])!)
  expect(batch.kind).toBe('batch')
  expect(batch.items.map(i => i.yes)).toEqual([true, false])
  expect(briefMove([])).toBe(null)
})

test('a question lists its options', async () => {
  const input = { questions: [{ question: 'Which one?', options: [{ label: 'A' }, { label: 'B' }] }] }
  expect(questionText(input)).toBe('Which one?\n- A\n- B')
  expect(questionText({})).toBe('')
})
