import { expect, test } from 'claude-code/testing'

import {
  answerFacts,
  briefStatus,
  EMPTY_PANE_STATE,
  endsOnQuestion,
  findBrief,
  isStatusFile,
  isTypedPrompt,
  isWorkTurn,
  keepTurns,
  paneView,
  parseCommits,
  parseEndReport,
  plain,
  sinceLabel,
  summaryFrom,
  typedFrom,
} from '../hooks/status-pane'
import type { BackgroundItem, EndReport, StatusPaneState, TurnRecord } from '../hooks/status-pane'
import { PATH_HEADING, parseComingUp, parsePath, position, UNREAD_TIME, whenRank, withoutSection } from '../hooks/brief'

const empty = { doneWhen: [], changed: [], notChecked: [], yourMove: [] }

test('parseEndReport reads bold inline labels, and "nothing" is an empty Your move', async () => {
  expect(parseEndReport('**Status:** Done.\n**Changed:** a.py\n**Your move:** nothing.')).toEqual({
    ...empty,
    status: 'Done.',
    changed: ['a.py'],
  })
})

test('parseEndReport reads bullets under a label', async () => {
  expect(parseEndReport('Your move:\n- merge it\n- say push\n')?.yourMove).toEqual(['merge it', 'say push'])
})

test('parseEndReport reads the heading form', async () => {
  const report = parseEndReport('## Changed\n- a\n\n## Your move\nmerge')
  expect(report?.changed).toEqual(['a'])
  expect(report?.yourMove).toEqual(['merge'])
})

test('parseEndReport reads "What I changed this session" as Changed', async () => {
  expect(parseEndReport('**What I changed this session:**\n- x\n**Your move:** y')?.changed).toEqual(['x'])
})

test('parseEndReport joins a continuation line to the item above', async () => {
  expect(parseEndReport('Your move:\n- start a\n  new session')?.yourMove).toEqual(['start a  \nnew session'])
})

test('parseEndReport reads every label, numbered items too', async () => {
  const text = [
    'Some prose first.',
    '',
    '**Status:** Done except the docs.',
    '**Done when:**',
    '- tests green: met',
    '- merged: not met',
    '**Changed:**',
    '1. `a.py`: new',
    '2. `b.py`: fixed',
    '**Assumed:** the default.',
    '**Not checked:** the GUI.',
    '**Your move:** answer the question above.',
  ].join('\n')
  expect(parseEndReport(text)).toEqual({
    status: 'Done except the docs.',
    doneWhen: ['tests green: met', 'merged: not met'],
    changed: ['`a.py`: new', '`b.py`: fixed'],
    notChecked: ['the GUI.'],
    yourMove: ['answer the question above.'],
  })
})

test('parseEndReport finds no report in a sentence that opens with the word', async () => {
  expect(parseEndReport('Changed the hook so it fires.\nYour move is easy.')).toBeNull()
})

test('findBrief takes the latest text holding both Doing and Done when', async () => {
  const brief = '**Doing:** a status pane.\n**Not doing:** pushing.\n**Done when:**\n- tests pass\n- it opens\n'
  expect(findBrief(['Doing: old\nDone when: old', brief, 'later text'])).toEqual({
    doing: 'a status pane.',
    doneWhen: ['tests pass', 'it opens'],
  })
  expect(findBrief(['no labels here', 'Doing: half a brief'])).toBeNull()
})

test('parseCommits reads git commit output, root commits too', async () => {
  expect(parseCommits('[main 6fb8925] Merge x\n 2 files changed, 3 insertions(+)')).toEqual([
    { branch: 'main', sha: '6fb8925' },
  ])
  expect(parseCommits('[status-pane (root-commit) abc1234] first')).toEqual([{ branch: 'status-pane', sha: 'abc1234' }])
  expect(parseCommits('nothing to commit, working tree clean')).toEqual([])
})

