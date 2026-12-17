/** What one session is waiting on the person for. */
export type Ask = {
  /** The id of the session that asks. */
  session: string
  /** A short name for that session: the title the app gave it, else its first prompt, else its folder. */
  label: string
  /** What the ask is about, in one phrase a small model wrote. Absent until that call answers, and when it fails. */
  topic?: string
  /** The minutes of agent work an answer starts, as the same call judged it. Absent until that call answers, and when it fails. */
  work?: number
  /** The desktop app's id for the session (`local_…`), which its deep link takes. Absent outside the desktop app. */
  host?: string
  /** When the ask was recorded, in `$.clock.now()` milliseconds. */
  at: number
  /**
   * `move` is the session brief's Waiting on Mick asks at the end of a turn (from a session that predates them, its
   * reply's old "Your move" block); `question` is an open AskUserQuestion dialog.
   */
  kind: 'move' | 'question'
  /** What the person must do or decide, as markdown. */
  move: string
  /** The "Changed" line, or empty. */
  changed: string
  /** What else stands above the "Details (skippable)" line, as markdown. */
  context: string
  /** The person set the ask aside: it is not counted as waiting, and is listed apart until brought back. */
  later?: true
}

/** A session the mod runs in, whether or not it is waiting on the person. */
export type Presence = {
  session: string
  label: string
  /** `running` from the start of a turn to its end. */
  state: 'running' | 'idle'
  /** When the state began, in `$.clock.now()` milliseconds. */
  at: number
}

/** What the pane last did for the person, kept in view so the action can be followed up or put back. */
export type Receipt = {
  session: string
  label: string
  /** The text that was sent; empty when an ask was cleared and nothing was sent. */
  sent: string
  /** How to undo what the answer started, as the session stated it; empty when it stated nothing. */
  undo: string
  /** The ask that was cleared with nothing sent, so "Put back" can restore it. */
  cleared?: Ask
  /** When the answered ask was recorded: an ask with this time back in the list means the answer was not delivered. */
  askAt?: number
}

/** What a session's brief says will come to the person, read from its Path and Coming up for Mick sections. */
export type Coming = {
  session: string
  label: string
  /** The desktop app's id for the session, as on an ask. */
  host?: string
  /** Where the session is on its Path ("step 3 of 5"); absent when the brief has no Path. */
  step?: { at: number; of: number }
  /** The brief's Coming up for Mick items, as written; empty when it lists none. */
  items: { when: string; what: string; trigger?: string }[]
}

/** Where a session's brief file is: the last brief it wrote with Write or Edit. */
export type BriefFile = {
  session: string
  path: string
  /** How many times the session has written its brief: an answered ask stays hidden until the next write. */
  writes?: number
}

/** An ask the person answered (in the pane, by Seen, or by typing while it showed), and the brief write it saw. */
export type HandledAsk = { session: string; move: string; writes: number }

/** The answers the person has set on a batch of asks so far: the items flipped from what the session recommends. */
export type BatchPicks = { session: string; at: number; flipped: number[] }

/** The pane's own state in one session. */
export type PaneView = {
  /** The session whose ask is the memo; null shows the first in order. */
  focus: string | null
  /** `view` shows buttons with keys; the others show one text field and no keys. */
  mode: 'view' | 'reply' | 'followup' | 'prompt'
  /** The session a new prompt goes to, in `prompt` mode. */
  target: string | null
  receipt: Receipt | null
}

declare module 'claude-code' {
  interface PluginState {
    asks: {
      list: Shaped<Ask[]>
      sessions: Shaped<Presence[]>
      view: Shaped<PaneView>
      pending: Shaped<string[]>
      coming: Shaped<Coming[]>
      picks: Shaped<BatchPicks | null>
    }
  }
}
