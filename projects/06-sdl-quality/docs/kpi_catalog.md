# SDL Quality: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Every KPI is a count, a sum or a ratio of sums over the curated rows of the selection
(`batch_quality`, `defect_fact`, `calibration_fact`, `spc_point`, `attribute_point`, `capability`),
so a month, a machine or a product is always the sum of its parts. Control-chart rules, chart
selection and capability gates are in [kpi_definitions.md](kpi_definitions.md); the verification
tests are in `tests/unit/test_qual_kpis.py` (hand-computed fixtures) and
`tests/integration/test_qual_curated.py` (independent pandas rebuild of the curated layer from the
raw tables). A signal is a possible process change, not a defect; control limits are not
specification limits; capability is reported only where its assumptions hold.

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `batches` | Batches | count | batch | Production |
| `units_produced` | Units Produced | units | batch | Production |
| `first_pass_yield` | First Pass Yield | ratio | batch | Quality |
| `defect_rate` | Defect Rate | ratio | batch | Quality |
| `scrap_rate` | Scrap Rate | ratio | batch | Quality |
| `rework_rate` | Rework Rate | ratio | batch | Quality |
| `customer_return_ppm` | Customer Return PPM | ppm | batch | Quality |
| `defect_events` | Defect Events | count | defect event | Quality |
| `scrap_cost` | Scrap Cost | CU | batch | Cost of poor quality |
| `rework_cost` | Rework Cost | CU | batch | Cost of poor quality |
| `external_failure_cost` | External Failure Cost | CU | batch | Cost of poor quality |
| `copq` | Cost of Poor Quality | CU | batch | Cost of poor quality |
| `copq_rate` | COPQ Rate | ratio | batch | Cost of poor quality |
| `appraisal_cost` | Appraisal Cost | CU | batch | Cost of poor quality |
| `calibration_on_time_rate` | Calibration On-Time Rate | ratio | calibration | Process stability |
| `subgroups_monitored` | Subgroups Monitored | count | subgroup | Process stability |
| `stability_alerts` | Stability Alerts | count | subgroup | Process stability |
| `stability_alert_rate` | Stability Alert Rate | ratio | subgroup | Process stability |
| `attribute_alerts` | Attribute Alerts | count | batch | Process stability |
| `streams_assessed` | Streams Assessed | count | stream | Capability |
| `streams_capable` | Streams Capable | count | stream | Capability |
| `streams_provisional` | Streams Provisional | count | stream | Capability |
| `capable_share` | Capable Share | ratio | stream | Capability |
| `stream_cpk` | Cpk | index | stream | Capability |
| `stream_ppk` | Ppk | index | stream | Capability |

### Batches (`batches`)

- **Definition:** Production batches completed.
- **Formula:** count(batch)
- **Grain:** batch. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Production
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### Units Produced (`units_produced`)

- **Definition:** Units made in the batches of the selection.
- **Formula:** sum(quantity_produced)
- **Grain:** batch. **Unit:** units. **Direction:** neither (context).
- **Display folder:** Production
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### First Pass Yield (`first_pass_yield`)

- **Definition:** Share of units that pass final inspection without scrap or rework.
- **Formula:** sum(units_passed) / sum(units_produced)
- **Grain:** batch. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.
- **Expected behavior:** Customer returns do not lower it: they passed inspection (see Customer Return PPM).

### Defect Rate (`defect_rate`)

- **Definition:** Share of inspected units found defective at final inspection.
- **Formula:** sum(units_defective) / sum(units_inspected)
- **Grain:** batch. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### Scrap Rate (`scrap_rate`)

- **Definition:** Share of units scrapped at final inspection.
- **Formula:** sum(units_scrapped) / sum(units_produced)
- **Grain:** batch. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### Rework Rate (`rework_rate`)

- **Definition:** Share of units reworked after final inspection.
- **Formula:** sum(units_reworked) / sum(units_produced)
- **Grain:** batch. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.
- **Expected behavior:** Rework is assumed to succeed; reworked units ship.

### Customer Return PPM (`customer_return_ppm`)

- **Definition:** Units returned by customers per million produced (defects that escaped final inspection).
- **Formula:** sum(units_returned) x 1,000,000 / sum(units_produced)
- **Grain:** batch. **Unit:** ppm. **Direction:** lower is better.
- **Display folder:** Quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.
- **Expected behavior:** Attributed to the production month; the last two months of 2025 are incomplete (returns arrive 7 to 60 days later).

### Defect Events (`defect_events`)

- **Definition:** Defect records (final inspection and customer returns) of the batches in the selection; one per batch, defect type and characteristic.
- **Formula:** count(defect_event)
- **Grain:** defect event. **Unit:** count. **Direction:** lower is better.
- **Display folder:** Quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.
- **Expected behavior:** Sliced by root cause or defect type it gives the Pareto of defects.

### Scrap Cost (`scrap_cost`)

- **Definition:** Cost of the scrapped units.
- **Formula:** sum(units_scrapped x unit_cost x 0.90)
- **Grain:** batch. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Cost of poor quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### Rework Cost (`rework_cost`)

- **Definition:** Cost of reworking units.
- **Formula:** sum(units_reworked x unit_cost x 0.35)
- **Grain:** batch. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Cost of poor quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### External Failure Cost (`external_failure_cost`)

- **Definition:** Cost of customer returns: replacement, freight, handling and credit.
- **Formula:** sum(units_returned x unit_cost x 4.00)
- **Grain:** batch. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Cost of poor quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### Cost of Poor Quality (`copq`)

