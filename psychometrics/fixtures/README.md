# Synthetic scoring parity fixtures

Both languages read the same CSV files. These fixtures contain synthetic parameters and responses for five sandbox items and 20 sandbox subjects.

The fixtures were generated once with NumPy `default_rng(20260911)`. Five slopes, difficulties, and guessing values were drawn from uniform distributions over [0.8, 1.8], [−1.5, 1.5], and [0.10, 0.25], respectively, and rounded to three decimals. The 2PL rows set guessing to zero, and the 1PL rows also set slopes to one. Responses were drawn under the 3PL for the recorded synthetic abilities. The two extreme patterns, the three-observed pattern, and the zero-observed pattern were set explicitly to exercise those cases. Blank cells are missing.
