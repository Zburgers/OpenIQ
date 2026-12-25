# How OpenIQ works out its numbers

This page is for anyone who wants to check the IQ estimate or the personality percentiles. Exact scoring rules are in [`SCORING_SPEC.md`](../psychometrics/SCORING_SPEC.md).

## The test

- The puzzles come from the Open Matrices Item Bank: 220 matrices, each built from one to five rules, answered by 2,572 medical-school applicants ([Koch et al., 2022](https://doi.org/10.3390/jintelligence10030041)).
- OpenIQ's form `gf-omib-v0.1` has 24 of them, chosen to measure well across ability levels: 4 with one rule, 5 with two, 6 with three, 5 with four and 4 with five. They run from easy to hard, after three practice puzzles.
- You build each answer by switching 20 drawing elements on or off. An answer is right only if all 20 match. A skipped puzzle counts as wrong. Puzzles you never reached are left out.
- A separate six-puzzle form is used for all development, so nobody working on the app needs to see the real one.

## From answers to ability

OpenIQ uses the two-parameter logistic model with the item values published by Koch et al. The chance of a right answer is

```text
P(right) = 1 / (1 + exp(-a * (theta - b)))
```

`theta` is ability, `b` is the puzzle's difficulty, and `a` is how sharply it separates people. The estimate is the average of the posterior for theta (EAP) with a standard normal prior, computed on a fixed grid. The same answers always give the same score.

## From ability to IQ

This is the weakest step, because the item bank has no general-population norms. OpenIQ places the study's applicants on the IQ scale by assumption:

```text
IQ = M + S * (theta - mu) / sigma
```

| Symbol | Meaning | Assumed value | Basis |
|---|---|---|---|
| `M` | Average IQ of the applicants | 110, SD 5 | Not measured. [Uttl et al. (2024)](https://doi.org/10.14293/pr2199.000694.v2) report about 102 for undergraduates; a small [German engineering sample](https://doi.org/10.1017/s0021932013000266) averaged 116 |
| `S` | Spread of IQ among them | 13, SD 1.5 | Koch et al. expected a narrower spread among applicants |
| `mu` | Their average theta | 0.3, SD 0.2 | Estimated in [`SCALE_CHECK.md`](../studies/002-omib-replication/SCALE_CHECK.md) |
| `sigma` | Their spread in theta | 0.9, SD 0.1 | Same check |

The 95% range comes from 32,768 fixed draws that vary your ability and all four assumptions together. The result page shows how the estimate moves if the applicants averaged 102 or 116 instead.

A perfect score gives about 133. The range names (such as "High average") follow the WISC-V, and the shares of people come from a normal curve with mean 100 and SD 15. The one-line verdicts are ours.

## The reasons

- **Most costly miss and most valuable solve** come from scoring your answers again with that one answer flipped.
- **Right and expected** compares your results with what the model expects at your own ability.
- **"Where it got harder for you"** appears only with at least four puzzles on each side, a gap of 25 points, and a difference of two standard errors. Before the standard-error rule, 60% of simulated people with no such pattern were told they had one; with it, 7% were ([script](../studies/002-omib-replication/insight_false_alarms.py)).

## Personality

The questionnaire is the IPIP-NEO-120 ([Johnson, 2014](https://doi.org/10.1016/j.jrp.2014.05.003)), whose statements are in the public domain. Percentiles come from Johnson's public data: 339,977 complete adult records out of 619,150. Those people chose to take a test online, so they are a large group but not a representative one. OpenIQ makes no link between personality and IQ. See [`SOURCES.md`](../app/openiq_app/personality/SOURCES.md) and the [script that builds the tables](../scripts/build_personality_norms.py).

## The sixteen types

A type says which side of the middle (the 50th percentile) you fall on for four traits: extraversion, openness, agreeableness and conscientiousness. The fifth trait, neuroticism, only changes the "under stress" text. The share of people in each type is counted from the same 339,977 records.

Splitting a scale in two throws information away. Two people just either side of the middle get different types and are nearly the same. OpenIQ names the neighbouring types when you are within 8 points of the middle, and always shows the traits. The names and descriptions are our own writing, based on what the traits mean. Nobody has tested them. They are not MBTI or 16Personalities types.

## Match rates

A match rate is a percentile: 70% means the pair fits better than 70 of 100 random pairs, from 999,993 pairs drawn from the same records. All parts use trait scores in standard deviations.

| Rate | What goes in | Basis |
|---|---|---|
| Love | The pair's average emotional stability (0.22), agreeableness (0.15), conscientiousness (0.12), extraversion (0.06) and openness (0.03), and a token 0.02 for being alike | The weights are the correlations between a person's traits and their partner's satisfaction in 19 samples ([Malouff et al., 2010](https://doi.org/10.1016/j.jrp.2009.09.004)). Likeness adds little beyond that ([Dyrenforth et al., 2010](https://doi.org/10.1037/a0020385)) |
| Friendship | Being alike in openness (0.4), extraversion (0.3) and agreeableness (0.3), plus average agreeableness (0.15) | Students tended to choose friends like themselves on these three ([Selfhout et al., 2010](https://doi.org/10.1111/j.1467-6494.2010.00625.x)). **The weights are our choice** |
| Work | The lower agreeableness (0.4), and average conscientiousness (0.4) and openness (0.2) | These predicted team performance in field studies ([Bell, 2007](https://doi.org/10.1037/0021-9010.92.3.595)). **The weights are our choice** |

A correlation of 0.22 is small. The rates rank pairs on weak evidence; they do not predict whether two people will get on. No couple, friends or team has been followed to test them.

"Who fits" on a type page scores you against the average member of each type with the same formulas. The love list looks alike for most types, because calm, warm and organised partners go with satisfaction for nearly everybody.

## Rating each other

Raters answer 20 of the 120 statements, four for each trait, reworded for another person. Among the 339,977 records these short scores correlate 0.74 to 0.87 with the full trait scores. Ratings by others can add to what people say about themselves ([Connelly & Ones, 2010](https://doi.org/10.1037/a0021212)), but the percentiles here come from people rating themselves, so the two views are only roughly comparable.

## Cognitive tests

The nine short tests are our own versions of well-known tasks. They have no comparison group, so OpenIQ shows raw scores and nothing else. Screens, keyboards and touch add their own delays, so compare reaction times only on the same device. Number series are generated fresh each time and have not been calibrated.

## What was checked

| Check | Result |
|---|---|
| Scoring against R's `mirt`, item formulas | Largest difference 6.7e-16 (limit 1e-8) |
| Scoring against R's `mirt`, ability estimates | Largest difference 0.0049 (limit 0.01) |
| Simulated sittings on the real form | True and estimated ability correlate 0.959; the 95% interval for ability held the true value 95.0% of the time |
| Personality scoring on 400 real records | 0 mismatches in 2,000 trait scores |

The simulations assume the published model is right. They say nothing about whether the IQ step is right.

## What failed or is unknown

- **No one has taken this and a full IQ test side by side.** The IQ step is reasoned, not validated.
- **The study's theta scale is unclear.** A standard normal ability distribution reproduces the published item averages poorly. See [`SCALE_CHECK.md`](../studies/002-omib-replication/SCALE_CHECK.md).
- **The MaRs-IB replication is not finished.** Its data rebuild matched the published files, but an independent `mirt` fit did not agree with the published item values (difficulty r = 0.73, discrimination r = 0.21), and the main Stan model has not been run. OpenIQ does not use MaRs-IB for scores. See [`RESULTS.md`](../studies/001-mars-replication/RESULTS.md).
- **One sitting is one sitting.** Sleep, effort, interruptions and practice all matter, and retest reliability has not been measured.
- **Matrix puzzles are one part of reasoning.** A Full Scale IQ also covers verbal ability, memory and speed.
- **Fairness has not been studied** across languages, countries, ages or devices.
