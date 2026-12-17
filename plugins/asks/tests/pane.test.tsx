import { expect, test } from 'claude-code/testing'
import type { TestBody } from 'claude-code/testing'

import type { Ask, Presence } from '../types'

const PANE = {
  plugin: 'asks',
  component: 'Pane',
  requestId: 'asks',
  surface: 'desktop',
  props: {
    title: 'Asks',
    isFocused: true,
    bodyColumns: 60,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 40 },
    view: {},
  },
} as const

const NOW = 10 * 3_600_000

const ask = (session: string, label: string, at: number, move: string, context = '', changed = ''): Ask => ({
  session,
  label,
  at,
  kind: 'move',
  move,
  changed,
  context,
})

const goAhead = ask(
  'mig',
  'Database import',
  NOW - 500,
  'Run the import migration on the rehearsal copy?\n**Recommend:** Yes. Not production.\n**Blocks:** 2 more tasks',
  '**Undo:** Easy. Drop the two columns.',
  'Script written.',
)
const choice = ask('ui', 'Asks UI', NOW - 900, 'Choose a route. I recommend route 2.\n1. Copy the table.\n2. Rename the table.')
const task = ask('gh', 'Email guard', NOW - 700, 'Run `gh auth login` in a terminal, then say "done".')
const review = ask('pr', 'Formula sandbox', NOW - 800, 'Review the draft PR https://github.com/acme/app/pull/42.')
const quiet: Presence = { session: 'quiet', label: 'Cleanup notes', state: 'running', at: NOW - 60_000 }

const seeded = (...asks: Ask[]) =>
  new Map<string, unknown>([
    ...asks.map(a => [`ask:${a.session}`, a] as [string, unknown]),
    ...asks.map(a => [`here:${a.session}`, { session: a.session, label: a.label, state: 'idle', at: a.at }] as [string, unknown]),
    ['here:quiet', quiet],
  ])

type On = Parameters<TestBody>[1]
type Engine = Parameters<TestBody>[0]

/** The time the engine reports. It moves on by `step` at each reading, as time does between a draw and a press. */
let clock = { now: NOW, step: 1000 }
/** The prompts the mod submitted in this session. */
let submitted: { text: string; origin: unknown }[] = []
/** Every pane the mod opened, and what `ASKS_PANE` is set to. */
let opened: string[] = []
let paneSwitch: string | undefined
/** What the desktop app calls this session, and what the small model answers. */
let hostSession: string | undefined
let modelText = 'Which login fix to ship.\n'
/** Every program the mod ran, with its arguments. */
let ran: string[][] = []

