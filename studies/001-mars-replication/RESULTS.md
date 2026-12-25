# Study 001 — MaRs-IB interim results

**G0-4 remains open.** These are checks of calibration input reconstruction, fixed guessing, published form information, and an independent marginal maximum-likelihood fit. The Stan reproduction and its convergence gate are pending.

## Calibration inputs

| Stage | Rows | Participants | Item templates | Item clones | Missing accuracy |
|---|---:|---:|---:|---:|---:|
| Raw records after collation and practice exclusion | 25,344 | 1,584 | 64 | 384 | 477 |
| Calibration likelihood after the tracked rejection filter | 24,016 | 1,501 | 64 | 384 | 420 before conversion to zero |
| Design regressions after the separate complete-case filter | 23,596 | 1,501 | 64 | 384 | 0 |

Zorowitz et al. report 1,584 recruits, 83 exclusions, 1,501 retained participants, 16 trials each, 64 templates and 384 clones. The corresponding expected trial counts are 25,344 and 24,016. Retained counts per clone averaged 62.542 (sample SD 6.904), in line with the paper’s approximately 62 (SD 7). Chierchia et al. describe the original 80-item bank and 659 participants, a separate cohort. [Zorowitz et al.](https://doi.org/10.3758/s13428-023-02067-8) · [Chierchia et al.](https://doi.org/10.1098/rsos.190232)

Collated `data.csv` (25,344 × 14), `metadata.tsv` (1,584 × 11), and X2 (384 × 5) match the pinned files byte for byte. X1 (1,501 × 4) matches numerically with maximum absolute difference 2.66 × 10⁻¹⁵. X3 (384 × 64) has zero numerical difference after normalizing the modern pandas Boolean one-hot encoding to integers. The pinned file establishes 64 family columns. The channel’s earlier model summary listed 76.

The pinned collation script expects `data/dimensionality.csv`. Git tracks the input under `designs/dimensionality.csv`. The runner copies that file to the expected path inside the disposable reconstruction and runs both Python scripts unchanged. Modern pandas emits deprecation/future warnings. The input comparison uses relative and absolute numerical tolerances of 10⁻¹² and normalizes Boolean X3 values. The design regressions drop incomplete rows. The likelihood and mirt use the retained administered records and convert 420 missing accuracies to incorrect. The 552,368 unadministered cells in the mirt matrix remain structurally missing.

## Predeclared ledger

`SD_up` is the sample between-item SD of the upstream parameter column. C8 is an exact specification check. C10 is an informational calculation from the published parameters. The C11 prerequisite applies to Stan-based reproduction claims.

| ID | Target | Predeclared threshold | Observed and denominator | Status |
|---|---|---|---|---|
| C1 | Stan β Pearson r | ≥ 0.99 | Pending, 384 reference items | NOT_RUN |
| C2 | Stan β Spearman ρ | ≥ 0.99 | Pending, 384 reference items | NOT_RUN |
| C3 | Stan β RMSE / SD_up | ≤ 0.10 | Pending, 384 reference items | NOT_RUN |
| C4 | Stan β overall absolute bias / SD_up | ≤ 0.10 | Pending, 384 reference items | NOT_RUN |
| C5 | Stan β feature-stratified bias and drift | Absolute bias ≤ 0.15 and maximum drift ≤ 0.10 in SD_up units | Pending, 384 reference items stratified by elements, rules, distractor, shape and family | NOT_RUN |
| C6 | Stan α Pearson, Spearman, normalized RMSE and bias | Same as C1–C4 | Pending, 384 reference items | NOT_RUN |
| C7 | Stan α feature-stratified bias and drift | Same as C5 | Pending, 384 reference items, same strata | NOT_RUN |
| C8 | Fixed γ exact equality | 100% exactly 0.25 | 384/384 published items exactly 0.25 | PASS |
| C9 | Interval coverage, both directions | ≥ 90% | Pending, 384 reference items each for β and α | NOT_RUN |
| C10 | Test information normalized sup deviation and θ=0 point | ≤ 0.10 and ≤ 0.05 | 8.88 × 10⁻¹⁶ and 1.27 × 10⁻¹⁶ worst case across 5 published forms, 5,001 θ points each. Same-parameter formula check | INFO |
| C11 | Stan convergence gate | R̂ ≤ 1.01, bulk ESS ≥ 400, zero divergences | No chains or draws | NOT_RUN |
| C12 | Prior and guessing sensitivity | Maximum absolute Δβ / SD_up ≤ 0.10 | Pending, 384 reference items across γ = 0.20, 0.25, 0.30 and `theta_mu ~ N(0, 0.5)` arms | NOT_RUN |
| C13 | Independent mirt fixed-guessing cross-check | INFO targets r ≥ 0.98 and RMSE / SD_up ≤ 0.15. Gate FAIL for r < 0.95 or sign flip | Free-slope β r = 0.734069, α r = 0.206973. 11 negative slopes. Both metrics use all 384 items including the boundary proxy | FAIL |

## Published form information

Both information implementations use the pinned `params.csv` and the static figure membership in `04_Validation/01_Assembly.ipynb`. Membership matches the validation response files for all five forms. The derivative-based Bernoulli information agrees with the notebook’s closed form on θ = −4 to 4 at increments of 0.0016. Point deviation at zero is normalized by reference I(0). Reliabilities use the notebook’s 1,001-point grid from −3 to 3 and normalized standard-normal weights. No MIP assembly was rerun.

| Form | Items | Max I | θ at max I | I(0) | IRT reliability |
|---|---:|---:|---:|---:|---:|
| Short 1 | 12 | 3.752692 | 0.1264 | 3.721441 | 0.706426 |
| Short 2 | 12 | 3.790549 | 0.1280 | 3.759557 | 0.709234 |
| Short 3 | 12 | 3.727021 | 0.1408 | 3.689662 | 0.705353 |
| Long 1 | 24 | 7.555650 | 0.3680 | 6.999756 | 0.820769 |
| Long 2 | 24 | 7.521095 | 0.3792 | 6.952001 | 0.820535 |

The paper table agrees after three-decimal rounding. The saved notebook long-form cell labels its outputs “Short form” and reports 0.820, 0.821. The displayed values and Figure 3 membership are the basis of the recomputation. The C10 comparison to independently refitted item parameters is still pending.

## mirt cross-check

Calibration data include 47–86 administered trials per clone (median 63). Item 47 has 69/69 correct and ordinary mirt rejects the one-category column. The run explicitly declares two possible categories, retains every administered response, and fixes item 47 at the near-boundary proxy `a = 1, d = 15`. Its intercept has no finite free estimate and its slope has no meaningful estimate at the boundary. The all-item comparison includes the proxy. The 383-item sensitivity shows what the association looks like among the remaining items.

Upstream uses `alpha * theta - beta` and mirt uses `a1 * theta + d`, so the comparison is `-d` versus β and `a1` versus α. Each estimate vector is aligned separately to the reference mean and sample SD with a positive affine transform. Aligned signed bias therefore approaches zero by construction. Raw bias is also reported. The fixed-slope arm holds slopes at 1 with latent ability variance fixed at 1. The free-slope arm estimates slopes for the 383 nonconstant items without Stan’s hierarchy, explanatory covariates, prior shrinkage, or upper bound of 5. The two arms share the fixed 0.25 floor.

| Fit and parameter | Items | Pearson r | Spearman ρ | Aligned RMSE / SD_up | Aligned signed bias | Aligned signed bias / SD_up | Raw signed bias | SD_up |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fixed-slope β | 384 | 0.802619 | 0.983860 | 0.627482 | +8.33 × 10⁻¹⁸ | +5.54 × 10⁻¹⁸ | +0.099613 | 1.502311 |
| Free-slope β | 384 | 0.734069 | 0.948908 | 0.728339 | −7.30 × 10⁻¹⁸ | −4.86 × 10⁻¹⁸ | +0.878212 | 1.502311 |
| Free-slope α | 384 | 0.206973 | 0.274313 | 1.257746 | −1.12 × 10⁻¹⁶ | −7.17 × 10⁻¹⁶ | +2.254429 | 0.155538 |
| Free-slope β, estimable-only sensitivity | 383 | 0.729595 | 0.948526 | 0.734437 | −4.60 × 10⁻¹⁷ | −3.08 × 10⁻¹⁷ | +0.911022 | 1.493349 |
| Free-slope α, estimable-only sensitivity | 383 | 0.208142 | 0.276017 | 1.256814 | +1.11 × 10⁻¹⁶ | +7.11 × 10⁻¹⁶ | +2.261398 | 0.155626 |

Both bounded EM arms met the numerical stopping criterion. The fixed-slope arm took 12 iterations (4.18 s) and the free-slope arm took 93 (99.87 s). The free-slope arm breached both the Pearson failure threshold and the sign rule. The fixed-slope difficulty Pearson also fell below 0.95. Guessing was exactly 0.25 on all 384 fitted item curves in both arms.

The initial unbounded attempt with the constant-item proxy reached 2,000 EM cycles in the fixed-slope arm. The final run uses finite optimizer bounds `d ∈ [−15,15]`, `a1 ∈ [−20,20]`, starts based on marginal rates, and SQUAREM acceleration. Twelve clones had observed accuracy below the fixed floor. In the free-slope arm 37 estimated intercepts reached a bound, plus item 47’s fixed proxy. Twenty-one slopes reached +20 and 67 exceeded 5. Eleven slopes were negative and eleven had absolute value below 0.1. The slope range was −1.766857 to 20, with median 1.386311. Starting-value generation warned about an empty category for the constant item. The bounded fit’s boundary pileup and poor reference agreement persist in the 383-item sensitivity. These results document instability of the sparse standalone fit and leave the hierarchical Stan estimates to be checked by the reproduction.

## Provenance and commands

- Upstream Git pin `04eecdaf77d0ee657c65351eab5ed9e744b1ce14`. The runner reads a Git archive of this commit. Published `params.csv` SHA-256 `8755deb8e680905c89881b15c1d616339baa444f05c584a5e47dc136b1883bbb`.
- Fedora 44, Intel Core i5-7600T. Python 3.14.10, pandas 2.2.3, NumPy 2.4.1 and SciPy 1.17.1. Deterministic Python checks use no seed.
- R 4.6.1 and mirt 1.47 from the existing renv cache exposed through a temporary R library. R uses `L'Ecuyer-CMRG` with seed `20260911`, EM with 61 quadrature points, tolerance 10⁻⁴ and at most 2,000 cycles. Thread limits are exported by the wrapper and the invocation constrains CPU affinity to two cores.

From the assigned OpenIQ worktree, with Python dependencies and mirt installed or `R_LIBS` pointing at the project R library:

```sh
taskset -c 0,1 studies/001-mars-replication/run.sh
```

The recorded output is under `/tmp/openiq-study001/run.wh3yhUpl`. The end-to-end command returned 1 after reporting the C13 gate failure. The wrapper prints the output directory. Its analysis commands, with `out` set to that directory and `calibration="$out/rebuilt/03_Calibration"`, are:

```sh
cp "$calibration/designs/dimensionality.csv" "$calibration/data/dimensionality.csv"
python3 "$calibration/scripts/collate_data.py" >"$out/collate.log" 2>&1
python3 "$calibration/scripts/make_design.py" >"$out/design.log" 2>&1
python3 studies/001-mars-replication/check_feasible.py "$out/source" "$calibration"
Rscript --vanilla psychometrics/R/study001_mirt_crosscheck.R \
  "$calibration/data" "$out/source/04_Validation/data/params.csv"
```

The wrapper returns nonzero on input, information, or fit execution failure, and on a C13 gate failure. No Stan installation, sampling, posterior diagnostics, parameter recovery simulation, reassembly, or validation refit was run. No Stan timing was measured. The requested four chains require 30,000 total iterations, with at most two chains in parallel under the current core cap. A wall-clock estimate would require measured warmup and sampling throughput.
