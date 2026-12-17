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
//   ## Waiting on Mick
//   1. Merge the branch into main?
//     - Recommend: Yes. Tests pass and the reviewer found nothing.
//     - Undo: easy, revert the merge commit.
//   2. Choose where the plugin lives.
//     - Option 1: dev-hooks — every machine gets it.
//     - Recommend: Option 1. Nothing in it is 80k-specific.
//     - Blocks: the install step.
//   (or `- none`). The brief is where a session keeps its status (State now) and its asks:
//   the session-status and Asks panes read them from here, not from the chat.

// brief.md or brief-<topic>.md in a session's scratchpad, or any .md right under a repo's
// .claude/briefs/. hook_helpers.BRIEF_FILE_RE copies it, pinned by test_status_pane_parity.py.
const STATUS_FILE = /\/(?:scratchpad\/brief(?:-[^/]+)?|\.claude\/briefs\/[^/]+)\.md$/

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

// Emphasis markers go; inside inline code they are the command's own (`rg -g '**/*.md'`).
const strip = (text: string) =>
  text
    .split(/(`[^`]*`)/)
    .map((part, i) => (i % 2 === 1 ? part : part.replace(/\*\*|__/g, '')))
    .join('')
    .trim()

export const FENCE = /^\s*(?:```|~~~)/
// "```bash ls```" opens and closes on one line, so it leaves the fence state alone.
const ONE_LINE_FENCE = /^\s*(```|~~~).*\S.*\1\s*$/
export const togglesFence = (line: string) => FENCE.test(line) && !ONE_LINE_FENCE.test(line)

// A `#` line inside a fenced block (a shell comment in a command for Mick) is no heading.
const headings = (lines: string[]): boolean[] => {
  let fenced = false
  return lines.map(line => {
    if (togglesFence(line)) fenced = !fenced
    return !fenced && HEADING.test(line)
  })
}

// Every section `name` matches, as [heading line, end] with its heading's text.
const allBounds = (lines: string[], name: RegExp): { title: string; at: [number, number] }[] => {
  const isHeading = headings(lines)
  return lines.flatMap((line, i) => {
    const title = isHeading[i] ? strip(HEADING.exec(line)?.[1] ?? '') : ''
    if (!isHeading[i] || !name.test(title)) return []
    const end = isHeading.findIndex((h, j) => j > i && h)
    return [{ title, at: [i, end < 0 ? lines.length : end] as [number, number] }]
  })
}

const bounds = (lines: string[], name: RegExp): [number, number] | null => allBounds(lines, name)[0]?.at ?? null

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
export const STATE_HEADING = /^state now$/i
export const WAITING_HEADING = /^waiting on\b/i

const COMING_FOR = /^coming up for (\S+)$/i
const OWN_WAITING = /^waiting on (?:mick|me|you)\b/i
const escaped = (word: string) => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/**
 * Which "Waiting on …" sections are the person's: the one named in the brief's "Coming up for <name>" heading; else
 * the only one; else "Waiting on Mick|me|you"; else all of them (a visible wrong ask beats a silently dropped one).
 * hook_helpers.waiting_section applies the same rule, pinned by tests/waiting-cases.ts.
 */
const waitingBounds = (lines: string[]): [number, number][] => {
  const all = allBounds(lines, WAITING_HEADING)
  const person = allBounds(lines, COMING_HEADING).map(c => COMING_FOR.exec(c.title)?.[1]).find(Boolean)
  const named = person ? all.filter(s => new RegExp(`^waiting on ${escaped(person)}\\b`, 'i').test(s.title)) : []
  const own = all.filter(s => OWN_WAITING.test(s.title))
  // Two sections under the same heading are both read: a brief that asks twice still asks.
  const chosen = named.length > 0 ? named : all.length <= 1 ? all : own.length > 0 ? own : all
  return chosen.map(s => s.at)
}

/** The lines of the person's Waiting on section(s); null when the brief has none. */
export const waitingLines = (text: string): string[] | null => {
  const lines = text.split(LINES)
  const at = waitingBounds(lines)
  return at.length > 0 ? at.flatMap(([start, end]) => lines.slice(start + 1, end)) : null
}

/** The text without the person's Waiting on section(s). */
export const withoutWaiting = (text: string): string => {
  const lines = text.split(LINES)
  const drop = new Set(waitingBounds(lines).flatMap(([start, end]) => lines.slice(start, end).map((_, k) => start + k)))
  return drop.size === 0 ? text : lines.filter((_, i) => !drop.has(i)).join('\n').replace(/\n{3,}/g, '\n\n').trim()
}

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

/** The brief's State now, as written. Null when the brief has no such section. */
export const parseStateNow = (text: string): string | null => {
  const lines = sectionLines(text, STATE_HEADING)
  return lines ? lines.join('\n').trim() : null
}

export type WaitingOption = { number: number; label: string; what: string }
/** One ask of Waiting on Mick: its numbered line, and the keyed sub-bullets under it. */
export type WaitingAsk = {
  text: string
  options: WaitingOption[]
  recommend?: string
  blocks?: string
  undo?: string
  /** Sub-lines under the ask that carry no key the format names. */
  notes: string[]
}

const NUMBERED = /^(\d{1,2})[.)]\s+(.*)$/
const SUB_BULLET = /^[-*+]\s+(.*)$/
// A whole line of "none" is passed over; a lone short unnumbered item opening with it ("None — all done.") empties
// the list. One that asks something ("Nothing merges until you approve the PR — approve?") is an ask, and so is
// "Nothing else blocks, but approve the deploy?" beside other asks. hook_helpers.waiting_has_asks mirrors this.
const NOTHING_WAITS = /^(?:none|nothing(?: waits)?)\.?$/i
const SAYS_NONE = /^(?:none|nothing)\b/i
const SAYS_NONE_WORDS = 6
const saysNone = (item: string) =>
  SAYS_NONE.test(item) && !item.includes('?') && item.split(/\s+/).length <= SAYS_NONE_WORDS