/** Stands for the engine under the mod: one store shared by every session, and this session named `mine`. */
function engine(
  on: On,
  store = new Map<string, unknown>(),
  title = 'Login page work',
  onSet: (value: unknown) => void = () => undefined,
) {
  clock = { now: NOW, step: 1000 }
  submitted = []
  opened = []
  on('store.set', (_, e) => {
    store.set(e.key, e.value)
    onSet(e.value)
    return { value: undefined }
  })
  on('store.delete', (_, e) => {
    store.delete(e.key)
    return { value: undefined }
  })
  on('store.keys', () => ({ value: [...store.keys()] }))
  on('store.get', (_, e) => ({ value: store.get(e.key) }))
  on('session.id', () => ({ value: 'mine' }))
  on('session.messages', () => ({ value: [{ role: 'user', text: 'Fix the login page', toolUses: [] }] }))
  on('session.cwd', () => ({ value: '/work' }))
  on('clock.now', () => ({ value: (clock.now += clock.step) }))
  on('env.get', (_, e) => ({
    value: e.name === 'ASKS_PANE' ? paneSwitch : e.name === 'CLAUDE_CODE_HOST_SESSION_ID' ? hostSession : '/home/me',
  }))
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true as const } }
  })
  on('session.attach', (_, e) => ({ clientId: e.clientId }))
  // What grep prints for the transcript's title rows; `title` is '' for a session the app has not named.
  ran = []
  on('process.run', (_, e) => ({
    value: {
      ...(ran.push([...e.argv]) && {}),
      exitCode: 0,
      stdout: title ? `"customTitle":"Old name"\n"customTitle":"${title}"\n` : '',
      stderr: '',
      isStdoutTruncated: false,
      isStderrTruncated: false,
    },
  }))
  on('model.complete', () => ({ value: { isAnswered: true, text: modelText, usage: {} } as never }))
  on('clock.every', () => ({ value: undefined }))
  on('command.register', () => ({ value: { command: 'asks' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.end', (_, e) => ({ sessionId: e.sessionId }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('prompt.submit', (_, e) => {
    submitted.push({ text: e.text, origin: e.origin })
    return { text: e.text }
  })

  return store
}

const turnEnds = ($: Engine, answer: string) =>
  $.turn.complete({ answer, durationMs: 1, isAborted: false, turnId: 't', reason: 'answer' })

/** What the pane left in the store for a session, oldest first. */
const sentTo = (store: Map<string, unknown>, session: string) =>
  [...store.entries()].filter(([k]) => k.startsWith(`send:${session}:`)).map(([, v]) => (v as { text: string }).text)

/** The pane as one session draws it, over a store that already holds `asks`. */
async function pane($: Engine, on: On, ...asks: Ask[]) {
  const store = engine(on, seeded(...asks))
  await $.session.start({ cwd: '/work', surface: 'desktop', isInteractive: true })

  return { store, ui: await $.ui.mount(PANE) }
}

test('a turn that ends with a move is saved, and the next prompt clears it', async ($, on) => {
  let store = new Map<string, unknown>()
  const topicSaved = new Promise<void>(saved => {
    store = engine(on, store, 'Login page work', value => (value as Ask).topic && saved())
  })

  await turnEnds($, '**Your move:** Choose A or B.\n\n**Changed:** One file.')
  // The subject is written after the ask is saved, by a call the turn does not wait for.
  await topicSaved
  const saved = store.get('ask:mine') as Ask
  expect(saved.move).toBe('Choose A or B.')
  expect(saved.label).toBe('Login page work')
  expect(saved.topic).toBe('Which login fix to ship')
  expect((store.get('here:mine') as Presence).state).toBe('idle')

  await $.prompt.submit({ text: 'A', origin: { kind: 'composer' }, wait: false })
  expect(store.has('ask:mine')).toBe(false)
})

test('in the desktop app the ask keeps the app’s id for its session and the work an answer starts', async ($, on) => {
  let store = new Map<string, unknown>()
  hostSession = 'local_1a2b-3c'
  modelText = 'Which login fix to ship\n45\n'
  const topicSaved = new Promise<void>(saved => {
    store = engine(on, store, 'Login page work', value => (value as Ask).topic && saved())
  })

  await turnEnds($, '**Your move:** Choose A or B.\n\n**Changed:** One file.')
  await topicSaved
  hostSession = undefined
  modelText = 'Which login fix to ship.\n'
  const saved = store.get('ask:mine') as Ask
  expect([saved.host, saved.topic, saved.work]).toEqual(['local_1a2b-3c', 'Which login fix to ship', 45])
})

test('an id that is not the desktop app’s is not kept, so nothing can be put into the link', async ($, on) => {
  hostSession = 'local_1&x=2'
  const store = engine(on)
  await turnEnds($, '**Your move:** Choose A or B.')
  hostSession = undefined
  expect((store.get('ask:mine') as Ask).host).toBeUndefined()
})

test('a session name is a link to the session; the memo is the ask that starts the most agent work', async ($, on) => {
  const long: Ask = { ...review, host: 'local_abc', work: 130 }
  const { ui } = await pane($, on, { ...goAhead, work: 30 }, { ...choice, work: 10 }, long)

  expect((await ui.find({ type: 'Text', text: /^Review the draft PR/ }))?.props.size).toBe('heading')
  expect(await ui.find({ type: 'Text', text: /^Your answer starts about 2 h 10 min of agent work$/ })).toBeTruthy()
  // Only a session the desktop app runs has a name that can be pressed.
  expect((await ui.findAll({ type: 'Button' })).filter(b => b.key?.startsWith('open-')).map(b => [b.key, b.text])).toEqual([
    ['open-pr', 'Formula sandbox'],
  ])
  await ui.press({ key: 'open-pr' })
  expect(ran.at(-1)).toEqual(['open', 'claude://code/continue?session=local_abc'])
  expect((await ui.findAll({ type: 'Text', text: /^starts \d+m · $/ })).map(t => t.text)).toEqual(['starts 30m · ', 'starts 10m · '])
  await ui.unmount()
})

test('a session the app has not named is called by its first prompt', async ($, on) => {
  const store = engine(on, new Map(), '')

  await turnEnds($, '**Your move:** Choose A or B.')
  expect((store.get('ask:mine') as Ask).label).toBe('Fix the login page')
})

test('a reply with no move block, or a slash command, keeps the ask; a move of nothing clears it', async ($, on) => {
  const store = engine(on)

  await turnEnds($, '**Your move:** Choose A or B.\n\n**Changed:** One file.')
  await $.prompt.submit({
    text: '/asks',
    origin: { kind: 'composer' },
    wait: false,
    command: { name: 'asks', args: '' },
  })
  expect(store.has('ask:mine')).toBe(true)

  await turnEnds($, 'The Asks pane opened.')
  expect((store.get('ask:mine') as Ask).move).toBe('Choose A or B.')

  await turnEnds($, '**Your move:** Nothing.\n\n**Changed:** Two files.')
  expect(store.has('ask:mine')).toBe(false)
})

test('the brief’s Waiting on Mick is the ask and wins over the reply; - none clears it; no section falls back', async ($, on) => {
  const store = engine(on, new Map<string, unknown>([['brief:mine', { session: 'mine', path: '/s/scratchpad/brief-x.md' }]]))
  let brief = '## Waiting on Mick\n1. Merge the branch into main?\n  - Recommend: Yes. Tests pass.\n'
  on('fs.read', () => ({ value: brief }))
  on('tool.call', () => ({ result: {} }))

  await turnEnds($, 'Merged nothing yet.\n\n**Your move:** Choose A or B.')
  const first = store.get('ask:mine') as Ask
  expect(first.move).toBe('Merge the branch into main?\n\n**Recommend:** Yes. Tests pass.')
  // The same list at the next turn's end keeps the ask as it was recorded.
  await turnEnds($, 'Still waiting.')
  expect((store.get('ask:mine') as Ask).at).toBe(first.at)

  // A typed prompt clears the ask, and the turn's end reads it again from the brief: typing
  // is not an answer the pane can trust (it may be about something else).
  await $.prompt.submit({ text: 'Yes, merge.', origin: { kind: 'composer' }, wait: false })
  expect(store.has('ask:mine')).toBe(false)
  expect(store.has('handled:mine')).toBe(false)
  await turnEnds($, 'Noted.')
  expect((store.get('ask:mine') as Ask).move).toBe(first.move)

  // An ask answered in the pane stays answered while the brief is not rewritten…
  store.delete('ask:mine')
  store.set('handled:mine', { session: 'mine', move: first.move, writes: 0 })
  await turnEnds($, 'Noted.')
  expect(store.has('ask:mine')).toBe(false)
  // …and a rewritten brief that still lists it, or asks it again, makes it live again.
  await $.tool.call({ tool: 'Write', file_path: '/s/scratchpad/brief-x.md', content: brief })
  await turnEnds($, 'Asked again.')
  expect((store.get('ask:mine') as Ask).move).toBe(first.move)

  brief = '## Waiting on Mick\n- none\n'
  await turnEnds($, '**Your move:** Choose A or B.')
  expect(store.has('ask:mine')).toBe(false)

  // shortcut: a brief with no Waiting on Mick section leaves the reply's old block in charge.
  brief = '## State now\nDone.\n'
  await turnEnds($, '**Your move:** Choose A or B.')
  expect((store.get('ask:mine') as Ask).move).toBe('Choose A or B.')
})

test('the store keeps the 40 most recent sessions: older ones lose presence, brief and handled asks', async ($, on) => {
  const old = new Map<string, unknown>([
    ...Array.from({ length: 41 }, (_, i) => [`here:s${i}`, { session: `s${i}`, label: `s${i}`, state: 'idle', at: NOW - 1000 + i }] as [string, unknown]),
    ['brief:s0', { session: 's0', path: '/s0/scratchpad/brief.md' }],
    ['handled:s0', { session: 's0', move: 'Merge?', writes: 0 }],
  ])
  const store = engine(on, old)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true })
  expect([store.has('here:s0'), store.has('brief:s0'), store.has('handled:s0')]).toEqual([false, false, false])
})