test('endsOnQuestion reads the last non-blank line', async () => {
  expect(endsOnQuestion('Ok.\n\n**Shall I push?**\n')).toBe(true)
  expect(endsOnQuestion('Is it?\n\nDone.')).toBe(false)
})

// ── The view ─────────────────────────────────────────────────────────────────────────
const T0 = Date.UTC(2026, 9, 25, 8, 53)
const NOW = T0 + 10 * 60_000
const report = (over: Partial<EndReport> = {}): EndReport => ({ ...empty, ...over })
const turn = ({ answer = 'ok', ...over }: Partial<TurnRecord> & { answer?: string } = {}): TurnRecord => ({
  id: 't',
  startedAt: T0,
  typed: true,
  endedAt: T0 + 60_000,
  end: 'answer',
  calls: 1,
  edits: 0,
  ...answerFacts(answer),
  report: null,
  ...over,
})
const state = (turns: TurnRecord[], over: Partial<StatusPaneState> = {}): StatusPaneState => ({
  ...EMPTY_PANE_STATE(T0),
  turns,
  turnsTotal: turns.length,
  ...over,
})
const CI: BackgroundItem = { label: 'CI dev-hooks@6fb8925', since: T0 + 2 * 60_000 }
const view = (s: StatusPaneState, extra: BackgroundItem[] = []) => paneView(s, extra, NOW)

test('each state the spec names, with its tone', async () => {
  const cases: [TurnRecord[], Partial<StatusPaneState>, string, string][] = [
    [[turn({ end: 'error' })], {}, 'stopped', 'red'],
    [[turn({ report: report({ yourMove: ['push'] }) })], {}, 'waiting', 'yellow'],
    [[turn({ report: report({ status: 'Blocked on the API key' }) })], {}, 'waiting', 'yellow'],
    [[turn({ answer: 'Shall I push?' })], {}, 'waiting', 'yellow'],
    [[turn({ edits: 1, answer: 'I fixed it.' })], {}, 'no-report', 'yellow'],
    [[turn({ endedAt: undefined, end: undefined })], {}, 'working', 'blue'],
    [[turn({ report: report() })], { background: [CI] }, 'running', 'blue'],
    [[turn({ report: report() })], {}, 'done', 'green'],
    [[turn({ answer: 'Here you go.' })], {}, 'replied', 'dim'],
    [[turn({ end: 'aborted' })], {}, 'interrupted', 'dim'],
    [[], {}, 'no-turns', 'dim'],
  ]
  for (const [turns, over, name, tone] of cases) {
    const v = view(state(turns, over))
    expect([name, v.state, v.tone]).toEqual([name, name, tone])
  }
})

test('a question with no report asks you to answer it', async () => {
  expect(view(state([turn({ answer: 'Shall I push?' })])).yourMove).toEqual(['answer the question in the chat'])
})

test("a later turn's nothing keeps an earlier ask", async () => {
  const v = view(
    state([turn({ report: report({ yourMove: ['push'] }) }), turn({ id: 'n', typed: false, report: report() })]),
  )
  expect([v.state, v.yourMove]).toEqual(['waiting', ['push']])
})

test('a typed prompt starts over', async () => {
  const v = view(state([turn({ report: report({ yourMove: ['push'] }) }), turn({ id: 'b', report: report() })]))
  expect([v.state, v.yourMove]).toEqual(['done', []])
})

test('background work running under an ask shows the ask, with the work listed', async () => {
  const v = view(state([turn({ report: report({ yourMove: ['push'] }) })], { background: [CI] }))
  expect(v.state).toBe('waiting')
  expect(v.running).toEqual(['CI dev-hooks@6fb8925 (8 min)'])
})

test('a live CI watch counts as running work', async () => {
  expect(view(state([turn({ report: report() })]), [CI]).state).toBe('running')
})

test('a summary stands in for a missing report', async () => {
  const t = turn({ edits: 1, answer: 'x', summary: report({ yourMove: ['merge'] }) })
  expect(view(state([t])).yourMove).toEqual(['merge'])
  expect(view(state([turn({ edits: 1, answer: 'x' })])).canSummarize).toBe(true)
  expect(view(state([t])).canSummarize).toBe(false)
})

