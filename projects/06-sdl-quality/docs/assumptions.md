# SDL Quality: assumptions

_Synthetic data. Every parameter below is an assumption of the synthetic world (values in
`config.yaml`), chosen to make SPC and capability realistic in shape (mostly capable processes, a
tail of marginal ones, slow wear and seasonal effects, rare special causes), not calibrated to any
real plant or published benchmark._

## Plant

- One plant, one currency (CU), 2024 and 2025. Four processes (CNC turning, CNC milling, grinding,
  stamping) with 20 machines installed 2008 to 2023; four product families with 40 products.
- Each product runs on a primary machine of its family's process; half also run 25% of their
  batches on a second machine. Batches of 200 to 600 parts in three shifts (C = night).
- Each family has three characteristics with a measurement plan (subgroup size 1, 5 or 10, one or
  two subgroups a batch). Three are one-sided form errors (roughness, flatness, roundness) with an
  upper limit only.

## Process behaviour (ground truth, never published)

- Each stream (product × characteristic × machine) draws an in-control Cp from a mixture: 75%
  between 1.40 and 2.20, 20% between 1.15 and 1.40, 5% between 0.90 and 1.15. Older machines lose
  0.010 Cp per year of age. The mean sits off target by N(0, 0.25) sigma.
- One-sided characteristics are log-normal with log-sd 0.25 to 0.45; the analysis charts them on
  the ln scale and has to discover the shape (normality gate).
- Common-cause movements of the batch mean: tool wear (0.20 sigma at 100% wear, with the
  characteristic's sign; tools change every 1,500 to 4,000 parts), coolant temperature (0.025 sigma
  per degC above 20, seasonal peak in July, two-sided characteristics), and a batch-to-batch offset
  of 0.05 sigma.
- The gauge adds repeatability noise (2% of the tolerance width) and a bias that drifts as a random
  walk (0.0006 of the tolerance per day) and resets at each calibration every 90 days.

## Defects

- Dimensional defects follow the true batch distribution against the specification; attribute
  defects (burr, surface damage, crack, contamination) follow per-batch occurrence rates and Beta
  shares of the batch. Burr grows with tool wear, crack with machine age, contamination with
  humidity; the night shift multiplies attribute rates by 1.30.
- Final inspection detects 85% to 98% of defective units depending on the mode; detected units are
  scrapped or reworked by mode-specific shares. Escapes reach the customer, who reports 80% of
  them 7 to 60 days later.
- The root cause recorded by the quality engineer follows the 6M categories with mode-specific
  probabilities: a raw fact of the plant, not a verified cause.

## Special causes (Phase II only, after 2024-07-01)

30 mean shifts, 15 drifts, 15 variance increases, 4 missed calibrations (gauge bias grows past the
due date), 12 attribute spikes on a machine and 40 recording errors (a single wrong value). Phase I
(2024-H1) is clean by design so control limits estimate common-cause variation; the evaluation
scores Phase II.

## Costs

- Scrap costs 0.90 × unit cost, rework 0.35 ×, an external failure (customer return) 4.00 ×;
  final inspection costs 0.02 CU per unit (appraisal); a calibration costs 180 CU.
- COPQ = scrap + rework + external failure. Appraisal is reported apart, not inside COPQ.

## Analysis choices

- Phase I = 2024-H1 with at least 25 subgroups and up to 3 rounds of exclusion; capability window =
  2025-H2; stability gate = at most 5% of window subgroups signal; normality = Anderson-Darling at
  5%; capable = Cpk at least 1.33.
- Scenarios annualise 2025-H2 (× 365 / 184) and simulate 2026 from estimates only, with 200 paired
  replications.