test('a session that ends takes its ask, its presence and its unread messages with it', async ($, on) => {
  const store = engine(
    on,
    new Map<string, unknown>([
      ['ask:mine', ask('mine', 'Login page work', NOW, 'Ship it?')],
      ['here:mine', { session: 'mine', label: 'Login page work', state: 'idle', at: NOW }],
      ['send:mine:1', { session: 'mine', text: 'Yes', at: NOW }],
      ['ask:ui', choice],
    ]),
  )

  await $.session.end({ reason: 'other', sessionId: 'mine', resume: undefined as never })
  expect([...store.keys()]).toEqual(['ask:ui'])
})

test('the memo is the ask that blocks other work; the other asks are listed under it', async ($, on) => {
  const { ui } = await pane($, on, choice, review, task, goAhead)

  expect(await ui.find({ type: 'Text', text: /^4 waiting on you$/ })).toBeTruthy()
  expect((await ui.find({ type: 'Text', text: /^Run the import migration on the rehearsal copy\?$/ }))?.props.size).toBe('heading')
  expect(await ui.find({ type: 'Text', text: /^Blocks 2 more tasks$/ })).toBeTruthy()
  expect(await ui.find({ type: 'Text', text: /Claude recommends: Yes\. Not production\./ })).toBeTruthy()
  expect(await ui.find({ type: 'Text', text: /^UNDO$/ })).toBeTruthy()
  expect(await ui.find({ type: 'Text', text: /ALSO WAITING · 3/ })).toBeTruthy()
  // The test's clock moves on at every reading, so the minutes are not pinned.
  expect(await ui.find({ type: 'Text', text: /Need nothing: Cleanup notes \(running \d min\) · Login page work \(idle\)/ })).toBeTruthy()
  // One filled button in the whole pane. The surface draws the key beside the label, so the label has none.
  const filled = (await ui.findAll({ type: 'Button' })).filter(b => b.props.variant === 'primary')
  expect(filled.map(b => b.key)).toEqual(['yes-mig'])
  expect(filled[0]?.props.hotkey).toBe('y')
  expect(filled[0]?.text).toBe('Yes')
  // No separator bars: a Box one cell high is a thick bar on the desktop.
  expect((await ui.findAll({ type: 'Box' })).filter(b => b.props.height === 1)).toEqual([])
  // The keys that answer come first, then the keys that move about.
  expect(await ui.find({ type: 'Text', text: /^y yes · n no · r other answer · l not now · j next · k previous · p prompt a session$/ })).toBeTruthy()
  await ui.unmount()
})

