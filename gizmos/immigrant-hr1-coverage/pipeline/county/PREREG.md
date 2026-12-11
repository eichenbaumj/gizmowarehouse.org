# Pre-registration: county model validation

Written 2026-11-30, before the first validation run and before any county estimate existed. Thresholds are the ones in the approved plan; where the plan left a choice open (which metric "beats the baselines by 20%" refers to, how "at least 4 states" is scored, which states enter Gate A), the choice is fixed here. `tests/test_prereg.py` fails if `config.py` disagrees with the machine-readable block at the bottom. Stage 08 records this file's SHA-256 in `validation-summary.json`, so any later edit is visible.

## What is being validated

County figures are modeled: state total (the paper's reported or modeled count, with its range) × each county's share of a within-state allocation key built from ACS 2020–2024 PUMS, smoothed with a Fay–Herriot model at the PUMA level and split to counties by tract-level counts of noncitizens who entered in 2010 or later. The gates ask whether that key puts people in the right places.

## Gate A: between states

- Truth: rows of `pipeline/inputs/state_counts.csv` with `kind = reported` whose `counts_what` is identified, notified or disenrolled. Projections and modeled rows are left out. Florida is left out of the pass/fail test because its count is a definitional outlier until the authors explain it (Cuban and Haitian entrants keep eligibility; the key gives them h = 0). The with-Florida result is reported alongside as a sensitivity.
- Compared: each included state's share of the included states' total, from the truth vs. from the key (Tier 1 main specification, direct PUMS key mass by state).
- Metrics: Spearman rank correlation; median over states of |ln(key share ÷ truth share)|.
- Baselines: (1) low-income recent noncitizens (PUMS noncitizens who entered 2012–2024 at POVPIP ≤ 200, plain weights); (2) B05005 alone (published count of noncitizens who entered 2010 or later).
- Pass if all three hold: Spearman ≥ 0.80; median |ln ratio| ≤ 0.5; the key's median |ln ratio| is at most 0.80 × each baseline's (at least 20% better than both).
- If fewer than 5 states qualify as truth, Gate A is recorded as "not evaluable", which counts as not passed.

## Gate B: within states (decisive)

- Truth: county refugee arrivals, FY2016–FY2024 summed, from state refugee-program files (`raw/admin/county_arrivals/`). A state is evaluated only if its file gives county counts for at least 5 of those 9 fiscal years. Refugee-only counts are used where the file separates categories. A state whose file mixes in Cuban/Haitian entrants without a split (Florida's digest) is not evaluated. A state whose file mixes in other humanitarian arrivals without a split (for example parolees or SIVs) is evaluated and flagged. Rows that are not a single county (unknown, other, regional) are dropped and the rest renormalized.
- Compared: within-state county shares of a refugee-only version of the key (refugee arrivals FY16–24 by nationality ÷ group stock that entered 2016–2024, naturalized citizens included, no income or eligibility rules), run through the same Fay–Herriot and PUMA-to-county steps, vs. the truth shares.
- Metric: dissimilarity D = ½ Σ |ŝ − s| over the state's counties.
- Baseline: county shares of the published B05005 count of noncitizens who entered 2010 or later.
- A state passes if D ≤ 0.30 and D ≤ 0.85 × baseline D (at least 15% better).
- Gate B passes if at least 4 states are evaluated and at least 75% of evaluated states pass. Fewer than 4 evaluable states: "not evaluable", which counts as not passed.
- Reported separately, not scored: D restricted to counties made of whole PUMAs vs. counties inside multi-county PUMAs.

## Gate C: precision

- A county is adequate if P50 ≥ 50 and (P90 − P10) ÷ P50 ≤ 1.0.
- P10/P90 come from the draws: 80 replicate-weight draws for each band specification (Tier 1, Tier 0, Tier 1 gross), each paired with a state total drawn from a triangular distribution on (low, estimate, high) and with the Fay–Herriot prediction error. P50 is the central estimate (Tier 1, full-sample weights, state estimate), which is the figure that sums to the state total.
- Reported: share of affected people (sum of P50) living in adequate counties, nationally.

## Gate D: known concentrations

- Pass if at least 80% of the 15 anchor counties below rank in their state's top 3 counties by P50.
- Anchors (chosen before any output existed; the first nine are the plan's examples): Sacramento CA, Erie NY, Oneida NY, Warren KY, Erie PA, Cass ND, Twin Falls ID, DeKalb GA, Spokane WA, Ramsey MN, Allen IN, Lancaster NE, Pima AZ, Davidson TN, Kent MI.

## Decision

- County view is the default only if A, B and D pass and at least 75% of affected people live in adequate counties.
- Otherwise the state view is the default, with a labeled lower-confidence county toggle.
- If B fails, only counties made of whole PUMAs are shown in the county view.
- Counties with P50 under 50 are suppressed (no number) in every view.
- `VALIDATION.md` goes to Joe and Harrison either way. A failed gate is reported as failed, with its numbers.

## Machine-readable block (tested against config.py)

```prereg
GATE_A_SPEARMAN_MIN = 0.80
GATE_A_MEDIAN_ABS_LOG_RATIO_MAX = 0.5
GATE_A_BASELINE_IMPROVEMENT_MIN = 0.20
GATE_A_INCLUDED_COUNTS = identified, notified, disenrolled
GATE_A_EXCLUDED_STATES = FL
GATE_B_D_MAX = 0.30
GATE_B_BASELINE_IMPROVEMENT_MIN = 0.15
GATE_B_MIN_STATES = 4
GATE_B_STATE_PASS_SHARE = 0.75
GATE_B_MIN_YEARS = 5
GATE_B_FY = 2016, 2024
GATE_B_ENTRY_WINDOW = 2016, 2024
GATE_C_P50_MIN = 50
GATE_C_REL_WIDTH_MAX = 1.0
GATE_D_TOP_K = 3
GATE_D_PASS_SHARE = 0.80
DECISION_ADEQUATE_SHARE_MIN = 0.75
SUPPRESS_P50_BELOW = 50
GATE_D_ANCHORS = 06067, 36029, 36065, 21227, 42049, 38017, 16083, 13089, 53063, 27123, 18003, 31109, 04019, 47037, 26081
BAND_SPECS = tier1, tier0, tier1_gross
```
