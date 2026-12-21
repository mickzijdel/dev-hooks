// dev-hooks' function-hook module (Claude Code mods, 2.1.287+). Command hooks stay in
// hooks.json; this file holds what only a mod can do, such as drawing UI.
//
// /context-bar: the context window as a stacked bar above the prompt, one color per
// /context category, refreshed after every turn from the local (API-free) estimate.
//
// Session facts: what this session did, recorded as it happens rather than rebuilt
// from git and the transcript at Stop — skills expanded (main loop and subagents),
// subagents dispatched, files edited per repo with net growth, and the Stop verdict
// the command hooks returned. The Stop orchestration below hands it to the Stop hooks.
//
// Stop orchestration: the module runs dev-hooks' own Stop command hooks itself and
// returns their reasons as one block. Its classic.Stop hook marks the session with
// DEV_HOOKS_MOD_SESSION, which makes the copies Claude Code runs directly stand down
// (reminder_stop_init), and runs its own copies with DEV_HOOKS_ORCHESTRATED set. Where
// that hook doesn't run (an older Claude Code, mods off, a plugin above that sends the
// event past it) nothing is marked and the command hooks run as before.
//
// Stop-nudge outcomes: each reason the orchestration returns is resolved at the next
// Stop as acted on or not (nudge-outcomes.ts), shown by /session-facts nudges.
//
// CI watch: after a git push the module follows that push's GitHub Actions runs and
// tells the person and Claude how they ended (the block marked below).
import type { EngineInterface, Register, ToolCallEnvelope } from 'claude-code'

import type { BackgroundItem, Facts, Nudge, NudgeRecord, Segment, Snapshot, StatusPaneState, TurnRecord } from '../types'
import {
  AUTO_FIX_GRACE_MS,
  autoFixEvent,
  autoFixKey,
  botNoiseEvent,
  ciNote,
  ciStatusLine,
  ciToast,
  ciVerdict,
  gitDir,
  githubRepo,
  isDryRun,
  isGitPush,
  isQuietPush,
  runsGitPush,
  parseHeadPrs,
  parsePushOutput,
  parseRuns,
  pushDir,
  pushRepositories,
  REPORTED_KEEP,
  reportKey,
  RUN_FIELDS,
  watchingNote,
} from './ci-watch'
import type { PushSection, Run, Watch } from './ci-watch'
import {
  exportedRecords,
  formatNudgeStats,
  hookName,
  isProbeSession,
  mergeNudgeLog,
  newNudge,
  NUDGE_LOG_KEY,
  nudgeExport,
  resolvePending,
  SKILL_QUEUE_WRITE_RE,
  toRecord,
} from './nudge-outcomes'
import {
  answerFacts,
  briefStatus,
  clockTime,
  drawable,
  EMPTY_PANE_STATE,
  findBrief,
  isStatusFile,
  keepTurns,
  noReportTurn,
  paneView,
  parseCommits,
  parseEndReport,
  plain,
  sinceLabel,
  summaryFrom,
  typedFrom,
} from './status-pane'
import { PATH_HEADING, parsePath, position, STATE_HEADING, withoutSection, withoutWaiting, type Step } from './brief'

const isShown = { plugin: 'dev-hooks', key: 'contextBarShown' } as const
const snapshot = { plugin: 'dev-hooks', key: 'contextBarSnapshot' } as const

const formatTokens = (n: number) =>
  n >= 1000 ? `${(n / 1000).toFixed(n >= 100_000 ? 0 : 1)}k` : `${n}`

// Largest-remainder split, so the cells always add up to the bar's width
// and any category with tokens gets at least the cell its share earns.
export const allocate = (segments: Segment[], width: number): number[] => {
  const total = segments.reduce((sum, s) => sum + s.tokens, 0)
  if (total === 0 || width <= 0) return segments.map(() => 0)
  const exact = segments.map(s => (s.tokens / total) * width)
  const cells = exact.map(Math.floor)
  let left = width - cells.reduce((sum, c) => sum + c, 0)
  const byRemainder = exact
    .map((x, i) => ({ i, rest: x - Math.floor(x) }))
    .sort((a, b) => b.rest - a.rest)
  for (const { i } of byRemainder) {
    if (left-- <= 0) break
    cells[i] = (cells[i] ?? 0) + 1
  }
  return cells
}

async function refresh($: EngineInterface) {
  const { context } = await $.session.usage({ breakdown: 'summary' })
  const b = context.breakdown
  if (!b) return
  const next: Snapshot = {
    segments: b.categories
      .filter(c => c.kind !== 'deferred' && c.tokens > 0)
      .map(c => ({ name: c.name, tokens: c.tokens, color: c.color, kind: c.kind as Segment['kind'] })),
    totalTokens: b.totalTokens,
    maxTokens: b.rawMaxTokens,
    percentage: b.percentage,
  }
  await $.state.set(snapshot, next)
}

type Patch = { lines: string[] }[]

// Net growth: a replaced line is a -/+ pair, not growth. A created file's
// patch is empty, so count its content instead.
export const netAdded = (patch: Patch | undefined, created: string | undefined): number => {
  const lines = (patch ?? []).flatMap(hunk => hunk.lines)
  if (lines.length === 0 && created !== undefined) {
    return created === '' ? 0 : created.replace(/\n$/, '').split('\n').length
  }
  return lines.filter(l => l.startsWith('+')).length - lines.filter(l => l.startsWith('-')).length
}

const FACTS_TTL_MS = 30 * 86_400_000
const emptyFacts = (): Facts => ({ updatedAt: 0, skills: [], agents: [], repos: [], stops: [] })

// $.store, not $.state: facts must survive a reboot or a resumed session.
async function loadFacts($: EngineInterface, sessionId?: string): Promise<Facts> {
  const id = sessionId ?? (await $.session.id())
  return ((await $.store.get(`facts:${id}`)) as Facts | undefined) ?? emptyFacts()
}

// The store has no compare-and-set and tool calls run in parallel, so every
// read-modify-write goes through one queue.
let factsQueue: Promise<unknown> = Promise.resolve()

function changeFacts($: EngineInterface, fn: (f: Facts) => Facts, sessionId?: string): Promise<Facts> {
  const run = factsQueue.then(async () => {
    const id = sessionId ?? (await $.session.id())
    const next = { ...fn(await loadFacts($, id)), updatedAt: Date.now() }
    await $.store.set(`facts:${id}`, next)
    return next
  })
  factsQueue = run.catch(() => undefined)
  return run
}

// Returns the facts kept, by session id.
async function pruneFacts($: EngineInterface): Promise<Map<string, Facts>> {
  const cutoff = Date.now() - FACTS_TTL_MS
  const kept = new Map<string, Facts>()
  for (const key of await $.store.keys()) {
    if (!key.startsWith('facts:')) continue
    const f = (await $.store.get(key)) as Facts | undefined
    if (!f || f.updatedAt < cutoff) await $.store.delete(key)
    else kept.set(key.slice('facts:'.length), f)
  }
  return kept
}