test('Yes sends a fixed text with the question it answers, and moves the memo to the next ask', async ($, on) => {
  const { ui, store } = await pane($, on, choice, goAhead)

  await ui.press({ key: 'yes-mig' })
  expect(sentTo(store, 'mig')).toEqual([
    'Yes, go ahead.\n\n(This answers your ask: “Run the import migration on the rehearsal copy?”)',
  ])
  expect(store.has('ask:mig')).toBe(false)
  // The other session has not read the message yet, and the pane says so.
  expect(await ui.find({ type: 'Text', text: /Queued: “Yes, go ahead\.” for Database import, not picked up yet\./ })).toBeTruthy()
  expect((await ui.find({ type: 'Button', key: 'follow-up' }))?.props.hotkey).toBe('u')
  expect(await ui.find({ type: 'Text', text: /^Choose a route\.$/ })).toBeTruthy()
  await ui.unmount()
})

test('an answer no session picks up is dropped, and its ask comes back', async ($, on) => {
  const { ui, store } = await pane($, on, goAhead)

  await ui.press({ key: 'yes-mig' })
  expect(store.has('ask:mig')).toBe(false)
  clock.now += 3 * 60_000
  // Any turn's end reads the store again, as the 3-second poll does.
  await turnEnds($, 'Still working.')
  expect(sentTo(store, 'mig')).toEqual([])
  expect((store.get('ask:mig') as Ask).move).toBe(goAhead.move)
  expect(await ui.find({ type: 'Text', text: /Not delivered: “Yes, go ahead\.” Database import is not running, so the ask is back/ })).toBeTruthy()
  await ui.unmount()
})

