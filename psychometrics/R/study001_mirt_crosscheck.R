#!/usr/bin/env Rscript
# Study 001 - reduced mirt cross-check (SMOKE / FEASIBILITY CHECK ONLY).
#
# This is NOT a replication of the upstream MaRs Stan analysis and must not be
# reported as one. It only verifies that the pinned R/mirt runtime can:
#   1. simulate a small binary 3PL sandbox from the upstream item parameters,
#   2. refit it with mirt and recover item parameters (correlation vs upstream),
#   3. refit a REDUCED subset of the public upstream validation responses
#      (04_Validation longform, 352 subjects x 48 items) with a 2PL and compare
#      the recovered b/a against upstream params.csv,
#   4. report test information and EAP theta standard errors, checking the
#      EAP SE against the analytic 1/sqrt(I(theta) + 1) approximation.
#
# Data handling constraints:
#   - reads ONLY numeric columns (subject, item_id, accuracy, beta, alpha,
#     gamma); item stimuli / assembly columns are never loaded or printed,
#   - never touches the personal baseline form,
#   - writes no files inside the repository (redirect stdout to /tmp).
#
# RNG policy (RUNTIME.md): RNGkind("L'Ecuyer-CMRG"), seed 20260911L.
# Runtime target: < 5 minutes (see RUNTIME.md "Portability").

file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_path <- if (length(file_arg)) sub("^--file=", "", file_arg[[1]]) else "study001_mirt_crosscheck.R"
project <- normalizePath(dirname(script_path), mustWork = TRUE)
if (requireNamespace("renv", quietly = TRUE)) {
  renv::load(project = project, quiet = TRUE)
}
root <- normalizePath(file.path(project, "..", ".."), mustWork = TRUE)

if (!requireNamespace("mirt", quietly = TRUE)) {
  stop("mirt is required; run renv::restore() in psychometrics/R first")
}

RNGkind("L'Ecuyer-CMRG")
set.seed(20260911L)

t_total <- proc.time()[["elapsed"]]

section <- function(...) cat("\n==", ..., "==\n")

section("environment")
cat("R:", R.version.string, "\n")
cat("mirt:", as.character(packageVersion("mirt")), "\n")
cat("seed: 20260911L  RNGkind:", RNGkind()[1], "\n")

params_path <- file.path(root, "external", "vendor", "mars-irt",
                         "04_Validation", "data", "params.csv")
longform_path <- file.path(root, "external", "vendor", "mars-irt",
                           "04_Validation", "data", "longform", "mars.csv")
if (!file.exists(params_path)) stop("missing upstream params: ", params_path)
if (!file.exists(longform_path)) stop("missing upstream responses: ", longform_path)

# ---------------------------------------------------------------------------
# 1. Upstream item parameters - numeric columns only (item stimuli skipped).
#    params.csv: item_id,item,n_elements,n_rules,distractor,shape_set,beta,alpha,gamma
# ---------------------------------------------------------------------------
section("upstream params (numeric columns only)")
params <- utils::read.csv(
  params_path,
  colClasses = c("integer", "NULL", "NULL", "NULL", "NULL", "NULL",
                 "numeric", "numeric", "numeric")
)
stopifnot(identical(names(params), c("item_id", "beta", "alpha", "gamma")))
stopifnot(nrow(params) == 384L, !anyNA(params))
params <- params[order(params$item_id), ]
cat("items:", nrow(params),
    " beta range: [", round(min(params$beta), 3), ", ", round(max(params$beta), 3), "]",
    " alpha range: [", round(min(params$alpha), 3), ", ", round(max(params$alpha), 3), "]",
    " gamma: unique = ", paste(unique(params$gamma), collapse = ","), "\n", sep = "")

# ---------------------------------------------------------------------------
# 2. Synthetic 3PL recovery: first 60 upstream items, 500 simulated subjects.
# ---------------------------------------------------------------------------
section("synthetic 3PL recovery (60 items x 500 subjects)")
n_sim_items <- 60L
n_sim_subj <- 500L
sim_items <- utils::head(params, n_sim_items)
stopifnot(nrow(sim_items) == n_sim_items)

