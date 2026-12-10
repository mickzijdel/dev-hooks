// The living brief a session keeps (trials/readable-output.md in Mick's claude-config): where
// it lives, and its Path and Coming up for Mick sections. Pure, with no imports: the asks
// plugin ships a byte-identical copy (it installs without dev-hooks), pinned by
// tests/test_brief_parity.py.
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

export type StepState = 'done' | 'now' | 'next'
export type StepOwner = 'claude' | 'mick' | 'wait'
export type Step = { state: StepState; owner: StepOwner; text: string; when?: string }
export type Upcoming = { when: string; what: string; trigger?: string }

const HEADING = /^\s*#{1,6}\s+(.*?)\s*#*\s*$/
const ITEM = /^\s*[-*+]\s+(?:\[[ xX]\]\s+)?(.*)$/
const STEP = /^(done|now|next)(?:\s*[,(/]\s*(mick|me|you|wait|waiting)\)?)?\s*:\s*(.+)$/i
// An older brief wrote a step of Mick's or a wait with no state: it is still to come.
const BARE_OWNER = /^(mick|wait|waiting)\s*:\s*(.+)$/i
const ROUGH_TIME = /\s*\((~[^)]*)\)\s*$/
const NONE = /^(?:none|nothing)(?:\s.*)?\.?$/i

const strip = (text: string) => text.replace(/\*\*|__/g, '').trim()

/** The lines under the first heading `name` matches, up to the next heading. Null when there is none. */
export const sectionLines = (text: string, name: RegExp): string[] | null => {
  const lines = text.split('\n')
  const start = lines.findIndex(line => name.test(strip(HEADING.exec(line)?.[1] ?? '')))
  if (start < 0) return null
  const end = lines.findIndex((line, i) => i > start && HEADING.test(line))
  return lines.slice(start + 1, end < 0 ? undefined : end)
}

/** The text without the section `name` matches: its heading and its lines. */
export const withoutSection = (text: string, name: RegExp): string => {
  const lines = text.split('\n')
  const start = lines.findIndex(line => name.test(strip(HEADING.exec(line)?.[1] ?? '')))
  if (start < 0) return text
  const end = lines.findIndex((line, i) => i > start && HEADING.test(line))
  return [...lines.slice(0, start), ...(end < 0 ? [] : lines.slice(end))].join('\n').replace(/\n{3,}/g, '\n\n').trim()
}

export const PATH_HEADING = /^path$/i
export const COMING_HEADING = /^coming up(?: for \S+)?$/i

const owner = (word: string | undefined): StepOwner => {
  const w = (word ?? '').toLowerCase()
  return w === '' ? 'claude' : w.startsWith('wait') ? 'wait' : 'mick'
}

const withTime = (text: string): { text: string; when?: string } => {
  const time = ROUGH_TIME.exec(text)
  return time ? { text: text.slice(0, time.index).trim(), when: (time[1] ?? '').trim() } : { text: text.trim() }
}

/** The brief's Path as steps. Null when the brief has no Path, or no line in it has a state. */
export const parsePath = (text: string): Step[] | null => {
  const lines = sectionLines(text, PATH_HEADING)
  if (!lines) return null
  const steps: Step[] = []
  for (const line of lines) {
    const item = strip(ITEM.exec(line)?.[1] ?? '')
    const step = STEP.exec(item)
    const bare = step ? null : BARE_OWNER.exec(item)
    if (step) steps.push({ state: (step[1] ?? 'next').toLowerCase() as StepState, owner: owner(step[2]), ...withTime(step[3] ?? '') })
    else if (bare) steps.push({ state: 'next', owner: owner(bare[1]), ...withTime(bare[2] ?? '') })
  }
  return steps.length > 0 ? steps : null
}

/** "step 3 of 5": the first step marked now, else the first not done. */
export const position = (steps: Step[]): { at: number; of: number } => {
  const now = steps.findIndex(s => s.state === 'now')
  const open = steps.findIndex(s => s.state !== 'done')
  const at = now >= 0 ? now + 1 : open >= 0 ? open + 1 : steps.length
  return { at, of: steps.length }
}

const TRIGGER = /\s+(?:—|–|--)\s+/

/** The brief's Coming up for Mick items. Null when the brief has no such section; empty when it says none. */
export const parseComingUp = (text: string): Upcoming[] | null => {
  const lines = sectionLines(text, COMING_HEADING)
  if (!lines) return null
  const items: Upcoming[] = []
  for (const line of lines) {
    const item = strip(ITEM.exec(line)?.[1] ?? '')
    if (!item || NONE.test(item)) continue
    const colon = item.indexOf(': ')
    const when = colon > 0 && colon <= 30 ? item.slice(0, colon).trim() : ''
    const rest = when ? item.slice(colon + 2).trim() : item
    const cut = TRIGGER.exec(rest)
    items.push({
      when: when || 'some time',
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
