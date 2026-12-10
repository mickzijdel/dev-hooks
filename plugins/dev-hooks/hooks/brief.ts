// The living brief a session keeps (trials/readable-output.md in Mick's claude-config): where
// it lives, and its Path and Coming up for Mick sections. Pure, with no imports: the asks
// plugin ships a byte-identical copy (it installs without dev-hooks), pinned by
// test_asks_reads_briefs_as_the_status_pane_does in tests/test_status_pane_parity.py.
//
// The format the trial states:
//   ## Path
//   - done: measure the check-ins
//   - now: build the pane
//   - next, wait: CI on the PR (~20 min)
//   - next, Mick: push main (~today)
//   ## Coming up for Mick
//   - ~1h: review the diff — after the reviewer subagent ends
//   - none

// brief*.md in a session's scratchpad, or any file in a repo's .claude/briefs/.
const STATUS_FILE = /\/(?:scratchpad\/brief[^/]*|\.claude\/briefs\/[^/]+)\.md$/

export const isStatusFile = (path: string): boolean => STATUS_FILE.test(path)

// `note`: a Path line with no state the format names, shown as written so nothing is lost.
export type StepState = 'done' | 'now' | 'next' | 'note'
export type StepOwner = 'claude' | 'mick' | 'wait'
export type Step = { state: StepState; owner: StepOwner; text: string; when?: string }
export type Upcoming = { when: string; what: string; trigger?: string }

const LINES = /\r?\n/
const HEADING = /^\s*#{1,6}\s+(.*?)\s*#*\s*$/
// Only a bullet at the start of the line is a step or an item; an indented one belongs to the line above.
const ITEM = /^[-*+]\s+(?:\[[ xX]\]\s+)?(.*)$/
const INDENTED = /^\s+\S/
// The words before a step's colon, with emphasis gone: "next, Mick", "next Mick", "now (wait)".
const STEP_HEAD = /^(done|now|next)(?:\s*[,(/]?\s*(mick|me|you|wait|waiting)\)?)?$/i
// An older brief wrote a step of Mick's or a wait with no state: it is still to come.
const BARE_OWNER = /^(mick|wait|waiting)$/i
const ROUGH_TIME = /\s*\((~[^)]*)\)\s*$/
const NONE = /^(?:none|nothing)(?:\s.*)?\.?$/i

const strip = (text: string) => text.replace(/\*\*|__/g, '').trim()

const bounds = (lines: string[], name: RegExp): [number, number] | null => {
  const start = lines.findIndex(line => name.test(strip(HEADING.exec(line)?.[1] ?? '')))
  if (start < 0) return null
  const end = lines.findIndex((line, i) => i > start && HEADING.test(line))
  return [start, end < 0 ? lines.length : end]
}

/** The lines under the first heading `name` matches, up to the next heading. Null when there is none. */
export const sectionLines = (text: string, name: RegExp): string[] | null => {
  const lines = text.split(LINES)
  const at = bounds(lines, name)
  return at ? lines.slice(at[0] + 1, at[1]) : null
}

/** The text without the section `name` matches: its heading and its lines. */
export const withoutSection = (text: string, name: RegExp): string => {
  const lines = text.split(LINES)
  const at = bounds(lines, name)
  if (!at) return text
  return [...lines.slice(0, at[0]), ...lines.slice(at[1])].join('\n').replace(/\n{3,}/g, '\n\n').trim()
}

export const PATH_HEADING = /^path$/i
export const COMING_HEADING = /^coming up(?: for \S+)?$/i

/** The section's entries: each top-level bullet or line, with the indented lines under it folded in. */
const entries = (lines: string[]): { text: string; isBullet: boolean }[] => {
  const found: { text: string; isBullet: boolean }[] = []
  for (const line of lines) {
    if (!line.trim()) continue
    const last = found.at(-1)
    if (INDENTED.test(line) && last) {
      last.text = `${last.text}; ${strip(line.trim().replace(/^[-*+]\s+/, ''))}`
      continue
    }
    const bullet = ITEM.exec(line)
    found.push({ text: strip(bullet ? (bullet[1] ?? '') : line), isBullet: !!bullet })
  }
  return found
}

const owner = (word: string | undefined): StepOwner => {
  const w = (word ?? '').toLowerCase()
  return w === '' ? 'claude' : w.startsWith('wait') ? 'wait' : 'mick'
}

