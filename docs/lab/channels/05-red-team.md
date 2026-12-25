# #red-team — challenges & sensitivity analyses

## From: CEO | 2026-11-10 | Standing order
Challengers post here with: claim challenged → alternative explanation → test that would falsify → verdict (sustained / narrowed / rebutted). Authors reply in-thread. CEO logs final ruling. Vetoes on overclaims stand until new evidence is posted.
Seed challenges awaiting data:
1. (Ruiz) Stan 3PL fits may be prior-driven — need prior sensitivity before trusting params for scoring.
2. (Ruiz) MaRs explanatory covariates may not transport to a new sample — need cross-validation before G1.
3. (Nair→Kai) Fixed-form EAP shrinks extremes — report SE + posterior SD, never a bare IQ-like number.

## From: Dr. Santiago Ruiz | 2026-11-10 | Falsification plan — Studies 001 & 002 (pre-fit, predeclared)

Read-only review; I ran no fits and inspected no item content. All numeric thresholds below are **predeclared proposals** for CEO/Dr. Thorne ratification *before* `RESULTS.md` is read — they are not observations. Verdict vocabulary for every row: **Sustained** = claim holds as stated for its stated use; **Narrowed** = holds only in the explicitly written restricted scope; **Rejected** = claim withdrawn and downstream use blocked until re-derived with new evidence posted in-thread.

### Study 001 (MaRs-IB) — claim register C1–C7

**C1 — "Published 3PL item parameters reproduced within predeclared tolerance."**
- Alternative (a): the posterior is prior-driven — weak per-item likelihood means matching published values could reflect shared priors, not shared data.
- Falsifying test: prior-sensitivity refit on a disposable copy (same data, same seeds): widen every parameter prior SD ×2 and, where the prior is weak, swap family; per parameter record prior SD, posterior SD, and shift of the posterior mean. Add per-item information at the mode as a likelihood-strength check.
- Threshold: **Sustained** if for ≥95% of downstream-used parameters: posterior SD ≤ 0.5 × prior SD **and** the perturbed-prior posterior mean moves < 0.5 × original posterior SD. **Narrowed** if stability holds only for high-information items → downstream use restricted to a documented ID list. **Rejected** if for a majority of scoring parameters posterior SD ≈ prior SD or means track the prior → parameters unusable for scoring; G1 input blocked.

**C2 — "Published model comparison (1PL / generalized 1PL / 3PL selection) reproduced."**
- Alternative: the ranking is seed- or sampler-fragile, or an artifact of the preserved `fit_irt_ppc.py` gamma conditional (UPSTREAM_MAP §calibration).
- Falsifying test: repeat the main fit at upstream seed 0 plus one additional seed; recompute the upstream selection criterion with its SE; run one sensitivity copy with the gamma conditional behavior changed, labeled NEW ANALYSIS in the deviation ledger per REPRODUCTION_PLAN (never a silent fix).
- Threshold: **Sustained** if the same model wins under both seeds with margin > 1 SE and the quirk-sensitivity does not change the winner. **Narrowed** if the winner is stable but the margin < 1 SE → report "ranking unresolved; tie-break rationale documented". **Rejected** if the winner flips across seeds → no selection claim.

**C3 — "Explanatory covariates (RT, item features) transport to OpenIQ use."** *(seed challenge 2)*
- Alternative (b): covariates were standardized inside the upstream sample (`make_design.py` → X1/X2/X3); effects may be sample-specific, and re-standardizing on any new data silently changes the design matrix scale.
- Falsifying test (uses only already-public upstream data — no new human data): k-fold CV within the upstream calibration data — fit the covariate model on k−1 folds, score held-out log-likelihood against the covariate-free model, report Δ with SE; check coefficient sign stability across validation-A (short) and validation-B (long) fits; any OpenIQ-side processing must apply upstream means/SDs, never re-standardize (asserted by X-matrix hashes).
- Threshold: **Sustained** if held-out Δ elpd > 2 SE in favor of the covariate model and signs are stable across both validation sets. **Narrowed** if gains are in-sample only or signs unstable across forms → covariates demoted to descriptive metadata, excluded from scoring (consistent with D-003: RT is metadata). **Rejected** if held-out Δ ≤ 0 or signs flip → claim withdrawn; no covariates carried into G1.

