// CI watch: the pure half. register.tsx detects a push, resolves what was pushed and
// polls GitHub with these; nothing here touches `$`, so tests import it directly.

// ci-watch-reminder.sh's rule, kept line-local: `git` (env-prefixed or flagged) walking
// tokens to a `push` subcommand. `git push`, `git -C dir push`, `… && git push`; not
// `git config …pushurl`, `git switch`, `git pushall`.
const GIT_PUSH = /(^|[^A-Za-z0-9_])git([ \t]+\S+)*[ \t]+push([^A-Za-z0-9_]|$)/m

export const isGitPush = (command: string): boolean => GIT_PUSH.test(command)

// A dry run prints the same ref lines but triggers no run, so a watch would only
// find the last real push's run.
export const isDryRun = (command: string): boolean =>
  /(^|[^A-Za-z0-9_])git([ \t]+\S+)*[ \t]+push([ \t]+[^\s;&|]+)*[ \t]+(--dry-run|-n)([ \t;&|]|$)/m.test(command)

// A quiet push prints no ref lines, so it is the one push watched without them.
export const isQuietPush = (command: string): boolean =>
  /(^|[^A-Za-z0-9_])git([ \t]+\S+)*[ \t]+push([ \t]+[^\s;&|]+)*[ \t]+(-q|--quiet)([ \t;&|]|$)/m.test(command)