const withTime = (text: string): { text: string; when?: string } => {
  const time = ROUGH_TIME.exec(text)
  return time ? { text: text.slice(0, time.index).trim(), when: (time[1] ?? '').trim() } : { text: text.trim() }
}

const step = (entry: string): Step | null => {
  const colon = entry.indexOf(':')
  if (colon < 0) return null
  const head = entry.slice(0, colon).replace(/[*_]/g, '').trim()
  const rest = entry.slice(colon + 1).trim()
  const marked = STEP_HEAD.exec(head)
  if (marked) return { state: (marked[1] ?? 'next').toLowerCase() as StepState, owner: owner(marked[2]), ...withTime(rest) }
  const bare = BARE_OWNER.exec(head)
  return bare ? { state: 'next', owner: owner(bare[1]), ...withTime(rest) } : null
}

/**
 * The brief's Path as steps; a line with no state is a `note`, kept in its place. Null when the brief has no Path,
 * or no line in it has a state.
 */
export const parsePath = (text: string): Step[] | null => {
  const lines = sectionLines(text, PATH_HEADING)
  if (!lines) return null
  const steps = entries(lines).map((e): Step => step(e.text) ?? { state: 'note', owner: 'claude', text: e.text })
  return steps.some(s => s.state !== 'note') ? steps : null
}

/** "step 3 of 5", over the steps with a state: the first marked now, else the first not done. */
export const position = (all: Step[]): { at: number; of: number } => {
  const steps = all.filter(s => s.state !== 'note')
  const now = steps.findIndex(s => s.state === 'now')
  const open = steps.findIndex(s => s.state !== 'done')
  const at = now >= 0 ? now + 1 : open >= 0 ? open + 1 : steps.length
  return { at, of: steps.length }
}

const TRIGGER = /\s+(?:—|–|--)\s+/
// A time the sort reads, or one that looks like a time ("~soon", "14 Dec"): "Review PR: see x" has none.
const LOOKS_LIKE_TIME = /^(?:~|\d|in\b|about\b|later\b|after\b|before\b|by\b|at\b|on\b|mon|tue|wed|thu|fri|sat|sun)/i
export const SOME_TIME = 'some time'

/** The brief's Coming up for Mick items. Null when the brief has no such section; empty when it says none. */
export const parseComingUp = (text: string): Upcoming[] | null => {
  const lines = sectionLines(text, COMING_HEADING)
  if (!lines) return null
  const items: Upcoming[] = []
  for (const { text: item } of entries(lines)) {
    if (NONE.test(item)) continue
    const colon = item.indexOf(': ')
    const head = colon > 0 && colon <= 30 ? item.slice(0, colon).trim() : ''
    const when = head && (whenRank(head) !== UNREAD_TIME || LOOKS_LIKE_TIME.test(head)) ? head : ''
    const rest = when ? item.slice(colon + 2).trim() : item
    const cut = TRIGGER.exec(rest)
    items.push({
      when: when || SOME_TIME,
      what: cut ? rest.slice(0, cut.index).trim() : rest,
      ...(cut ? { trigger: rest.slice(cut.index + cut[0].length).trim() } : {}),
    })
  }
  return items
}

const UNITS: [RegExp, number][] = [
  [/(\d+(?:\.\d+)?)\s*(?:m|mins?|minutes?)\b/, 1],
  [/(\d+(?:\.\d+)?)\s*(?:h|hrs?|hours?)\b/, 60],
  [/(\d+(?:\.\d+)?)\s*(?:d|days?)\b/, 1440],
]
const WORDS: [RegExp, number][] = [
  [/\b(?:now|asap|immediately)\b/, 0],
  [/\b(?:an? hour)\b/, 60],
  [/\b(?:today|this (?:morning|afternoon|evening)|tonight)\b/, 480],
  [/\btomorrow\b/, 1440],
  [/\bthis week\b/, 4320],
  [/\bnext week\b/, 10080],
]
/** A time the sort cannot read ("after the deploy", "Mon 14 Dec") sorts after every time it can. */
export const UNREAD_TIME = 100_000

/** Minutes until the person is needed, roughly, for sorting: "now" 0, "~2h" 120, "tomorrow" 1440. */
export const whenRank = (when: string): number => {
  const w = when.toLowerCase()
  for (const [pattern, minutes] of UNITS) {
    const n = pattern.exec(w)?.[1]
    if (n) return Number(n) * minutes
  }
  for (const [pattern, minutes] of WORDS) if (pattern.test(w)) return minutes
  return UNREAD_TIME
}