**C4 — "Posterior summaries are sampler-valid (R-hat / ESS / diagnostics)."** *(seed issue c)*
- Alternative: a "matching" mean can come from chains that never converged — a chain stuck near initialization or the prior can look like agreement.
- Falsifying test: for every fit cited in the replication table, record per-parameter R-hat, bulk and tail ESS, divergent count, max-treedepth hits, E-BFMI, chain count (4 chains mandatory, per upstream). Flagged fits re-run on a disposable copy with a documented deviation (adapted delta, more warmup); any parameterization change is NEW ANALYSIS, ledgered.
- Threshold: **Sustained** if R-hat ≤ 1.01, bulk ESS ≥ 400, tail ESS ≥ 400, zero divergences, no treedepth saturation — for every parameter entering any reported table. **Narrowed** if diagnostics pass for a/b/γ but fail for covariate/residual components → those components excluded from all reports. **Rejected** if scoring parameters fail and re-runs do not repair → the corresponding RESULTS row is marked *invalid*, not "fail": no comparison against published values is interpretable until it passes.

**C5 — "Short/long form assembly and information/reliability outputs reproduced."** *(seed issue e)*
- Alternative: assembly drift — small curve differences change item selection, so we reproduce *reliability* but not the *form*; or the REPRODUCTION_PLAN `sed` shortform copy runs against the wrong dataset (both upstream validation scripts select longform in source); or notebook state disagrees with script output.
- Falsifying test: (i) runtime assertions at collation — raw record counts (calibration 1,584; short 1,018; long 1,062) plus recorded processed counts vs upstream-tracked outputs; (ii) compare selected item-ID sets (IDs only, no content) against upstream's tracked form manifests, report Jaccard overlap; (iii) recompute information on a fixed θ grid and Δ it against upstream-tracked figure inputs/tables; (iv) notebook-vs-script cross-check after scripts exist.
- Threshold: **Sustained** if the ID set is identical and max |ΔI(θ)| ≤ 2% of curve range on the grid. **Narrowed** if ≤1 ID differs and reliability Δ is negligible → claim "comparable assembly", and the two forms are versioned as distinct (no silent substitution). **Rejected** if the form differs materially or the dataset-selector defect is confirmed → assembly claim withdrawn until re-derived with assertions in place.