theta_true <- rnorm(n_sim_subj)
# P(x=1) = gamma + (1 - gamma) * plogis(alpha * (theta - beta))
p_mat <- outer(theta_true, sim_items$beta,
               function(th, b) sim_items$gamma + (1 - sim_items$gamma) *
                 plogis(sim_items$alpha * (th - b)))
sim_resp <- matrix(rnorm(n_sim_subj * n_sim_items) < 0, # placeholder shape
                   n_sim_subj, n_sim_items)
sim_resp <- matrix(as.numeric(
  matrix(runif(n_sim_subj * n_sim_items), n_sim_subj, n_sim_items) < p_mat
), n_sim_subj, n_sim_items)
colnames(sim_resp) <- as.character(sim_items$item_id)

t_fit1 <- system.time({
  fit_sim <- mirt::mirt(sim_resp, 1, itemtype = "3PL", verbose = FALSE)
})
cf_sim <- coef(fit_sim, IRTpars = TRUE, simplify = TRUE)$items
stopifnot(nrow(cf_sim) == n_sim_items)
# mirt order matches column order of sim_resp
cor_b <- cor(cf_sim[, "b"], sim_items$beta)
cor_a <- cor(cf_sim[, "a"], sim_items$alpha)
cor_c <- if (stats::sd(cf_sim[, "c"]) > 0 && stats::sd(sim_items$gamma) > 0) {
  cor(cf_sim[, "c"], sim_items$gamma)
} else {
  NA_real_  # upstream gamma is constant 0.25 -> correlation undefined
}
cat("fit converged:", fit_sim@OptimInfo$converged,
    " elapsed:", round(t_fit1[["elapsed"]], 1), "s\n")
cat(sprintf("cor(b_hat, upstream beta)  = %.4f\n", cor_b))
cat(sprintf("cor(a_hat, upstream alpha) = %.4f\n", cor_a))
if (is.na(cor_c)) {
  cat(sprintf("gamma: upstream constant = %.3f, mean(c_hat) = %.3f, sd(c_hat) = %.3f\n",
              unique(sim_items$gamma), mean(cf_sim[, "c"]), stats::sd(cf_sim[, "c"])))
} else {
  cat(sprintf("cor(c_hat, upstream gamma) = %.4f\n", cor_c))
}
cat(sprintf("median |b_hat - beta| = %.4f  median |a_hat - alpha| = %.4f\n",
            stats::median(abs(cf_sim[, "b"] - sim_items$beta)),
            stats::median(abs(cf_sim[, "a"] - sim_items$alpha))))

# ---------------------------------------------------------------------------
# 3. Reduced real-data fit: upstream public validation longform only.
#    longform/mars.csv columns:
#      subject,trial,item_set,long_form,item_id,item,distractor,shape_set,
#      choice,accuracy,rt,all_loaded,minimum_resolution,browser_interactions
#    Loads subject, item_id, accuracy only; `item`/`distractor` never read.
# ---------------------------------------------------------------------------
section("reduced real-data 2PL fit (validation longform subset)")
lf <- utils::read.csv(
  longform_path,
  colClasses = c("integer",  # subject
                 "NULL", "NULL", "NULL",
                 "integer",  # item_id
                 "NULL", "NULL", "NULL", "NULL",
                 "numeric",  # accuracy
                 "NULL", "NULL", "NULL", "NULL")
)
stopifnot(identical(names(lf), c("subject", "item_id", "accuracy")))
lf <- lf[!is.na(lf$accuracy) & lf$accuracy %in% c(0, 1), ]
stopifnot(nrow(lf) > 0L, !anyDuplicated(lf[c("subject", "item_id")]))

subj_ids <- sort(unique(lf$subject))
item_ids <- sort(unique(lf$item_id))
stopifnot(all(item_ids %in% params$item_id))
resp <- matrix(NA_real_, nrow = length(subj_ids), ncol = length(item_ids),
               dimnames = list(NULL, as.character(item_ids)))
