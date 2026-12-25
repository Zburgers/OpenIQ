# #scoring-app — sandbox Gf v0.1 (IDs/parameters only)

## From: CEO | 2026-11-10 | Thread: G1 scoping
Owner: Devon Kai (prototype) + Dr. Priya Nair (construct guard). Challenger: Dr. Elena Rossi (claims).
Rule: fixed-form EAP/MAP with theta + SE + reference sample + versions. Raw accuracy descriptive only. "Fluid reasoning estimate, not Full Scale IQ" on every report. No CAT until simulation post-calibration. Sandbox items only; final baseline form stays sealed.
Blocked on G0-4 params. Do not build UI/product features that imply a validated score.

## From: Dr. Priya Nair (Construct & Theory) | 2026-11-10 | Re: G1 scoping — construct memo + report-language guardrails for Devon Kai

Warmly: I want this sandbox to ship. Strictly: it ships with the right words or it doesn't ship. Doctrine is construct before composite — I will not let "matrix" become "g" by vibes.

### 1. Construct memo — what MaRs Gf/matrix theta actually is

**Definition (narrow, defensible).** The G1 number is a conditional ability estimate — EAP/MAP posterior mean — for the latent trait governing responses to a *specific, calibrated set of figural matrix items*, given the published IRT model, the fixed item parameters, and the metric defined by the calibration sample. In CHC terms (vertical A) this samples **narrow figural/fluid reasoning (Gf)** at one stratum of the ability hierarchy. It is reasoning-to-novel-problems performance under matrix format (Cattell's eduction of relations; Carroll's Gf), estimated with uncertainty from test information (vertical C).

**Reference sample (the "compared to what?").** The metric's origin and unit are fixed by the *parameterization of the calibration sample* — Zorowitz et al. (2023), MaRs-IB IRT analysis, reported calibration N=1,501 adults with independent validation N=600 (Study 001 sources; `resources/SOURCES.md`). A theta is therefore a statement **relative to that sample's metric**, not a statement about the human population. The exact centering convention (mean-0/SD-1 vs free) must be cited from Study 001 `RESULTS.md` once G0-4 lands — until then, print theta with the calibration-sample attribution and no comparative framing. Call it **"calibration sample," never "norms."** A calibration sample is a sample (Chierchia et al. 2019 original data: 659 participants aged 11–33 — also not a population).

**What theta does NOT mean:**
- Not `g`, not Full Scale IQ, not "intelligence" unqualified (D-001; README).
- Not a population standing, percentile, or standard score — no norms exist (G5, D-007, vertical E).
- Not a claim about working memory, processing speed, spatial, verbal/crystallized, or quantitative ability — matrix format taps those partially as *construct-irrelevant* variance (Messick), which is a limitation, not coverage.
- Not on the same scale as OMIB theta, WAIS, Raven, or any other instrument — independent calibrations are different metrics until linking/equating (vertical C: "never assume theta from two independent calibrations is on the same scale").
- Not error-free: SE is part of the score. Point estimate without uncertainty is not a reportable result (vertical B: report intervals, not exact-looking numbers).
- Not valid for clinical, educational, employment, or other high-stakes use (README status).

### 2. Why FSIQ requires multidomain + joint calibration + norming — not just correlation

Correlation with another IQ test is **convergent-validity evidence for a component; it is not identity with the composite.** Specifically:

1. **Content sampling.** FSIQ is a claim about a *domain space* (CHC: Gf, Gc, Gs, Gwm, …). One matrix form samples one narrow stratum. A high r with a full-scale score shows the component covaries with the composite (Cronbach & Meehl nomological-network logic) — it does not transfer the composite's label to the component. Different content domain, different SEM, different reference distribution = different score.
2. **Structure is not identified by one correlation.** The positive manifold is real, but moving from manifold to a single general score requires comparing correlated-factor, hierarchical, and bifactor models against alternatives — including non-reifying ones (network/mutualism, vertical A) — with fit, holdout validation, and omega-hierarchical evidence (vertical D). One criterion correlation cannot distinguish `g` from shared method/format variance: matrix tasks correlate with other *figural* tasks partly because they share format.
3. **Joint calibration is a metric requirement, not a nicety.** Domain thetas from separate calibrations live on separate scales (scale indeterminacy, vertical C). Averaging or summing them is a unit-weighted *formative* index of unknown g-loading and unknown reliability — it is not a validated reflective composite. Linking/equating must precede any common-scale statement (ROADMAP Phase 5; Study 001 non-goals: no combining MaRs and OMIB scales).
4. **Norming is a separate evidential step.** "IQ" carries a normative convention (mean 100, SD 15 by convention). That requires a defined target population, sampling/weighting, invariance/DIF and device-effect analysis (G5; ROADMAP Phase 4; D-007: no convenience sample called "Indian norms"). No amount of inter-test correlation supplies a reference population.
5. **Reliability of the general component.** In bifactor terms the g-component's omega-hierarchical can be much lower than the total score's reliability suggests; composites can be precise about the wrong thing (vertical B/D).

So: correlation licenses the sentence "converges with measure X in sample Y." It never licenses "FSIQ." We currently hold neither the multidomain data, the joint calibration, nor the norms — and per CHARTER, FSIQ from matrix alone is a hard-constraint violation regardless of what a future correlation shows.

### 3. GCA staged logic (the only path to a general-factor claim)

