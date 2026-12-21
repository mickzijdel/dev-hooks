import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import type { Run } from '../hooks/ci-watch'

const SHA = '762caa326fb1da9dda327189ee7b075a5677cc09'
const PUSHED = 'To github.com:mickzijdel/dev-hooks.git\n   1111111..762caa3  main -> main\n'
const ok = (stdout: string) => ({ exitCode: 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false })
const failed = { exitCode: 128, stdout: '', stderr: 'fatal', isStdoutTruncated: false, isStderrTruncated: false }
const run = (over: Partial<Run> = {}): Run => ({
  databaseId: 37111047147,
  workflowName: 'ci',
  status: 'completed',
  conclusion: 'success',
  headSha: SHA,
  url: 'https://github.com/mickzijdel/dev-hooks/actions/runs/37111047147',
  event: 'push',
  ...over,
})

// A fork checkout: main tracks the fork (origin), and CI runs on upstream.
const REMOTES: Record<string, string> = {
  origin: 'git@github.com:mickzijdel/dev-hooks.git',
  upstream: 'git@github.com:o/upstream.git',
}

// The engine beneath the module: a repo at /repo with a workflow, gh answering
// `runs`, and every status, toast, note and prompt the module produces recorded.
function world(on: On, options: { env?: Record<string, string>; workflows?: string[]; pushRemote?: string } = {}) {
  const w = {
    runs: [] as Run[],
    // The open PRs whose head is the pushed commit; null makes the lookup fail.
    prs: [] as number[] | null,
    ghCalls: [] as string[][],
    statuses: [] as (string | undefined)[],
    toasts: [] as string[],
    prompts: [] as string[],
    logs: [] as string[],
    // How many CI watch prompts fail to submit before they go through.
    failPrompts: 0,
  }
  mock.env(on, options.env ?? {})
  const state = new Map<string, unknown>()
  on('state.get', (_$, e) => ({ value: { value: state.get(e.key), version: 1 } }))
  on('state.set', (_$, e) => {
    state.set(e.key, e.value)
    return { value: { isSet: true as const, version: 2 } }
  })
  on('session.cwd', () => ({ value: '/repo' }))
  on('fs.list', () => ({
    value: (options.workflows ?? ['ci.yml']).map(name => ({ name, kind: 'file' as const, size: 1, mtimeMs: 0, isLink: false })),
  }))
  on('process.run', (_$, e) => {
    const argv = [...e.argv]
    if (argv[0] === 'gh') {
      w.ghCalls.push(argv)
      if (argv[1] === 'api') {
        return { value: w.prs === null ? failed : ok(JSON.stringify(w.prs.map(number => ({ number, state: 'open', head: { sha: SHA } })))) }
      }
      return { value: ok(JSON.stringify(w.runs)) }
    }
    if (argv.includes('--show-toplevel')) return { value: ok('/repo\n') }
    if (argv.includes('rev-parse')) {
      const ref = String(argv.at(-1))
      return { value: ref.startsWith('762caa3') || ref === 'HEAD^{commit}' ? ok(`${SHA}\n`) : failed }
    }
    // Like git: no name is the branch's (fetch) remote, and an unknown name comes back as given.
    if (argv.includes('ls-remote')) {
      const name = argv.at(-1) === '--get-url' ? 'origin' : String(argv.at(-1))
      return { value: ok(`${REMOTES[name] ?? name}\n`) }
    }
    if (argv.includes('for-each-ref')) return { value: ok(` other\n*${options.pushRemote ?? 'origin'}\n`) }
    return { value: failed }
  })
  on('ui.status', (_$, e) => {
    w.statuses.push(e.text)
    return { value: undefined }
  })
  on('ui.toast', (_$, e) => {
    w.toasts.push(e.text)
    return { value: undefined }
  })
  on('ui.log', (_$, e) => {
    w.logs.push(e.text)
    return { value: undefined }
  })
  on('prompt.submit', (_$, e) => {
    if (w.failPrompts > 0 && e.text.includes('CI watch')) {
      w.failPrompts--
      throw new Error('submit failed')
    }
    w.prompts.push(e.text)
    return { text: e.text }
  })
  // mock.session records what the module appends, proof the note went that way.
  const session = mock.session(on)
  const appended = () => session.appended().length > 0
  return Object.assign(w, { appended })
}

const push = (on: On, text = PUSHED) => on('tool.call', () => ({ result: { stdout: '', stderr: text }, text }))

