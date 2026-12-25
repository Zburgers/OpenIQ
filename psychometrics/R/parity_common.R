parity_inputs <- function(project, args) {
  if (length(args) != 1L) stop("Supply the Python-exported results CSV as the only argument")
  fixtures <- file.path(project, "..", "fixtures")
  params <- read.csv(file.path(fixtures, "scoring_sbX.csv"))
  responses <- read.csv(file.path(fixtures, "responses_sbX.csv"), check.names = FALSE)
  python <- read.csv(args[[1L]])
  stopifnot(
    all(startsWith(params$item_id, "SBX-")),
    all(startsWith(responses$subject_id, "SBX-")),
    !anyDuplicated(python[c("family", "case_id", "metric")])
  )
  list(params = params, responses = responses, python = python)
}

metric_rows <- function(family, case_id, values) {
  data.frame(family = family, case_id = case_id, metric = names(values), value = unname(values))
}

compare_parity <- function(reference, python, metrics, tolerance, tier) {
  keys <- c("family", "case_id", "metric")
  python <- python[python$metric %in% metrics, ]
  stopifnot(!anyDuplicated(reference[keys]))
  comparison <- merge(reference, python, by = keys, all = TRUE, suffixes = c("_R", "_Python"))
  delta <- abs(comparison$value_R - comparison$value_Python)
  if (!length(delta)) stop("No parity rows to compare")
  if (any(!is.finite(delta))) {
    print(comparison[!is.finite(delta), ], row.names = FALSE)
    stop("Missing or non-finite parity values")
  }
  comparison$delta <- delta
  cat(sprintf("%s: %d comparisons, absolute tolerance %.8g\n", tier, length(delta), tolerance))
  print(aggregate(delta ~ metric, comparison, max), row.names = FALSE, digits = 10)
  cat(sprintf("Overall max delta: %.12g\n", max(delta)))
  if (any(delta > tolerance)) {
    print(comparison[delta > tolerance, ], row.names = FALSE, digits = 10)
    stop(sprintf("%s exceeded its tolerance", tier))
  }
}
