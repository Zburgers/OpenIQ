# OMIB theta scale check (2026-12-25)

**Finding: nothing upstream shows that theta = 0 is the calibration sample's average, and a rough check suggests it is not.**

Koch et al. (2022) equated ten separately calibrated forms with `equateMultiple`. Neither the paper's method text nor the
OSF files say which group the final scale is centred on. This check asks whether theta ~ N(0, 1) with the published `a`
and `b` reproduces the published item means (219 of 220 items; one has no parameters).

| Assumed ability distribution | Implied mean item score | Published | RMSE |
|---|---:|---:|---:|
| N(0, 1), D = 1 | 0.521 | 0.601 | 0.116 |
| N(0, 1), D = 1.702 | 0.526 | 0.601 | 0.118 |
| Best grid fit: mean 0.30, SD 0.9, D = 1 | | 0.601 | 0.078 |

Fitted one set at a time with SD fixed at 1, the mean ranges from -0.15 to 0.60 across the ten sets.

Consequences:

- Do not write "0 is the average of the sample" or read theta as standard deviations from that sample's mean.
- The best fit puts the sample mean near +0.3, but that is only a hint. N(0, 1) fits poorly, and so may the normal shape,
  the published means (which count skipped items) or the metric. It neither establishes the mean nor rules out zero.
- The check does not discriminate well between D = 1 and D = 1.702. D = 1 is used because the paper estimated the 2PL in
  `mirt`, which uses the logistic metric.
- Asking the authors which form or group anchors the scale would settle both points.

Run: `uv run --no-project --with openpyxl --with numpy python studies/002-omib-replication/scale_check.py "external/downloads/omib/Item Data.xlsx"`
It prints aggregates only.