- **Definition:** Internal and external failure costs.
- **Formula:** Scrap Cost + Rework Cost + External Failure Cost
- **Grain:** batch. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Cost of poor quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.
- **Expected behavior:** Appraisal (inspection, calibration) and prevention costs are not part of it.

### COPQ Rate (`copq_rate`)

- **Definition:** Cost of poor quality as a share of production cost.
- **Formula:** Cost of Poor Quality / sum(units_produced x unit_cost)
- **Grain:** batch. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Cost of poor quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.

### Appraisal Cost (`appraisal_cost`)

- **Definition:** Cost of final inspection.
- **Formula:** sum(units_inspected x 0.02)
- **Grain:** batch. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Cost of poor quality
- **Filters and scope:** Production month or year (batch end); machine; product; family; process.
- **Expected behavior:** Calibration cost (180 CU an event) is shown on the calibration measures, not here.

### Calibration On-Time Rate (`calibration_on_time_rate`)

- **Definition:** Share of gauge calibrations done on or before their due date.
- **Formula:** count(calibration where calibration_date <= due_date) / count(calibration)
- **Grain:** calibration. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Process stability
- **Filters and scope:** Calibration month or year; machine; process. Product and family do not apply.

### Subgroups Monitored (`subgroups_monitored`)

- **Definition:** Phase II subgroups plotted on a location chart.
- **Formula:** count(spc_point where monitored)
- **Grain:** subgroup. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Process stability
- **Filters and scope:** Month or year of the subgroup; machine; product; family; process; characteristic; stream.

### Stability Alerts (`stability_alerts`)

- **Definition:** Monitored subgroups where a control-chart rule fires (WE1 to WE4 on the location chart, WE1 on the dispersion chart).
- **Formula:** count(spc_point where monitored and any_signal)
- **Grain:** subgroup. **Unit:** count. **Direction:** lower is better.
- **Display folder:** Process stability
- **Filters and scope:** Month or year of the subgroup; machine; product; family; process; characteristic; stream.
- **Expected behavior:** A signal is a possible process change, not a defect; control limits are not specification limits.

### Stability Alert Rate (`stability_alert_rate`)

- **Definition:** Share of monitored subgroups with a signal.
- **Formula:** Stability Alerts / Subgroups Monitored
- **Grain:** subgroup. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Process stability
- **Filters and scope:** Month or year of the subgroup; machine; product; family; process; characteristic; stream.
- **Expected behavior:** With limits estimated from Phase I, about 3% of subgroups of a stable stream signal.

### Attribute Alerts (`attribute_alerts`)

- **Definition:** Phase II batches whose p or Laney p' point is beyond its control limits.
- **Formula:** count(attribute_point where signal)
- **Grain:** batch. **Unit:** count. **Direction:** lower is better.
- **Display folder:** Process stability
- **Filters and scope:** Production month or year; machine; product; family; process.

### Streams Assessed (`streams_assessed`)

- **Definition:** Streams that pass the data, stability and normality gates.
- **Formula:** count(capability where status in capable, not_capable)
- **Grain:** stream. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Capability
- **Filters and scope:** Machine; product; family; process; characteristic; stream. NaN with a month or year selected (fixed window 2025-H2).

### Streams Capable (`streams_capable`)

- **Definition:** Assessed streams with Cpk >= 1.33.
- **Formula:** count(capability where status = capable)
- **Grain:** stream. **Unit:** count. **Direction:** higher is better.
- **Display folder:** Capability
- **Filters and scope:** Machine; product; family; process; characteristic; stream. NaN with a month or year selected (fixed window 2025-H2).

### Streams Provisional (`streams_provisional`)

- **Definition:** Streams with enough data that fail the stability or the normality gate: Pp and Ppk only, labelled provisional.
- **Formula:** count(capability where status in provisional_unstable, provisional_non_normal)
- **Grain:** stream. **Unit:** count. **Direction:** lower is better.
- **Display folder:** Capability
- **Filters and scope:** Machine; product; family; process; characteristic; stream. NaN with a month or year selected (fixed window 2025-H2).
- **Expected behavior:** Unstable streams need stabilization before any capability work.

### Capable Share (`capable_share`)

- **Definition:** Share of assessed streams that are capable.
- **Formula:** Streams Capable / Streams Assessed
- **Grain:** stream. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Capability
- **Filters and scope:** Machine; product; family; process; characteristic; stream. NaN with a month or year selected (fixed window 2025-H2).

### Cpk (`stream_cpk`)

- **Definition:** Within-subgroup capability index of the selected stream (one-sided: Cpu on the ln scale).
- **Formula:** min(USL - mean, mean - LSL) / (3 sigma_within)
- **Grain:** stream. **Unit:** index. **Direction:** higher is better.
- **Display folder:** Capability
- **Filters and scope:** Machine; product; family; process; characteristic; stream. NaN with a month or year selected (fixed window 2025-H2).
- **Expected behavior:** Shown only when exactly one assessed stream is selected; otherwise blank.

### Ppk (`stream_ppk`)

- **Definition:** Overall performance index of the selected stream.
- **Formula:** min(USL - mean, mean - LSL) / (3 sigma_overall)
- **Grain:** stream. **Unit:** index. **Direction:** higher is better.
- **Display folder:** Capability
- **Filters and scope:** Machine; product; family; process; characteristic; stream. NaN with a month or year selected (fixed window 2025-H2).
- **Expected behavior:** Shown when exactly one stream with enough data is selected; provisional unless the stream is assessed.
