import { FENCE, togglesFence, type WaitingAsk } from './brief'

export type ParsedAsk = { move: string; changed: string; context: string }

// A batch item's lines are joined into one sentence run, so each prose line ends in a stop. A line that already
// ends in one, a colon or code, and a fence or a line inside one, keep what they have.
const ends = (text: string) => (/[.?!:`]$/.test(text) ? text : `${text}.`)
const noteLines = (notes: string[]): string[] => {
  let fenced = false
  return notes.map(n => {
    const isCode = fenced || FENCE.test(n)
    if (togglesFence(n)) fenced = !fenced
    return `   ${isCode ? n : ends(n)}`
  })
}
const optionLine = (o: WaitingAsk['options'][number]) => `${o.label}${o.what ? ` — ${o.what}` : ''}`

/**
 * The brief's Waiting on Mick asks written as the move `describe` reads, so the memo draws them as it drew a reply's
 * "Your move" block: one ask with its options and `**Recommend:**`/`**Blocks:**`/`**Undo:**` lines, or, for two and
 * more, a batch ("2 asks", then a numbered list) answered item by item. Null when nothing waits.
 */
export function briefMove(asks: WaitingAsk[]): ParsedAsk | null {
  if (asks.length === 0) return null
  if (asks.length > 1) {
    const items = asks.map((a, i) =>
      [
        `${i + 1}. ${ends(a.text)}`,
        ...noteLines(a.notes),
        ...a.options.map(o => `   Option ${o.number}: ${ends(optionLine(o))}`),
        ...(a.recommend ? [`   Recommend: ${ends(a.recommend)}`] : []),
        ...(a.blocks ? [`   Blocks: ${ends(a.blocks)}`] : []),
        ...(a.undo ? [`   Undo: ${ends(a.undo)}`] : []),
      ].join('\n'),
    )
    return { move: [`${asks.length} asks; answer each by number.`, ...items].join('\n'), changed: '', context: '' }
  }
  const [a] = asks as [WaitingAsk]
  // "Option 2." in Recommend names the option the memo marks, the way "I recommend 2" did in a reply.
  const picked = /^option\s*(\d{1,2})\b/i.exec(a.recommend ?? '')?.[1]
  const intro = a.options.length > 0 && picked ? `${a.text} I recommend ${picked}.` : a.text
  const labels = [
    ...(a.recommend ? [`**Recommend:** ${a.recommend}`] : []),
    ...(a.blocks ? [`**Blocks:** ${a.blocks}`] : []),
    ...(a.undo ? [`**Undo:** ${a.undo}`] : []),
  ]
  const move = [
    [intro, ...a.notes, ...a.options.map(o => `${o.number}. ${optionLine(o)}`)].join('\n'),
    ...(labels.length > 0 ? [labels.join('\n')] : []),
  ].join('\n\n')
  return { move, changed: '', context: '' }
}

const DETAILS = /^\s*Details \(skippable\)\s*$/im
/** The label opens a line: a reply that only mentions it inside a sentence states no move. */
const MOVE = /^[ \t]*\*\*Your move:\*\*/im
/** The line that links the session's brief file: a pointer, not context for the decision. */
const BRIEF_LINE = /^Brief:.*$/im
const CHANGED = /\*\*Changed:\*\*/i
/** A bold label that opens a line, as `**Risk:**`: where the "Changed" text ends. */
const NEXT_LABEL = /^\*\*[^*\n]+:\*\*/m
/** A move whose first line says nothing is needed. "None of the tests pass. Decide…" is an ask, so "none" must stand alone. */
const NOTHING = /^(nothing\b|no action\b|none\s*[.!]?\s*$)/i

/**
 * Reads the "Your move" block that opens a reply. Null when the reply has none, or when the move is "nothing".
 * Only the text above the "Details (skippable)" line is read.
 */
export function parseAsk(answer: string): ParsedAsk | null {
  const head = answer.split(DETAILS)[0] ?? ''
  const moveAt = head.search(MOVE)
  if (moveAt < 0) return null
  const afterMove = head.slice(moveAt).replace(MOVE, '')
  const changedAt = afterMove.search(CHANGED)
  const move = (changedAt < 0 ? afterMove : afterMove.slice(0, changedAt)).trim()
  if (!move || NOTHING.test(move.split('\n')[0]!.trim())) return null
  if (changedAt < 0) return { move, changed: '', context: '' }
  const afterChanged = afterMove.slice(changedAt).replace(CHANGED, '')
  const labelAt = afterChanged.search(NEXT_LABEL)
  const changed = (labelAt < 0 ? afterChanged : afterChanged.slice(0, labelAt)).trim()
  const context = labelAt < 0 ? '' : afterChanged.slice(labelAt).replace(BRIEF_LINE, '').trim()

  return { move, changed, context }
}

const OPTION = /^\s*(\d{1,2})[.)]\s+(.*)$/
/** The numbers that stand right after "I recommend": "I recommend 1 and 2", "Recommended: option 3". */
const RECOMMENDS =
  /(?:^|\s)(?:I recommend|Recommended:|Recommendation:)\s*(?:(?:options?|routes?|choices?|steps?)\s*)?(\d{1,2}(?:\s*(?:,|and|&|\+)\s*\d{1,2})*)\b/i

export type MoveChoice = {
  /** What stands around the numbered list: the decision in a sentence or two. */
  intro: string
  /**
   * The numbered items, each with its continuation lines joined on. `number` is the item's place in the list, so
   * every option has its own key even when the list repeats or restarts its numbers.
   */
  options: { number: number; text: string }[]
  /** The options the intro recommends, as "I recommend 1 and 2 together". */
  recommended: number[]
}

/** Splits a move into its intro and its numbered options. A move with no numbered list is all intro. */
export function moveChoice(move: string): MoveChoice {
  const intro: string[] = []
  const options: MoveChoice['options'] = []
  const written: number[] = []
  // A blank line after the list closes it: what follows is prose about the choice, not more of the last option.
  let isClosed = false
  for (const line of move.split('\n')) {
    const item = OPTION.exec(line)
    if (item) {
      written.push(Number(item[1]))
      options.push({ number: options.length + 1, text: item[2]!.trim() })
      isClosed = false
    } else if (options.length === 0 || isClosed) intro.push(line)
    else if (line.trim()) options.at(-1)!.text += ` ${line.trim()}`
    else isClosed = true
  }
  const introText = intro
    .join('\n')
    .replace(/\n\s*\n+/g, '\n')
    .trim()
  const named = (RECOMMENDS.exec(introText)?.[1]?.match(/\d{1,2}/g) ?? []).map(Number)
  // A recommendation names an option by the number the session wrote; the first item with that number is meant.
  const recommended = named.map(n => written.indexOf(n) + 1).filter(place => place > 0)

  return { intro: introText, options, recommended }
}

/**
 * The session's title as the app last set it, from the `"customTitle":"…"` matches a grep of the transcript printed,
 * oldest first. Empty when the transcript holds none.
 */
export function titleFrom(matches: string): string {
  const last = matches.trim().split('\n').pop() ?? ''
  try {
    const title = (JSON.parse(`{${last}}`) as { customTitle?: unknown }).customTitle
    return typeof title === 'string' ? title.trim() : ''
  } catch {
    return ''
  }
}

/** A reply says what comes next at its end. */
const REPLY_TAIL = 6000

/** What the small model is asked. `reply` is the whole reply: its details say what work is still to come. */
export function topicPrompt(session: string, parts: ParsedAsk, reply = ''): string {
  return [
    'An AI coding assistant ended its turn with a request to its user. Answer in exactly two lines, no preamble.',
    'Line 1: the subject of that request as one plain phrase of at most 9 words, so the user sees at a glance what',
    'the decision is about. Name the concrete thing, not the act of deciding. No quotes, no full stop.',
    'Line 2: a whole number of minutes and nothing else: how long AI agents will then work without the user, once',
    'the user answers. Count the work this assistant does next, and the work of other tasks or sessions the request',
    'says are waiting on the answer. 0 when an answer starts no work, as for a finished task or a review to read.',
    '',
    `Session: ${session}`,
    `Request: ${parts.move}`,
    parts.changed && `What changed: ${parts.changed}`,
    parts.context && `Context: ${parts.context}`,
    reply && `The whole reply, for what work remains:\n${reply.slice(-REPLY_TAIL)}`,
  ]
    .filter(line => line !== '')
    .join('\n')
}

/** Only a bare count of minutes is read: "2 hours" or "90-120" would be misread as 2 or 90. */
const MINUTES = /^(?:about |around |~)?(\d{1,4})(?: ?min(?:ute)?s?)?\.?$/i
/** No estimate ranks an ask above a day's work. */
const MOST_MINUTES = 1440

/** The small model's last two lines, so a preamble is passed over. A last line that is no count of minutes gives none. */
export function topicFrom(text: string): { topic: string; work?: number } {
  const lines = text
    .split('\n')
    .map(line => line.replace(/^\s*Line \d:\s*/i, '').trim())
    .filter(Boolean)
  const minutes = lines.length > 1 ? MINUTES.exec(lines.at(-1)!)?.[1] : undefined
  const topic = (minutes ? lines.at(-2)! : (lines[0] ?? '')).replace(/[."]+$/, '')

  return { topic, ...(minutes ? { work: Math.min(Number(minutes), MOST_MINUTES) } : {}) }
}

const TAGGED_BLOCK = /<([a-z][a-z-]*)\b[^>]*>[\s\S]*?<\/\1>/gi

/** A session's name from its first prompt: reminders and command tags left out, one line, at most `length` characters. */
export function sessionName(prompt: string, length: number): string {
  const text = prompt.replace(TAGGED_BLOCK, ' ').replace(/\s+/g, ' ').trim()

  return text.length > length ? `${text.slice(0, length)}…` : text
}

/** Whether the reply states a move at all above the details line. A reply that states none leaves an earlier ask open. */
export function statesMove(answer: string): boolean {
  return MOVE.test(answer.split(DETAILS)[0] ?? '')
}

/** The questions of an AskUserQuestion call as markdown, each with its options. */
export function questionText(input: unknown): string {
  const questions = (input as { questions?: unknown } | null)?.questions
  if (!Array.isArray(questions)) return ''

  return questions
    .map(q => {
      const one = q as { question?: unknown; options?: unknown }
      const options = Array.isArray(one.options)
        ? one.options.map(o => `- ${String((o as { label?: unknown }).label ?? '')}`).join('\n')
        : ''

      return `${String(one.question ?? '')}\n${options}`.trim()
    })
    .join('\n\n')
}