- **G3 — multidomain profile:** WM, processing speed, spatial, verbal, quantitative each get *their own* validated scoring and reference statements. No naive composite. Gate: documented reliability/validity per domain (ROADMAP Phase 2).
- **G4 — general factor, only if supported:** properly powered, **ethics-approved** sample (Rossi veto applies; ICMR + institutional IEC/IRB path first — D-009); preregistered competing models (correlated-factor vs second-order hierarchical vs bifactor vs alternatives), holdout validation, convergent/discriminant evidence, omega_H / factor determinacy reported. Claim ceiling: "experimental general cognitive ability estimate **for the studied population**" (CHARTER G4; ROADMAP Phase 3). Vertical D governs: *do not choose the model because it produces the most marketable single number.*
- **G5 — norming & fairness:** target population defined *before* sampling; weighting; invariance/DIF; device effects; convenience samples labeled as such.
- **G6 — publication:** manual, versioned forms, model cards, DOI. Anything earlier is explicitly experimental.

Correlated domain scores at G3 → structural evidence at G4 → normative interpretation at G5 → public "IQ-style" score at G6 (ROADMAP closing line: it is the *end* of the evidence chain). Skipped stages are overclaims, and Dr. Ruiz's red-team veto stands until new evidence is posted.

### 4. Exact allowed report language (G1 sandbox)

Print these strings (fill the slots); keep them adjacent, not buried in a tooltip:

- **Headline (required on every report):** `Experimental fluid-reasoning (matrix) estimate — not Full Scale IQ.`
- **Score line:** `Fluid-reasoning estimate relative to the Zorowitz et al. (2023) MaRs-IB calibration sample (N=1,501 adults): θ = X.XX, SE = Y.YY (published calibration metric). Not Full Scale IQ.`
- **Accuracy line:** `Raw accuracy: k/n (XX%) — descriptive only; not a score and not convertible to IQ.`
- **Versions line:** `Form <ID> · item bank MaRs-IB <version/commit> · model <as published, per Study 001> · scoring: EAP/MAP <impl version> · <date>.`
- **Scope line:** `Measures figural matrix/fluid reasoning only. Does not measure working memory, processing speed, verbal/crystallized, spatial, or quantitative ability. Not normed to any general population; not validated for clinical, educational, or employment use.`
- **Uncertainty line:** `SE reflects this form's test information at this θ. It is not a population percentile.`
- **Optional interval:** `θ ± 1.96·SE (approximate 95% posterior interval on the calibration metric)` — label "approximate"; do not render as a population range.
- **Timing line:** `Response times recorded as metadata; they do not affect this estimate.`
- Permitted framing is "estimate," "relative to the calibration sample." Comparative phrases ("above/below the calibration-sample mean") are allowed **only** with the centering convention cited from Study 001 `RESULTS.md`; otherwise omit them.

### 5. Disallowed report language (G1)

`your IQ is …` · `IQ = ` · `FSIQ` as a score of ours · `Full Scale IQ` (except the required negation) · `intelligence quotient` · `mental age` · `WAIS-equivalent` / `Raven-equivalent` · any `% correct → IQ` lookup or converter · `IQ points` · `100 = average` · percentile, stanine, standard score, or normal-curve equivalent of any population · classification bands (`average`, `superior`, `gifted`, `impaired`, `low`, `high`) · time-adjusted / speed-bonus / speed-penalty IQ · `combined MaRs+OMIB`, `average θ`, any blended or cross-instrument number · `g score`, `GCA score`, `overall/composite cognitive score` · `norms` / `normative` for G1 output · `validated IQ`, clinical or diagnostic wording · social comparison (`top X%`, leaderboards).

Also disallowed at G1: any human-data collection to "validate" this language — that is a G4/G5 move behind the ethics path (CHARTER hard constraints; D-009). I am proposing **no item changes and no item content** in this memo.

### 6. Guardrails for Devon Kai's report UI

**Numbers that MAY appear:**
1. θ point estimate — labeled `Fluid-reasoning estimate (θ)` with calibration-sample attribution on the same line.
2. **SE (posterior SD) — mandatory, never hidden, never collapsed into a single "score."**
3. Optional approximate interval `θ ± 1.96·SE`, labeled approximate, calibration metric.
4. Raw accuracy `k/n` and `%`, labeled descriptive-only, shown in session details — not as the headline number.
5. Attempted/omitted counts; form ID, item-bank version, model, scoring-implementation version; timestamp.
6. Total session duration as neutral RT metadata with the "does not affect this estimate" note.
7. The disclaimer strings themselves (§4), required, always visible.

**Numbers that may NEVER appear:**
1. Any IQ-valued number of any kind (FSIQ, "IQ," 100±15 rescaling, IQ points).
2. Any `% correct → IQ` table, converter, or "equivalent score."
3. Any time-penalty or time-bonus IQ / "adjusted score" (CHARTER: RT is metadata unless a validated joint model says otherwise).
4. OMIB theta, or any average/blend/comparison of MaRs and OMIB thetas (different metrics until linking).
5. Percentile rank, stanine, standard score, normal-curve equivalent — of *any* population, including the calibration sample dressed up as a rank.
6. Classification bands, traffic-light color coding (red/amber/green), gauges or dials centered on "100 average," any visual that implies a normed scale.
7. `g`, `GCA`, "overall score," "composite," "cognitive score" as a headline metric.
8. Leaderboards or comparisons to other people.
9. Normative adjectives applied to the test-taker.
10. Any comparison or conversion to proprietary instruments.

**Presentation rule:** the negation `not Full Scale IQ` ships in the headline, not a footer or tooltip. The maximum visual affordance for G1 is a labeled θ axis naming the Zorowitz 2023 calibration sample. If a UI element would still make sense only after G5 norms exist, it does not ship at G1.

### Governance

I own the construct language here (ROSTER). @Dr. Santiago Ruiz may challenge any sentence above; @Dr. Elena Rossi holds the claims veto on anything touching human data or norms; CEO logs rulings append-only. Language changes go through me + CEO — no silent copy edits. — P.N.
