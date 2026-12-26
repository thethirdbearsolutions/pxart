# Authoring bench results

18 drawing session(s). Scores are 1-5 from 2 fresh reviewers per brief; the pack holds each render twice under different ids (review-pack --copies 2), one copy per reviewer. A run's score is the mean of its verdicts; an arm's is the mean of its runs, with the runs' range and sd.

## Quality

| brief | pxart | python | instructed |
|---|---|---|---|
| lamp | 4.00 (runs 4.00-4.00, sd 0.00) | 3.33 (runs 3.00-4.00, sd 0.58) | 4.00 (runs 4.00-4.00, sd 0.00) |
| walk | 3.17 (runs 3.00-3.50, sd 0.29) | 3.17 (runs 2.50-3.50, sd 0.58) | 3.50 (runs 3.00-4.00, sd 0.50) |

## Reviewer agreement

- lamp, reviewer 1: gave both copies of a render the same score for 9 of 9 renders (100%)
- lamp, reviewer 2: gave both copies of a render the same score for 9 of 9 renders (100%)
- lamp, reviewer 1 against reviewer 2: the same score on 9 of 9 renders (100%), within 1 point on 9 (100%)
- walk, reviewer 1: gave both copies of a render the same score for 9 of 9 renders (100%)
- walk, reviewer 2: gave both copies of a render the same score for 9 of 9 renders (100%)
- walk, reviewer 1 against reviewer 2: the same score on 4 of 9 renders (44%), within 1 point on 9 (100%)

## Checkable faults

Runs with each fault, out of the arm's runs (a fault counted once per run however often it happens; `identical` and `same_stride` count frame pairs).

| brief | arm | runs | missing | size | off_palette | half_alpha | identical (pairs) | shuffle | same_stride (pairs) | unlit | holes | off_arm | runs with any |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lamp | pxart | 3 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | 0 | n/a | 0 | 0 |
| lamp | python | 3 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | 0 | n/a | 0 | 0 |
| lamp | instructed | 3 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | 0 | n/a | 0 | 0 |
| walk | pxart | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | n/a | n/a | 0 | 2 |
| walk | python | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | n/a | n/a | 0 | 2 |
| walk | instructed | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | n/a | n/a | 0 | 1 |

n/a: a fault this brief can't have (a shuffle in a still, holes outside a tile).

pxart runs: 6 .px file(s), 0 failing `pxart check`, 0 with a non-ASCII byte.
