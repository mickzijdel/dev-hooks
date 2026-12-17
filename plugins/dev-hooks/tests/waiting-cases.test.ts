import { expect, test } from 'claude-code/testing'

import { waitingLines } from '../hooks/brief'
import { WAITING_CASES } from './waiting-cases'

test('the person’s Waiting on section is picked by the shared rule', async () => {
  for (const c of WAITING_CASES) expect([c.name, waitingLines(c.text)]).toEqual([c.name, c.lines])
})