test('Changed, Not checked and the last thing said come from the latest turn', async () => {
  const v = view(
    state([
      turn({ report: report({ changed: ['old'], notChecked: ['old'] }) }),
      turn({ id: 'b', typed: false, report: report({ changed: ['a', 'b'], notChecked: ['gui'] }) }),
    ]),
  )
  expect([v.changed, v.notChecked]).toEqual([['a', 'b'], ['gui']])
  expect(view(state([turn({ edits: 1, answer: 'I fixed it.\nMore.' })])).lastSaid).toBe('I fixed it.')
})

test('the brief comes first: Waiting on Mick fills Your move, State now the changes, a briefed turn counts as reported', async () => {
  const brief = briefStatus(
    '## State now\nParser done; PR open.\n## Waiting on Mick\n1. Choose where it lives.\n  - Option 1: dev-hooks — all machines\n  - Recommend: Option 1.\n',
  )
  // An old report's lines lose to the brief's sections.
  const old = turn({ edits: 1, briefed: true, report: report({ changed: ['a.py'], yourMove: ['push'] }) })
  const v = paneView(state([old]), [], NOW, undefined, brief)
  expect([v.state, v.yourMove, v.changedTitle, v.changed]).toEqual([
    'waiting',
    ['Choose where it lives. (1: dev-hooks) Recommend: Option 1.'],
    'State now',
    ['Parser done; PR open.'],
  ])
  // A work turn that wrote the brief is reported, not "brief not updated"; one that did not is.
  const none = briefStatus('## State now\nDone.\n## Waiting on Mick\n- none\n')
  expect(paneView(state([turn({ edits: 1, briefed: true })]), [], NOW, undefined, none).state).toBe('done')
  expect(paneView(state([turn({ edits: 1 })]), [], NOW, undefined, none).state).toBe('no-report')
  // An ask in the brief keeps the session waiting after a reply that did no work.
  expect(paneView(state([turn({ answer: 'Here you go.' })]), [], NOW, undefined, brief).state).toBe('waiting')
  // No brief sections: the old report's labels, as before.
  const fallback = paneView(state([old]), [], NOW, undefined, briefStatus('## Path\n- now: x\n'))
  expect([fallback.yourMove, fallback.changedTitle, fallback.changed]).toEqual([['push'], 'Changed', ['a.py']])
})

test('a Summarize answer reads as brief sections, else as labelled lines', async () => {
  expect(summaryFrom('## State now\nBlocked on the key.\n## Waiting on Mick\n1. Paste the key.')).toEqual({
    status: 'Blocked on the key.',
    doneWhen: [],
    changed: ['Blocked on the key.'],
    notChecked: [],
    yourMove: ['Paste the key.'],
  })
  expect(summaryFrom('Status: Done\nYour move:\n- push')?.yourMove).toEqual(['push'])
})

test('repo lines say how many commits and whether they were pushed', async () => {
  const repos = [
    { repo: 'dev-hooks', commits: 3, lastCommitAt: T0, lastPushAt: T0 + 1 },
    { repo: 'claude-config', commits: 1, lastCommitAt: T0 },
  ]
  expect(view(state([turn({ report: report() })], { repos })).repoLines).toEqual([
    'dev-hooks: 3 commits, pushed',
    'claude-config: 1 commit, not pushed',
  ])
})

test('Done when ticks by position only when the counts match', async () => {
  const brief = { doing: 'x', doneWhen: ['a', 'b', 'c'] }
  const ticked = view(state([turn({ report: report({ doneWhen: ['met: a', 'met: b', 'not met: c'] }) })], { brief }))
  expect(ticked.doneWhen.map(d => d.met)).toEqual([true, true, false])
  const loose = view(state([turn({ report: report({ doneWhen: ['all met'] }) })], { brief }))
  expect(loose.doneWhen.map(d => d.met)).toEqual([null, null, null])
  expect(loose.doneWhenNote).toBe('all met')
  const working = view(state([turn({ endedAt: undefined, end: undefined })], { brief }))
  expect(working.doneWhen.map(d => d.met)).toEqual([null, null, null])
  expect(working.doing).toBe('x')
})