const CHECKBOX = /^\[[ xX]\]\s+/
const CHECKED = /^\[[xX]\]\s+/
const indentOf = (line: string) => line.length - line.trimStart().length
// "Recommend: Yes.", "**Recommend:** Yes." (bold is gone by now), "Option 1: dev-hooks — every machine".
const ASK_KEY = /^(recommend(?:ed|ation)?|blocks?|undo|option\s*(\d{1,2}))\s*:\s*(.*)$/i
const OPTION_CUT = /\s+(?:—|–|--?)\s+/

const keyed = (ask: WaitingAsk, key: RegExpExecArray) => {
  const name = (key[1] ?? '').toLowerCase()
  const value = (key[3] ?? '').trim()
  if (key[2]) {
    const cut = OPTION_CUT.exec(value)
    const label = cut ? value.slice(0, cut.index).trim() : value
    ask.options.push({ number: Number(key[2]), label, what: cut ? value.slice(cut.index + cut[0].length).trim() : '' })
  } else if (name.startsWith('recommend')) ask.recommend = value
  else if (name.startsWith('block')) ask.blocks = value
  else ask.undo = value
}

/**
 * The brief's Waiting on Mick asks, in order. Null when the brief has no such section; empty when it says none.
 * Read loosely: a line indented past the asks' own numbers is a sub-line, `-` or `*` bullets, bold or plain keys, a
 * numbered sub-line is an option, and a key line at the start of the line still belongs to the ask above it. A
 * top-level bullet that is no key is an ask of its own; its `[ ]` checkbox goes, and a checked `[x]` item is done,
 * so it and its sub-lines are passed over. Lines inside a fenced block are notes of the ask above. An unnumbered key
 * line before any ask is passed over, and a lone short item that opens with "none" or "nothing" and asks nothing
 * ("None — all done.") says nothing waits. The section is the person's, by waitingLines' rule.
 */
export const parseWaiting = (text: string): WaitingAsk[] | null => {
  const lines = waitingLines(text)
  if (!lines) return null
  const asks: WaitingAsk[] = []
  // The asks' own numbers sit at the first numbered line's indent (markdown allows up to three spaces).
  let top: number | undefined
  let fenced = false
  let none = false
  let checked = false
  for (const line of lines) {
    if (!line.trim()) continue
    const last = asks.at(-1)
    if (togglesFence(line)) fenced = !fenced
    if (FENCE.test(line) || fenced) {
      last?.notes.push(line.trim())
      continue
    }
    const body = strip(line.trim())
    const number = NUMBERED.exec(body)
    const isTop = indentOf(line) <= (top ?? 3)
    if (number && isTop) top ??= indentOf(line)
    const numbered = number && isTop ? number : null
    const raw = numbered ? (numbered[2] ?? '') : (SUB_BULLET.exec(body)?.[1] ?? body)
    const inner = raw.replace(CHECKBOX, '')
    const key = ASK_KEY.exec(inner)
    const sub = !numbered && (key || !isTop || !SUB_BULLET.test(body))
    if (sub && checked) continue
    if (!last && key && !numbered) continue
    if (last && sub) {
      if (key) keyed(last, key)
      // A numbered sub-line is an option: "  1. dev-hooks — every machine".
      else if (number) keyed(last, ASK_KEY.exec(`Option ${number[1]}: ${number[2] ?? ''}`)!)
      else last.notes.push(inner)
      continue
    }
    checked = CHECKED.test(raw)
    if (checked) continue
    if (!numbered && NOTHING_WAITS.test(inner)) continue
    if (asks.length === 0) none = !numbered && saysNone(inner)
    asks.push({ text: inner, options: [], notes: [] })
  }
  return asks.length === 1 && none ? [] : asks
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