test('a press that lands on an ask which only just appeared is not an answer to it', async ($, on) => {
  const second = ask('two', 'Second import', NOW - 400, 'Run the second migration too?')
  const { ui, store } = await pane($, on, goAhead, second)

  // Time stands still from here: the second "y" of a double press lands the moment the memo has changed.
  clock.now += 1000
  clock.step = 0
  await ui.press({ key: 'yes-mig' })
  expect(sentTo(store, 'mig').length).toBe(1)
  expect(await ui.find({ type: 'Text', text: /^Run the second migration too\?$/ })).toBeTruthy()
  await ui.press({ key: 'yes-two' })
  expect(sentTo(store, 'two')).toEqual([])
  expect(store.has('ask:two')).toBe(true)

  clock.now += 1000
  await ui.press({ key: 'yes-two' })
  expect(sentTo(store, 'two').length).toBe(1)
  await ui.unmount()
})

test('a more urgent ask that arrives waits in the list; the memo does not change under the reader', async ($, on) => {
  const { ui, store } = await pane($, on, choice)

  expect(await ui.find({ type: 'Text', text: /^Choose a route\.$/ })).toBeTruthy()
  store.set('ask:mig', goAhead)
  await turnEnds($, 'Still working.')
  expect((await ui.find({ type: 'Text', text: /^Choose a route\.$/ }))?.props.size).toBe('heading')
  expect(await ui.find({ type: 'Text', text: /ALSO WAITING · 1/ })).toBeTruthy()
  await ui.unmount()
})

test('an answer for this session is submitted at once, as the person', async ($, on) => {
  const { ui, store } = await pane($, on, ask('mine', 'Login page work', NOW - 400, 'Ship it?'))

  await ui.press({ key: 'yes-mine' })
  await ui.unmount()
  expect(submitted.map(s => s.text)).toEqual(['Yes, go ahead.\n\n(This answers your ask: “Ship it?”)'])
  expect((submitted[0]?.origin as { asUser?: boolean }).asUser).toBe(true)
  expect(sentTo(store, 'mine')).toEqual([])
})

test('an ask that is not a yes-or-no question has no Yes button, only an answer field and Seen', async ($, on) => {
  const { ui, store } = await pane($, on, ask('shot', 'Asks UI', NOW - 400, 'Send a screenshot and say what is unclear.'))

  expect(await ui.find({ type: 'Button', key: 'yes-shot' })).toBeUndefined()
  expect(await ui.find({ type: 'Text', text: /^ANSWER$/ })).toBeTruthy()
  expect((await ui.find({ type: 'Button', key: 'other' }))?.props.variant).toBe('primary')
  expect(await ui.find({ type: 'Text', text: /^r answer · e seen · l not now · p prompt a session$/ })).toBeTruthy()
  await ui.press({ key: 'other' })
  await ui.input({ key: 'reply-shot', text: 'The title is cut off' })
  await ui.unmount()
  expect(sentTo(store, 'shot')[0]).toMatch(/^The title is cut off\n/)
})

