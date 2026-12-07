# SDL Flow: Assumptions

**Status: generator, analytical and scenario assumptions written (M2 to M4); Power BI and publication choices are in `docs/architecture.md` and the ADRs.**

Scope of this document: Business rules, distributions, causal relationships, parameter sources and known simplifications.

All values live in `config.yaml` (sections `plant`, `process`, `flow_anomalies`) and are synthetic assumptions, not benchmarks from any real plant.

## How the facts are produced

The fact tables are the event log of a SimPy plant engine (`src/simulation/plant.py`). Dimensions, demand, machine traits and anomalies are drawn first on named SeedFactory streams (`flow:machines`, `flow:products`, `flow:orders`, `flow:machine_traits`, `flow:anomalies`, one stream per machine and one for cycle noise, `flow:inspection`). Adding a stream never changes the numbers drawn on another.

## Plant and demand

- 3 lines in series of 5 station types (CUT, MACHINE, ASSEMBLE, TEST, PACK) with 1 to 2 parallel machines per station, 20 machines. Plant runs 24 h, 7 days a week. Jobs are lots (one order at one station), first come first served per station.
- A station queue holds 3 jobs; when it is full the upstream machine finishes and then waits, which is the **blocked** state. A machine with an empty queue is **starved**.
- Orders: 6,000 in the demo, product and eligible line drawn at random, line weighted by its nominal capacity. Release time follows a seasonal curve (peak in October, amplitude 0.12) and stops 7 days before the end so nearly all orders finish. Batch sizes are scaled per line so the busiest station carries the target nominal load (Line 1 0.60, Line 2 0.55, Line 3 0.64 of ideal capacity). With the losses below, real load on the busiest stations is higher, which is what creates queues. In dev mode (60 orders) the plant is lightly loaded rather than loaded with giant batches.
- Due date = release + the larger of 48 h and 4 times the nominal processing time. About 8% of demo orders finish late.

## Causal rules (applied before noise)

1. Run hours since the last preventive maintenance raise wear: `wear = run_hours / 240 x machine wear_rate`, capped at 1.5.
2. Wear lengthens the cycle time (`+12% per unit of wear`), raises the failure hazard (`x (1 + 2.5 wear^2)`) and the scrap probability (`x (1 + wear)`).
3. A preventive maintenance stop (about 3 h, planned) fires when run hours reach 240 and resets wear. A repair after a failure does not reset it.
4. Machines are never faster than the ideal cycle time: cycle = ideal x max(1, machine factor x wear effect x shift factor x anomaly x noise). Performance therefore cannot exceed 1.
5. Changeover happens when a machine's job has a different product family than its previous job: 12 min + 5 min per family step, lognormal spread. No setup for a machine's first job.
6. Scrap probability depends on the station, the product family, a machine multiplier, wear and the shift (night shift slower by 4% and 20% more scrap).
7. Failures and minor stops only occur while running. Planned breaks (30 min per shift, fixed clock times) and planned maintenance are excluded from planned production time.

## Hidden truth and anomalies

- Per machine: wear rate, base failure rate and scrap multiplier are drawn lognormally; two machines are made chronically unreliable (x2.5 failure rate). The highest-load station of each line is the structural bottleneck. These live only in `data/ground_truth`.
- Injected: 4 failure bursts (x6 hazard for 3 to 5 days), 3 scrap drifts (up to x3 over 20 to 30 days), 2 degraded shifts (+12% cycle time, x2 scrap for 10 to 14 days on one line and shift).

## Known simplifications (limitations)

- No rework loop, no operator model beyond headcount per station (column `operators_per_shift` is for scenario E), no material shortage, no overtime, no scheduling rules beyond first come first served.
- Cycle time, failure hazard and scrap are evaluated at the start of a job (or of a run segment for the hazard), not continuously.
- A job still running at the end of the window is kept with its time so far and zero quantities (flag `is_complete`), so performance and quality are very slightly understated for the last day.
- The optional raw data-quality-error variant (missing or duplicated rows) is not implemented.

## Scenario assumptions (M4)

- Scenarios keep the baseline demand (orders and batch sizes come from the baseline layout) except F, which raises the nominal load of every line by 20%. Added machines therefore add capacity instead of being absorbed by larger batches.
- Operators: by default one per machine, which never binds, so the facts are unaffected. Fewer operators than machines at a station limits how many of its machines run at once (a machine waiting for an operator is logged as starved). More than one per machine speeds the station by `helper_gain` (0.06) per extra operator per machine, never below the ideal cycle time.
- Scenario D adds one machine per line at one station; ids continue after the baseline machines. E1 adds one operator per line at ASSEMBLE; E2 moves one operator per line from MACHINE to ASSEMBLE.
- 10 replications per scenario in the demo (3 in dev); the interval widths shrink with more replications, `scenario_runs.replications` sets the number.
