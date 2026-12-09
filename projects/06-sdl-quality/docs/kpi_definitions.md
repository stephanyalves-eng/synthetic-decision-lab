# SDL Quality: definitions, SPC rules, capability gates and evaluation rules

_Synthetic data for portfolio demonstration. Nothing here describes a real organization._

Written before the curated layer (M1, 2026-12-08). The SQL in `sql/`, the Python reference in
`src/analytics/`, the DAX in `powerbi/dax/measures.dax` and the tests follow this file. When they
disagree, this file is corrected first and the change is recorded in DECISIONS.md.

## 1. Wording

- A **control limit** is the voice of the process: computed from the process's own Phase I data
  (section 5). A **specification limit** (LSL, USL) is the voice of the customer: set by engineering
  in the `specification` table. They live in different tables (`control_limit` and
  `specification`), carry different names in every report, and are never plotted on the same chart
  (QUAL-17). A point inside the control limits can be out of specification, and the reverse.
- A **signal** (stability alert) is a control-chart rule firing on a subgroup. It says the process
  may have changed; it is not a defect and not a proven special cause.
- A **defect** is a nonconforming unit found at final inspection or reported by a customer.
- **Capability** (Cp, Cpk) is reported only for streams that pass the gates of section 6. Every
  other figure is labelled **provisional** (Pp, Ppk) or not shown. A capability index of the
  synthetic world is not a validated statement about any real process.
- The generator plants **special causes** (section 8). They are ground truth for scoring the SPC
  rules, live only in `data/ground_truth`, and never enter a feature, a limit or a KPI.

## 2. Scope, units and time attribution

- Window: 2024-01-01 to 2025-12-31 (24 months). Money in CU (generic currency unit), two decimals.
  Dimensions in mm, angles in degrees, hardness in HRC, roughness in micrometres (um).
- A **stream** is one product x characteristic x machine: the unit of SPC and capability.
- Each fact is attributed to one month:

| Fact | Month from |
|---|---|
| Batch, its inspection and all its defects (final and customer) | batch `end_ts` (the month the units were made) |
| Subgroup (SPC point) | subgroup timestamp (first measurement of the subgroup) |
| Calibration | `calibration_date` |

- Customer returns are attributed to the production month, so the last two months of 2025 are
  incomplete: returns arrive 7 to 60 days after production and the window ends on 2025-12-31.
- Selections: a month, a year or the whole window, optionally a machine, a product, a product
  family or a process. Every aggregate is a count, a sum or a ratio of sums over the rows of the
  selection (never an average of ratios).

## 3. Process rules (causal order of the synthetic plant)

1. A product belongs to a family; each family runs on the machines of one process (turning,
   milling, grinding, stamping). A product runs on a primary machine, some also on a second one.
2. A **batch** runs on one machine at a time; quantity / process rate gives its duration.
   Parameters (coolant temperature, spindle speed, tool wear, humidity) are recorded per batch.
3. During the batch, each characteristic of the product is measured by its sampling plan:
   `subgroup_size` parts together, `subgroups_per_batch` times (`dim_characteristic`).
4. After the batch, **final inspection** checks every unit. Each defective unit is scrapped or
   reworked (`defect_event`, stage `final_inspection`). Units that pass go to the customer.
5. Defective units that inspection missed may be **returned by the customer** weeks later
   (`defect_event`, stage `customer`, disposition: returned).
6. Each machine's gauge is calibrated every 90 days (`calibration_event`).

Rules 1 to 6 are applied before noise and special causes (QUAL-04). Reconciliation identities
(checked by `src/generation/contracts.py`, QUAL-06 and QUAL-18):

- `inspection.units_inspected = production_batch.quantity_produced`;
  `units_passed + units_defective = units_inspected`.
- `units_defective` = sum of `units_affected` of the batch's final-inspection defects.
- Every defect: `units_affected = units_scrapped + units_reworked + units_returned`; customer
  events are returns only, final-inspection events have no return.
- Chain: every defect names its batch; a final-inspection defect names the inspection of that
  batch; the batch names a machine of its product family's process. Dimensional defects (and only
  they) name a characteristic of the batch's product.

## 4. Quality and cost KPIs (per batch, summed)

| Quantity | Definition |
|---|---|
| Units produced | `quantity_produced` |
| Units defective (final) | `inspection.units_defective` |
| Units passed first time | `units_produced - units_defective (final)` |
| Units scrapped, reworked | sums over final-inspection defects |
| Units returned | sum of `units_returned` (customer events) |
| Scrap cost | units scrapped x unit cost x 0.90 |
| Rework cost | units reworked x unit cost x 0.35 |
| External failure cost | units returned x unit cost x 4.00 |
| **Cost of poor quality (COPQ)** | scrap + rework + external failure cost |
| Appraisal cost | units inspected x 0.02 CU + 180 CU per calibration (not part of COPQ) |
| Production cost | units produced x unit cost |