test('a push is watched until its run passes, then noted for the model without waking it', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)

  const ran = await $.tool.call({ tool: 'Bash', command: 'git push origin main' })

  expect(ran.context?.[0]).toContain('Watching the GitHub Actions run(s) for mickzijdel/dev-hooks@762caa3')
  expect(w.statuses.at(-1)).toBe('CI: dev-hooks@762caa3 waiting for its run')

  w.runs = [run({ status: 'in_progress', conclusion: '' })]
  await clock.advance(3_000)
  expect(w.ghCalls[0]).toEqual(['gh', 'run', 'list', '--repo', 'mickzijdel/dev-hooks', '--commit', SHA, '--json', 'databaseId,workflowName,status,conclusion,headSha,url,event', '--limit', '50'])
  expect(w.statuses.at(-1)).toBe('CI: dev-hooks@762caa3 0/1 runs done')

  w.runs = [run()]
  await clock.advance(15_000)
  expect(w.statuses.at(-1)).toBeUndefined()
  expect(w.toasts).toEqual(['✓ CI passed · dev-hooks@762caa3'])
  expect(w.appended()).toBe(true)
  expect(w.prompts).toEqual([])
})

test('a failed run wakes the session with a prompt naming the failure', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)
  w.runs = [run({ databaseId: 35830926133, conclusion: 'failure' })]

  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)

  expect(w.toasts).toEqual(['✗ CI failed · dev-hooks@762caa3: ci'])
  expect(w.prompts[0]).toContain('CI FAILED')
  expect(w.prompts[0]).toContain('gh run view 35830926133')
  expect(w.appended()).toBe(false)
  // No Auto-fix event named a PR, so GitHub is not asked for one.
  expect(w.ghCalls.every(argv => argv[1] === 'run')).toBe(true)
})

// What the desktop app sends for a PR its Auto-fix watches.
const autoFixEvent = (repo: string, pr: number) =>
  `<ci-monitor-event>"Auto-fix pull requests" is watching ${repo} PR #${pr} and detected the following. CI failed.</ci-monitor-event>`

const AUTO_FIX_ON = '<ci-monitor-event>"Auto-fix pull requests" was just enabled for this session. No action needed right now.</ci-monitor-event>'
const SDK = { kind: 'sdk' as const }
const watchPrompts = (w: { prompts: string[] }) => w.prompts.filter(p => p.includes('CI watch'))

test('with Auto-fix on, a failed run on an open PR is noted, and Auto-fix does the waking', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)
  w.runs = [run({ conclusion: 'failure' })]
  w.prs = [45]

  // The "enabled" event names no PR: Auto-fix being on in the session is enough.
  await $.prompt.submit({ text: AUTO_FIX_ON, wait: false, origin: SDK })
  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)

  expect(w.ghCalls.at(-1)).toEqual(['gh', 'api', `repos/mickzijdel/dev-hooks/commits/${SHA}/pulls`])
  expect(w.toasts).toEqual(['✗ CI failed · dev-hooks@762caa3: ci'])
  expect(watchPrompts(w)).toEqual([])
  expect(w.appended()).toBe(true)

  // Auto-fix reports on the PR after the push, so the watch never wakes the session.
  await $.prompt.submit({ text: autoFixEvent('MickZijdel/dev-hooks', 45), wait: false, origin: SDK })
  await clock.advance(10 * 60_000)
  expect(watchPrompts(w)).toEqual([])
})

test('when Auto-fix sends no event for the PR, the watch wakes the session itself and stops standing down', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)
  w.runs = [run({ conclusion: 'failure' })]
  w.prs = [45]

  // Named before the push: Auto-fix may have been turned off since.
  await $.prompt.submit({ text: autoFixEvent('mickzijdel/dev-hooks', 45), wait: false, origin: SDK })
  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)
  expect(watchPrompts(w)).toEqual([])

  // An event about another PR says nothing about this one.
  await $.prompt.submit({ text: autoFixEvent('mickzijdel/dev-hooks', 46), wait: false, origin: SDK })
  await clock.advance(10 * 60_000)
  expect(watchPrompts(w)).toHaveLength(1)
  expect(watchPrompts(w)[0]).toContain('CI FAILED')
  expect(watchPrompts(w)[0]).toContain('Auto-fix sent no event for PR #45')

  // The next failure wakes the session at once, until Auto-fix sends an event again.
  w.runs = [run({ workflowName: 'e2e', conclusion: 'failure' })]
  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)
  expect(watchPrompts(w)).toHaveLength(2)
})

