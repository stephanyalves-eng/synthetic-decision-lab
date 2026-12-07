# SDL Flow: OEE, MTBF and MTTR definition sheet

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

**Status: definitions agreed before any code (FLOW-15).** Every KPI in `kpi_catalog.md`, every DAX measure and every SimPy output must use exactly these definitions. A change here is a change to the model version and needs an entry in DECISIONS.md.

Unit conventions: time in minutes in the data, hours in displays; quantities in units; rates are fractions (0 to 1). Grain of calculation is **machine x period**; plant, line and station values are **ratios of sums** (never an average of machine ratios).

## 1. Time hierarchy (per machine, per period)

| Term | Definition |
|---|---|
| Scheduled time (ST) | Minutes in the shift calendar for the period (the plant runs 24 h, 7 days a week, 3 shifts x 8 h). |
| Planned downtime | Stops known in advance and excluded from OEE: planned preventive maintenance and shift breaks. `downtime_event.is_planned = true`. |
| **Planned production time (PPT)** | ST minus planned downtime. The OEE denominator. |
| Unplanned loss | Equipment failure (breakdown), minor stops, plus flow losses (starved, blocked). `is_planned = false`. |
| Setup time | Changeover minutes between product families, recorded on the production event. Counted as an availability loss. |
| **Operating time (OT)** | PPT minus unplanned loss minus setup time. Time the machine was able to run. |
| Run time (processing) | Minutes spent processing units. Equals OT minus idle gaps inside OT; used only for diagnostics, not for OEE. |

Flow losses (`starved`, `blocked`) are losses of the machine's availability for OEE, but they are **not equipment losses**: they are excluded from MTBF and MTTR and are never labelled as a machine problem in a finding. This is what keeps a bottleneck's neighbours from looking unreliable.

## 2. OEE and its three factors

| KPI | Formula |
|---|---|
| **Availability** | OT / PPT |
| **Performance** | (ideal cycle time x total count) / OT, bounded to [0, 1]. Total count = good + scrap. |
| **Quality** | good count / total count for one product at one station; when products or stations are aggregated, weighted by ideal time: sum(ideal time x good) / sum(ideal time x total) |
| **OEE** | Availability x Performance x Quality = (ideal cycle time x good count) / PPT |

- **Ideal cycle time** is per unit, per (station type, product family): the nominal cycle time x the family multiplier in `config.yaml`. It is an input of the synthetic plant, not measured from data, so wear can lower Performance but never raise it above 1. If the data ever gives Performance above 1, it is a data error and fails the contract.
- **Good count** is first-pass good units. Scrap units are lost. There is no rework loop in model v1 (recorded as a limitation), so **Quality = first pass yield at the machine**.
- Aggregation: sums of PPT, OT, ideal time of all units and ideal time of good units first, then divide. Weighting Quality by ideal time keeps A x P x Q exactly equal to ideal time of good units / PPT when products with different cycle times are mixed (a plain count ratio would differ by a fraction of a point). Scrap rate stays a plain unit ratio. Pareto of losses is expressed in minutes of PPT lost (availability losses directly; performance loss = OT - ideal x total; quality loss = ideal x scrap), so the three factors decompose into the same unit.
- Machines or periods with PPT = 0 give no OEE (null, not zero).

## 3. MTBF and MTTR

| KPI | Formula |
|---|---|
| **Failure** | One `downtime_event` with `category = equipment_failure` (unplanned breakdown). Minor stops, setups, starved, blocked and planned stops are **not** failures. |
| **MTBF** | OT / number of failures, in the period (operating hours per failure). |
| **MTTR** | Sum of failure durations / number of failures (repair minutes per failure, from stop to restart). |

- Uses operating time, not calendar time, so MTBF is comparable between a busy and an idle machine.
- With zero failures MTBF is **undefined (null)**, not infinity; the failure count is shown next to it. Plant-level MTBF = total OT / total failures (ratio of sums).
- Failures spanning the period boundary are attributed to the period in which the failure started; OT is clipped to the period.
- Availability from reliability: expect `MTBF / (MTBF + MTTR)` to approximate the failure part of Availability; used as a consistency test, not as the KPI.

### Equipment OEE (companion KPI, added in M3)

Plant OEE is low mainly because machines wait for work (starved) or are held by a full buffer (blocked), not because equipment is poor. **Equipment OEE** removes starved and blocked time from planned production time: operating time / (PPT - starved - blocked) x Performance x Quality. It is always shown next to OEE, never instead of it, because the removed time is exactly what reveals the bottleneck.

## 4. Flow KPIs

| KPI | Definition |
|---|---|
| Throughput | Good units leaving the last station of a routing per scheduled hour (line) and good units per operating hour (machine). |
| First Pass Yield (order) | Units finishing the routing good / units released. Equals the product of station quality (rolled throughput yield), since there is no rework in v1. |
| Scrap rate | scrap count / total count. |
| Setup time | Sum of setup minutes; also average minutes per changeover (family change only). |
| Capacity utilization | (ideal cycle time x total count) / PPT = Availability x Performance. Distinct from loading (planned work / capacity). |
| Production plan adherence | sum over orders of min(good, planned quantity) / sum of planned quantity, for orders due in the period. Companion: on-time rate = orders completed on or before due date / orders due. |
| Work-in-process | Units released to the line and not yet finished at the last station, at end of day; the period value is the daily average. |
| Manufacturing lead time | Order completion at the last station minus release time, in hours, for completed orders, assigned to the completion month. Companion: queue wait = step start minus previous step end. |

## 5. Bottleneck rule

A station is called the **bottleneck** by flow evidence, **never by utilization alone**: sustained queue in front of it, blocking of the station upstream, starvation of the station downstream, and the highest share of the line's lost throughput. Utilization is reported as a comparison baseline (the naive rule) and the project reports how often the two rules disagree. All of this is analytical evidence on synthetic data, not a finding about a real plant.

## 6. Simulation outputs

SimPy results (scenarios A to F) use the same formulas on simulated event logs. They are always `data_origin = scenario`, replicated N times with a mean and a 95% confidence interval, and are never mixed with synthetic facts.

## Not covered in model v1 (limitations)

No rework loop, no operator skill model beyond headcount per shift, no material shortage, no scheduled overtime, no real-time scheduling rules beyond first-come-first-served per machine. Each is a candidate for a later model version.