Factors come from `config.yaml` (`costs`). Ratios: First Pass Yield = passed first time / produced;
Defect Rate = defective (final) / inspected; Scrap Rate = scrapped / produced; Rework Rate =
reworked / produced; Customer Return PPM = returned / produced x 1,000,000; COPQ Rate = COPQ /
production cost.

## 5. Statistical process control

### Subgroups and statistics

A subgroup is (batch, characteristic, subgroup_no) with its `subgroup_size` values. Per subgroup:
mean, range (max - min), sample standard deviation (n >= 2), and for n = 1 the individual value and
the moving range |x_i - x_(i-1)| to the previous subgroup of the same stream. Subgroups are ordered
by timestamp, then batch, then subgroup number.

### Chart selection (QUAL-15)

One-sided form errors (roughness, flatness, roundness) are bounded at zero and right-skewed; they
are charted, gated and assessed on the natural log of the value (`spc_stream.scale = 'ln'`, USL
becomes ln USL). Every other characteristic is charted as measured.

| Data type | Subgroup size | Location chart | Dispersion chart |
|---|---|---|---|
| Variable | n = 1 | Individuals (I) | Moving range (MR) |
| Variable | 2 to 9 | X-bar | Range (R) |
| Variable | 10 or more | X-bar | Standard deviation (S) |
| Attribute: defectives | varying n | p chart (Laney p' when sigma_z > 1.2) | none |
| Attribute: defectives | constant n | np chart | none |
| Attribute: defects | constant area | c chart | none |
| Attribute: defects | varying area | u chart | none |

The decision table is code (`chart_for` in `src/analytics/spc.py`) and data (`spc_stream.chart_type`).
This project uses I-MR (roughness, flatness, roundness, hardness), X-bar R (most dimensions),
X-bar S (inner diameter, n = 10) and a p or p' chart of final-inspection defectives per machine
(units inspected vary by batch). np, c and u are in the table and tested but unused here.

### Phase I: control limits

Phase I = the stream's subgroups up to 2024-06-30; if fewer than 25, its first 25 subgroups.
Limits (constants from n: d2, d3, c4 tabulated in `sql/10_staging.sql`):

| Chart | Centre | Limits |
|---|---|---|
| X-bar (with R) | grand mean | CL +/- A2 R-bar, A2 = 3 / (d2 sqrt n) |
| R | R-bar | D3 R-bar, D4 R-bar; D3 = max(0, 1 - 3 d3 / d2), D4 = 1 + 3 d3 / d2 |
| X-bar (with S) | grand mean | CL +/- A3 S-bar, A3 = 3 / (c4 sqrt n) |
| S | S-bar | B3 S-bar, B4 S-bar; B3 = max(0, 1 - 3 sqrt(1 - c4^2) / c4), B4 = 1 + 3 sqrt(1 - c4^2) / c4 |
| I | mean | CL +/- 2.66 MR-bar (3 / 1.128) |
| MR | MR-bar | 0, 3.267 MR-bar |

Phase I subgroups beyond the location or dispersion limits are dropped and the limits recomputed,
up to 3 times. The within-subgroup sigma of Phase I (R-bar / d2, S-bar / c4 or MR-bar / 1.128) is
kept on `spc_stream` as the stream's baseline sigma. Streams that never reach 25 subgroups get no
limits.

### Phase II: signals

Every subgroup after Phase I is a monitored point. With z = (x - CL) / ((UCL - CL) / 3) on the
location chart, the Western Electric rules fire at point i when:

| Rule | Fires when |
|---|---|
| WE1 | abs(z_i) > 3 |
| WE2 | z_i > 2 and at least 2 of z_(i-2..i) > 2 (or the mirror below -2) |
| WE3 | z_i > 1 and at least 4 of z_(i-4..i) > 1 (or the mirror below -1) |
| WE4 | z_(i-7..i) all > 0 (or all < 0) |

Windows run over the stream's whole sequence (Phase I points can complete a Phase II pattern). The
dispersion chart uses WE1 only (above UCL or below a positive LCL). A monitored point is a
**stability alert** when any rule fires on either chart. The attribute chart uses WE1 only.

### Attribute chart (per machine)

p_i = defective units / units inspected of batch i. p-bar = sum of Phase I defectives / sum of
Phase I inspected (batches ending up to 2024-06-30). sigma_i = sqrt(p-bar (1 - p-bar) / n_i).
Laney: z_i = (p_i - p-bar) / sigma_i, sigma_z = mean moving range of the Phase I z / 1.128. When
sigma_z > 1.2 the chart is p' with limits p-bar +/- 3 sigma_i sigma_z, otherwise p with limits
p-bar +/- 3 sigma_i (LCL floored at 0).

## 6. Capability and its gates (QUAL-16)

Capability window: subgroups from 2025-07-01 to 2025-12-31. Estimates over the window's values:

- mu = mean of the values; sigma_within = R-bar / d2, S-bar / c4 or MR-bar / 1.128 of the window;
  sigma_overall = sample standard deviation of the values.
- Two-sided: Cp = (USL - LSL) / (6 sigma_within); Cpk = min(USL - mu, mu - LSL) / (3 sigma_within);
  Pp and Ppk the same with sigma_overall.
- One-sided (USL only, on the ln scale): Cp and Pp do not exist; Cpk = (ln USL - mu) /
  (3 sigma_within) and Ppk = (ln USL - mu) / (3 sigma_overall).

Gates, in order; the first that fails sets the status:

| Gate | Passes when | Status if it fails |
|---|---|---|
| Data | control limits exist, at least 25 window subgroups and 100 window values | `insufficient_data` (nothing reported) |
| Stability | at most 5% of the window's subgroups are stability alerts | `provisional_unstable` (Pp, Ppk only, labelled provisional) |
| Normality | Anderson-Darling on the window values, p >= 0.05 | `provisional_non_normal` (Pp, Ppk only, labelled provisional) |

A stream that passes all three is **assessed**: `capable` when Cpk >= 1.33, else `not_capable`.
Only assessed streams publish Cp and Cpk. The 5% stability threshold is about three times the
nominal in-control false-alarm share of WE1 to WE4 plus the dispersion chart (about 1.5% of points
with known limits); limits estimated from Phase I and run rules raise false alarms in practice.
It is a judgment recorded in DECISIONS.md, not a standard, and the evaluation reports how often it
flags streams with no special cause.

The Anderson-Darling p-value uses the D'Agostino and Stephens approximation on
A*^2 = A^2 (1 + 0.75 / n + 2.25 / n^2).

## 7. Stability and capability KPIs

| KPI | Definition |
|---|---|
| Subgroups Monitored | Phase II subgroups (location chart points) in the selection |
| Stability Alerts | monitored subgroups with any signal (location or dispersion chart) |
| Stability Alert Rate | Stability Alerts / Subgroups Monitored |
| Attribute Alerts | Phase II batches whose p or p' point is beyond its limits |
| Streams Assessed, Capable, Provisional | streams by capability status (section 6) |
| Capable Share | Streams Capable / Streams Assessed |
| Cpk, Ppk | the stream's value when exactly one stream is selected; Cpk only if assessed |

Capability KPIs ignore month and year (the window is fixed) and are NaN when a month or a year is
selected.

## 8. Special causes (ground truth) and evaluation rules

Injected after 2024-07-01 only (`config.yaml`, `special_causes`):

| Class | What changes | Affects |
|---|---|---|
| mean_shift | stream mean moves 1.0 to 2.5 sigma for 15 to 60 batches | parts and measurements |
| drift | stream mean drifts linearly to 1.5 to 3.0 sigma over 20 to 60 batches | parts and measurements |
| variance_increase | stream sigma x 1.6 to 2.5 for 20 to 60 batches | parts and measurements |
| gauge_bias | a calibration is missed; the gauge drifts for 90 days | measurements only |
| attribute_spike | one attribute defect mode x 3 to 6 on a machine for 5 to 20 days | defects only |
| recording_error | one value typed wrongly by 5 to 8 sigma | one measurement only |

Evaluation (M4, `reports/evaluation/`), never fed back into limits, gates or KPIs:

- A labelled (batch, characteristic) subgroup is **positive** for the variable-chart classes; a
  stream cause is **detected** when any of its subgroups signals, and its **delay** is the number of
  its subgroups before the first signal. Attribute spikes are scored on the machine's p chart.
- **False alarm rate** = signalling share of Phase II subgroups with no label.
- Baselines: WE1 only; and a **specification alarm** (subgroup mean outside LSL or USL), the
  mistake section 1 warns against.
- Capability: estimated Cpk against `gt_stream_truth.true_cpk` for assessed streams; the same
  error for a naive Cpk computed on every stream shows what the gates prevent.

## 9. Process-variable association

Per characteristic, the standardized location deviation of each subgroup,
(mean - CL) / Phase I sigma_within, is regressed on coolant temperature, spindle speed, tool wear
and humidity (ordinary least squares, batch-clustered standard errors), fitted on 2024 and checked
on 2025. Per attribute mode, the occurrence of a final-inspection defect in a batch is regressed
on the same parameters, night shift and machine age (logistic). Coefficients are associations in
data; the synthetic truth (`gt_parameter_effect`) is used only to score them.

## 10. COPQ scenarios (hypothetical, `data_origin = scenario`)

2026 is simulated from **estimated** parameters (window means and sigmas, Phase I sigma, attribute
event rates and sizes per machine and mode), never from ground truth: Q1 current process, Q2
stabilize unstable streams, Q3 centre off-target stable streams, Q4 reduce variation on stable
streams below Cpk 1.33, Q5 fix the three machines with the highest attribute COPQ. 200 paired
replications; results are simulations of the synthetic plant, not forecasts.