test('no list is cut short', async () => {
  const seven = ['1', '2', '3', '4', '5', '6', '7']
  const v = view(state([turn({ report: report({ yourMove: seven, changed: seven, notChecked: seven }) })]))
  expect([v.yourMove, v.changed, v.notChecked]).toEqual([seven, seven, seven])
})

test("a later report's move replaces an earlier one, so a repeated report shows once", async () => {
  const v = view(
    state([
      turn({ report: report({ yourMove: ['Push the commit?'] }) }),
      turn({ id: 'h', typed: false, report: report({ yourMove: ['Push the commit to main?'] }) }),
      turn({ id: 'n', typed: false, report: report() }),
    ]),
  )
  expect([v.state, v.yourMove]).toEqual(['waiting', ['Push the commit to main?']])
})

test('only a written move replaces earlier ones: not a blocked status, a question or a summary', async () => {
  const ask = turn({ report: report({ yourMove: ['approve the deploy'] }) })
  const moves = (later: Parameters<typeof turn>[0]) => view(state([ask, turn({ id: 'n', typed: false, ...later })])).yourMove
  expect(moves({ report: report({ status: 'blocked on CI' }) })).toEqual(['approve the deploy', 'blocked on CI'])
  expect(moves({ answer: 'Shall I?', report: report() })).toEqual(['approve the deploy', 'answer the question in the chat'])
  expect(moves({ edits: 1, summary: report({ yourMove: ['read the CI log'] }) })).toEqual(['approve the deploy', 'read the CI log'])
})

test('emphasis that wraps a label and its value leaves no marker on the value', async () => {
  const r = parseEndReport('**Your move: merge the PR**\n**Changed: x**')
  expect([r?.yourMove, r?.changed]).toEqual([['merge the PR'], ['x']])
  expect(parseEndReport('**Your move:** **Push** it')?.yourMove).toEqual(['**Push** it'])
})

test('a list or table under a value stays inside that value', async () => {
  const choose = '**Your move:** Choose a route. I recommend 1.\n1. Copy — slow\n2. Rename — fast\n\n**Changed:** two files\n| File | Why |\n|---|---|\n| a.py | fix |'
  const r = parseEndReport(choose)
  expect(r?.yourMove).toEqual(['Choose a route. I recommend 1.\n1. Copy — slow\n2. Rename — fast'])
  expect(r?.changed).toEqual(['two files\n| File | Why |\n|---|---|\n| a.py | fix |'])
  expect(plain('tests  \npass')).toBe('tests pass')
})

test('a move keeps its markdown and the lines under it', async () => {
  const text = '**Your move:** Push to `main`?\n**Recommend:** Yes. See [the PR](https://example.com/1).\n\n**Changed:** x'
  expect(parseEndReport(text)?.yourMove).toEqual(['Push to `main`?  \n**Recommend:** Yes. See [the PR](https://example.com/1).'])
  expect(plain('**Recommend:** Yes, _now_.')).toBe('Recommend: Yes, now.')
})

test('since reads as a clock time and an age', async () => {
  expect(sinceLabel(T0, T0 + 12 * 60_000, 'UTC')).toBe('since 08:53 (12 min)')
  expect(sinceLabel(T0, T0 + 20_000, 'UTC')).toBe('since 08:53 (just now)')
  expect(sinceLabel(T0, T0 + 65 * 60_000, 'UTC')).toBe('since 08:53 (1 h 5 min)')
})

test('a typed prompt is one the person wrote, not a notification', async () => {
  expect(['push!', '', '<task-notification>x', '[dev-hooks CI watch] x', '<agent-message from="a">'].map(isTypedPrompt)).toEqual(
    [true, false, false, false, false],
  )
})

