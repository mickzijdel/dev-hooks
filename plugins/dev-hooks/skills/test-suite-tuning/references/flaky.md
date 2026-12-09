# Flaky tests

A flaky test fails and passes on the same commit. The hard part is not the fix: it is finding
the flakes and then proving a fix worked.

## 1. Find them in CI history, not locally

Local repeats on a fast laptop find almost nothing. Measured (Nov 2026, two Rails apps): 16 full
runs of one suite and 5 of a 149-test system suite, with random seeds, gave zero failures, while
CI history on the second app named two system tests that failed again and again on unrelated
commits. On a busy laptop the opposite happens (third app): five tests failed at a load of 2 to
9 times the core count, and none of them appears in 346 CI runs.

```bash
gh workflow list                                    # use the name as printed; it is not always "CI"
bash $SKILL/scripts/ci_failures.sh -n 200 "<workflow name>"   # in the background: about a second per run
```

**Main is the evidence; the merge queue nearly so.** A queue run tests a pull request merged
with main and the requests ahead of it, so one queue failure may be that change; a test that
fails in the queue at two or more unrelated pull requests is a flake. With a merge queue,
pass `-b` with the branches of both: `-b '^(main|mergify/merge-queue/)'` for Mergify,
`-b '^(main|gh-readonly-queue/)'` for GitHub's own queue. Read pull-request runs only to
count a test at more commits. A test that fails only in nightly `schedule` runs usually
points at a live service the run calls, not at the test.

It reads check-run annotations, not logs: one small API call per run plus one per job, so
state the number before you start. It prints how many calls failed (a rate limit): the
counts are then a lower bound. With a scope, keep only the lines for tests in the scope
list. Read its output in this order:

1. **The date range.** `-n` is a number of runs, not a window: on a busy repo 400 runs is one
   day. Raise `-n` until the range covers two weeks or you reach 1,000 runs, whichever comes
   first, and put the range in the report.
2. **The table**: one line per annotated test, with the number of distinct head commits it
   failed at. Green runs and every attempt of a re-run job are read too, because where the
   runner retries, a flake almost never fails a run: its only record is a "passed on retry"
   annotation, which exists only where a reporter writes one.
3. **Failed or timed-out jobs with no test annotation.** That lane writes none (a runner config with a
   hand-written reporter list, a runner with no GitHub reporter), so its failures are only in
   the logs. The list gives one run id per job; `gh run list --workflow NAME --status failure`
   gives the rest. Fetch each failed run's log once, outside the repo, search it with the
   stack file's pattern, and count each test by distinct head commit:

   ```bash
   mkdir -p /tmp/ci
   gh run view "$id" --log-failed > /tmp/ci/$id.log   # the whole job: megabytes. Search it, never read it.
   ```

   One job's log through the API needs `--allow-escape-sequences`: a log with colour codes
   otherwise comes back empty, with only a warning on stderr, and a search of it finds no
   failing test. Strip the codes before you search:
   `gh api --allow-escape-sequences repos/OWNER/REPO/actions/jobs/ID/logs | sed -E 's/\x1b\[[0-9;]*m//g'`.

If the runner retries and nothing records a retried pass (no annotation, no log line), the
history is blind. Say so, and propose a retry reporter (a reporter that writes one line or
annotation per test that passed only on a retry) as the first finding; then go on with what
the failed runs show.

**A candidate** is a test that fails, or passes only on retry, at two or more unrelated head
commits. One failure on a pull-request or merge-queue branch may be the change under test. Skip
failures in lint, audit or dependency-update jobs.

**Drop what someone already fixed.** In a repo where several people or agent sessions watch
the same red CI, most flakes get a fix within hours (measured, Dec 2026: five of six flakes
seen on main and in the merge queue already had one, and one landed while a session was
editing the same test). For each candidate, after `git fetch`:

1. Note the date of its last failure on main or in the queue.
2. `git log --since=<that date> origin/main -- <test file> <code under it>`, and the open pull
   requests that touch those files: `gh pr list --state open --limit 200 --json number,title,files
   --jq '.[] | select(any(.files[]; .path == "<test file>")) | "\(.number) \(.title)"'` (PR
   search has no path filter). Read each one: drop the test only when a commit or PR is about
   that failure, or CI shows no failure since it, and report it as fixed with the commit or
   PR. A rename or an unrelated edit to the file fixes nothing.
3. Ask the other sessions that are running now which flakes they cover (in Claude Code, the
   session list and their transcripts), and leave theirs alone.