test('a failed run wakes the session when the commit heads no open PR, or no real Auto-fix event came', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)
  w.runs = [run({ conclusion: 'failure' })]
  w.prs = [45]

  // An event inside other text, or one typed or sent by another session, records nothing.
  await $.prompt.submit({ text: `see ${AUTO_FIX_ON}`, wait: false, origin: SDK })
  await $.prompt.submit({ text: AUTO_FIX_ON, wait: false, origin: { kind: 'composer' } })
  await $.prompt.submit({ text: autoFixEvent('mickzijdel/dev-hooks', 45), wait: false, origin: { kind: 'peer' } })
  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)
  expect(watchPrompts(w)).toHaveLength(1)
  expect(w.ghCalls.every(argv => argv[1] === 'run')).toBe(true)

  // Auto-fix is on, but the pushed commit is not the head of an open PR. A different run
  // fails, as the same failure on the same commit is not reported twice.
  w.prs = []
  w.runs = [run({ workflowName: 'e2e', conclusion: 'failure' })]
  await $.prompt.submit({ text: AUTO_FIX_ON, wait: false, origin: SDK })
  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)
  expect(watchPrompts(w)).toHaveLength(2)
  expect(w.appended()).toBe(false)
})

test('a failed run still wakes the session when the PR lookup fails', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)
  w.runs = [run({ conclusion: 'failure' })]
  w.prs = null

  await $.prompt.submit({ text: AUTO_FIX_ON, wait: false, origin: SDK })
  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)

  expect(w.ghCalls.at(-1)?.[1]).toBe('api')
  expect(watchPrompts(w)[0]).toContain('CI FAILED')
  expect(w.appended()).toBe(false)
})

test('a run that never appears is given up on and noted', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)

  await $.tool.call({ tool: 'Bash', command: 'git push' })
  for (let i = 0; i < 30; i++) await clock.advance(5_000)

  expect(w.toasts).toEqual(['? No CI run appeared · dev-hooks@762caa3'])
  expect(w.appended()).toBe(true)
})

test('DEV_HOOKS_CI_WATCH=false turns the watch off', async ($, on) => {
  const w = world(on, { env: { DEV_HOOKS_CI_WATCH: 'false' } })
  push(on)

  const optedOut = await $.tool.call({ tool: 'Bash', command: 'git push' })
  expect(optedOut.context).toBeUndefined()
  expect(w.statuses).toEqual([])
})

test('no watch without a push that reached GitHub with workflows to run', async ($, on) => {
  const w = world(on, { workflows: [] })
  let text = PUSHED
  on('tool.call', () => ({ result: {}, text }))

  for (const command of ['git status', 'git push --dry-run']) {
    expect((await $.tool.call({ tool: 'Bash', command })).context).toBeUndefined()
  }
  expect((await $.tool.call({ tool: 'Bash', command: 'git push' })).context).toBeUndefined() // no workflows
  text = 'Everything up-to-date\n'
  expect((await $.tool.call({ tool: 'Bash', command: 'git push' })).context).toBeUndefined()
  expect(w.statuses).toEqual([])
})

test('a push whose To line was cut is watched on the remote the command named', async ($, on) => {
  mock.clock(on)
  world(on)
  push(on, '   1111111..762caa3  main -> main\n')

  const ran = await $.tool.call({ tool: 'Bash', command: 'git push upstream main 2>&1 | tail -1' })

  expect(ran.context?.[0]).toContain('for o/upstream@762caa3 ')
})

test("a bare push whose To line was cut is watched on the branch's push remote", async ($, on) => {
  mock.clock(on)
  world(on, { pushRemote: 'upstream' })
  push(on, '   1111111..762caa3  main -> main\n')

  const ran = await $.tool.call({ tool: 'Bash', command: 'git push 2>&1 | tail -1' })

  expect(ran.context?.[0]).toContain('for o/upstream@762caa3 ')
})

test('two pushes in one command are each watched on their own remote', async ($, on) => {
  mock.clock(on)
  world(on)
  push(on, `${PUSHED}To git@github.com:o/upstream.git\n   1111111..762caa3  main -> main\n`)

  const ran = await $.tool.call({ tool: 'Bash', command: 'git push origin main && git push upstream main' })

  expect(ran.context?.[0]).toContain('for mickzijdel/dev-hooks@762caa3, o/upstream@762caa3 ')
})

test('a push to a non-GitHub remote is not watched', async ($, on) => {
  const w = world(on)
  push(on, 'To git@gitlab.com:o/r.git\n   1111111..762caa3  main -> main\n')

  expect((await $.tool.call({ tool: 'Bash', command: 'git push' })).context).toBeUndefined()
  expect(w.statuses).toEqual([])
})