test('a work turn edited a file or made 10 tool calls', async () => {
  expect([turn({ edits: 1 }), turn({ calls: 10 }), turn({ calls: 9 })].map(t => isWorkTurn(t))).toEqual([true, true, false])
  // A long read-only turn in a session with no brief needs none, as end-report-reminder rules.
  expect([isWorkTurn(turn({ calls: 12 }), false), isWorkTurn(turn({ edits: 1 }), false)]).toEqual([false, true])
})

test('Stopped names the stopped turn, even when a later turn ran', async () => {
  expect(view(state([turn({ end: 'refusal' }), turn({ id: 'n', typed: false, report: report() })])).label).toBe(
    'Stopped: refused',
  )
  expect(view(state([turn({ end: 'error' })])).label).toBe('Stopped: API error')
})

// ── Found by the final review ────────────────────────────────────────────────────────
test('a label, a blank line, then prose: the prose is the value', async () => {
  const report = parseEndReport('## Status\n\nDone.\n\n## Your move\n\nMerge the branch when CI is green.')
  expect([report?.status, report?.yourMove]).toEqual(['Done.', ['Merge the branch when CI is green.']])
  expect(parseEndReport('**Your move:**\n\nMerge the branch.')?.yourMove).toEqual(['Merge the branch.'])
})

test('emphasis around a value never hides what it says', async () => {
  expect(parseEndReport('**Your move:** **nothing**.')?.yourMove).toEqual([])
  expect(parseEndReport('**Your move:** *nothing*')?.yourMove).toEqual([])
  expect(parseEndReport('**Status:** **Blocked** on the key\n**Your move:** x')?.status).toBe('**Blocked** on the key')
  expect(view(state([turn({ report: report({ status: '**Blocked** on the key' }) })])).state).toBe('waiting')
  expect(parseEndReport('**Changed:** `a_b.py` and snake_case_names\n**Your move:** x')?.changed).toEqual([
    '`a_b.py` and snake_case_names',
  ])
})

test('a report with no Your move line leaves it unknown, not empty', async () => {
  expect(parseEndReport('**Status:** Done.\n**Changed:** a.py')?.yourMove).toBeUndefined()
})

test('a prompt is typed by its origin; text is the fallback when none arrived', async () => {
  expect(['composer', 'sdk', 'bridge'].map(o => typedFrom(o, 'x'))).toEqual([true, true, true])
  expect(['scheduled-trigger', 'task-notification', 'peer', 'auto-continuation'].map(o => typedFrom(o, 'x'))).toEqual([
    false,
    false,
    false,
    false,
  ])
  expect([typedFrom(undefined, 'go'), typedFrom(undefined, '')]).toEqual([true, false])
})

test('the pane keeps the first line and whether the answer ends on a question', async () => {
  expect(answerFacts('First line.\n\nMore.\n\nShall I push?')).toEqual({ lastSaid: 'First line.', asksQuestion: true })
  expect(answerFacts('x'.repeat(20_000)).lastSaid?.length).toBeLessThanOrEqual(300)
})

test('a question after a report that says nothing for you is still a question', async () => {
  const v = view(state([turn({ answer: '**Your move:** nothing.\n\nWant me to push it too?', report: report() })]))
  expect([v.state, v.yourMove]).toEqual(['waiting', ['answer the question in the chat']])
})

test('a report with no Your move line never reads as Done', async () => {
  const partial = { ...report({ changed: ['a.py'] }), yourMove: undefined }
  expect(view(state([turn({ report: partial })])).state).toBe('replied')
  expect(view(state([turn({ edits: 1, report: partial })])).state).toBe('no-report')
})

test('a turn waiting on a question in the chat is waiting, not working', async () => {
  const v = view(state([turn({ endedAt: undefined, end: undefined, asking: true })]))
  expect([v.state, v.yourMove]).toEqual(['waiting', ['answer the question in the chat']])
})