4. On your own branch, `git log HEAD..origin/main -- <files>` shows fixes your branch lacks.
   When a local check fails only on tests your change does not touch, merge `origin/main`
   before you retry or fix anything.

Fetch again just before you edit a test, and check it once more.

Then read each failure message, and every other error in the same log (one "timeout" was a
torn read: a fixture rewrote a JSON file in place while the test polled it). The message
says which kind of flake it is (table below, and the stack file's table), and that matters
more than reproducing it. Two candidates with the same message ("the admin card click does
not navigate in 5 s") have one cause: one fix, not two.

**Before you rerun a suite to see a message,** look for logs you already have: the output a
local hook or check script keeps after a failed full run, and other sessions' scratchpads
(`rg -l "<test title>" <those folders>`). A fresh run on a quiet machine often reproduces
none of the failures (measured: zero of five).

## 2. Reproduce, and measure a rate

1. Run the candidate's file 10 times with retries off
   (`for i in $(seq 10); do <command> FILE > /tmp/rep-$i.log 2>&1 || echo "fail $i"; done`).
   Then slow it down to imitate a CI runner and run 10 more: `taskset -c 0,1 <command>` on
   Linux; on macOS, which has no `taskset`, `taskpolicy -b <command>` (background priority).
   Use growing batches (10, 20, 50) and record failures per batch, with the load: a failure
   that appears only when the load is above the core count is the machine (SKILL.md, Runs).
2. For order dependence, rerun with the failing run's seed, then bisect (stack file). A
   fixed-seed failure can still depend on speed: rerun it at low load before you name the cause.
3. For time dependence, run with a frozen clock at the CI run's time, or in another time zone.

Measured on the two system-test flakes above: 1 failure in 10 runs on 2 cores, 0 in 10 at full
speed, 0 in 20 on 1 core, and 0 in 20 on 2 cores with 2 CPU hogs. **1 in 70 is too rare to prove
a fix locally**: you would need 100 or more runs on each side to see a drop.

**Some flakes need a faster machine than yours**: two events inside one clock tick, a race that
a slow disk or a containerised database hides (measured: 3,000 local tries, 0 failures, for a
test that fails on CI). When the message points at one, do not chase a rate. Force the condition
by hand (the same timestamp, the same random value, the reversed order) and show the test fails
the same way as on CI. That forced failure is the "before"; the same forced run after the fix
is the "after".

### Passes alone, times out under load

A test that times out only in a loaded full run, and passes alone, is a slow test near its
limit, or a stalled machine. Tell which before you change the test:

1. **Get the unloaded time from CI.** The CI log of a green run gives the test's own duration.
   0.8 s against a 5 s limit says the local timeout was the machine; 4 s says the test.
2. **Check swap.** CPU contention slows a test by about the oversubscription ratio (3 to 4×).
   A stall of 25× or more is a worker paged out to swap: `sysctl vm.swapusage` and `vm_stat`
   on macOS, `free -m` and `vmstat 1` on Linux. Compare with the slowdown of the same run's
   retry. Under swap, report the machine and leave the test alone.
3. **Time each statement.** Put a time mark (`performance.now()`, `time.perf_counter()`,
   `Process.clock_gettime`) after each statement of the test and print the gaps; under fake
   timers, take the real clock before the timers are faked, or use the runner's report. The slow
   statement names the fix. Measured: a query by role and name over ~200 elements (0.4 s; a
   query by label is far cheaper), 26 typed keystrokes (0.7 s; paste the text), a fake-timer
   loop of 7,000 steps (3 s), 60 process spawns in a shell-script test.
4. **A cold dynamic import.** Code that imports a module on its first call charges the cold
   load (2 s, measured) to whichever test calls it first. Time the import inside the test to
   see it; import the module at the top of the file to fix it.
5. **Fix only the first timeout in a file.** A test that timed out keeps running, and it
   breaks every later test in the file ("host never rendered"). Fix the first, then rerun.

A negative assertion ("X is not shown") can pass by racing an effect that has not run yet.
Put a short wait before it, once, as a probe: when the test then fails every time, the test
was wrong, not slow.

### Timing assertions

A test that asserts speed ("parses 10,000 rows in under 50 ms", "runs in linear time") fails
whenever the machine is busy. Measured: a single `performance.now()` bound saw 4 to 5× its
idle time in a loaded full run.

1. **Look for a helper first:** `rg -i 'linear.?time|cpu.?time|cpuUsage|timing' <test dirs>`.
   A repo may already have a linear-time helper, and a brief that asks for a new one may not
   know.
2. **Prefer CPU time and a size ratio** over a wall-clock bound: run the code at two sizes
   (full and 1/8, say), measure the CPU time of the thread (`process.threadCpuUsage()`,
   `time.thread_time()`, `Process.clock_gettime(Process::CLOCK_THREAD_CPUTIME_ID)`), and fail
   when the time ratio is well above the size ratio (2× it, say). Load does not move a ratio
   of CPU times.
3. **Probe with a quadratic slowdown**, applied by hand to the code (`hand_bug.py`): the check
   must fail. A constant slowdown passes a ratio check by design and proves nothing.

A check that some call does not wait ("returns before the upload ends") has a different shape
and keeps its bound.

## 3. Fix, with proof

- With a measurable rate (at least 1 in 10): fix, then run the same batch under the same
  slowing. A fix counts when the rate goes to zero over at least 3× the runs it took to see a
  failure. Then remove each part of the fix in turn and rerun; keep only the parts that matter.
  Agent fixes tend to add sleeps and extra waits beside the one change that matters.
- With a rate too low to measure: fix the mechanism the error message names, say in the commit
  that the fix is unproven, and check CI history again after a few weeks. Do not loop CI jobs to
  measure: they cost Actions minutes.
- An order dependence that only your shuffled runs show (CI may never shuffle) is still a
  defect in the tests: fix it when the fix stays inside the test file, otherwise report it.
- After three attempts that do not lower the rate: quarantine the test with an owner and an
  expiry, and report it.
- The rule against waits is about waiting for work to finish. A wait for the clock itself to
  move (to leave a millisecond or a second) is right when the test needs two different
  timestamps, and the test then asserts that they differ.

## Playwright end-to-end flakes

The failure message says what the test waited for, not why the page did not get there. The
trace says why.

1. **Read the test's own record first.** When CI uploads the JSON report as an artifact, each
   attempt of the test carries its error text and attachments there: the numbers, before you
   guess. With the dot and GitHub reporters, Playwright names a test in the log only in its
   failure and flaky lists (`[project] › e2e/<spec>.spec.ts:<line>`).
2. **Unzip the trace** into a new folder per trace (`unzip -o trace.zip -d DIR`; `-o` stops
   the prompt when the folder is reused, but old files stay). It holds `N-trace.trace`
   (actions as `before`/`after` lines with `startTime`, console lines) and `N-trace.network`
   (`resource-snapshot` lines whose `.snapshot` is a HAR entry: `startedDateTime`,
   `request.method`, `request.url`, `response.status`).
3. **Put the three on one timeline**: actions, console lines and requests, sorted by time.
   Action times are monotonic milliseconds and request times are wall-clock dates; the
   trace's `context-options` line gives a `wallTime` and a `monotonicTime` taken together,
   which convert one into the other. Check these field names on the first trace you read.
   The cause is usually a gap of tens of milliseconds that no single file shows: measured,
   a click landed 60 ms after the page's load-time POST started.
4. **A common React cause:** an async handler that reads hook state after an `await` reads
   the render it was created in (a stale closure), so a fast click sees "preparing" for
   ever. Fix the component: give the hook an awaitable `settled()` (a promise for the work
   in flight) and await it in the handler. Wider test waits hide it and leave the bug for
   users.

## Kinds of flake, by message

The stack file has the rows for your framework. These hold everywhere:

| Message | Likely cause | Fix |
|---|---|---|
| Fails near midnight, month end or DST | Time | Freeze the clock in the test; never compare a local date with a UTC timestamp. |
| Ordering of a list | A query with no `ORDER BY` | Add the order. Only when the order is not part of the behaviour, compare sorted lists. |
| Two rows or events "at the same time" | Two timestamps inside one clock tick | Assert on what must differ, and make the clock move between the two (see the last point of section 3). |
| A timeout on a test that takes seconds when the machine is quiet | The test is near its timeout and the runner was busy | Find the slow statement ("Passes alone, times out under load") and make the test do less there (read the files once, not once per case). A longer timeout is a looser assertion. |
| "Took longer than N ms" on a speed check | A wall-clock bound under load | A CPU-time ratio between two sizes ("Timing assertions"). |
| Passes alone, fails in the suite | State that one test leaves for the next | Bisect with the seed (stack file); reset the state in teardown. |
