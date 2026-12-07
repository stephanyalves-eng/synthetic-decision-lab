# SDL Flow: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Reference implementations are in `src/analytics/kpis.py`, tested against hand-computed fixtures. Definitions of time, losses and failures are in `kpi_definitions.md`. All KPIs are ratios of sums over the selected machine x day, order or line x day rows. Rates are fractions (0 to 1). Monthly attribution: machine KPIs by calendar day, failures by start day, quantities by the day a job ends, orders by completion month (lead time, yield) or due month (plan adherence, on-time).

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `oee` | Overall Equipment Effectiveness | ratio (0 to 1) | machine x day (ratio of sums) | OEE |
| `availability` | Availability | ratio (0 to 1) | machine x day (ratio of sums) | OEE |
| `performance` | Performance | ratio (0 to 1) | machine x day (ratio of sums) | OEE |
| `quality` | Quality (good share) | ratio (0 to 1) | machine x day (ratio of sums) | OEE |
| `oee_equipment` | Equipment OEE (excluding flow losses) | ratio (0 to 1) | machine x day (ratio of sums) | OEE |
| `availability_equipment` | Equipment Availability (excluding flow losses) | ratio (0 to 1) | machine x day (ratio of sums) | OEE |
| `capacity_utilization` | Capacity Utilization | ratio (0 to 1) | machine x day (ratio of sums) | Capacity |
| `scrap_rate` | Scrap Rate | ratio (0 to 1) | machine x day (ratio of sums) | Quality |
| `mtbf_hours` | MTBF (operating hours per failure) | hours | machine x day (ratio of sums) | Reliability |
| `mttr_minutes` | MTTR (repair minutes per failure) | minutes | failure | Reliability |
| `avg_setup_minutes` | Average Setup Time | minutes | job | Flow |
| `first_pass_yield` | First Pass Yield (order level) | ratio (0 to 1) | order | Quality |
| `throughput_per_line_hour` | Throughput (good units per line-hour) | units per hour | line x day | Flow |
| `wip_units` | Work-in-Process | units | line x day | Flow |
| `lead_time_hours` | Manufacturing Lead Time | hours | order | Flow |
| `plan_adherence` | Production Plan Adherence | ratio (0 to 1) | order | Plan |
| `on_time_rate` | On-Time Order Rate | ratio (0 to 1) | order | Plan |

### Overall Equipment Effectiveness (`oee`)

- **Definition:** Share of planned production time that produced good units at ideal speed.
- **Formula:** Availability x Performance x Quality = sum(ideal time of good units) / sum(planned production time)
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** OEE
- **Filters and scope:** Planned production time excludes breaks and planned maintenance. Starved and blocked time count as availability losses.
- **Expected behavior:** Low at plant level mostly because machines wait (starved); compare Equipment OEE.

### Availability (`availability`)

- **Definition:** Share of planned production time the machine was running (not set up, failed, stopped, starved or blocked).
- **Formula:** operating time / planned production time
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** OEE

### Performance (`performance`)

- **Definition:** Ideal processing time of everything produced over operating time; never above 1.
- **Formula:** min(1, sum(ideal cycle time x total count) / operating time)
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** OEE
- **Expected behavior:** Wear, shift and machine speed push it below 1.

### Quality (good share) (`quality`)

- **Definition:** Good share of what was processed, weighted by ideal processing time. No rework loop in model v1.
- **Formula:** sum(ideal time of good units) / sum(ideal time of all units); equals good / (good + scrap) for one product
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** OEE

### Equipment OEE (excluding flow losses) (`oee_equipment`)

- **Definition:** OEE with starved and blocked time removed from planned production time: what the machines do when they are neither waiting for work nor held by a full buffer.
- **Formula:** operating time / (PPT - starved - blocked) x Performance x Quality
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** OEE
- **Expected behavior:** Companion to OEE, not a replacement: it hides the flow losses that reveal the bottleneck.

### Equipment Availability (excluding flow losses) (`availability_equipment`)