test("a later turn's report covers an earlier turn that left none", async () => {
  const v = view(state([turn({ edits: 1, answer: 'Saved.' }), turn({ id: 'c', typed: false, report: report() })]))
  expect([v.state, v.canSummarize]).toEqual(['done', false])
})

test('Done when reads the verdict word, before or after the criterion', async () => {
  const brief = { doing: 'x', doneWhen: ['a', 'b', 'c'] }
  const ticks = (items: string[]) =>
    view(state([turn({ report: report({ doneWhen: items }) })], { brief })).doneWhen.map(d => d.met)
  expect(ticks(['Met: no lost counts', 'tests green: met', 'not met: c'])).toEqual([true, true, false])
  expect(ticks(['partly met: vscode only', 'met', 'met'])).toEqual([null, null, null])
})

// ── Backlog: the review's deferred minors ────────────────────────────────────────────
test('a quoted or fenced label is not a report line', async () => {
  const text = 'Template:\n```\nYour move: <every action>\n```\n**Your move:** merge it\n\n> Your move: nothing'
  expect(parseEndReport(text)?.yourMove).toEqual(['merge it'])
})

test('Waiting reads since the ask, not since the latest turn', async () => {
  const later = turn({ id: 'n', typed: false, endedAt: T0 + 61 * 60_000, report: report() })
  expect(view(state([turn({ report: report({ yourMove: ['push'] }) }), later])).since).toBe(T0 + 60_000)
})

test('an ask survives however many turns follow it', async () => {
  const notes = Array.from({ length: 25 }, (_, i) => turn({ id: `n${i}`, typed: false, report: report() }))
  expect(view(state(keepTurns([turn({ report: report({ yourMove: ['push'] }) }), ...notes]))).yourMove).toEqual(['push'])
  expect(keepTurns([turn({ id: 'old' }), turn({ id: 'new' }), ...notes]).map(t => t.id)[0]).toBe('new')
  expect(keepTurns(Array.from({ length: 30 }, (_, i) => turn({ id: `t${i}` }))).length).toBe(20)
})

test('isStatusFile takes a brief in a scratchpad or in .claude/briefs, and no other file', async () => {
  expect(
    [
      '/tmp/claude-501/x/scratchpad/brief-pane.md',
      '/tmp/claude-501/x/scratchpad/brief.md',
      '/r/.claude/briefs/asks-ui.md',
      '/r/docs/brief-pane.md',
      '/tmp/claude-501/x/scratchpad/notes.md',
      '/r/.claude/briefs/asks-ui.txt',
    ].map(isStatusFile),
  ).toEqual([true, true, true, false, false, false])
})

// ── The brief's Path and Coming up for Mick (hooks/brief.ts) ──────────────────────────────
const BRIEF = [
  '# Brief: awareness',
  '',
  '## Goal',
  'See where each session is.',
  '',
  '## Path',
  '- done: measure the check-ins',
  '- **now**: build the rail',
  '- next, wait: CI on the PR (~20 min)',
  '- next, Mick: push main (~today)',
  '- Mick: read the cloud list',
  '- a note with no state',
  '',
  '## Coming up for Mick',
  '- ~1h: review the diff — after the reviewer subagent ends',
  '- tomorrow: test the pane on the laptop',
  '- read the list when research ends',
  '',
  '## Links',
  '- none',
].join('\n')

test('the Path gives each step its state, owner and rough time; a line with no state is kept as a note', async () => {
  expect(parsePath(BRIEF)).toEqual([
    { state: 'done', owner: 'claude', text: 'measure the check-ins' },
    { state: 'now', owner: 'claude', text: 'build the rail' },
    { state: 'next', owner: 'wait', text: 'CI on the PR', when: '~20 min' },
    { state: 'next', owner: 'mick', text: 'push main', when: '~today' },
    { state: 'next', owner: 'mick', text: 'read the cloud list' },
    { state: 'note', owner: 'claude', text: 'a note with no state' },
  ])
  expect(parsePath('# Brief\n## Goal\nx')).toBe(null)
  expect(parsePath('## Path\n- measure things\n- build things')).toBe(null)
})

