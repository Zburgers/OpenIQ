#!/usr/bin/env Rscript
# Independent marginal ML cross-check of the calibration likelihood.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2L) stop("usage: study001_mirt_crosscheck.R CALIBRATION_DATA PARAMS_CSV")
suppressPackageStartupMessages(library(mirt))
RNGkind("L'Ecuyer-CMRG")
set.seed(20260911L)
cat(R.version.string, "| mirt", as.character(packageVersion("mirt")),
    "| seed 20260911 |", RNGkind()[1], "\n")

data <- read.csv(file.path(args[1], "data.csv"),
                 colClasses = c("character", rep("NULL", 2), "integer",
                                rep("NULL", 6), "numeric", rep("NULL", 3)))
reject <- read.csv(file.path(args[1], "reject.csv"),
                   colClasses = c(subject = "character"))
params <- read.csv(args[2], colClasses = c("integer", rep("NULL", 5), rep("numeric", 3)))
stopifnot(identical(names(data), c("subject", "item_id", "accuracy")),
          nrow(params) == 384L, !anyDuplicated(params$item_id),
          !anyNA(params), all(params$gamma == 0.25))
data <- data[data$subject %in% reject$subject[which(reject$reject == 0)], ]
missing <- sum(is.na(data$accuracy))
data$accuracy[is.na(data$accuracy)] <- 0
subjects <- sort(unique(data$subject))
items <- sort(unique(data$item_id))
stopifnot(setequal(items, params$item_id), all(data$accuracy %in% 0:1),
          !anyDuplicated(data[c("subject", "item_id")]))
up <- params[match(items, params$item_id), ]
resp <- matrix(NA_integer_, length(subjects), length(items),
               dimnames = list(NULL, paste0("item_", items)))
resp[cbind(match(data$subject, subjects), match(data$item_id, items))] <- data$accuracy
cat(sprintf("participants=%d items=%d administered=%d timeouts_to_zero=%d unadministered_NA=%d\n",
            nrow(resp), ncol(resp), nrow(data), missing, sum(is.na(resp))))
cat("Trials per item (min, median, max):", range(colSums(!is.na(resp)))[1],
    median(colSums(!is.na(resp))), max(colSums(!is.na(resp))), "\n")

compare <- function(label, fitted, reference) {
  stopifnot(all(is.finite(fitted)), sd(fitted) > 0, sd(reference) > 0)
  aligned <- mean(reference) + (fitted - mean(fitted)) * sd(reference) / sd(fitted)
  delta <- aligned - reference
  pearson <- cor(fitted, reference)
  rho <- cor(fitted, reference, method = "spearman")
  rmse <- sqrt(mean(delta^2)) / sd(reference)
  cat(sprintf(paste0("%s n=%d r=%.9f Spearman=%.9f RMSE/SD_up=%.9f ",
                    "bias=%+.3g bias/SD_up=%+.3g raw_bias=%+.9f ref_SD=%.9f\n"),
              label, length(reference), pearson, rho, rmse,
              mean(delta), mean(delta) / sd(reference), mean(fitted - reference),
              sd(reference)))
  c(r = pearson, rmse = rmse)
}

# A constant item has no finite free intercept or identifiable slope.
# Keep it in the likelihood with a fixed near-boundary ICC and report the
# finite proxy in all-item metrics, plus a sensitivity excluding that proxy.
correct <- colSums(resp == 1L, na.rm = TRUE)
administered <- colSums(!is.na(resp))
constant <- which(correct == administered)
stopifnot(all(correct > 0))
cat("All-correct item IDs:", items[constant],
    "| administered:", administered[constant], "| fixed a=1 d=15\n")
categories <- rep(2L, ncol(resp))

# A Rasch item with fixed 0.25 guessing and fixed N(0,1) ability variance
# provides the 1PL comparison on the Stan beta scale.
fit_failed <- FALSE
for (model in c("fixed_slope", "free_slope")) {
  values <- mirt::mirt(resp, 1, itemtype = "3PL", guess = 0.25, pars = "values",
                       technical = list(customK = categories))
  values$est[values$name %in% c("g", "u")] <- FALSE
  # Finite optimizer bounds keep near-separated and floor-only items in
  # the comparison. The slope bounds permit negative slopes and exceed 5.
  intercept <- values$name == "d"
  slope <- values$name == "a1"
  rate <- (correct + 0.5) / (administered + 1)
  values$value[intercept] <- qlogis(pmin(0.99, pmax(0.01, (rate - 0.25) / 0.75)))
  values$value[slope] <- 1
  values$lbound[intercept | slope] <- ifelse(intercept[intercept | slope], -15, -20)
  values$ubound[intercept | slope] <- ifelse(intercept[intercept | slope], 15, 20)
  if (model == "fixed_slope") {
    values$value[values$name == "a1"] <- 1
    values$est[values$name == "a1"] <- FALSE
  }
  boundary_slope <- values$item %in% colnames(resp)[constant] & values$name == "a1"
  boundary_intercept <- values$item %in% colnames(resp)[constant] & values$name == "d"
  values$value[boundary_slope] <- 1
  values$value[boundary_intercept] <- 15
  values$est[boundary_slope | boundary_intercept] <- FALSE
  elapsed <- system.time({
    fit <- mirt::mirt(resp, 1, itemtype = "3PL", pars = values, method = "EM",
                      quadpts = 61L, TOL = 1e-4, accelerate = "squarem", verbose = FALSE,
                      technical = list(NCYCLES = 2000L, customK = categories))
  })
  cf <- coef(fit, simplify = TRUE)$items
  stopifnot(identical(rownames(cf), colnames(resp)), all(cf[, "g"] == 0.25))
  converged <- mirt::extract.mirt(fit, "converged")
  cat(sprintf("%s converged=%s iterations=%d elapsed_s=%.2f\n", model, converged,
              mirt::extract.mirt(fit, "iterations"), elapsed[["elapsed"]]))
  # Stan uses alpha*theta-beta, whereas mirt uses a1*theta+d.
  beta <- compare(paste(model, "beta"), -cf[, "d"], up$beta)
  cat("Intercept boundary item IDs:", items[abs(cf[, "d"]) >= 14.999], "\n")
  cat("Slope boundary item IDs:", items[abs(cf[, "a1"]) >= 19.999], "\n")
  if (!converged) fit_failed <- TRUE
  if (model == "fixed_slope") next
  a <- cf[, "a1"]
  alpha <- compare("free_slope alpha", a, up$alpha)
  cat(sprintf(paste0("free_slope alpha min=%.6f median=%.6f max=%.6f ",
                    "negative=%d abs_lt_0.1=%d above_upstream_bound_5=%d\n"),
              min(a), median(a), max(a), sum(a < 0), sum(abs(a) < 0.1), sum(a > 5)))
  if (length(constant)) {
    estimable <- setdiff(seq_along(items), constant)
    compare("free_slope beta (estimable-only sensitivity)", -cf[estimable, "d"], up$beta[estimable])
    compare("free_slope alpha (estimable-only sensitivity)", a[estimable], up$alpha[estimable])
  }
  if (any(a < 0)) cat("Negative slope item IDs:", items[a < 0], "\n")
  if (any(a > 5)) cat("Slope above 5 item IDs:", items[a > 5], "\n")
}
scores <- rbind(beta, alpha)
if (fit_failed || any(scores[, "r"] < 0.95) || any(a < 0)) {
  cat("C13=FAIL\n")
  quit(status = 1L)
}
cat("C13=INFO | informational targets met:",
    all(scores[, "r"] >= 0.98 & scores[, "rmse"] <= 0.15), "\n")
