#!/usr/bin/env Rscript

# Compare against mirt with fixed upstream-style parameters and a fixed N(0, 1) prior.
script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[[1L]])
project <- dirname(normalizePath(script, mustWork = TRUE))
source(file.path(project, "parity_common.R"))
inputs <- parity_inputs(project, commandArgs(trailingOnly = TRUE))
renv::load(project = project, quiet = TRUE)
suppressPackageStartupMessages(library(mirt))
stopifnot("full.scores.SE" %in% names(formals(fscores)))
cat(R.version.string, "| mirt", as.character(packageVersion("mirt")), "\n")

fixed_mirt <- function(params, responses) {
  # mirt uses slope-intercept a*theta + d, where d is -a*b.
  itemtype <- if (any(params$c > 0)) "3PL" else "2PL"
  values <- mirt(responses, 1, itemtype = itemtype, pars = "values", verbose = FALSE)
  by_item <- match(values$item, params$item_id)
  values$value[values$name == "a1"] <- params$a[by_item[values$name == "a1"]]
  intercepts <- -params$a * params$b
  values$value[values$name == "d"] <- intercepts[by_item[values$name == "d"]]
  values$value[values$name == "g"] <- params$c[by_item[values$name == "g"]]
  values$est[] <- FALSE
  model <- mirt(responses, 1, itemtype = itemtype, pars = values, verbose = FALSE)
  final <- mod2values(model)
  stopifnot(
    !any(final$est),
    isTRUE(all.equal(final$value, values$value, tolerance = 1e-12)),
    final$value[final$name == "MEAN_1"] == 0,
    final$value[final$name == "COV_11"] == 1
  )
  model
}

reference <- list()
raw_map_se_deltas <- numeric()
probes <- c(-3, -1, 0, 1, 3)
for (family in unique(inputs$params$model)) {
  params <- subset(inputs$params, model == family)
  responses <- as.matrix(inputs$responses[params$item_id])
  observed <- rowSums(!is.na(responses)) > 0L
  responses <- responses[observed, , drop = FALSE]
  subjects <- inputs$responses$subject_id[observed]
  model <- fixed_mirt(params, responses)
  eap <- fscores(model, method = "EAP", full.scores.SE = TRUE, quadpts = 1201L,
                 theta_lim = c(-6, 6), verbose = FALSE)
  map <- fscores(model, method = "MAP", full.scores.SE = TRUE, expected.info = TRUE,
                 verbose = FALSE)
  stopifnot(nrow(eap) == length(subjects), nrow(map) == length(subjects))
  for (i in seq_along(subjects)) {
    theta_map <- unname(map[i, "F1"])
    observed_items <- which(!is.na(responses[i, ]))
    # mirt's expected SE uses test information without prior precision.
    # Apply the spec's N(0,1) precision to information for observed items.
    observed_info <- testinfo(model, matrix(theta_map), which.items = observed_items)
    se_map <- 1 / sqrt(1 + observed_info)
    python_se <- with(inputs$python, value[family == params$model[1L] &
                                          case_id == subjects[i] & metric == "se_map"])
    raw_map_se_deltas <- c(raw_map_se_deltas, abs(map[i, "SE_F1"] - python_se))
    reference[[length(reference) + 1L]] <- metric_rows(family, subjects[i], c(
      theta_eap = unname(eap[i, "F1"]), se_eap = unname(eap[i, "SE_F1"]),
      theta_map = theta_map, se_map = se_map
    ))
  }
  info <- testinfo(model, matrix(probes))
  reference[[length(reference) + 1L]] <- metric_rows(family, paste0("theta=", probes),
                                                    setNames(info, rep("information", length(info))))
}

reference <- do.call(rbind, reference)
tolerance <- 0.01
cat(sprintf("Raw mirt MAP SE diagnostic: %d/%d exceed %.2f, max delta %.12g\n",
            sum(raw_map_se_deltas > tolerance), length(raw_map_se_deltas),
            tolerance, max(raw_map_se_deltas)))
compare_parity(reference, inputs$python, unique(reference$metric), tolerance, "Tier B")