test('a brief written with CRLF line ends reads the same', async () => {
  const crlf = '## Path\r\n- now: b\r\n## Coming up for Mick\r\n- ~1h: review — x\r\n'
  expect(parsePath(crlf)).toEqual([{ state: 'now', owner: 'claude', text: 'b' }])
  expect(parseComingUp(crlf)).toEqual([{ when: '~1h', what: 'review', trigger: 'x' }])
  expect(withoutSection(crlf, PATH_HEADING)).toBe('## Coming up for Mick\n- ~1h: review — x')
})

test('an indented bullet is part of the step above it, not a step of its own', async () => {
  const steps = parsePath('## Path\n- now: build\n  - done: sub detail\n- next, Mick: merge')
  expect(steps).toEqual([
    { state: 'now', owner: 'claude', text: 'build; done: sub detail' },
    { state: 'next', owner: 'mick', text: 'merge' },
  ])
  expect(position(steps ?? [])).toEqual({ at: 1, of: 2 })
  expect(parseComingUp('## Coming up for Mick\n- ~1h: review\n  - the diff first')).toEqual([{ when: '~1h', what: 'review; the diff first' }])
})

test('a step marker in single emphasis or without its comma still reads; a note does not count toward the position', async () => {
  expect(parsePath('## Path\n- *next*, Mick: x\n- next Mick: push main\n- _now_: y\n- Note: z')).toEqual([
    { state: 'next', owner: 'mick', text: 'x' },
    { state: 'next', owner: 'mick', text: 'push main' },
    { state: 'now', owner: 'claude', text: 'y' },
    { state: 'note', owner: 'claude', text: 'Note: z' },
  ])
  expect(position(parsePath('## Path\n- done: a\n- an aside\n- now: b') ?? [])).toEqual({ at: 2, of: 2 })
})

test('a colon in an item is a time only when it reads as one', async () => {
  expect(parseComingUp('## Coming up for Mick\n- Review PR: see https://x\n- Mon 14 Dec: demo\n- ~soon: look')).toEqual([
    { when: 'some time', what: 'Review PR: see https://x' },
    { when: 'Mon 14 Dec', what: 'demo' },
    { when: '~soon', what: 'look' },
  ])
})

test('the position is the step marked now, else the first not done', async () => {
  const steps = parsePath(BRIEF) ?? []
  expect(position(steps)).toEqual({ at: 2, of: 5 })
  expect(position(steps.map(s => (s.state === 'now' ? { ...s, state: 'done' as const } : s)))).toEqual({ at: 3, of: 5 })
  expect(position(steps.map(s => (s.state === 'note' ? s : { ...s, state: 'done' as const })))).toEqual({ at: 5, of: 5 })
})

test('Coming up for Mick gives each item its time, what and trigger; "none" gives an empty list', async () => {
  expect(parseComingUp(BRIEF)).toEqual([
    { when: '~1h', what: 'review the diff', trigger: 'after the reviewer subagent ends' },
    { when: 'tomorrow', what: 'test the pane on the laptop' },
    { when: 'some time', what: 'read the list when research ends' },
  ])
  expect(parseComingUp('## Coming up for Mick\n- none\n')).toEqual([])
  expect(parseComingUp('## Path\n- now: x')).toBe(null)
})

test('a rough time sorts as minutes from now; one the sort cannot read goes last', async () => {
  expect(['now', '~20 min', '~1h', 'in 2 hours', 'later today', 'tomorrow', 'next week', 'after the deploy'].map(whenRank)).toEqual([
    0, 20, 60, 120, 480, 1440, 10080, UNREAD_TIME,
  ])
})

test('the rest of the brief keeps every section but the Path', async () => {
  const rest = withoutSection(BRIEF, PATH_HEADING)
  expect(rest).toContain('## Goal')
  expect(rest).toContain('## Coming up for Mick')
  expect(rest).not.toContain('build the rail')
})