test('Next moves the memo; a choice has one digit key per option and the recommended one filled', async ($, on) => {
  const { ui, store } = await pane($, on, choice, goAhead)

  await ui.press({ key: 'next' })
  const second = await ui.find({ type: 'Button', key: 'option-ui-2' })
  expect(second?.props.variant).toBe('primary')
  expect(second?.props.hotkey).toBe('2')
  // The key chip the surface draws is the option's number, so the label does not repeat it.
  expect(second?.text).toBe('Pick')
  expect((await ui.find({ type: 'Button', key: 'option-ui-1' }))?.props.variant).toBe('secondary')
  await ui.press({ key: 'option-ui-2' })
  await ui.unmount()

  expect(sentTo(store, 'ui')[0]).toMatch(/^Option 2: Rename the table\.\n/)
})

test('a task for the person shows its command, and Done sends "done"', async ($, on) => {
  const { ui, store } = await pane($, on, task)

  expect((await ui.find({ type: 'Code' }))?.props.source).toBe('gh auth login')
  expect((await ui.find({ type: 'Button', key: 'copy' }))?.props.hotkey).toBe('c')
  await ui.press({ key: 'done-gh' })
  await ui.unmount()

  expect(sentTo(store, 'gh')[0]).toMatch(/^done\n/)
})

test('Seen clears a review with nothing sent, and Put back restores it', async ($, on) => {
  const { ui, store } = await pane($, on, review)

  expect((await ui.find({ type: 'Button', key: 'open' }))?.props.hotkey).toBe('o')
  await ui.press({ key: 'seen-pr' })
  expect(store.has('ask:pr')).toBe(false)
  expect(sentTo(store, 'pr')).toEqual([])
  expect(await ui.find({ type: 'Text', text: /Cleared the ask of Formula sandbox\. Nothing was sent\./ })).toBeTruthy()
  expect(await ui.find({ type: 'Text', text: /^Nothing waiting on you$/ })).toBeTruthy()

  await ui.press({ key: 'put-back' })
  expect((store.get('ask:pr') as Ask).move).toBe(review.move)
  await ui.unmount()
})

test('while a text field is open no button has a key, and the typed answer is what is sent', async ($, on) => {
  const { ui, store } = await pane($, on, goAhead)

  await ui.press({ key: 'other' })
  expect(await ui.find({ type: 'Input', key: 'reply-mig' })).toBeTruthy()
  expect((await ui.findAll({ type: 'Button' })).filter(b => b.props.hotkey !== undefined)).toEqual([])
  expect(await ui.find({ type: 'Text', text: /^Typing: every key goes into the field/ })).toBeTruthy()

  await ui.input({ key: 'reply-mig', text: 'Yes, but tell Robin first' })
  await ui.unmount()
  expect(sentTo(store, 'mig')[0]).toMatch(/^Yes, but tell Robin first\n/)
  expect(store.has('ask:mig')).toBe(false)
})

test('a new prompt goes to the session picked, and with nothing waiting the pane says so', async ($, on) => {
  const { ui, store } = await pane($, on)

  expect(await ui.find({ type: 'Text', text: /^Nothing waiting on you$/ })).toBeTruthy()
  expect((await ui.find({ type: 'Button', key: 'prompt' }))?.props.hotkey).toBe('p')
  await ui.press({ key: 'prompt' })
  await ui.select({ key: 'target', value: 'quiet' })
  await ui.input({ key: 'prompt-quiet', text: 'Summarise the open questions' })
  await ui.unmount()

  expect(sentTo(store, 'quiet')).toEqual(['Summarise the open questions'])
})

test('the pane opens by itself in the desktop app and VS Code, not in a terminal, and not when switched off', async ($, on) => {
  paneSwitch = undefined
  engine(on)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true })
  expect(opened).toEqual([])
  await $.session.start({ cwd: '/work', surface: 'desktop', isInteractive: true })
  await $.session.attach({ surface: 'vscode', clientId: 'c1' })
  expect(opened).toEqual(['asks', 'asks'])

  paneSwitch = 'false'
  opened = []
  await $.session.start({ cwd: '/work', surface: 'desktop', isInteractive: true })
  await $.session.attach({ surface: 'vscode', clientId: 'c1' })
  paneSwitch = undefined
  expect(opened).toEqual([])
})