const unquote = (s: string) => s.replace(/^(['"])(.*)\1$/, '$2')

const resolveDir = (dir: string, cwd: string) => {
  const d = unquote(dir)
  return d.startsWith('/') ? d : `${cwd.replace(/\/$/, '')}/${d}`
}

// The simple commands of a shell line, outside quotes: split at ; & | and newlines, each
// with its subshell depth. A quoted multi-line commit message stays inside its command.
const shellCommands = (command: string): { text: string; depth: number }[] => {
  const out: { text: string; depth: number }[] = []
  let cur = ''
  let depth = 0
  let quote = ''
  const end = () => {
    if (cur.trim()) out.push({ text: cur.trim(), depth })
    cur = ''
  }
  for (let i = 0; i < command.length; i++) {
    const c = command[i] ?? ''
    if (quote) {
      if (c === '\\' && quote === '"') cur += c + (command[++i] ?? '')
      else cur += c
      if (c === quote) quote = ''
    } else if (c === '"' || c === "'") {
      quote = c
      cur += c
    } else if (c === '\\') cur += c + (command[++i] ?? '')
    else if (c === '(' || c === ')') {
      end()
      depth = Math.max(0, depth + (c === '(' ? 1 : -1))
    } else if (';&|\n'.includes(c)) end()
    else cur += c
  }
  end()
  return out
}

const words = (text: string) => (text.match(/"[^"]*"|'[^']*'|\S+/g) ?? []).filter(w => !/^\d*[<>]/.test(w))

// The words after `git` up to its subcommand, when this command is `git … <sub>`.
const gitOptions = (text: string, sub: string): string[] | null => {
  const ws = words(text)
  let i = 0
  while (/^\w+=/.test(ws[i] ?? '')) i++
  if (ws[i] !== 'git') return null
  const opts: string[] = []
  for (i++; i < ws.length; i++) {
    const w = ws[i] ?? ''
    if (!w.startsWith('-')) return w === sub ? opts : null
    opts.push(w)
    if (w === '-C' || w === '-c') opts.push(ws[++i] ?? '')
  }
  return null
}

// The directory a git subcommand ran in: each `cd <dir>` before it, in order, from cwd
// (a `cd` inside a subshell ends with it), then its own `-C <dir>`.
export const gitDir = (command: string, cwd: string, sub: string): string => {
  const dirs = [cwd]
  for (const { text, depth } of shellCommands(command)) {
    while (dirs.length > depth + 1) dirs.pop()
    while (dirs.length < depth + 1) dirs.push(dirs.at(-1) ?? cwd)
    const dir = dirs.at(-1) ?? cwd
    const ws = words(text)
    if (ws[0] === 'cd' && ws[1]) dirs[dirs.length - 1] = resolveDir(ws[1], dir)
    const opts = gitOptions(text, sub)
    if (opts) {
      const c = opts.indexOf('-C')
      return c >= 0 && opts[c + 1] ? resolveDir(opts[c + 1] ?? '', dir) : dir
    }
  }
  return cwd
}

export const pushDir = (command: string, cwd: string): string => gitDir(command, cwd, 'push')

// Whether a `git push` runs as a command of its own, not only inside quoted text: the
// check for a push that left no output to show it ran.
export const runsGitPush = (command: string): boolean =>
  shellCommands(command).some(({ text }) => gitOptions(text, 'push') !== null)

// Options of `git push` that take the next word as their value.
const VALUE_OPTIONS = new Set(['-o', '--push-option', '--receive-pack', '--exec'])

// The words after each `push` subcommand, up to the end of that shell command.
const PUSH_ARGS = /(?:^|[^A-Za-z0-9_])git(?:[ \t]+\S+)*?[ \t]+push(?=$|[\s;&|()])((?:[ \t]+[^\s;&|()]+)*)/gm

// The repository each `git push` in the command names (its first word that is not an
// option or a redirect), or null for a bare push, which goes to the branch's push remote.
export const pushRepositories = (command: string): (string | null)[] => {
  const repos = [...command.matchAll(PUSH_ARGS)].map(m => {
    const words = (m[1] ?? '').split(/[ \t]+/).filter(w => w && !/^\d*[<>]/.test(w)).map(unquote)
    for (let i = 0; i < words.length; i++) {
      const word = words[i] ?? ''
      if (word === '--') return words[i + 1] ?? null
      if (VALUE_OPTIONS.has(word)) i++
      else if (!word.startsWith('-')) return word
    }
    return null
  })
  return repos.length > 0 ? repos : [null]
}

export type PushedRef = { src: string; dst: string; sha?: string }
// One per `To` line. Refs printed before any `To` line (cut off, as by `| tail -1`)
// come without a remote.
export type PushSection = { remote?: string; refs: PushedRef[] }

// git push's human output (stderr, which the Bash tool's result carries):
//   To github.com:owner/repo.git
//      762caa3..abc1234  main -> main
//    + 1111111...2222222 main -> main (forced update)
//    * [new branch]      feat -> feat
// A deletion (` - [deleted]`) and a rejection (` ! [rejected]`) start no run.
export const parsePushOutput = (text: string): PushSection[] => {
  const sections: PushSection[] = []
  let section: PushSection | undefined
  const add = (ref: PushedRef) => {
    if (!section) sections.push((section = { refs: [] }))
    section.refs.push(ref)
  }
  for (const line of text.split('\n')) {
    const to = /^To (\S+)/.exec(line)
    if (to?.[1]) {
      sections.push((section = { remote: to[1], refs: [] }))
      continue
    }
    const updated = /^\s*[+ ]?\s*[0-9a-f]{7,40}\.\.\.?([0-9a-f]{7,40})\s+(\S+)\s+->\s+(\S+)/.exec(line)
    if (updated?.[1] && updated[2] && updated[3]) {
      add({ sha: updated[1], src: updated[2], dst: updated[3] })
      continue
    }
    const created = /^\s*\*\s+\[new (?:branch|tag|reference)\]\s+(\S+)\s+->\s+(\S+)/.exec(line)
    if (created?.[1] && created[2]) add({ src: created[1], dst: created[2] })
  }
  return sections
}

// owner/repo of a GitHub remote URL in any spelling git accepts (scp-like, ssh://,
// https:// with or without credentials); null for any other host.
export const githubRepo = (url: string): string | null => {
  const m = /(?:^|[@/])github\.com[:/]+([^/\s:]+)\/([^/\s]+?)(?:\.git)?\/?$/.exec(url.trim())
  return m?.[1] && m[2] ? `${m[1]}/${m[2]}` : null
}

export type Run = {
  databaseId: number
  workflowName: string
  status: string
  conclusion: string
  headSha: string
  url: string
  event: string
}

export const RUN_FIELDS = 'databaseId,workflowName,status,conclusion,headSha,url,event'

export const parseRuns = (stdout: string): Run[] => {
  try {
    const rows = JSON.parse(stdout) as unknown
    return Array.isArray(rows) ? (rows as Run[]) : []
  } catch {
    return []
  }
}

// What a desktop-app Auto-fix event says: the PR it reports on, as `owner/repo#N` in lower
// case, or AUTO_FIX_ON for one that names none ("was just enabled for this session"). The
// event's text is data: only its fixed opening is read, and only at the very start, so an
// event quoted inside another prompt says nothing. Nor does one of an origin the desktop
// app's events don't have: transcripts record them as `sdk` or `auto_continuation` turns
// (the kinds `sdk` and `auto-continuation` here), so another session's message, a channel's
// or a notification never counts. A prompt typed in an SDK host may also arrive as `sdk`.
const AUTO_FIX_EVENT = /^<ci-monitor-event>"Auto-fix pull requests" (?:is watching ([\w.-]+\/[\w.-]+) PR #(\d+) )?/
const AUTO_FIX_ORIGINS = new Set(['sdk', 'auto-continuation'])

export const AUTO_FIX_ON = '*'
// How long the watch waits for Auto-fix's own event before it wakes the session itself.
export const AUTO_FIX_GRACE_MS = 10 * 60_000

export const autoFixKey = (repo: string, pr: number): string => `${repo.toLowerCase()}#${pr}`

export const autoFixEvent = (text: string, origin: string): string | null => {
  const m = AUTO_FIX_ORIGINS.has(origin) ? AUTO_FIX_EVENT.exec(text) : null
  if (!m) return null
  return m[1] && m[2] ? autoFixKey(m[1], Number(m[2])) : AUTO_FIX_ON
}

// An Auto-fix event that reports only new comments, every one of them a bot's status or
// acknowledgement with no finding: Mergify's queue payload or protections table (unless it
// reports a merge or a dequeue), a CodeRabbit summary, skip notice or reply that withdraws a
// finding, a Vercel deploy table. Returns the PR's key for such an event, else null, so a
// failing check, a merge conflict, a person's comment or a real review finding still wakes
// the session. Only entry lines the app writes are read as structure; quoted bodies are
// matched, never followed.
const NEW_COMMENTS_ONLY = /^[\w.-]+\/[\w.-]+ PR #\d+ has \d+ new review comments? \(quoted below\)\./
const COMMENT_ENTRY = /^Comment \d+ — /
const AUTHOR_LINE = /^> ([\w.-]+\[bot\]|[\w.-]+)(?: on [^\n]*)?:$/
const MERGIFY_ACTS =
  /"state":\s*"(?:merged|dequeued|failed|error|cancel\w*)"|\bdequeued\b|\bhas been merged\b|\bmerge (?:queue )?fail|removed from the (?:merge )?queue|\bconflict/i
// Any finding label wakes: a review summary with findings, an inline comment's severity or kind.
const CODERABBIT_FINDING =
  /Actionable comments posted:\s*[1-9]|actionable-findings-layout|review-comment-icons|Architecture findings|Potential issue|Refactor suggestion|Nitpick|Verification agent|Outside diff range|\b(?:Critical|Major|Minor|Trivial)\b/i

const botCommentIsNoise = (author: string, body: string): boolean => {
  if (author === 'mergify[bot]') return !MERGIFY_ACTS.test(body)
  if (author === 'coderabbitai[bot]') return !CODERABBIT_FINDING.test(body)
  return author === 'vercel[bot]'
}

export const botNoiseEvent = (text: string, origin: string): string | null => {
  const pr = autoFixEvent(text, origin)
  if (pr === null || pr === AUTO_FIX_ON) return null
  const paras = text.split('\n\n')
  const quoted = paras.findIndex(p => p.startsWith('Quoted from GitHub'))
  const own = paras.slice(1, quoted)
  if (quoted < 0 || own.length === 0 || !own.every(p => NEW_COMMENTS_ONLY.test(p))) return null
  const all = paras.slice(quoted).join('\n\n').split('\n')
  const first = all.findIndex(line => COMMENT_ENTRY.test(line))
  if (first < 0) return null
  const lines = all.slice(first)
  const comments: { author: string; body: string[] }[] = []
  for (const [i, line] of lines.entries()) {
    if (COMMENT_ENTRY.test(line)) {
      const author = AUTHOR_LINE.exec(lines[i + 1] ?? '')?.[1]
      if (author === undefined) return null
      comments.push({ author, body: [] })
    } else if (line.startsWith('>')) {
      comments.at(-1)?.body.push(line.replace(/^> ?/, ''))
    } else if (line.trim() && !/^\(End of quoted GitHub text\.\)|^<\/ci-monitor-event>/.test(line)) {
      return null
    }
  }
  const noise = comments.length > 0 && comments.every(c => botCommentIsNoise(c.author, c.body.slice(1).join('\n')))
  return noise ? pr : null
}

// The open PRs whose head is the commit, from `gh api repos/<repo>/commits/<sha>/pulls`.
// Head only: Auto-fix reports a PR's head checks, so a PR that merely contains the
// commit (a stacked PR, an older push) gets no Auto-fix event for it.
export const parseHeadPrs = (stdout: string, sha: string): number[] => {
  try {
    const rows = JSON.parse(stdout) as unknown
    if (!Array.isArray(rows)) return []
    return (rows as { number?: unknown; state?: unknown; head?: { sha?: unknown } }[])
      .filter(r => r.state === 'open' && r.head?.sha === sha)
      .map(r => r.number)
      .filter((n): n is number => typeof n === 'number')
  } catch {
    return []
  }
}

export type Verdict = 'none' | 'pending' | 'success' | 'failure' | 'cancelled'

const FAILED = new Set(['failure', 'timed_out', 'startup_failure', 'action_required'])

// Runs are selected by head sha, never by recency: the newest run in the list can
// belong to an older push still running.
export const ciVerdict = (runs: Run[], sha: string): { verdict: Verdict; runs: Run[] } => {
  const mine = runs.filter(r => r.headSha === sha)
  if (mine.length === 0) return { verdict: 'none', runs: mine }
  if (mine.some(r => r.status !== 'completed')) return { verdict: 'pending', runs: mine }
  if (mine.some(r => FAILED.has(r.conclusion))) return { verdict: 'failure', runs: mine }
  if (mine.some(r => r.conclusion === 'cancelled')) return { verdict: 'cancelled', runs: mine }
  return { verdict: 'success', runs: mine }
}

export type Watch = { repo: string; sha: string; done: number; total: number }

const short = (sha: string) => sha.slice(0, 7)
const name = (repo: string) => repo.slice(repo.indexOf('/') + 1)

export const ciStatusLine = (watches: Watch[]): string | undefined => {
  if (watches.length === 0) return undefined
  const parts = watches.map(w =>
    w.total === 0
      ? `${name(w.repo)}@${short(w.sha)} waiting for its run`
      : `${name(w.repo)}@${short(w.sha)} ${w.done}/${w.total} runs done`,
  )
  return `CI: ${parts.join(' · ')}`
}

// What a report says, for spotting a repeat: the verdict, for a failure which runs failed,
// and for no runs whether gh failed, so a different outcome on the same commit still reports.
export const reportKey = (verdict: Verdict, runs: Run[], error?: string): string => {
  if (verdict === 'failure') {
    return `failure:${[...new Set(runs.filter(r => FAILED.has(r.conclusion)).map(r => r.workflowName))].sort().join(',')}`
  }
  return verdict === 'none' && error ? 'none:error' : verdict
}

// How many commits' reports a session keeps (the oldest go first).
export const REPORTED_KEEP = 200

const runLine = (r: Run) => `- ${r.workflowName}: ${r.conclusion || r.status} (${r.event}) ${r.url}`

export const ciToast = (repo: string, sha: string, verdict: Verdict, runs: Run[]): string => {
  const where = `${name(repo)}@${short(sha)}`
  const bad = runs.filter(r => FAILED.has(r.conclusion)).map(r => r.workflowName)
  switch (verdict) {
    case 'success':
      return `✓ CI passed · ${where}`
    case 'failure':
      return `✗ CI failed · ${where}: ${bad.join(', ')}`
    case 'cancelled':
      return `◌ CI cancelled · ${where}`
    case 'none':
      return `? No CI run appeared · ${where}`
    default:
      return `… CI still running · ${where}`
  }
}

// What the model reads. A failure arrives as a prompt of its own, so it says what to do.
// With Auto-fix on (`autoFix`, the PR the commit heads) it is first a note that leaves the
// fix to Auto-fix's own event, then, `late`, the prompt sent when no such event came.
export const ciNote = (
  repo: string,
  sha: string,
  verdict: Verdict,
  runs: Run[],
  error?: string,
  autoFix?: { pr: number; late?: true },
): string => {
  const grace = `${AUTO_FIX_GRACE_MS / 60_000} minutes`
  const head = `[dev-hooks CI watch] ${repo}@${short(sha)}`
  const lines = runs.map(runLine)
  switch (verdict) {
    case 'success':
      return [`${head}: CI passed.`, ...lines].join('\n')
    case 'failure': {
      // Failed runs first and named in the head line: skipped deploy runs listed first
      // would hide the run that broke.
      const failedRuns = runs.filter(r => FAILED.has(r.conclusion))
      const others = runs.filter(r => !FAILED.has(r.conclusion))
      return [
        `${head}: CI FAILED on the commit you pushed: ${failedRuns.map(r => r.workflowName).join(', ')}`,
        ...failedRuns.map(runLine),
        ...(others.length > 0 ? ['Other runs:', ...others.map(runLine)] : []),
        ...(autoFix?.late ? [`Auto-fix sent no event for PR #${autoFix.pr} in ${grace}, so this watch reports the failure.`] : []),
        autoFix && !autoFix.late
          ? `Auto-fix should report this failure on PR #${autoFix.pr} in its own event: act on that event, not on this note. If none comes in ${grace}, this watch wakes you with the failure.`
          : `Find the cause (\`gh run view ${failedRuns[0]?.databaseId ?? '<id>'} --repo ${repo} --log-failed\`), fix it, and push the fix.`,
      ].join('\n')
    }
    case 'cancelled':
      return [`${head}: CI was cancelled (often a newer push superseded it).`, ...lines].join('\n')
    case 'none':
      return error
        ? `${head}: couldn't read its GitHub Actions runs (${error}). Watch it yourself: \`gh run list --repo ${repo} --commit ${sha}\`.`
        : `${head}: no GitHub Actions run appeared for this commit; its workflows may not trigger on this ref. Check \`gh run list --repo ${repo}\` if you expected one.`
    default:
      return [`${head}: CI is still running; the watch gave up waiting.`, ...lines].join('\n')
  }
}

// Read with the push's own tool result, so Claude doesn't start a watch of its own.
export const watchingNote = (targets: { repo: string; sha: string }[]): string =>
  `[dev-hooks CI watch] Watching the GitHub Actions run(s) for ${targets
    .map(t => `${t.repo}@${short(t.sha)}`)
    .join(', ')} in the background. Don't run \`gh run watch\` or poll for it: a failure comes back to you as a new message, and a pass is noted in the conversation.`