resp[cbind(match(lf$subject, subj_ids), match(lf$item_id, item_ids))] <- lf$accuracy
cat("matrix:", nrow(resp), "subjects x", ncol(resp), "items;",
    sum(!is.na(resp)), "observed responses;",
    sprintf("p̄ = %.3f", mean(resp, na.rm = TRUE)), "\n")
stopifnot(ncol(resp) >= 10L, nrow(resp) >= 50L)

t_fit2 <- system.time({
  fit_real <- mirt::mirt(resp, 1, itemtype = "2PL", verbose = FALSE)
})
cf_real <- coef(fit_real, IRTpars = TRUE, simplify = TRUE)$items
up <- params[match(as.integer(colnames(resp)), params$item_id), ]
stopifnot(nrow(cf_real) == nrow(up), !anyNA(up))
cor_b_real <- cor(cf_real[, "b"], up$beta)
cor_a_real <- cor(cf_real[, "a"], up$alpha)
cat("fit converged:", fit_real@OptimInfo$converged,
    " elapsed:", round(t_fit2[["elapsed"]], 1), "s\n")
cat(sprintf("cor(b_hat, upstream beta)  = %.4f\n", cor_b_real))
cat(sprintf("cor(a_hat, upstream alpha) = %.4f\n", cor_a_real))
cat(sprintf("median |b_hat - beta| = %.4f  median |a_hat - alpha| = %.4f\n",
            stats::median(abs(cf_real[, "b"] - up$beta)),
            stats::median(abs(cf_real[, "a"] - up$alpha))))

# ---------------------------------------------------------------------------
# 4. Test information + EAP theta SE (real-data reduced fit).
#    Expected: EAP posterior SE ~= 1 / sqrt(I(theta) + 1) for a N(0,1) prior.
# ---------------------------------------------------------------------------
section("test information and EAP theta SE")
grid <- seq(-4, 4, by = 0.5)
ti <- mirt::testinfo(fit_real, grid)
ti_tbl <- data.frame(theta = grid, test_info = round(ti, 3),
                     analytic_se = round(1 / sqrt(ti + 1), 3))
print(ti_tbl, row.names = FALSE)
cat(sprintf("max test info = %.3f at theta = %.2f; I(0) = %.3f\n",
            max(ti), grid[which.max(ti)], ti[grid == 0]))

fs <- mirt::fscores(fit_real, method = "EAP", SE = TRUE, full.scores = TRUE)
se_eap <- fs[, "SE_F1"]
ti_at_eap <- mirt::testinfo(fit_real, fs[, "F1"])
se_analytic <- 1 / sqrt(ti_at_eap + 1)
cat(sprintf("EAP theta: mean = %.3f, sd = %.3f, range = [%.3f, %.3f]\n",
            mean(fs[, "F1"]), stats::sd(fs[, "F1"]),
            min(fs[, "F1"]), max(fs[, "F1"])))
cat(sprintf("EAP SE: min = %.3f, median = %.3f, max = %.3f\n",
            min(se_eap), stats::median(se_eap), max(se_eap)))
cat(sprintf("check vs 1/sqrt(I+1): median |diff| = %.4f, max |diff| = %.4f, cor = %.4f\n",
            stats::median(abs(se_eap - se_analytic)),
            max(abs(se_eap - se_analytic)),
            cor(se_eap, se_analytic)))
stopifnot(all(is.finite(se_eap)), all(se_eap > 0), all(se_eap < 3))

section("summary")
t_total <- proc.time()[["elapsed"]] - t_total
cat(sprintf("total elapsed: %.1f s (target < 300 s)\n", t_total))
cat(sprintf("synthetic recovery: cor_b=%.4f cor_a=%.4f\n", cor_b, cor_a))
cat(sprintf("real subset cross-check: cor_b=%.4f cor_a=%.4f\n", cor_b_real, cor_a_real))
cat("NOTE: smoke/feasibility cross-check only - NOT a replication of the\n")
cat("upstream Stan analysis, NOT an IQ score, no personal form data used.\n")
if (t_total > 300) cat("WARNING: runtime exceeded the 5 minute target\n")
cat("cross-check complete\n")