- **Definition:** Availability with starved and blocked time removed from the denominator.
- **Formula:** operating time / (PPT - starved - blocked)
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** OEE

### Capacity Utilization (`capacity_utilization`)

- **Definition:** Ideal processing time of everything produced over planned production time. Equals Availability x Performance.
- **Formula:** sum(ideal cycle time x total count) / planned production time
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** neither (context).
- **Display folder:** Capacity
- **Expected behavior:** Not loading, and not a bottleneck test by itself (see docs/model_card.md).

### Scrap Rate (`scrap_rate`)

- **Definition:** Scrapped units over all units processed.
- **Formula:** scrap count / (good + scrap)
- **Grain:** machine x day (ratio of sums). **Unit:** ratio (0 to 1). **Direction:** lower is better.
- **Display folder:** Quality

### MTBF (operating hours per failure) (`mtbf_hours`)

- **Definition:** Operating time per equipment failure. Failures only; minor stops, setups, starved and blocked do not count.
- **Formula:** operating hours / failure count
- **Grain:** machine x day (ratio of sums). **Unit:** hours. **Direction:** higher is better.
- **Display folder:** Reliability
- **Expected behavior:** Undefined (NaN) with zero failures, never infinite.

### MTTR (repair minutes per failure) (`mttr_minutes`)

- **Definition:** Mean duration of equipment failures, from stop to restart.
- **Formula:** failure minutes / failure count
- **Grain:** failure. **Unit:** minutes. **Direction:** lower is better.
- **Display folder:** Reliability
- **Filters and scope:** Failures booked on the day they start, with their full duration.

### Average Setup Time (`avg_setup_minutes`)

- **Definition:** Mean changeover minutes per changeover (family change only).
- **Formula:** setup minutes / number of changeovers
- **Grain:** job. **Unit:** minutes. **Direction:** lower is better.
- **Display folder:** Flow
- **Filters and scope:** Setup is booked on the day the job starts (excess over that day's work moves to the next day).

### First Pass Yield (order level) (`first_pass_yield`)

- **Definition:** Good units leaving the last station over units released, for orders completed in the period. Equals the product of station quality.
- **Formula:** sum(final good) / sum(planned quantity)
- **Grain:** order. **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** Quality
- **Filters and scope:** Plant or line only. Orders attributed to their completion month.

### Throughput (good units per line-hour) (`throughput_per_line_hour`)

- **Definition:** Good units leaving the last station per scheduled line-hour.
- **Formula:** sum(good units out) / (lines x days x 24)
- **Grain:** line x day. **Unit:** units per hour. **Direction:** higher is better.
- **Display folder:** Flow
- **Filters and scope:** Plant or line only.

### Work-in-Process (`wip_units`)

- **Definition:** Units released and not yet finished at day end, averaged over the days of the period (planned quantity of orders in the plant).
- **Formula:** sum(daily WIP units) / days
- **Grain:** line x day. **Unit:** units. **Direction:** lower is better.
- **Display folder:** Flow
- **Filters and scope:** Plant or line only. Plant value is the sum over lines of the daily average.

### Manufacturing Lead Time (`lead_time_hours`)

- **Definition:** Hours from release to completion at the last station, for orders completed in the period.
- **Formula:** mean(completion - release)
- **Grain:** order. **Unit:** hours. **Direction:** lower is better.
- **Display folder:** Flow
- **Filters and scope:** Plant or line only. Orders attributed to their completion month.

### Production Plan Adherence (`plan_adherence`)

- **Definition:** Good quantity, capped at the planned quantity, over planned quantity, for orders due in the period.
- **Formula:** sum(min(good, planned)) / sum(planned)
- **Grain:** order. **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** Plan
- **Filters and scope:** Plant or line only. Orders attributed to their due month; in-process orders count as 0 good.

### On-Time Order Rate (`on_time_rate`)

- **Definition:** Orders completed on or before the due date over orders due in the period.
- **Formula:** orders completed by due date / orders due
- **Grain:** order. **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** Plan
- **Filters and scope:** Plant or line only.