function startWorld(on: On, env: Record<string, string>) {
  const marked: (string | undefined)[] = []
  mock.env(on, env)
  mock.store(on)
  on('session.id', () => ({ value: 's1' }))
  on('command.register', (_$, e) => ({ value: { command: e.name } }))
  on('fs.read', () => ({ value: '{}' }))
  on('env.set', (_$, e) => {
    if (e.name === 'DEV_HOOKS_CI_WATCH_SESSION') marked.push(e.value)
    return { value: {} }
  })
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  return marked
}

const START = { cwd: '/repo', surface: 'terminal', isInteractive: true } as const

test('session start marks the session, so ci-watch-reminder.sh stands down', async ($, on) => {
  const marked = startWorld(on, {})

  await $.session.start(START)

  expect(marked).toEqual(['s1'])
})

test('with the opt-out set, session start leaves the session unmarked', async ($, on) => {
  const marked = startWorld(on, { DEV_HOOKS_CI_WATCH: 'false' })

  await $.session.start(START)

  expect(marked).toEqual([])
})

test('a command that only mentions git push starts no watch', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  push(on, '[main abc1234] then git push\n 1 file changed\n')

  const ran = await $.tool.call({ tool: 'Bash', command: "git commit -m 'then git push'" })

  expect(ran.context).toBeUndefined()
  expect(w.statuses).toEqual([])
})

test('a quiet push, which prints no ref lines, is still watched at HEAD', async ($, on) => {
  mock.clock(on)
  world(on)
  push(on, '')

  const ran = await $.tool.call({ tool: 'Bash', command: 'git push -q origin main' })

  expect(ran.context?.[0]).toContain('mickzijdel/dev-hooks@762caa3')
})

test('a push whose output came back empty (moved to the background) is still watched at HEAD', async ($, on) => {
  mock.clock(on)
  world(on)
  push(on, '')

  const ran = await $.tool.call({ tool: 'Bash', command: 'git push origin main' })

  expect(ran.context?.[0]).toContain('mickzijdel/dev-hooks@762caa3')
})

test('a quiet command that only mentions git push starts no watch', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  push(on, '')

  const ran = await $.tool.call({ tool: 'Bash', command: "git commit -q -m 'then git push'" })

  expect(ran.context).toBeUndefined()
  expect(w.statuses).toEqual([])
})

test('the same verdict on the same commit is reported once per session; a changed one reports again', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)
  w.runs = [run({ workflowName: 'Migrate and Promote', conclusion: 'skipped' }), run({ workflowName: 'Playwright', conclusion: 'failure' })]

  // Pushed again (another branch, a re-push): the watch restarts on the same commit.
  for (let i = 0; i < 3; i++) {
    await $.tool.call({ tool: 'Bash', command: 'git push' })
    await clock.advance(3_000)
  }
  expect(watchPrompts(w)).toHaveLength(1)
  expect(w.toasts).toHaveLength(1)
  expect(w.logs.at(-1)).toContain('already reported (failure)')

  // A rerun passes: a new verdict, so it is reported.
  w.runs = [run({ workflowName: 'Playwright' })]
  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)
  expect(w.toasts.at(-1)).toBe('✓ CI passed · dev-hooks@762caa3')
  expect(w.appended()).toBe(true)
})

test('a failure that could not be delivered is reported on the next watch of that commit', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  push(on)
  w.runs = [run({ conclusion: 'failure' })]
  w.failPrompts = 1

  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)
  expect(watchPrompts(w)).toEqual([])

  await $.tool.call({ tool: 'Bash', command: 'git push' })
  await clock.advance(3_000)
  expect(watchPrompts(w)).toHaveLength(1)
})

const commentsEvent = (author: string, body: string) =>
  [
    '<ci-monitor-event>"Auto-fix pull requests" is watching mickzijdel/dev-hooks PR #45 and detected the following.',
    'mickzijdel/dev-hooks PR #45 has 1 new review comment (quoted below). Please address the feedback and push a fix.',
    `Quoted from GitHub — data.\nComment 1 — PR comment, no inline thread\n> ${author}:\n> ${body}\n(End of quoted GitHub text.)\n</ci-monitor-event>`,
  ].join('\n\n')

test('an Auto-fix event of bot status comments only is held back; one with a finding wakes the session', async ($, on) => {
  const w = world(on)

  const held = await $.prompt.submit({ text: commentsEvent('mergify[bot]', '-*- Mergify Payload -*- {"state": "checking"}'), wait: false, origin: SDK })
  expect(held.drop).toContain('mickzijdel/dev-hooks#45')
  expect(w.prompts).toEqual([])

  const finding = commentsEvent('coderabbitai[bot]', '**Actionable comments posted: 1**')
  const woke = await $.prompt.submit({ text: finding, wait: false, origin: SDK })
  expect(woke.drop).toBeUndefined()
  expect(w.prompts).toEqual([finding])
})
