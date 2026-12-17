export type Segment = { name: string; tokens: number; color: string; kind: 'used' | 'free' | 'buffer' }
export type Snapshot = { segments: Segment[]; totalTokens: number; maxTokens: number; percentage: number }

// Session facts, kept in $.store under `facts:<session id>`.
export type RepoEdits = { root: string | null; files: string[]; added: number; bySubagent: number }
export type Facts = {
  updatedAt: number
  skills: { skill: string; at: number }[]
  agents: { description: string; subagentType: string; at: number }[]
  // root null: edited outside any git repo (scratchpad, memory dir, ~/.claude).
  repos: RepoEdits[]
  stops: { at: number; block: string | null }[]
  // Per file, when an Edit/Write last touched it: the evidence window for Stop nudges.
  lastEdit?: Record<string, number>
  // Per path a Bash command wrote to (the skill-candidate queue, as SKILL_QUEUE_WRITE_RE matched
  // it), when last: the queue writes `cat >> … <<EOF` makes, which lastEdit never sees.
  bashNamed?: Record<string, number>
  // Stop nudges this session: one per hook reason the Stop orchestration returned.
  nudges?: Nudge[]
}

// Stop-nudge outcomes. A nudge is pending until a later Stop (or the session's end)
// resolves it from what the session did after it fired.
export type NudgeOutcome = 'acted' | 'ignored' | 'declined' | 'unknown'
export type Nudge = {
  hook: string
  at: number
  // The reason's first line, cut short.
  summary: string
  // Files the reason named (debug-leftover, missing-test).
  files?: string[]
  outcome?: NudgeOutcome
  resolvedAt?: number
  evidence?: string
}
// One resolved nudge, as kept across sessions in $.store under `nudgeOutcomes`.
export type NudgeRecord = {
  hook: string
  session: string
  at: number
  resolvedAt: number
  outcome: NudgeOutcome
  evidence: string
}
export type NudgeCounts = { fired: number } & Record<NudgeOutcome, number>

// The session-status pane's record of the session, kept in $.state under `statusPane`.
// EndReport is what a turn left for the pane: from a session that predates the brief as the
// source of status, the labelled lines of its final message (the fallback); from a Summarize
// press, the brief sections the fork wrote. yourMove: undefined when it states no asks at all,
// which is not the same as "nothing".
export type EndReport = { status?: string; doneWhen: string[]; changed: string[]; notChecked: string[]; yourMove?: string[] }
export type Brief = { doing: string; doneWhen: string[] }
export type TurnEnd = 'answer' | 'aborted' | 'refusal' | 'error'
export type TurnRecord = {
  id: string
  startedAt: number
  // Started by a prompt the person typed: it opens the window of turns the pane reads.
  typed: boolean
  endedAt?: number
  end?: TurnEnd
  calls: number
  edits: number
  // What the pane keeps of the final message: its first line, and whether it ends on a question.
  lastSaid?: string
  asksQuestion?: boolean
  // An open turn waiting on a question in the chat (AskUserQuestion, the guard dialog).
  asking?: boolean
  // The turn wrote the status file (isStatusFile) with Write or Edit: its report is the brief.
  briefed?: boolean
  report?: EndReport | null
  summary?: EndReport
  summaryError?: string
}
export type RepoCommits = { repo: string; commits: number; lastCommitAt: number; lastPushAt?: number }
// id: a background task's, so its age survives the next Stop's list.
export type BackgroundItem = { label: string; since: number; id?: string }
export type StatusPaneState = {
  turns: TurnRecord[]
  turnsTotal: number
  brief: Brief | null
  repos: RepoCommits[]
  background: BackgroundItem[]
  startedAt: number
  // The status file this session last wrote (isStatusFile); the pane draws it from disk.
  statusFile?: string
  // When the record last changed: the pane shows it, so a stale pane is visible.
  updatedAt?: number
}


declare module 'claude-code' {
  interface PluginState {
    'dev-hooks': {
      contextBarShown: boolean
      contextBarSnapshot: Snapshot | null
      guardTimedOut: Record<string, string>
      emailsAllowedTo: Record<string, string[]>
      // What the desktop app's Auto-fix events said, by when (ms): `owner/repo#N`, or `*`.
      autoFixSeen: Record<string, number>
      // What the CI watch last reported per `owner/repo@sha` (reportKey in ci-watch.ts).
      ciReported: Record<string, string>
      statusPane: Shaped<StatusPaneState>
    }
  }
}