/** How many label columns the memo draws for an ask whose Changed line is `changed`. */
async function labelColumns($: Engine, on: On, changed: string) {
  const { ui } = await pane($, on, ask('f', 'Facts', NOW - 500, 'Merge the branch?', '', changed))
  expect(await ui.find({ type: 'Text', text: /^CHANGED$/ })).toBeTruthy()
  const boxes = await ui.findAll({ type: 'Box' })
  await ui.unmount()

  return boxes.filter(b => b.props.width === 10).length
}

test('a short fact sits beside its label', async ($, on) => {
  expect(await labelColumns($, on, 'The migration script.')).toBe(1)
})

test('a long fact is drawn under its label, at full width', async ($, on) => {
  expect(await labelColumns($, on, 'Both checks are scheduled.\n\n| Task | Due |\n|---|---|\n| Check | Sun |')).toBe(0)
})

test('the Done button says what it sends by its label alone', async ($, on) => {
  const { ui } = await pane($, on, task)
  expect(await ui.find({ key: 'done-gh' })).toBeTruthy()
  expect(await ui.find({ type: 'Text', text: /Sends “done”/ })).toBeUndefined()
})

test('a batch of asks starts at the recommendations; a digit flips one, and Send answers them all', async ($, on) => {
  const batch = ask(
    'bat',
    'Hands-off rules',
    NOW - 500,
    [
      'Three asks; yes to all clears them.',
      '1. Merge the branch into main? Recommend yes.',
      '2. Push to the shared remote?',
      '   **Recommend:** No. The reviewer has not read it.',
      '3. Archive the two finished sessions?',
    ].join('\n'),
  )
  const { ui, store } = await pane($, on, batch)

  expect(await ui.find({ type: 'Text', text: /^ASKS$/ })).toBeTruthy()
  const answers = async () => (await ui.findAll({ type: 'Button' })).filter(b => b.key?.startsWith('item-bat-')).map(b => [b.props.hotkey, b.text])
  expect(await answers()).toEqual([['1', 'Yes'], ['2', 'No'], ['3', 'Yes']])
  expect(await ui.find({ type: 'Text', text: /^Sends “1\. Yes 2\. No 3\. Yes”, as recommended$/ })).toBeTruthy()
  await ui.press({ key: 'item-bat-3' })
  expect(await answers()).toEqual([['1', 'Yes'], ['2', 'No'], ['3', 'No']])
  expect(sentTo(store, 'bat')).toEqual([])
  expect((await ui.find({ type: 'Button', key: 'send-bat' }))?.props.hotkey).toBe('s')
  await ui.press({ key: 'send-bat' })
  await ui.unmount()
  expect(sentTo(store, 'bat')).toEqual(['1. Yes 2. No 3. No\n\n(This answers your ask: “Three asks; yes to all clears them.”)'])
})

test('Yes to all answers every ask of a batch yes', async ($, on) => {
  const batch = ask('bat', 'Hands-off rules', NOW - 500, 'Two asks.\n1. Merge it? Recommend no.\n2. Push it?')
  const { ui, store } = await pane($, on, batch)

  expect((await ui.find({ type: 'Button', key: 'all-bat' }))?.props.hotkey).toBe('a')
  await ui.press({ key: 'all-bat' })
  await ui.unmount()
  expect(sentTo(store, 'bat')[0]).toMatch(/^1\. Yes 2\. Yes\n/)
})

