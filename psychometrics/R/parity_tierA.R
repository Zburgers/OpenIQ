#!/usr/bin/env Rscript

# Hand-rolled logistic IRT on the same standard-normal grid as OpenIQ.
script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[[1L]])
project <- dirname(normalizePath(script, mustWork = TRUE))
source(file.path(project, "parity_common.R"))
inputs <- parity_inputs(project, commandArgs(trailingOnly = TRUE))

item_information <- function(params, theta) {
  info <- numeric(length(theta))
  for (j in seq_len(nrow(params))) {
    z <- params$a[j] * (theta - params$b[j])
    core <- plogis(z)
    incorrect <- (1 - params$c[j]) * plogis(-z)
    correct <- params$c[j] + (1 - params$c[j]) * core
    info <- info + params$a[j]^2 * core^2 * incorrect / correct
  }
  info
}

posterior_grid <- function(params, responses, bound, step) {
  theta <- seq.int(-round(bound / step), round(bound / step)) * step
  log_posterior <- -0.5 * theta^2
  for (j in seq_len(nrow(params))) {
    z <- params$a[j] * (theta - params$b[j])
    if (responses[j] == 1L) {
      guessing <- params$c[j]
      log_likelihood <- if (guessing == 0) plogis(z, log.p = TRUE) else
        log(guessing + (1 - guessing) * plogis(z))
    } else {
      log_likelihood <- log1p(-params$c[j]) + plogis(-z, log.p = TRUE)
    }
    log_posterior <- log_posterior + log_likelihood
  }
  weights <- exp(log_posterior - max(log_posterior))
  list(theta = theta, log_posterior = log_posterior, weights = weights / sum(weights))
}

score_grid <- function(params, responses) {
  n_total <- length(responses)
  observed <- !is.na(responses)
  if (!any(observed)) return(c(no_estimate = 1))
  params <- params[observed, , drop = FALSE]
  responses <- responses[observed]

  for (bound in seq.int(6, 16, by = 2)) {
    grid <- posterior_grid(params, responses, bound, 0.01)
    overflow <- grid$weights[1L] + tail(grid$weights, 1L) >= 1e-6
    if (!overflow) break
  }
  theta_eap <- sum(grid$theta * grid$weights)
  theta_map <- grid$theta[which.max(grid$log_posterior)]
  cdf <- cumsum(grid$weights)
  fine <- posterior_grid(params, responses, bound, 0.005)
  result <- c(
    theta_eap = theta_eap,
    se_eap = sqrt(sum(grid$weights * (grid$theta - theta_eap)^2)),
    ci_lo = grid$theta[which(cdf >= 0.025)[1L]],
    ci_hi = grid$theta[which(cdf >= 0.975)[1L]],
    theta_map = theta_map,
    se_map = 1 / sqrt(1 + item_information(params, theta_map)),
    n_observed = sum(observed),
    n_total = n_total,
    num_err = abs(sum(fine$theta * fine$weights) - theta_eap)
  )
  attr(result, "bound") <- bound
  attr(result, "overflow") <- overflow
  result
}

reference <- list()
probes <- c(-3, -1, 0, 1, 3)
for (family in unique(inputs$params$model)) {
  params <- subset(inputs$params, model == family)
  responses <- as.matrix(inputs$responses[params$item_id])
  stopifnot(is.integer(responses) || is.numeric(responses))
  results <- lapply(seq_len(nrow(responses)), function(i) score_grid(params, responses[i, ]))
  for (i in seq_along(results)) {
    reference[[length(reference) + 1L]] <- metric_rows(family, inputs$responses$subject_id[i], results[[i]])
  }
  info <- item_information(params, probes)
  reference[[length(reference) + 1L]] <- metric_rows(family, paste0("theta=", probes), setNames(info, rep("information", length(info))))
}

# These two deliberately extreme synthetic calibrations exercise expansion and its cap.
expanded <- score_grid(data.frame(a = 30, b = 7, c = 0), 1L)
capped <- score_grid(data.frame(a = 30, b = 20, c = 0), 1L)
stopifnot(
  attr(expanded, "bound") == 10, !attr(expanded, "overflow"), expanded[["theta_eap"]] < 10,
  attr(capped, "bound") == 16, attr(capped, "overflow"), capped[["theta_eap"]] < 16
)

reference <- do.call(rbind, reference)
compare_parity(reference, inputs$python, unique(reference$metric), 1e-8, "Tier A")
