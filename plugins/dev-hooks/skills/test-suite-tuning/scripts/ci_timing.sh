#!/usr/bin/env bash
# How long a workflow's runs, jobs and steps take on GitHub Actions, per day: p50 and p90.
#   ci_timing.sh [-R OWNER/REPO] [-n RUNS] [-k PER_DAY] [-b BRANCH_REGEX] [-s MIN_SECONDS] WORKFLOW
# Lists the last RUNS completed runs (default 300). Whole-run times come from that list. For
# jobs and steps it keeps at most PER_DAY runs per day and event (default 5), green ones first,
# and reads their jobs: one API call per kept run, checked against the rate limit before the
# first (the run list's own page calls, one per 100 runs, come on top). Events get
# their own rows: push, pull_request, merge_group and schedule runs differ (a nightly schedule
# run may call live services). Only what succeeded is timed: a failed job stops early.
# Steps are printed when their p50 is at least MIN_SECONDS (default 10) on some day.
# Job logs, when you need them next: gh api --allow-escape-sequences repos/R/actions/jobs/ID/logs
# (without the flag gh drops a log with colour codes and prints nothing on stdout).
set -uo pipefail

repo=""
runs=300
per_day=5
branch=""
min_step=10
while getopts "R:n:k:b:s:" opt; do
  case "$opt" in
    R) repo="$OPTARG" ;;
    n) runs="$OPTARG" ;;
    k) per_day="$OPTARG" ;;
    b) branch="$OPTARG" ;;
    s) min_step="$OPTARG" ;;
    *) exit 2 ;;
  esac
done
shift $((OPTIND - 1))
if [ $# -ne 1 ]; then
  echo "usage: ci_timing.sh [-R OWNER/REPO] [-n RUNS] [-k PER_DAY] [-b BRANCH_REGEX] [-s MIN_SECONDS] WORKFLOW" >&2
  exit 2
fi
for v in "$runs" "$per_day" "$min_step"; do
  if ! [[ "$v" =~ ^[0-9]+$ ]]; then
    echo "ci_timing.sh: -n, -k and -s take a whole number, not: $v" >&2
    exit 2
  fi
done
if ! jq -n --arg b "$branch" '"" | test($b)' >/dev/null 2>&1; then
  echo "ci_timing.sh: -b is not a regular expression jq accepts: $branch" >&2
  exit 2
fi
[ -n "$repo" ] || repo="$(gh repo view --json nameWithOwner -q .nameWithOwner)" || exit 1

# GitHub writes 2026-12-04T10:00:00Z for runs and jobs, and may add fractions or an offset
# for steps
# shellcheck disable=SC2016
TS='def ts: sub("\\.[0-9]+"; "") | if test("Z$") then fromdate else
  capture("^(?<d>.{19})(?<s>[+-])(?<h>[0-9]{2}):(?<m>[0-9]{2})$")
  | (.d + "Z" | fromdate) - (if .s == "+" then 1 else -1 end) * ((.h | tonumber) * 3600 + (.m | tonumber) * 60) end;'

list="$(gh run list -R "$repo" --workflow "$1" --status completed --limit "$runs" \
  --json databaseId,conclusion,event,headBranch,createdAt,startedAt,updatedAt)" || exit 1
list="$(jq --arg b "$branch" '[.[] | select(.headBranch // "" | test($b))]' <<<"$list")"
count="$(jq length <<<"$list")"
if [ "$count" -eq 0 ]; then
  echo "ci_timing.sh: no completed run of workflow '$1' in $repo${branch:+ on a branch matching $branch}" >&2
  exit 1
fi
kept="$(jq -c --argjson k "$per_day" \
  'group_by([.createdAt[0:10], .event])
   | map(sort_by([.conclusion == "success", .createdAt]) | reverse | .[0:$k]) | flatten' <<<"$list")"
calls="$(jq length <<<"$kept")"
jq -r '"runs: \(length), from \(map(.createdAt) | min) to \(map(.createdAt) | max); by event: " +
  (group_by(.event) | map("\(.[0].event) \(length)") | join(", "))' <<<"$list"
echo "job reads: $calls (at most $per_day per day and event)"
if left="$(gh api rate_limit --jq .resources.core.remaining 2>/dev/null)" && [ -n "$left" ]; then
  if [ "$calls" -gt $((left / 2)) ]; then
    echo "ci_timing.sh: $calls calls would use more than half of the $left left this hour (shared by every session on this token); lower -n or -k" >&2
    exit 1
  fi
else
  echo "rate limit unknown: reading anyway"
fi

rows="$(mktemp)"
trap 'rm -f "$rows"' EXIT
jq -r "$TS"' .[] | select(.conclusion == "success" and .startedAt and .updatedAt)
  | [.createdAt[0:10], .event, "run", "(whole run)", ((.updatedAt | ts) - (.startedAt | ts))] | @tsv' \
  <<<"$list" >>"$rows"
skipped=0
while IFS=$'\t' read -r id day event; do
  if ! jobs="$(gh api "repos/$repo/actions/runs/$id/jobs?per_page=100&filter=latest")"; then
    skipped=$((skipped + 1))
    continue
  fi
  if ! jq -r --arg day "$day" --arg event "$event" "$TS"'
    .jobs[] | select(.conclusion == "success" and .started_at and .completed_at) as $j
    | (["job", $j.name, (($j.completed_at | ts) - ($j.started_at | ts))]),
      ($j.steps[]? | select(.conclusion == "success" and .started_at and .completed_at)
        | ["step", $j.name + " / " + .name, ((.completed_at | ts) - (.started_at | ts))])
    | [$day, $event] + . | @tsv' <<<"$jobs" >>"$rows"; then
    skipped=$((skipped + 1))
  fi
done < <(jq -r '.[] | [.databaseId, .createdAt[0:10], .event] | @tsv' <<<"$kept")
[ "$skipped" -eq 0 ] || echo "job reads that failed and were left out: $skipped"

echo
echo "day         event           n    p50    p90  what (seconds; nearest-rank percentiles)"
jq -R -s -r --argjson min "$min_step" '
  def pct($p): sort as $a | $a[(($p * ($a | length)) | ceil) - 1];
  def pad($w): tostring | " " * ($w - length) + .;
  split("\n") | map(select(length > 0) | split("\t")
    | {day: .[0], event: .[1], kind: .[2], name: .[3], s: (.[4] | tonumber)})
  | group_by([.kind, .name, .day, .event])
  | map({kind: .[0].kind, name: .[0].name, day: .[0].day, event: .[0].event,
         n: length, p50: (map(.s) | pct(0.5)), p90: (map(.s) | pct(0.9))})
  | (map(select(.kind == "step")) | group_by(.name)
     | map({key: .[0].name, value: (map(.p50) | max)}) | from_entries) as $peak
  | map(select(.kind != "step" or $peak[.name] >= $min))
  | sort_by([({run: 0, job: 1, step: 2})[.kind], .name, .day, .event])
  | .[] | "\(.day)  \(.event[0:13] | . + " " * (13 - length))  \(.n | pad(3))  \(.p50 | floor | pad(5))  \(.p90 | floor | pad(5))  \(.kind): \(.name)"
' "$rows"