test('Coming up lists what each brief says comes next, soonest first, with the step each session is on', async ($, on) => {
  const brief = (path: string) => (session: string) => [`brief:${session}`, { session, path }] as [string, unknown]
  const files: Record<string, string> = {
    '/s/mig/scratchpad/brief-mig.md': '## Path\n- done: a\n- now: b\n- next, Mick: c\n## Coming up for Mick\n- tomorrow: test the import\n',
    '/s/ui/scratchpad/brief-ui.md': '## Coming up for Mick\n- now: look at the screenshots — after the build\n- ~2h: merge\n',
    '/s/quiet/scratchpad/brief-q.md': '## Path\n- done: a\n- now: b\n## Coming up for Mick\n- none\n',
  }
  const store = seeded(goAhead, choice)
  for (const [path, session] of [['/s/mig/scratchpad/brief-mig.md', 'mig'], ['/s/ui/scratchpad/brief-ui.md', 'ui'], ['/s/quiet/scratchpad/brief-q.md', 'quiet']] as const) {
    const [key, value] = brief(path)(session)
    store.set(key, value)
  }
  engine(on, store)
  const read: string[] = []
  on('fs.read', (_, e) => {
    read.push(e.path)
    return { value: files[e.path] ?? '' }
  })
  // A session whose Asks pane is not on screen reads no brief: every session polls, and each read is every file.
  let shown = false
  on('ui.panes', () => ({ value: [{ id: 'asks', title: 'Asks', isShown: shown, isFocused: false, isPlaced: true }] }))
  await $.session.start({ cwd: '/work', surface: 'desktop', isInteractive: true })
  await turnEnds($, 'Still working.')
  expect(read).toEqual([])
  shown = true
  await turnEnds($, 'Still working.')
  expect(read.length).toBe(3)
  const ui = await $.ui.mount(PANE)

  expect(await ui.find({ type: 'Text', text: /^COMING UP FOR YOU$/ })).toBeTruthy()
  const rows = (await ui.findAll({ type: 'Text' })).map(t => t.text)
  const from = rows.indexOf('COMING UP FOR YOU')
  expect(rows.slice(from + 1, from + 10)).toEqual([
    'Asks UI',
    'now',
    'look at the screenshots',
    'after the build',
    '~2h',
    'merge',
    'Database import',
    'step 2 of 3',
    'tomorrow',
  ])
  // "now" also stands in the memo's corner, as the ask's age.
  expect((await ui.findAll({ type: 'Text', text: /^now$/ })).filter(t => t.props.color === '#e08a80').length).toBe(1)
  expect(await ui.find({ type: 'Text', text: /^Cleanup notes · step 2 of 2 · nothing coming up$/ })).toBeTruthy()
  await ui.unmount()
})

test('writing a brief records its path for every pane; another file does not', async ($, on) => {
  const store = engine(on)
  on('tool.call', () => ({ result: {} }))

  await $.tool.call({ tool: 'Write', file_path: '/work/notes.md', content: 'x' })
  expect(store.has('brief:mine')).toBe(false)
  await $.tool.call({ tool: 'Write', file_path: '/tmp/s/scratchpad/brief-x.md', content: 'x', agentId: 'ag' })
  expect(store.has('brief:mine')).toBe(false)
  await $.tool.call({ tool: 'Edit', file_path: '/work/.claude/briefs/x.md', old_string: 'a', new_string: 'b', replace_all: false })
  expect(store.get('brief:mine')).toEqual({ session: 'mine', path: '/work/.claude/briefs/x.md', writes: 1 })
  await $.session.end({ reason: 'other', sessionId: 'mine', resume: undefined as never })
  expect(store.has('brief:mine')).toBe(false)
})

test('Not now sets the ask aside: nothing sent, out of the count, and it can be brought back', async ($, on) => {
  const { ui, store } = await pane($, on, task, goAhead)

  expect(await ui.find({ type: 'Text', text: /^2 waiting on you$/ })).toBeTruthy()
  await ui.press({ key: 'next' })
  await ui.press({ key: 'later-gh' })
  expect(await ui.find({ type: 'Text', text: /^1 waiting on you$/ })).toBeTruthy()
  expect(await ui.find({ type: 'Text', text: /^SET ASIDE · 1$/ })).toBeTruthy()
  expect([(store.get('ask:gh') as Ask).later, sentTo(store, 'gh')]).toEqual([true, []])

  await ui.press({ key: 'aside-gh' })
  expect((await ui.find({ key: 'later-gh' }))?.props.hotkey).toBe('l')
  await ui.press({ key: 'later-gh' })
  await ui.unmount()
  expect((store.get('ask:gh') as Ask).later).toBeUndefined()
})
