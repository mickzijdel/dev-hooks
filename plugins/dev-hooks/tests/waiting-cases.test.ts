import { expect, test } from 'claude-code/testing'

import { parseWaiting, waitingLines } from '../hooks/brief'
import { WAITING_CASES } from './waiting-cases'

test('the person’s Waiting on section is picked by the shared rule', async () => {
  for (const c of WAITING_CASES) expect([c.name, waitingLines(c.text)]).toEqual([c.name, c.lines])
})

test('whether the section holds an ask follows the shared rule', async () => {
  for (const c of WAITING_CASES.filter(c => c.asks !== undefined))
    expect([c.name, (parseWaiting(c.text)?.length ?? 0) > 0]).toEqual([c.name, c.asks])
})

test('a numbered ask that opens with a key word keeps its text', async () => {
  expect(parseWaiting('## Waiting on Mick\n1. Recommendation: ship Friday. Agree?')?.map(a => a.text)).toEqual([
    'Recommendation: ship Friday. Agree?',
  ])
})
