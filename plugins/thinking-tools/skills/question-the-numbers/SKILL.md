---
name: question-the-numbers
description: Use when analysing data or drawing a conclusion from numbers - a query result, metric, dashboard, survey, experiment or A/B test, before-and-after comparison, impact or cost-effectiveness estimate - and before reporting a finding drawn from data or recommending a decision from one. Also on "what does the data say", "did X work", "is this significant", "which option do the numbers favour", "sanity-check this analysis". Not for chart design (practical-charts) or which fields a view shows (data-before-design).
---

# Question the numbers

Most wrong conclusions from data are not maths errors. They come from a missing comparison, a
broken denominator, a biased sample, or a result that was a bug. These questions combine standard
statistics with effective-altruism habits from cost-effectiveness work such as GiveWell's and
80,000 Hours': ask what would have happened anyway, respect base rates, expect heavy tails, and
say how sure you are.

**Ask every question that applies; report only what changed the answer.** The questions are your working,
not the reader's. A short answer that is right beats a long one that shows its checklist.

## 1. Before you look

1. **What decision does this change?** Name it, and the result that would flip it. If no
   plausible result changes what anyone does, say so in one line and answer cheaply.
2. **What do I expect, and how sure am I?** Note a prediction privately before the query, so
   the data can surprise you. Don't print it.
3. **Which metric, comparison and subgroups?** Fix them now. Choosing after seeing the data
   finds patterns in noise: label any later cut as post hoc, a lead to test rather than a
   finding.

## 2. Check the data before the answer

4. **What exactly does each number count?** Definition, filter, time window, unit. Is a row a
   person, an event or an attempt? Is a change in percentage points or per cent, absolute or
   relative?
5. **Read raw rows.** Ten real records plus the extremes. Look for duplicates (by the real key,
   such as email, not the row ID), nulls, test data, impossible values, and rows that arrived
   in one batch. Reconcile totals with a number you trust.
6. **If a result is surprising, suspect a bug first** (Twyman's law). Recheck the join, filter
   and units before you explain it.

For a plain count or lookup, phases 1 and 2 are the whole job: give the number, plus one line if
a check changed it ("20 rows, but 2 are people we already had: 18 new").

## 3. Run each question whose trigger applies

| Trigger | Question |
| --- | --- |
| You claim an effect or impact | **Compared to what?** What would have happened anyway? A before-and-after is not a comparison: trends, seasons, one-off events and regression to the mean move numbers too. Check a second "before" window: a baseline that was itself a spike can flip the conclusion. Is the effect replacing something that would have happened through another route? |
| You report a count or total | **What is the denominator?** Per search, person, hour or pound. A bigger group produces more of everything. A pooled rate (total leads over total searches) differs from an average of per-item rates; say which you used. |
| The period or cohort is recent | **Is it complete?** A month in progress looks like a dip, and recent cohorts haven't had time to convert or be rated. Compare like ages. |
| The data is a sample, survey or opt-in group | **Who is missing?** Report the response rate. Compare who answered with who didn't on anything you know about both. |
| You compare groups | **What else differs between them?** Who chose which group, and when? Check that the effect holds inside the subgroups that explain the difference, such as who was targeted (Simpson's paradox). |
| Small numbers, a single run, or many cuts and metrics checked | **Could this be noise?** Compute a range, not a point. Check twenty cuts and expect one false hit. To propose a test, state the smallest effect worth detecting and compute the sample size for it. |
| You picked the best of several options or estimates | **Am I overrating the winner?** The top of many noisy estimates is too high on average (winner's curse). Shrink the noisier estimates more toward the group mean, say how, and label raw and adjusted figures. If you can't estimate the noise, say the winner is likely overstated and give no adjusted figure. |
| Values are heavy-tailed (money, impact, sizes) | **Do a few cases drive it?** Show the median, the total and the result without the top case beside the mean. Don't delete an outlier as a typo without checking: in heavy-tailed work the outliers may be the point. |
| You extrapolate: scale up, spend more, extend | **Marginal or average?** The next unit is usually worth less than the average one. Is there enough supply for 10x? |
| The metric is a target people are rewarded for | **Does it still track the goal?** Rewarded measures drift (Goodhart's law). Check quality, not only volume. |
| The result is what you or the asker hoped | **Why is it this convenient?** Give it the scrutiny you'd give an unwelcome result. |

## 4. Before you share

7. **Recompute every number you state.** Ranges, sample sizes, overlaps and percentages are
   computed, never estimated from memory.
8. **Does a Fermi estimate agree?** A rough calculation from known totals should land within
   about 3x; a bigger gap is a finding to explain. "£60k at £50 each is 1,200 signups, four times this year's total" is a finding.
9. **What is the strongest other explanation, and is there a crucial consideration** that would
   flip the sign (a harm, a displaced alternative, an uncounted cost)?

## How to write the answer

1. **The answer first,** in one or two sentences, including when it is "the data doesn't show
   that".
2. **The number they can use** in place of the misleading one: the like-for-like rate, the
   median, the net count, the accurate rewording of their claim. A rewording must stay true for
   a reader who takes it at face value: keep the denominator in it ("of the 16% who answered"),
   and don't swap in a flattering subgroup.
3. **Why the headline misleads,** with only the findings that changed the answer. Name a concept
   in brackets when it helps the reader look it up (winner's curse, Simpson's paradox).
4. **What to do next:** the test or data that would settle it, sized.
5. **One closing line on confidence, under 25 words:** how sure you are, checked or inferred, and
   the one fact that would change the answer.

Aim for the length of a good chat reply, about 150 to 300 words, unless the reader asked for
depth. Don't add a checklist, a recap of the method, priors or a block that repeats the body. Caveats
that don't change the answer are left out. A caveat that does is a finding: put it in step 3.

## Common mistakes

- **Showing the working instead of the answer.** The reader wants the corrected number and what
  to do, not a tour of the questions.
- **Explaining a surprising number before checking it.** Most surprises are joins and filters.
- **A point estimate with no range** from 30 cases.
- **Listing caveats instead of resolving them.** "Could be confounded" is a question to check,
  not a disclaimer to append.
- **Treating a recommendation to delete an outlier as safe.** Show results with and without it.