export const ago = (at: number, now: number): string => {
  const mins = Math.floor((now - at) / 60_000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  if (mins < 24 * 60) return `${Math.floor(mins / 60)}h${mins % 60 ? `${mins % 60}m` : ''} ago`
  return `${Math.floor(mins / (24 * 60))}d ago`
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

// This session's Stop nudges, shown only once one fired.
const nudgeSection = (nudges: Nudge[], when: (at: number) => string): string[] =>
  nudges.length === 0
    ? []
    : [
        '',
        `Stop nudges (${nudges.length})`,
        ...nudges.map(n => `  ${when(n.at)} ${n.hook} · ${n.outcome ? `${n.outcome} (${n.evidence})` : 'pending'}`),
      ]

// Plain text: command output is shown as-is, not rendered as markdown.
export const formatFacts = (f: Facts, now: number, home: string): string => {
  const tilde = (path: string) => (home && path.startsWith(`${home}/`) ? `~${path.slice(home.length)}` : path)
  const when = (at: number) => ago(at, now).padEnd(8)
  // "Title: none" when empty; otherwise the heading (with its count) and the rows.
  const section = (title: string, count: string, rows: string[]) =>
    rows.length === 0 ? [`${title}: none`] : [`${title}${count}`, ...rows, '']

  const repos = [...f.repos].sort((a, b) => Number(a.root === null) - Number(b.root === null))
  const edits = repos.flatMap(r => {
    const where = r.root === null ? 'outside any repo' : tilde(r.root)
    const inRepo = (file: string) => r.root !== null && file.startsWith(`${r.root}/`)
    const bySub = r.bySubagent > 0 ? ` · ${plural(r.bySubagent, 'edit')} by subagents` : ''
    return [
      `  ${where} · ${r.added >= 0 ? '+' : ''}${r.added} lines · ${plural(r.files.length, 'file')}${bySub}`,
      ...r.files.map(file => `    ${inRepo(file) ? file.slice((r.root ?? '').length + 1) : tilde(file)}`),
    ]
  })
  const blocked = f.stops.filter(s => s.block !== null)
  // A merged block is its reasons joined by blank lines, then the footer: one line for each.
  const reasons = (block: string) =>
    block
      .replace(END_REPORT_FOOTER, '')
      .split(/\n\s*\n/)
      .map(part => part.trim().split('\n')[0] ?? '')
      .filter(Boolean)

  const lines = [
    f.updatedAt ? `Session facts · updated ${ago(f.updatedAt, now)}` : 'Session facts · nothing recorded yet',
    '',
    ...section('Skills', ` (${f.skills.length})`, f.skills.map(s => `  ${when(s.at)} ${s.skill}`)),
    ...section(
      'Subagents',
      ` (${f.agents.length})`,
      f.agents.map(a => `  ${when(a.at)} ${a.subagentType} · ${a.description}`),
    ),
    ...section('Edits via Edit/Write (Bash-made edits are not tracked)', '', edits),
    ...(f.stops.length === 0
      ? ['Stops: none']
      : [
          `Stops (${f.stops.length}, ${blocked.length || 'none'} blocked)`,
          ...blocked.flatMap(s =>
            reasons(s.block ?? '').map((r, i) => `  ${i === 0 ? when(s.at) : ' '.repeat(8)} ${r}`),
          ),
        ]),
    ...nudgeSection(f.nudges ?? [], when),
  ]
  if (lines[lines.length - 1] !== '') lines.push('')
  return [
    ...lines,
    '/session-facts json prints the raw record; /session-facts nudges, Stop-nudge outcomes across sessions.',
  ].join('\n')
}

const repoRoots = new Map<string, string | null>()

async function repoRoot($: EngineInterface, file: string): Promise<string | null> {
  const dir = file.slice(0, file.lastIndexOf('/')) || '/'
  const known = repoRoots.get(dir)
  if (known !== undefined) return known
  const run = await $.process.run(['git', '-C', dir, 'rev-parse', '--show-toplevel'])
  const root = run.exitCode === 0 ? run.stdout.trim() : null
  repoRoots.set(dir, root)
  return root
}

export type StopHook = { command: string; timeoutMs: number }

// Claude Code's default for a command hook with no `timeout`, in seconds.
const DEFAULT_HOOK_TIMEOUT_S = 600

type HookEntry = { type?: string; command?: string; timeout?: number }

export const stopHooks = (config: unknown): StopHook[] => {
  const groups = (config as { hooks?: { Stop?: { hooks?: HookEntry[] }[] } } | null)?.hooks?.Stop ?? []
  return groups
    .flatMap(group => group.hooks ?? [])
    .filter((h): h is HookEntry & { command: string } => h.type === 'command' && typeof h.command === 'string')
    .map(h => ({ command: h.command, timeoutMs: (h.timeout ?? DEFAULT_HOOK_TIMEOUT_S) * 1000 }))
}

// A command hook's Stop answer, read as Claude Code reads it: exit 2 blocks with
// stderr as the reason; exit 0 blocks only with a decision:block JSON answer.
// verify-work.sh's stderr (exit 0, which Claude Code ignores) when it stood down at its
// block cap with the failure still standing.
export const STOP_CAPPED_MARK = 'dev-hooks: block cap reached'

type StopRun = { exitCode: number; stdout: string; stderr: string }

export const stopCapped = (run: StopRun): boolean => run.exitCode === 0 && run.stderr.includes(STOP_CAPPED_MARK)

export const stopReason = (run: StopRun): string | null => {
  if (run.exitCode === 2) return run.stderr.trim() || null
  if (run.exitCode !== 0) return null
  try {
    const out = JSON.parse(run.stdout) as { decision?: unknown; reason?: unknown }
    return out.decision === 'block' && typeof out.reason === 'string' && out.reason.trim() ? out.reason : null
  } catch {
    return null
  }
}

// reminder-common.sh's REMINDER_END_REPORT_FOOTER, which the orchestrated hooks leave to the
// merged block; pinned by test_end_report_footers_match.
export const END_REPORT_FOOTER =
  'Whatever the above asks, do it without narrating it. If doing it changed the state, update the session brief (State now, Path, Waiting on Mick) and reply with a closing message in plain prose, written for someone who reads only that message: what is different now, and each action still waiting on the person, one line each; no fixed labels, and no Status, Assumed or Not checked lists. Report that work only as what it changed, what it found that needs the person, or what it left undone: never a clean result, an ask that did not apply, a hook name, why a hook fired, or that it misfired. If doing it changed nothing, reply with one line saying so.'

// A footer the writing plugin's Stop hook gave `below` moves to the end, once.
export const mergeBlocks = (below: string | undefined, reasons: string[], footer = true): string | undefined => {
  if (reasons.length === 0) return below
  const parts = [...(below ? [below.replace(END_REPORT_FOOTER, '').trim()] : []), ...reasons].filter(Boolean)
  return [...parts, ...(footer ? [END_REPORT_FOOTER] : [])].join('\n\n')
}

// A `claude -p` or Agent SDK run, or a nested one (which keeps the entrypoint of the session
// that started it): nobody reads its closing message (reminder_is_headless).
const isHeadless = async ($: EngineInterface) =>
  ((await $.env.get('CLAUDE_CODE_ENTRYPOINT')) ?? '').startsWith('sdk-') ||
  (await $.env.get('CLAUDE_CODE_CHILD_SESSION')) !== undefined

async function ownStopHooks($: EngineInterface): Promise<StopHook[]> {
  return stopHooks(JSON.parse(await $.fs.read(`${$.plugin.root}/hooks/hooks.json`)))
}

// A failed orchestration is remembered against this plugin version, so a broken
// release doesn't cost every new session its first Stop; a new version tries again.
const ORCHESTRATION_FAILED = 'stopOrchestrationFailed'

async function pluginVersion($: EngineInterface): Promise<string> {
  const manifest = JSON.parse(await $.fs.read(`${$.plugin.root}/.claude-plugin/plugin.json`)) as { version?: string }
  return manifest.version ?? 'unknown'
}

// Takes this session's Stop hooks over by marking it, once their config reads cleanly
// and not on a version whose orchestration already failed. False leaves the session
// unmarked, so the command hooks keep running directly.
async function markStopTakenOver($: EngineInterface, sessionId: string): Promise<boolean> {
  const willing = !stopHandedBack.has(sessionId) && (await stopTakeoverAllowed($).catch(() => false))
  if (willing && (await $.env.set('DEV_HOOKS_MOD_SESSION', sessionId).then(() => true, () => false))) return true
  // A mark left by an earlier Stop would silence the direct runs with nothing orchestrating.
  const marked = await $.env.get('DEV_HOOKS_MOD_SESSION').catch(() => undefined)
  if (marked === sessionId) await $.env.set('DEV_HOOKS_MOD_SESSION', undefined).catch(() => undefined)
  return false
}

// The mark is proof for one Stop, not for the session: each main-loop turn starts
// unmarked, so a Stop sent past the module finds the command hooks running. Also clears
// the mark an older version made at session start.
async function clearStopMark($: EngineInterface) {
  if ((await $.env.get('DEV_HOOKS_MOD_SESSION')) === (await $.session.id())) {
    await $.env.set('DEV_HOOKS_MOD_SESSION', undefined)
  }
}

async function stopTakeoverAllowed($: EngineInterface): Promise<boolean> {
  const failedOn = await $.store.get(ORCHESTRATION_FAILED)
  return (await ownStopHooks($)).length > 0 && failedOn !== (await pluginVersion($))
}

// Sessions whose orchestration failed: Stop stays with their command hooks even if the
// failure never reached the store.
const stopHandedBack = new Set<string>()

// Runs dev-hooks' Stop commands as Claude Code would and merges their reasons after
// `below` (any block from hooks beneath the module).
async function orchestrateStop(
  $: EngineInterface,
  e: StopInput,
  below: string | undefined,
): Promise<string | undefined> {
  const stdin = JSON.stringify(e)
  // The facts reach the shell hooks as a file (reminder_transcript_invoked reads it):
  // they see skills and agents run inside subagents, which the transcript doesn't.
  // Optional — without them the hooks fall back to the transcript.
  const factsFile = `${(await $.env.get('TMPDIR')) || '/tmp'}/dev-hooks-facts-${e.session_id}.json`
  const hasFacts = await $.fs
    .write(factsFile, JSON.stringify(await loadFacts($)))
    .then(() => true, () => false)
  const env = {
    CLAUDE_PLUGIN_ROOT: $.plugin.root,
    DEV_HOOKS_ORCHESTRATED: '1',
    ...(hasFacts ? { DEV_HOOKS_FACTS_FILE: factsFile } : {}),
  }
  const hooks = await ownStopHooks($)
  const runs = await Promise.all(
    hooks.map(hook =>
      $.process
        .run(['bash', '-c', hook.command], { cwd: e.cwd, stdin, env, timeoutMs: hook.timeoutMs })
        .then(
          run => ({ reason: stopReason(run), capped: stopCapped(run) }),
          () => ({ reason: null, capped: false }),
        ),
    ),
  )
  const block = mergeBlocks(
    below,
    runs.flatMap(r => (r.reason !== null ? [r.reason] : [])),
    !(await isHeadless($)),
  )
  const stop = { at: Date.now(), block: block ?? null }
  await changeFacts($, f => ({ ...f, stops: [...f.stops, stop].slice(-20) })).catch(() => undefined)
  const fired = hooks.flatMap((hook, i) => {
    const reason = runs[i]?.reason
    return reason ? [{ hook: hookName(hook.command), reason }] : []
  })
  const capped = hooks.flatMap((hook, i) => (runs[i]?.capped ? [hookName(hook.command)] : []))
  await trackNudges($, e, fired, capped).catch(() => undefined)
  return block
}

// ── Guard dialog ─────────────────────────────────────────────────────────────────
// When a guard asks (dangerous-command-guard.sh's `ask` modes, private-email-guard.sh), the
// mod puts the question to the person in Claude Code's own dialog: a PreToolUse `ask` is
// answered by the auto-mode classifier, the dialog is not. Allow only withdraws the guard's
// question — the normal permission flow still runs — and Deny refuses; a hard deny is never asked.
export const GUARD_PREFIX = 'dev-hooks guard — '

export const isGuardAsk = (ask: string | undefined): ask is string => !!ask && ask.startsWith(GUARD_PREFIX)

// The call as the dialog shows it: a Bash command as typed, any other tool by its name and
// where the call goes.
export const guardSubject = (e: ToolCallEnvelope): string => {
  if (e.tool === 'Bash') return e.command
  const { tool, tool_use_id: _id, ...args } = e as { tool: string; tool_use_id?: string } & Record<string, unknown>
  const target = args.url ?? args.query ?? args.file_path ?? args.notebook_path
  return `${tool} ${typeof target === 'string' ? target : JSON.stringify(args)}`
}

// The key a late Allow is kept under: the whole call, so a later call to the same file or
// service with other content is a new question.
export const guardKey = (e: ToolCallEnvelope): string => {
  if (e.tool === 'Bash') return e.command
  const { tool_use_id: _id, ...call } = e as { tool_use_id?: string } & Record<string, unknown>
  return JSON.stringify(call)
}

// private-email-guard.sh names every address it asks about after EMAIL_ASK_MARK and, when it
// can see every target of the call, ends with DEST_MARK and that destination (both pinned by
// test_email_ask_marker_matches_the_mod). The dialog then offers to allow those addresses to
// that destination for the rest of the session, kept in $.state; a later ask whose addresses
// are all allowed for its destination is not put to the person again. Keyed by destination so
// an address approved for one service can't then go to any other unasked; no destination, no
// session button.
export const EMAIL_ASK_MARK = 'Not on your allowed list (DEV_HOOKS_ALLOWED_EMAILS): '
export const DEST_MARK = 'Destination: '
export const SESSION_ALLOW = 'Allow for this session'
const EMAILS_ALLOWED = { plugin: 'dev-hooks', key: 'emailsAllowedTo' } as const

export const askedEmails = (ask: string): string[] => {
  const at = ask.indexOf(EMAIL_ASK_MARK)
  if (at < 0) return []
  const list = ask.slice(at + EMAIL_ASK_MARK.length).split('. ')[0] ?? ''
  return list.split(', ').map(address => address.trim().toLowerCase()).filter(Boolean)
}

// The first DEST_MARK after the address list is the hook's: nothing before it comes from the
// call, and taking the first keeps a marker inside a file path part of that one destination.
export const askedDestination = (ask: string): string | undefined => {
  const from = ask.indexOf(EMAIL_ASK_MARK)
  const at = from < 0 ? -1 : ask.indexOf(DEST_MARK, from)
  return at < 0 ? undefined : ask.slice(at + DEST_MARK.length).trim() || undefined
}

const COMMAND_SHOWN = 300

const waitLabel = (seconds: number) => (seconds % 60 === 0 ? `${seconds / 60} min` : `${seconds}s`)

export const guardQuestion = (ask: string, command: string, seconds = 0, sessionTo?: string): string => {
  const reason = ask.slice(GUARD_PREFIX.length).replace(/^please confirm:\s*/i, '')
  const shown = command.length > COMMAND_SHOWN ? `${command.slice(0, COMMAND_SHOWN)}…` : command
  const session = sessionTo
    ? `\n\n"${SESSION_ALLOW}" stops asking about these addresses going to ${sessionTo}, until this session ends.`
    : ''
  const wait = seconds > 0 ? `\n\n(No answer within ${waitLabel(seconds)} refuses it.)` : ''
  return `${reason}\n\nCommand: ${shown}${session}${wait}\n\nLet it run?`
}

// An unanswered dialog refuses after this long, and tells Claude the safer route instead of
// leaving it stuck. DEV_HOOKS_GUARD_DIALOG_TIMEOUT (seconds; 0 waits forever) set in front of
// the command itself wins — Claude may pick a longer wait, since a timeout only ever refuses —
// then the session's setting, then this default.
const DEFAULT_GUARD_TIMEOUT_S = 120

const COMMAND_TIMEOUT_RE =
  /(?:^|[;&|]\s*)(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*DEV_HOOKS_GUARD_DIALOG_TIMEOUT=(['"]?)(\d+)\1(?=\s)/

export const commandTimeout = (command: string): number | undefined => {
  const match = COMMAND_TIMEOUT_RE.exec(command)
  return match ? Number(match[2]) : undefined
}

export const guardTimeoutReason = (ask: string, seconds: number): string => {
  const base =
    `No answer in the dev-hooks guard dialog within ${seconds}s, so this command did not run.` +
    ' (If the person may need longer, put DEV_HOOKS_GUARD_DIALOG_TIMEOUT=<seconds> in front of the command; 0 waits indefinitely.)'
  return /the `[^`]+` branch directly/.test(ask)
    ? `${base} Make this change on a separate branch in a git worktree instead (branch off the current HEAD), not directly on the main branch.`
    : `${base} Ask the person in the chat before trying again, or find a route that doesn't need this command.`
}

// A dialog can't be closed from the mod, so one that timed out stays on screen. The mod
// remembers it (question text -> note) and its render hook redraws it as a note: what was
// asked, what Claude was told instead, and options that just close it.
const GUARD_TIMED_OUT = { plugin: 'dev-hooks', key: 'guardTimedOut' } as const
const TIMED_OUT_KEPT = 20

export const timedOutNote = (command: string, seconds: number, toldClaude: string): string => {
  const shown = command.length > COMMAND_SHOWN ? `${command.slice(0, COMMAND_SHOWN)}…` : command
  return (
    `⏱ This guard question timed out after ${waitLabel(seconds)} and no longer does anything.` +
    `\n\nIt asked about: ${shown}\n\nClaude was told: ${toldClaude}\n\nEither option just closes this.`
  )
}

// The dialog outlives its timeout (VS Code doesn't draw it through the render hook above), and
// the person may still answer it. That late answer reaches Claude as a prompt; a late Allow
// also lets that exact command through once, for a while, without asking again.
const LATE_ALLOW_MS = 10 * 60_000
const lateAllowed = new Map<string, number>()

export const lateAnswerNote = (command: string, answer: string): string => {
  const head = `[dev-hooks guard] The person answered the guard question about \`${command}\` after it had timed out:`
  if (answer === 'Allow')
    return `${head} Allow. If you still want it, run that exact command again — it will go through once without asking (for the next 10 minutes).`
  if (answer === SESSION_ALLOW)
    return `${head} ${SESSION_ALLOW}. If you still want it, run it again — those email addresses no longer ask when sent to the same place in this session.`
  if (answer === 'Deny') return `${head} Deny. Don't run it.`
  return `${head} "${answer}"`
}

// From session.start: whether a person is there to answer the dialog.
let isInteractive = false

async function guardTimeoutSeconds($: EngineInterface, command: string): Promise<number> {
  const own = commandTimeout(command)
  if (own !== undefined) return own
  const raw = await $.env.get('DEV_HOOKS_GUARD_DIALOG_TIMEOUT').catch(() => undefined)
  const seconds = Number(raw)
  return raw !== undefined && raw.trim() !== '' && Number.isFinite(seconds) && seconds >= 0
    ? seconds
    : DEFAULT_GUARD_TIMEOUT_S
}

// ── Stop-nudge outcomes ─────────────────────────────────────────────────────────
// Each reason the orchestration returns is a nudge in this session's facts; the next
// Stop resolves the pending ones as acted/ignored/declined/unknown (nudge-outcomes.ts
// holds the remedy per hook), and the resolved ones go to a cross-session log in the
// store (`nudgeOutcomes`), exported for the automation review.

type StopInput = { session_id: string; cwd: string; last_assistant_message?: string }

// A session idle this long with a nudge still pending never reached another Stop or a
// clean session end (killed, crashed): resolve it from its facts at the next start.
const NUDGE_SWEEP_IDLE_MS = 6 * 3_600_000

async function trackNudges(
  $: EngineInterface,
  e: StopInput,
  fired: { hook: string; reason: string }[],
  capped: string[],
) {
  // A probe never adds a nudge, so session end and the sweep have none to log either.
  const home = (await $.env.get('HOME')) ?? ''
  const probe = await $.env.get('DEV_HOOKS_PROBE')
  const nested = await $.env.get('CLAUDE_CODE_CHILD_SESSION')
  if (isProbeSession({ session: e.session_id, cwd: e.cwd, home, probe, nested })) return
  const now = Date.now()
  let resolved: Nudge[] = []
  await changeFacts($, f => {
    const ev = { facts: f, refired: fired.map(x => x.hook), capped, lastMessage: e.last_assistant_message, atStop: true }
    const r = resolvePending(f, ev, now)
    resolved = r.resolved
    if (fired.length === 0) return r.facts
    const added = fired.map(x => newNudge(x.hook, x.reason, now))
    return { ...r.facts, nudges: [...(r.facts.nudges ?? []), ...added].slice(-100) }
  })
  await logNudges($, resolved.map(n => toRecord(e.session_id, n)))
}

// The session is ending: whatever is still pending gets no further Stop.
async function closeNudges($: EngineInterface, sessionId: string) {
  if (!((await loadFacts($, sessionId)).nudges ?? []).some(n => n.outcome === undefined)) return
  let resolved: Nudge[] = []
  await changeFacts(
    $,
    f => {
      const r = resolvePending(f, { facts: f, refired: [], atStop: false }, Date.now())
      resolved = r.resolved
      return r.facts
    },
    sessionId,
  )
  await logNudges($, resolved.map(n => toRecord(sessionId, n)))
}

// At session start: resolve abandoned sessions' pending nudges, and re-add every resolved
// nudge the kept facts hold, repairing a log write another process raced.
async function sweepNudges($: EngineInterface, kept: Map<string, Facts>, current: string) {
  const now = Date.now()
  const records: NudgeRecord[] = []
  for (const [id, f] of kept) {
    let facts = f
    const pending = (f.nudges ?? []).some(n => n.outcome === undefined)
    if (id !== current && pending && f.updatedAt < now - NUDGE_SWEEP_IDLE_MS) {
      facts = resolvePending(f, { facts: f, refired: [], atStop: false }, now).facts
      await $.store.set(`facts:${id}`, facts)
    }
    for (const n of facts.nudges ?? []) if (n.outcome !== undefined) records.push(toRecord(id, n))
  }
  await logNudges($, records)
}

async function loadNudgeLog($: EngineInterface): Promise<NudgeRecord[]> {
  return ((await $.store.get(NUDGE_LOG_KEY)) as NudgeRecord[] | undefined) ?? []
}

async function logNudges($: EngineInterface, records: NudgeRecord[]) {
  if (records.length === 0) return
  const now = Date.now()
  const log = mergeNudgeLog(await loadNudgeLog($), records, now)
  await $.store.set(NUDGE_LOG_KEY, log)
  // Beside the prompt log and hook-fires.jsonl; only where that directory already exists.
  const dir = `${(await $.env.get('HOME')) ?? ''}/.claude/automation-review`
  if (await $.fs.exists(dir)) {
    const file = `${dir}/stop-nudges.json`
    const held = (await $.fs.exists(file)) ? exportedRecords(await $.fs.read(file)) : []
    await $.fs.write(file, `${JSON.stringify(nudgeExport(mergeNudgeLog(held, log, now), now))}\n`)
  }
}

// ── CI watch ────────────────────────────────────────────────────────────────────────
// After a successful `git push` the module watches that push's GitHub Actions runs:
// progress in the status line, a toast when they end, and the outcome handed to Claude
// (a pass as a conversation note, a failure as a prompt that wakes the session, or, with
// the desktop app's Auto-fix on, as a note first and a prompt only if Auto-fix stays silent). It
// marks the session with DEV_HOOKS_CI_WATCH_SESSION so ci-watch-reminder.sh stands down;
// DEV_HOOKS_CI_WATCH=false turns both off. Watches live in module variables: a reload
// of the module drops them.
const CI_FIRST_POLL_MS = 3_000
const CI_APPEAR_MS = 120_000
const CI_RETRY_MS = 5_000
const CI_POLL_MS = 15_000
const CI_GIVE_UP_MS = 90 * 60_000

const ciWatches = new Map<string, Watch & { startedAt: number }>()

async function ciOptedOut($: EngineInterface): Promise<boolean> {
  return (await $.env.get('DEV_HOOKS_CI_WATCH')) === 'false'
}

async function claimCiWatch($: EngineInterface) {
  if (!(await ciOptedOut($))) await $.env.set('DEV_HOOKS_CI_WATCH_SESSION', await $.session.id())
}

function showCiStatus($: EngineInterface) {
  $.ui.status(ciStatusLine([...ciWatches.values()]))
}

async function git($: EngineInterface, cwd: string, ...args: string[]): Promise<string | null> {
  const run = await $.process.run(['git', '-C', cwd, ...args]).catch(() => null)
  return run?.exitCode === 0 ? run.stdout.trim() : null
}

// Where a bare `git push` goes, as git picks it: branch.<name>.pushRemote, then
// remote.pushDefault, then the branch's upstream remote. Null when none is set (git
// then pushes to origin).
async function branchPushRemote($: EngineInterface, root: string): Promise<string | null> {
  const branches = await git($, root, 'for-each-ref', '--format=%(HEAD)%(push:remotename)', 'refs/heads')
  return branches?.split('\n').find(line => line.startsWith('*'))?.slice(1) || null
}

// The URLs the command pushed to: each remote a push names, or the branch's push remote
// for a bare push. Never just the fetch remote, which in a fork checkout is the fork.
async function commandRemotes($: EngineInterface, root: string, command: string): Promise<string[]> {
  const urls = await Promise.all(
    pushRepositories(command).map(async named => {
      const remote = named ?? (await branchPushRemote($, root))
      return remote ? git($, root, 'ls-remote', '--get-url', remote) : git($, root, 'ls-remote', '--get-url')
    }),
  )
  return [...new Set(urls.filter((u): u is string => u !== null))]
}

// The commits a push sent to GitHub and where it sent them, from its output. Refs whose
// `To` line was cut (`| tail -1`) go to the remotes the command names; a quiet push (`-q`)
// prints no ref lines, and a push moved to the background reaches this hook with no output
// at all, so both fall back to HEAD.
async function pushTargets($: EngineInterface, command: string, output: string): Promise<{ repo: string; sha: string }[]> {
  const root = await git($, pushDir(command, await $.session.cwd()), 'rev-parse', '--show-toplevel')
  if (root === null) return []
  const workflows = await $.fs.list(`${root}/.github/workflows`).catch(() => [])
  if (!workflows.some(w => /\.ya?ml$/.test(w.name))) return []

  const sections = parsePushOutput(output)
  // No ref lines: up to date, or no push ran at all (the command only mentioned one), unless
  // a quiet push or an empty result hid them.
  const hidden = isQuietPush(command) || (output.trim() === '' && runsGitPush(command))
  if (sections.length === 0 && (/Everything up-to-date/.test(output) || !hidden)) return []
  const parts: PushSection[] = sections.length > 0 ? sections : [{ refs: [] }]
  const targets = new Map<string, { repo: string; sha: string }>()
  for (const section of parts) {
    const urls = section.remote ? [section.remote] : await commandRemotes($, root, command)
    const repos = urls.map(githubRepo).filter((r): r is string => r !== null)
    const refs = section.refs.length > 0 ? section.refs.map(r => r.sha ?? r.src) : ['HEAD']
    const shas = await Promise.all(refs.map(ref => git($, root, 'rev-parse', `${ref}^{commit}`)))
    for (const repo of repos) for (const sha of shas) if (sha !== null) targets.set(`${repo}@${sha}`, { repo, sha })
  }
  return [...targets.values()]
}

// The desktop app's Auto-fix wakes the session for a CI failure on a PR it watches, so
// with Auto-fix on the watch only notes such a failure, then wakes the session itself if
// Auto-fix stays silent. What Auto-fix's <ci-monitor-event> prompts said, by when: a PR
// they named (`owner/repo#N`), or AUTO_FIX_ON for one that names none. Kept in $.state,
// so a reload or a resumed session still knows.
const AUTO_FIX = { plugin: 'dev-hooks', key: 'autoFixSeen' } as const

async function recordAutoFix($: EngineInterface, text: string, origin: string) {
  const said = autoFixEvent(text, origin)
  if (said === null) return
  const seen = (await $.state.get(AUTO_FIX)).value ?? {}
  await $.state.set(AUTO_FIX, { ...seen, [said]: await $.clock.now() })
}

// The open PR the commit heads, when Auto-fix is on in this session. Anything that fails
// on the way (the state, gh) reads as none, so the failure wakes the session as before.
async function autoFixPrOf($: EngineInterface, repo: string, sha: string): Promise<number | undefined> {
  try {
    const seen = (await $.state.get(AUTO_FIX)).value ?? {}
    if (Object.keys(seen).length === 0) return undefined
    const run = await $.process.run(['gh', 'api', `repos/${repo}/commits/${sha}/pulls`], { timeoutMs: 30_000 })
    if (run.exitCode !== 0) return undefined
    return parseHeadPrs(run.stdout, sha).find(pr => seen[autoFixKey(repo, pr)] !== AUTO_FIX_SILENT)
  } catch {
    return undefined
  }
}

// Stored for a PR that Auto-fix stayed silent on: its failures wake the session at once
// until an Auto-fix event names it again (which stores that event's time over this).
const AUTO_FIX_SILENT = -1

// AUTO_FIX_GRACE_MS after a failure was only noted: if no Auto-fix event has named the PR
// since the push (Auto-fix is off for it, or was turned off), the watch sends the failure
// as a prompt after all and marks the PR silent. Any event naming the PR counts, whatever
// it reports: it shows Auto-fix still watches the PR, and only repo and number are read.
async function wakeIfAutoFixSilent($: EngineInterface, w: Watch & { startedAt: number }, pr: number, runs: Run[]) {
  try {
    const seen = (await $.state.get(AUTO_FIX)).value ?? {}
    const key = autoFixKey(w.repo, pr)
    if ((seen[key] ?? AUTO_FIX_SILENT) > w.startedAt) return
    await $.state.set(AUTO_FIX, { ...seen, [key]: AUTO_FIX_SILENT })
  } catch {
    // Unreadable state: wake the session rather than lose the failure.
  }
  await $.prompt.submit({ text: ciNote(w.repo, w.sha, 'failure', runs, undefined, { pr, late: true }) }).catch(err => {
    $.ui.log(`dev-hooks: CI watch could not report ${w.repo}@${w.sha}: ${String(err)}`)
  })
}

// What this session last reported per `repo@sha` (reportKey), in $.state so a reload or a
// resumed session still knows. A later push can watch the same commit again (a re-push, a
// push of the same commit to another branch); its report is skipped unless it changed.
// Recorded only once the report was delivered; writes go one at a time, since watches of
// different commits can end together. Unreadable state reports rather than lose a verdict.
const CI_REPORTED = { plugin: 'dev-hooks', key: 'ciReported' } as const
let ciReportedQueue: Promise<unknown> = Promise.resolve()

async function reportedBefore($: EngineInterface, key: string, report: string): Promise<boolean> {
  try {
    return ((await $.state.get(CI_REPORTED)).value ?? {})[key] === report
  } catch {
    return false
  }
}

function markReported($: EngineInterface, key: string, report: string): Promise<unknown> {
  ciReportedQueue = ciReportedQueue
    .then(async () => {
      const seen = (await $.state.get(CI_REPORTED)).value ?? {}
      const kept = Object.entries(seen)
        .filter(([k]) => k !== key)
        .slice(-(REPORTED_KEEP - 1))
      await $.state.set(CI_REPORTED, { ...Object.fromEntries(kept), [key]: report })
    })
    .catch(err => $.ui.log(`dev-hooks: CI watch could not record its report of ${key}: ${String(err)}`))
  return ciReportedQueue
}

async function startCiWatch($: EngineInterface, target: { repo: string; sha: string }) {
  const key = `${target.repo}@${target.sha}`
  if (ciWatches.has(key)) return
  ciWatches.set(key, { ...target, done: 0, total: 0, startedAt: await $.clock.now() })
  showCiStatus($)
  $.clock.after(CI_FIRST_POLL_MS, () => void pollCi($, key))
}

async function pollCi($: EngineInterface, key: string) {
  const w = ciWatches.get(key)
  if (!w) return
  try {
    let runs: Run[] = []
    let error: string | undefined
    try {
      const argv = ['gh', 'run', 'list', '--repo', w.repo, '--commit', w.sha, '--json', RUN_FIELDS, '--limit', '50']
      const run = await $.process.run(argv, { timeoutMs: 30_000 })
      if (run.exitCode === 0) runs = parseRuns(run.stdout)
      else error = run.stderr.trim().split('\n')[0] || `gh exited ${run.exitCode}`
    } catch (err) {
      error = String(err)
    }
    const { verdict, runs: mine } = ciVerdict(runs, w.sha)
    const elapsed = (await $.clock.now()) - w.startedAt
    if (verdict === 'pending' ? elapsed < CI_GIVE_UP_MS : verdict === 'none' && elapsed < CI_APPEAR_MS) {
      w.done = mine.filter(r => r.status === 'completed').length
      w.total = mine.length
      showCiStatus($)
      $.clock.after(verdict === 'none' ? CI_RETRY_MS : CI_POLL_MS, () => void pollCi($, key))
      return
    }

    ciWatches.delete(key)
    showCiStatus($)
    const report = reportKey(verdict, mine, error)
    if (await reportedBefore($, key, report)) {
      $.ui.log(`dev-hooks: CI watch for ${key} ended as already reported (${verdict}); not reported again`)
      return
    }
    $.ui.toast(ciToast(w.repo, w.sha, verdict, mine), { timeoutMs: verdict === 'success' ? 8_000 : 20_000 })
    const pr = verdict === 'failure' ? await autoFixPrOf($, w.repo, w.sha) : undefined
    const note = ciNote(w.repo, w.sha, verdict, mine, error, pr === undefined ? undefined : { pr })
    // A failure needs Claude to act, so it starts a turn (once the session is idle),
    // unless Auto-fix is on and starts that turn itself; anything else is read with
    // Claude's next request without waking it.
    // The fallback is armed before the note, so a note that fails to append still gets its prompt.
    if (pr !== undefined) $.clock.after(AUTO_FIX_GRACE_MS, () => void wakeIfAutoFixSilent($, w, pr, mine))
    if (verdict === 'failure' && pr === undefined) await $.prompt.submit({ text: note })
    else await $.session.append({ message: { type: 'user', content: [{ type: 'text', text: note }] } })
    await markReported($, key, report)
  } catch (err) {
    ciWatches.delete(key)
    showCiStatus($)
    $.ui.log(`dev-hooks: CI watch for ${key} failed: ${String(err)}`)
  }
}
// ── end CI watch ────────────────────────────────────────────────────────────────────

// ── Session-status pane ───────────────────────────────────────────────────────────
// Records the session's turns, tool counts, commits and background work for the pane;
// what it shows is derived in status-pane.ts.
const PANE_STATE = { plugin: 'dev-hooks', key: 'statusPane' } as const
// Change the tag when StatusPaneState changes: a value stored under another is declined.
const PANE_SHAPE = 'status-pane-2'
const EDIT_TOOLS = new Set(['Edit', 'Write', 'MultiEdit', 'NotebookEdit'])

async function loadPane($: EngineInterface): Promise<StatusPaneState> {
  const stored = (await $.state.get(PANE_STATE)).value
  return stored?.shape === PANE_SHAPE ? stored.value : EMPTY_PANE_STATE(await $.clock.now())
}

// Tool calls run in parallel and $.state has no compare-and-set: one queue, as for facts.
let paneQueue: Promise<unknown> = Promise.resolve()

function changePane($: EngineInterface, fn: (s: StatusPaneState, now: number) => StatusPaneState): Promise<void> {
  const run = paneQueue.then(async () => {
    const now = await $.clock.now()
    const next = { ...fn(await loadPane($), now), updatedAt: now }
    await $.state.set(PANE_STATE, { shape: PANE_SHAPE, value: next })
  })
  paneQueue = run.catch(() => undefined)
  return run
}

const changeOpenTurn = (s: StatusPaneState, fn: (t: TurnRecord) => TurnRecord): StatusPaneState => {
  const open = s.turns.findLast(t => t.endedAt === undefined)
  return open ? { ...s, turns: s.turns.map(t => (t === open ? fn(t) : t)) } : s
}

// The open turn is waiting on the person: an AskUserQuestion, or the guard's dialog.
const setAsking = ($: EngineInterface, asking: boolean) =>
  changePane($, s => changeOpenTurn(s, t => ({ ...t, asking }))).catch(() => undefined)

// prompt.submit names the next turn's origin before turn.start; a Stop hook's continuation
// has none, and reads as not typed.
let nextOrigin: string | undefined

// A repo by its main checkout's name, so a worktree's commits count for their repo.
const repoNames = new Map<string, string | null>()

async function repoName($: EngineInterface, dir: string): Promise<string | null> {
  if (!repoNames.has(dir)) {
    const common = await git($, dir, 'rev-parse', '--path-format=absolute', '--git-common-dir')
    repoNames.set(dir, common?.replace(/\/\.git\/?$/, '').split('/').at(-1) || null)
  }
  return repoNames.get(dir) ?? null
}

async function recordGit($: EngineInterface, command: string, output: string) {
  const commits = parseCommits(output)
  const pushed = isGitPush(command) && !isDryRun(command) && parsePushOutput(output).some(p => p.refs.length > 0)
  if (commits.length === 0 && !pushed) return
  const cwd = await $.session.cwd()
  const repo = await repoName($, gitDir(command, cwd, pushed && commits.length === 0 ? 'push' : 'commit'))
  if (repo === null) return
  await changePane($, (s, now) => {
    const prev = s.repos.find(r => r.repo === repo) ?? { repo, commits: 0, lastCommitAt: 0 }
    const next = {
      ...prev,
      commits: prev.commits + commits.length,
      ...(commits.length > 0 ? { lastCommitAt: now } : {}),
      ...(pushed ? { lastPushAt: now } : {}),
    }
    return { ...s, repos: [...s.repos.filter(r => r.repo !== repo), next] }
  })
}

type StopBackground = {
  background_tasks?: { id: string; type: string; status: string; description: string }[]
  session_crons?: { id: string; prompt: string }[]
}

// What still runs when a turn stops: a task keeps the time it was first seen.
async function recordBackground($: EngineInterface, e: StopBackground) {
  const tasks = (e.background_tasks ?? []).filter(t => t.status === 'running' || t.status === 'pending')
  const crons = e.session_crons ?? []
  await changePane($, (s, now) => {
    const seen = new Map(s.background.map(b => [b.id, b.since]))
    const items: BackgroundItem[] = [
      ...tasks.map(t => ({ id: t.id, label: t.description || t.type, since: seen.get(t.id) ?? now })),
      ...crons.map(c => ({ id: c.id, label: `wakes up: ${c.prompt}`, since: seen.get(c.id) ?? now })),
    ]
    return { ...s, background: items }
  })
}
const STATUS_PANE = 'session-status'
const PANE_TITLE = 'Session status'
// shortcut: a fullscreen terminal docks a pane too, but can't be told apart here; it
// gets /session-status.
const DOCKING_SURFACES = new Set(['vscode', 'desktop'])

async function openPaneUnasked($: EngineInterface, surface: string | null) {
  if (surface === null || !DOCKING_SURFACES.has(surface)) return
  if ((await $.env.get('DEV_HOOKS_STATUS_PANE')) === 'false') return
  void $.ui.open({ id: STATUS_PANE, title: PANE_TITLE }).catch(() => undefined)
}

const ciBackground = (): BackgroundItem[] =>
  [...ciWatches.values()].map(w => ({ label: `CI ${w.repo.split('/').at(-1)}@${w.sha.slice(0, 7)}`, since: w.startedAt }))

const SUMMARY_PROMPT =
  'Write the session brief\'s status for the turn that just ended, as markdown and nothing else: a "## State now" heading with one or two lines on where the work stands, then a "## Waiting on Mick" heading with one numbered line per action the person must take (a "  - Recommend: …" sub-bullet under a yes-or-no question or a choice), or "- none".'

// The turn a Summarize press is answering, if any: module memory, so a reload mid-fork
// clears it instead of leaving the button gone for good.
let summarizing: string | undefined

// The pane's one model call, made only when the person presses Summarize.
async function summarizeTurn($: EngineInterface) {
  const target = noReportTurn(await loadPane($))?.id
  if (target === undefined || summarizing !== undefined) return
  const mark = (fn: (t: TurnRecord) => TurnRecord) =>
    changePane($, s => ({ ...s, turns: s.turns.map(t => (t.id === target ? fn(t) : t)) }))
  summarizing = target
  await mark(t => ({ ...t, summaryError: undefined }))
  const answer = await $.model.fork({ prompt: SUMMARY_PROMPT }).catch(() => null)
  summarizing = undefined
  const summary = answer?.isAnswered ? summaryFrom(answer.text) : null
  const failed = answer === null ? 'the call failed' : answer.isAnswered ? 'the answer held no status' : answer.reason
  await mark(t => ({ ...t, ...(summary ? { summary } : { summaryError: failed }) }))
}

// The pane's ages ("12 min") move on their own: redraw once a minute while it is open.
let paneTicking = false

function tickPane($: EngineInterface) {
  if (paneTicking) return
  paneTicking = true
  const tick = async () => {
    const panes = await $.ui.panes().catch(() => [])
    if (!panes.some(p => p.id === STATUS_PANE)) {
      paneTicking = false
      return
    }
    $.ui.invalidate('ui.render')
    $.clock.after(60_000, () => void tick())
  }
  $.clock.after(60_000, () => void tick())
}

// ── end session-status pane ─────────────────────────────────────────────────────────

async function guardNow($: EngineInterface): Promise<number> {
  return $.clock.now().catch(() => Date.now())
}

async function allowEmails($: EngineInterface, destination: string, emails: string[]) {
  const allowed = (await $.state.get(EMAILS_ALLOWED)).value ?? {}
  await $.state.set(EMAILS_ALLOWED, { ...allowed, [destination]: [...new Set([...(allowed[destination] ?? []), ...emails])] })
}

async function lateGuardAnswer(
  $: EngineInterface,
  command: string,
  key: string,
  answer: string,
  emails: string[],
  destination?: string,
) {
  if (answer === 'Allow') lateAllowed.set(key, (await guardNow($)) + LATE_ALLOW_MS)
  if (answer === SESSION_ALLOW && destination !== undefined) await allowEmails($, destination, emails).catch(() => undefined)
  await $.prompt.submit({ text: lateAnswerNote(command, answer) }).catch(() => undefined)
}

// One run can arrive twice: as the Skill call and as its skill.prompt expansion. Either can be
// the only one (a team organization skips skill.prompt; a slash command makes no Skill call).
const SKILL_SEEN_TWICE_MS = 10_000

async function recordSkill($: EngineInterface, skill: string) {
  const at = Date.now()
  await changeFacts($, f => {
    const last = f.skills.findLastIndex(s => s.skill === skill)
    const seen = f.skills[last]
    // The later time is kept, so a nudge fired between two close runs still sees the second.
    return seen && at - seen.at < SKILL_SEEN_TWICE_MS
      ? { ...f, skills: f.skills.with(last, { skill, at }) }
      : { ...f, skills: [...f.skills, { skill, at }].slice(-200) }
  })
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    isInteractive = e.isInteractive
    await $.command.register({
      name: 'context-bar',
      description: 'Toggle a stacked context-usage bar above the prompt',
    })
    await $.command.register({
      name: 'session-facts',
      description: 'Show what dev-hooks recorded about this session (nudges: Stop-nudge outcomes)',
    })
    await $.command.register({
      name: STATUS_PANE,
      description: 'Show where this session stands: what it needs from you, what runs, what changed',
    })
    const kept = await pruneFacts($)
    await sweepNudges($, kept, await $.session.id()).catch(() => undefined)
    if ((await $.state.get(isShown)).value) await refresh($)
    await claimCiWatch($)
    await openPaneUnasked($, e.surface).catch(() => undefined)

    return next(e)
  })

  on('command.run', { command: 'context-bar' }, async $ => {
    const shown = !(await $.state.get(isShown)).value
    await $.state.set(isShown, shown)
    if (shown) await refresh($)

    return { text: shown ? 'Context bar on.' : 'Context bar off.' }
  })

  on('session.measure', async ($, e, next) => {
    if ((await $.state.get(isShown)).value) await refresh($)

    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey || !(await $.state.get(isShown)).value) return next(e)
    const snap = (await $.state.get(snapshot)).value
    const { Box, Text } = $.ui.resolve(e)
    // Stack above whatever the plugins beneath draw (another plugin's band), never replace it.
    const below = await next(e).catch(() => undefined)
    const stacked = (mine: JSX.Element) =>
      below ? (
        <Box flexDirection="column">
          {mine}
          {below}
        </Box>
      ) : (
        mine
      )

    if (!snap) {
      return stacked(
        <Box>
          <Text dimColor>Context bar: waiting for the first measurement…</Text>
        </Box>,
      )
    }

    const summary = ` ${snap.percentage}% · ${formatTokens(snap.totalTokens)}/${formatTokens(snap.maxTokens)}`
    const width = Math.max(10, e.props.bodyColumns - summary.length - 1)
    const cells = allocate(snap.segments, width)
    const glyph = (s: Segment) => (s.kind === 'free' ? '░' : s.kind === 'buffer' ? '▒' : '█')

    return stacked(
      <Box flexDirection="column">
        <Box>
          <Text>
            {snap.segments.map((s, i) => (
              <Text color={s.color} dimColor={s.kind === 'free'}>
                {glyph(s).repeat(cells[i] ?? 0)}
              </Text>
            ))}
          </Text>
          <Text dimColor>{summary}</Text>
        </Box>
        <Box flexWrap="wrap">
          {snap.segments.map(s => (
            <Text>
              <Text color={s.color}>{glyph(s)} </Text>
              <Text dimColor>
                {s.name} {formatTokens(s.tokens)}
                {'  '}
              </Text>
            </Text>
          ))}
        </Box>
      </Box>
    )
  })

  on('command.run', { command: 'session-facts' }, async ($, e) => {
    const [sub, arg] = e.args.trim().split(/\s+/)
    if (sub === 'nudges') {
      const days = Number(arg) > 0 ? Number(arg) : 7
      return { text: formatNudgeStats(await loadNudgeLog($), Date.now(), days) }
    }
    const f = await loadFacts($)
    if (sub === 'json') return { text: JSON.stringify(f, null, 2) }

    return { text: formatFacts(f, Date.now(), (await $.env.get('HOME')) ?? '') }
  })

  on('skill.prompt', async ($, e, next) => {
    await recordSkill($, e.skill)

    return next(e)
  })

  on('agent.spawn', async ($, e, next) => {
    const agent = { description: e.description, subagentType: e.subagentType, at: Date.now() }
    await changeFacts($, f => ({ ...f, agents: [...f.agents, agent].slice(-200) }))

    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    const asks = e.agentId === undefined && e.tool === 'AskUserQuestion'
    if (asks) await setAsking($, true)
    const ran = await next(e)
    if (asks) await setAsking($, false)
    if (e.tool === 'Skill' && typeof e.skill === 'string' && ran.deny === undefined && !ran.isError) {
      await recordSkill($, e.skill).catch(() => undefined)
    }
    if (e.agentId === undefined) {
      const edited = EDIT_TOOLS.has(e.tool) && ran.deny === undefined && !ran.isError
      const statusFile = edited && 'file_path' in e && typeof e.file_path === 'string' && isStatusFile(e.file_path) ? e.file_path : undefined
      await changePane($, s => ({
        ...changeOpenTurn(s, t => ({
          ...t,
          calls: t.calls + 1,
          edits: t.edits + (edited ? 1 : 0),
          ...(statusFile ? { briefed: true } : {}),
        })),
        ...(statusFile ? { statusFile } : {}),
      })).catch(() => undefined)
    }
    if (ran.deny !== undefined || ran.isError || (e.tool !== 'Edit' && e.tool !== 'Write')) return ran

    const result = ran.result as { structuredPatch?: Patch; type?: string } | undefined
    const created = e.tool === 'Write' && result?.type === 'create' ? e.content : undefined
    const added = netAdded(result?.structuredPatch, created)
    const root = await repoRoot($, e.file_path)
    const bySubagent = e.agentId === undefined ? 0 : 1

    await changeFacts($, f => {
      const prev = f.repos.find(r => r.root === root) ?? { root, files: [], added: 0, bySubagent: 0 }
      const repo = {
        root,
        files: prev.files.includes(e.file_path) ? prev.files : [...prev.files, e.file_path],
        added: prev.added + added,
        bySubagent: prev.bySubagent + bySubagent,
      }
      const lastEdit = { ...f.lastEdit, [e.file_path]: Date.now() }
      return { ...f, repos: [...f.repos.filter(r => r.root !== root), repo], lastEdit }
    })

    return ran
  })

  on('session.attach', async ($, e, next) => {
    await openPaneUnasked($, e.surface).catch(() => undefined)

    return next(e)
  })

  on('command.run', { command: STATUS_PANE }, async $ => {
    await $.ui.open({ id: STATUS_PANE, title: PANE_TITLE })

    return { text: 'Session status pane opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: STATUS_PANE }, async ($, e) => {
    const { Box, Text, Button, Markdown } = $.ui.resolve(e)
    tickPane($)
    const s = await loadPane($)
    const now = await $.clock.now()
    // Read on every draw: the session rewrites the file between turns.
    const statusText = s.statusFile ? ((await $.fs.read(s.statusFile).catch(() => '')) ?? '').trim() : ''
    // The brief's State now and Waiting on Mick fill the State now and Asks for you sections.
    const brief = briefStatus(statusText)
    const v = paneView(s, ciBackground(), now, summarizing, brief)
    // The brief's Path is drawn as a rail; the rest of the file stays as written, less the
    // sections drawn above it. A brief with none of them is drawn whole, as before.
    const path = statusText ? parsePath(statusText) : null
    const shownAbove = [...(path ? [PATH_HEADING] : []), ...(brief.stateNow ? [STATE_HEADING] : [])].reduce(
      (text, heading) => withoutSection(text, heading),
      statusText,
    )
    const restText = brief.waiting ? withoutWaiting(shownAbove) : shownAbove
    // Report text is drawn whole, as the markdown the reply wrote; a coloured row is a Text, so it
    // gets the plain words.
    const section = (title: string, markdown: string, dim = false) => (
      <Box flexDirection="column" marginTop={1}>
        <Text dimColor>{title}</Text>
        <Markdown text={drawable(markdown)} dimColor={dim} />
      </Box>
    )
    // One row is drawn as written: it may hold a list or a table of its own.
    const bullets = (rows: string[]) => (rows.length === 1 ? (rows[0] ?? '') : rows.map(row => `- ${row}`).join('\n'))
    // Done steps fade, the current one stands out, and the person's own steps are marked in
    // magenta: they are what the rail is for. A wait carries its rough time.
    const pathRail = (steps: Step[]) => {
      const { at, of } = position(steps)
      const row = (step: Step, i: number) => {
        // A line the format doesn't name is shown as written, so dropping the section from the file loses nothing.
        if (step.state === 'note') return <Text key={`step-${i}`}>{`  ${plain(step.text)}`}</Text>
        const mark = step.state === 'done' ? '✓' : step.state === 'now' ? '●' : '○'
        const who = step.owner === 'mick' ? 'you · ' : step.owner === 'wait' ? 'wait · ' : ''
        const text = `${mark} ${who}${plain(step.text)}${step.when ? ` (${step.when})` : ''}`
        if (step.state === 'done') return <Text key={`step-${i}`} dimColor>{text}</Text>
        if (step.owner === 'mick') return <Text key={`step-${i}`} color="magenta" bold>{text}</Text>
        if (step.owner === 'wait') return <Text key={`step-${i}`} color="yellow" bold={step.state === 'now'}>{text}</Text>
        return step.state === 'now' ? <Text key={`step-${i}`} color="blue" bold>{text}</Text> : <Text key={`step-${i}`}>{text}</Text>
      }
      return (
        <Box flexDirection="column" marginTop={1}>
          <Text dimColor>{`Path · step ${at} of ${of}`}</Text>
          {steps.map(row)}
        </Box>
      )
    }
    const moves =
      v.yourMove.length === 0
        ? 'nothing'
        : v.yourMove.length === 1
          ? (v.yourMove[0] ?? '')
          : v.yourMove.map((m, i) => `${i + 1}. ${m}`).join('\n')
    const parts = [
      <Text dimColor>{`updated ${clockTime(s.updatedAt ?? s.startedAt)}`}</Text>,
      <Box>
        {v.tone === 'dim' ? <Text dimColor>{`● ${v.label}`}</Text> : <Text color={v.tone} bold>{`● ${v.label}`}</Text>}
        <Text dimColor>{` · ${sinceLabel(v.since, now)}`}</Text>
      </Box>,
      ...(v.lastSaid ? [<Text dimColor>{`last said: "${plain(v.lastSaid)}"`}</Text>] : []),
      ...(v.canSummarize ? [<Button key="summarize" label="Summarize this turn" onPress={() => summarizeTurn($)} />] : []),
      ...(v.summarizing ? [<Text dimColor>Summarizing…</Text>] : []),
      ...(v.summaryError ? [<Text color="red">{`summary failed: ${v.summaryError}`}</Text>] : []),
      section('Asks for you', moves, v.yourMove.length === 0),
      ...(v.doing ? [section('Doing', v.doing)] : []),
      ...(v.doneWhen.length > 0
        ? [
            <Box flexDirection="column" marginTop={1}>
              <Text dimColor>Done when</Text>
              {v.doneWhen.map(d =>
                d.met === null ? (
                  <Text dimColor>{`○ ${plain(d.text)}`}</Text>
                ) : (
                  <Text color={d.met ? 'green' : 'red'}>{`${d.met ? '✓' : '✗'} ${plain(d.text)}`}</Text>
                ),
              )}
              {v.doneWhenNote ? <Text dimColor>{`report: ${plain(v.doneWhenNote)}`}</Text> : <Text> </Text>}
            </Box>,
          ]
        : []),
      ...(v.running.length > 0 ? [section('Running', bullets(v.running))] : []),
      ...(v.changed.length + v.repoLines.length > 0
        ? [
            <Box flexDirection="column" marginTop={1}>
              <Text dimColor>{v.changedTitle}</Text>
              {[
                ...(v.changed.length > 0 ? [<Markdown text={drawable(bullets(v.changed))} />] : []),
                ...v.repoLines.map(row => <Text dimColor>{row}</Text>),
              ]}
            </Box>,
          ]
        : []),
      ...(v.notChecked.length > 0 ? [section('Not checked', bullets(v.notChecked), true)] : []),
      ...(path ? [pathRail(path)] : []),
      ...(restText ? [section(`Status file · ${s.statusFile?.split('/').at(-1)}`, restText)] : []),
      <Box marginTop={1}>
        <Text dimColor>{`${v.turnCount} turn${v.turnCount === 1 ? '' : 's'} · session ${sinceLabel(s.startedAt, now)}`}</Text>
      </Box>,
    ]

    return <Box flexDirection="column">{parts}</Box>
  })

  on('prompt.submit', async ($, e, next) => {
    await recordAutoFix($, e.text, e.origin.kind).catch(() => undefined)
    // Bot status comments with no finding don't wake the session; recorded above first, so
    // the CI watch still knows Auto-fix is on for that PR.
    const noise = botNoiseEvent(e.text, e.origin.kind)
    if (noise !== null) return { drop: `dev-hooks: Auto-fix event on ${noise} held back: bot status comments only, no finding.` }
    if (e.turnId === undefined) nextOrigin = e.origin.kind

    return next(e)
  })

  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) {
      await clearStopMark($).catch(() => undefined)
      const turn: TurnRecord = { id: e.turnId, startedAt: 0, typed: typedFrom(nextOrigin, e.text), calls: 0, edits: 0 }
      nextOrigin = undefined
      await changePane($, (s, now) => ({
        ...s,
        turns: keepTurns([
          // Main-loop turns don't overlap: one still open never got its end.
          ...s.turns.map(t => (t.endedAt === undefined ? { ...t, endedAt: now, end: 'aborted' as const } : t)),
          { ...turn, startedAt: now },
        ]),
        turnsTotal: s.turnsTotal + 1,
      })).catch(() => undefined)
    }

    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) {
      // A brief comes with a task the person typed; other turns don't read the transcript.
      const typed = (await loadPane($)).turns.find(t => t.id === e.turnId)?.typed === true
      const messages = typed ? await $.session.messages().catch(() => []) : []
      const texts = Array.isArray(messages) ? messages.filter(m => m.role === 'assistant').map(m => m.text) : []
      const brief = findBrief(texts)
      await changePane($, (s, now) => ({
        ...s,
        turns: s.turns.map(t => (t.id !== e.turnId ? t : {
          ...t,
          endedAt: now,
          end: e.reason,
          ...answerFacts(e.answer),
          report: parseEndReport(e.answer),
        })),
        brief: brief ?? s.brief,
      })).catch(() => undefined)
    }

    return next(e)
  })

  on('session.end', async ($, e, next) => {
    await closeNudges($, e.sessionId).catch(() => undefined)

    return next(e)
  })

  // CI watch: a push that went through starts a watch on its runs.
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const ran = await next(e)
    if (ran.deny !== undefined || ran.isError || e.tool !== 'Bash') return ran
    await recordGit($, e.command, ran.text ?? '').catch(() => undefined)
    // Sessions append skill candidates with `cat >> … <<EOF`, which the Edit/Write facts miss.
    const queue = e.command.match(SKILL_QUEUE_WRITE_RE)?.[1]
    if (queue !== undefined) {
      const at = Date.now()
      await changeFacts($, f => ({ ...f, bashNamed: { ...f.bashNamed, [queue]: at } })).catch(() => undefined)
    }
    if (!isGitPush(e.command) || isDryRun(e.command) || (await ciOptedOut($))) return ran

    const targets = await pushTargets($, e.command, ran.text ?? '')
    if (targets.length === 0) return ran
    for (const target of targets) await startCiWatch($, target)

    return { ...ran, context: [...(ran.context ?? []), watchingNote(targets)] }
  })

  // Sees the command hooks' Stop verdict folded last-write-wins: with several
  // blocking, only the last reason arrives here (Claude still gets them all).
  on('classic.Stop', async ($, e, next) => {
    // Marked here, not at session start: a plugin seated above can send this event past
    // the module, and a mark made earlier would then silence the command hooks with
    // nothing running them. Before `next`, so this Stop's direct runs already stand down.
    const takesOver = await markStopTakenOver($, e.session_id).catch(() => false)
    const below = await next(e)
    await recordBackground($, e).catch(() => undefined)
    if (!takesOver) return below

    try {
      const block = await orchestrateStop($, e, below.block)
      return block === undefined ? below : { ...below, block }
    } catch (error) {
      // The command hooks stood down for this session, so a failure here would
      // silence every later Stop too: hand Stop back to them from the next turn.
      stopHandedBack.add(e.session_id)
      await $.env.set('DEV_HOOKS_MOD_SESSION', undefined)
      await $.store.set(ORCHESTRATION_FAILED, await pluginVersion($).catch(() => 'unknown')).catch(() => undefined)
      $.ui.log(`dev-hooks: Stop orchestration failed, the Stop hooks run directly from now on: ${String(error)}`)
      return below
    }
  })

  on('ui.render', { component: 'AskUserQuestion' }, async ($, e, next) => {
    const first = e.props.questions[0] as { question?: unknown } | undefined
    if (!first || typeof first.question !== 'string') return next(e)
    // Read while drawing, so a timeout recorded later redraws this dialog.
    const note = ((await $.state.get(GUARD_TIMED_OUT)).value ?? {})[first.question]
    if (!note) return next(e)
    const closes = { description: 'Closes this note; it changes nothing.' }
    return next({
      ...e,
      props: {
        ...e.props,
        questions: [{ ...first, question: note, multiSelect: false, options: [{ label: 'Close', ...closes }, { label: 'OK', ...closes }] }],
      },
    })
  })

  on('classic.PreToolUse', async ($, e, next) => {
    const decided = await next(e)
    if (!isGuardAsk(decided.ask)) return decided
    const emails = askedEmails(decided.ask)
    const destination = emails.length > 0 ? askedDestination(decided.ask) : undefined
    if (destination !== undefined) {
      const allowed = (await $.state.get(EMAILS_ALLOWED)).value?.[destination] ?? []
      if (emails.every(address => allowed.includes(address))) {
        const { ask: _allowedThisSession, ...rest } = decided
        return rest
      }
    }
    const subject = guardSubject(e)
    const key = guardKey(e)
    const allowedUntil = lateAllowed.get(key)
    if (allowedUntil !== undefined) {
      lateAllowed.delete(key)
      if (allowedUntil > (await guardNow($))) {
        const { ask: _answeredLate, ...rest } = decided
        return rest
      }
    }
    const seconds = await guardTimeoutSeconds($, subject)
    const question = guardQuestion(decided.ask, subject, seconds, destination)
    await setAsking($, true)
    const asked = $.ui.ask(question, {
      header: 'dev-hooks',
      options: destination !== undefined ? ['Allow', SESSION_ALLOW, 'Deny'] : ['Allow', 'Deny'],
    })
    let answer: string
    try {
      const never = new Promise<never>(() => {})
      // A timer that can't run means no timeout, never a decision.
      const timedOut = seconds > 0 ? $.clock.sleep(seconds * 1000).then(() => undefined, () => never) : never
      const first = await Promise.race([asked, timedOut])
      if (first === undefined) {
        asked.then(
          answer => lateGuardAnswer($, subject, key, answer, emails, destination),
          () => undefined,
        )
        const reason = guardTimeoutReason(decided.ask, seconds)
        const notes = (await $.state.get(GUARD_TIMED_OUT)).value ?? {}
        const kept = Object.entries(notes).slice(-(TIMED_OUT_KEPT - 1))
        await $.state.set(GUARD_TIMED_OUT, { ...Object.fromEntries(kept), [question]: timedOutNote(subject, seconds, reason) })
        return { deny: reason }
      }
      answer = first
    } catch {
      // Dismissed: refuse, since handing the question back would let auto mode answer
      // it. With no one to ask at all (claude -p) the guard's question stands as it was.
      return isInteractive
        ? { deny: 'The dev-hooks guard dialog was dismissed, so this command did not run.' }
        : decided
    } finally {
      await setAsking($, false)
    }
    if (answer === SESSION_ALLOW && destination !== undefined) await allowEmails($, destination, emails)
    if (answer === 'Allow' || answer === SESSION_ALLOW) {
      const { ask: _withdrawn, ...rest } = decided
      return rest
    }
    return { deny: `The person declined this command in the dev-hooks guard dialog (answer: ${answer}).` }
  })
}