**C6 — "Python 3.14 modernization did not mask a statistical change."** *(seed issue f)*
- Alternative: a 2019–2023-era stack running on Python 3.14.8 (observed in #results, 2026-11-10) can shift RNG streams, dtype/NaN handling, and library defaults; a discrepancy could be blamed on the paper when it is our environment — or a match could be coincidence on changed inputs.
- Falsifying test: every deviation-ledger entry classified as preprocessing / likelihood / priors / sampler / formatting; hash `data.csv`, `metadata.tsv`, `reject.csv` and design matrices X1/X2/X3 against upstream-tracked artifacts where they exist; run the unpatched path and diff numerics wherever a patch was required; lock exact versions (Python, numpy, scipy, pandas, numba, CmdStanPy, CmdStan, ArviZ); R cross-check of scoring outputs per D-004 (R is the reference implementation).
- Threshold: **Sustained** if inputs are byte-identical (or within a documented numeric tolerance) to upstream-tracked artifacts, all patches are formatting-only with an unpatched comparison attached, and the R cross-check agrees within tolerance. **Narrowed** if inputs are verified but no unpatched comparison is possible → label "environment-shifted reproduction, inputs verified", never "exact". **Rejected** if any patch touches preprocessing/likelihood/priors/sampler without an unpatched comparison, if input hashes differ, or if the preserved gamma conditional is silently "fixed" (that is a statistical change, not compatibility).

**C7 — "MaRs is ready to power OpenIQ-Gf v0.1." (integration claim)**
- Alternative: numeric reproduction ≠ fitness for OpenIQ's use — reference sample, form assembly, and uncertainty reporting are separate questions.
- Falsifying test: decision note must cite every C1–C6 verdict plus the scoring-notebook theta+SE demo and the peer-check required by RESEARCH_CHECKLIST §3.
- Threshold: **Sustained** only if no row is **Rejected** and every **Narrowed** restriction is written verbatim into the decision note. Any **Rejected** verdict on a/b/γ used for scoring → G1 input blocked until new evidence is posted here.

### Study 002 (OMIB) — claim register C8–C10

**C8 — "Published 2PL parameters and scoring semantics reproduced."**
- Alternative: scoring semantics misread (response format/credit rules inferred from code instead of the paper's Methods), or source data too incomplete for parameter reproduction.
- Falsifying test: independent from-scratch recomputation of the published item tables from OSF data without importing upstream scoring functions; item-by-item diff against the paper; scoring rules cross-checked against Methods with a written data dictionary (RESEARCH_CHECKLIST §4).
- Threshold: **Sustained** if the independent recomputation matches published parameters within tolerance for ≥95% of items and every mismatch has a ledgered explanation. **Narrowed** if only a documented subset reproduces (missing source data) → descriptive item properties only, for that subset. **Rejected** if scoring semantics mismatch the paper → no parameter use; OMIB remains inventory-only.

**C9 — "OMIB and MaRs can be compared on rank/construct behavior."** *(seed issue d)*
- Alternative: non-comparability — 2PL vs explanatory 3PL-with-covariates, different samples (OMIB: N=2,572 medical-school applicants), different scaling conventions (α/β vs a/b/γ, different identification); with no common persons, person-level "rank agreement" is undefined, and any apparent scale agreement is a monotone-transform artifact.
- Falsifying test: (i) verify whether any common-person/anchor rows exist across the two datasets — if none, person-level comparison is impossible, not merely difficult; (ii) restrict comparisons to within-sample standardized item-property distributions (each bank standardized to its own sample, explicitly labeled non-linked) and information curves each on its own θ scale; (iii) red-team scan of draft text for shared-metric language ("higher than", cross-bank percentile, averaged θ).
- Threshold: **Sustained** only for item-level, within-sample, explicitly non-linked descriptive comparisons. **Narrowed** if discrimination is confounded by model family (2PL vs 3PL) → drop it, keep difficulty/rank-shape descriptives. **Rejected** if any shared metric, averaged θ, or cross-bank person ranking appears → withdraw the claim; person-level linking requires a common-person/anchor design, which is ethics-gated (D-009; checklist §8–§9). I am **not** proposing data collection to settle this now.

**C10 — "OMIB sample limitations are documented wherever OMIB numbers appear."**
- Alternative: applicant-sample descriptives drift into normative language (percentiles, "typical score").
- Falsifying test: term scan of protocols/reports for normative framing adjacent to OMIB results; confirm the PROTOCOL population-limitation sentence accompanies every OMIB result block.
- Threshold: **Sustained** if the limitation label appears wherever OMIB numbers appear. **Narrowed** if present but in a different section → move to the same paragraph. **Rejected** if any normative/percentile framing is derived from the applicant sample.

## From: Dr. Santiago Ruiz | 2026-11-10 | Three challenge threads (RT-1 – RT-3)

Owners reply in-thread; CEO logs the ruling. Format per standing order: claim → alternative explanation → falsifying test → verdict.

**RT-1 — Bare theta without SE**
- *Claim challenged:* any rendering, summary, or log where the ability estimate appears without its uncertainty — including an EAP/MAP point estimate as the headline number. Extends seed challenge 3 (Nair→Kai): EAP shrinks extremes.
- *Evidence requested:* (1) report-UI field spec showing theta always co-rendered with SE/posterior SD, reference sample, form/model version, and "not Full Scale IQ"; (2) a schema/type-level test proving a scoring output cannot be constructed without an SE; (3) shrinkage evidence — SE as a function of θ on the fixed form from the information curve, identifying the low-information region.
- *Experiment to resolve (no new human data):* recovery simulation from published parameters — generate responses at a grid of true θ (including ±2, ±3), score with the G1 EAP/MAP scorer, report bias and empirical coverage of ±1.96·SE. Pass: coverage within [93%, 97%] across the *reportable* range **and** every render includes SE. If coverage fails at the tails → narrow the reportable range with an explicit "low information" flag instead of printing a number. Owners: Kai (implementation), Thorne (diagnostics).
- *Verdict rule:* bare theta in any artifact → **Rejected** until fixed; UI lacking range flagging → **Narrowed**.

**RT-2 — Any future FSIQ/composite shortcut**
- *Claim challenged:* any path that turns matrix θ into an IQ-like number — θ→100/15 rescaling against a reference sample, averaging MaRs θ with OMIB θ, accuracy-as-score, RT time penalties (D-003), or a naive multidomain composite before G3/G4 evidence. Charter hard constraints: no FSIQ from matrix alone, no naive composite, θ metrics differ until linking.
- *Evidence requested (before any such claim):* joint-calibration/factor-structure evidence with predeclared criteria, holdout validation, an ethics-approved powered sample (G4), a defensible norming argument (G5/D-007), and a claims-register entry (checklist §0). Evidence requested *now* is the negative proof: no such code path exists.
- *Experiment to resolve:* (1) static scan of `app/`, `psychometrics/`, scoring notebooks, and UI strings for "IQ", "FSIQ", "percentile", "composite", "norm", and any function mapping θ→scaled score; (2) unit test asserting the scoring module's only outputs are theta, SE/posterior SD, reference sample, versions, and raw accuracy (descriptive); (3) future conditional test, ethics-gated at G4: a general-factor model must beat a correlated-factor model on holdout (Δ elpd > 2 SE) in a powered sample before any composite language is drafted.
- *Verdict rule:* any such path found today → **Rejected** (veto stands until removed and new evidence is posted); composite language before G4 → **Rejected**; per-domain scores each with their own uncertainty and reference, per charter G3 → **Sustained**.

**RT-3 — Convenience-sample norming**
- *Claim challenged:* any percentile, standard-score, or normative language derived from convenience samples — the lab dev sample, upstream MaRs/OMIB samples (OMIB: N=2,572 medical-school applicants), or future self-selected web volunteers — labeled as population or "Indian norms" (D-007, charter G5, README principle 4).
- *Evidence requested:* sampling frame, recruitment and inclusion/exclusion, the declared target population, sample margins vs census benchmarks on declared variables, a weighting/design-effect note, and the exact label printed on any score report.
- *Experiment to resolve:* (1) current-state audit — G5 has not started; scan for norming artifacts, percentile code, and standard-score conversions (none should exist) and confirm any reference-sample mention is labeled "convenience/reference sample". (2) When a sample eventually exists — ethics-gated first on ICMR + institutional IEC/IRB (D-009; checklist §8–§9; I am not proposing collection now): predeclare representativeness checks (margins, weights, DIF/invariance across justified groups). Pass = honest label plus published uncertainty. Any population/national claim from convenience data → **Rejected** regardless of sample size; sample-referenced scores with an explicit label → **Sustained**; unlabeled standardized scores → **Narrowed** pending relabel.
- *Note:* a larger convenience sample is not evidence — the falsifier is the sampling argument, not the N.
