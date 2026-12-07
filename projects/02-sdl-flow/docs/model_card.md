# SDL Flow: Model card

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

**Status: analytics (OEE loss analysis, bottleneck identification) and the scenario model (below) written and evaluated on the demo data.**

## Purpose

Show where a synthetic plant loses capacity and which station constrains each line, with rules that can be checked against a known answer. This is not a forecast and not a validated model of any real plant.

## Data

The 12 raw tables and 3 curated tables of the demo dataset (seed 20260102): 20 machines, 6,000 orders, 26,915 production events, 59,439 downtime rows. The curated layer is built in DuckDB from `sql/` (`machine_period`, `order_flow`, `line_day`) and reconciles with the raw tables (checked on every build).

## Modules

| Module | What it does | Baseline |
|---|---|---|
| OEE loss waterfall and Pareto (`flow_analysis.loss_waterfall`, `loss_pareto`) | Splits planned production time into good output at ideal speed and seven losses (starved, blocked, failure, minor stop, setup, speed, scrap); the parts add up to PPT exactly | none needed (an identity) |
| Bottleneck identification (`flow_analysis.identify`, `evaluate`) | Picks one station per line, per month and for the whole window | highest utilization |

**Flow rule.** For each station in flow order: score = blocked share of the station upstream + starved share of the station downstream - its own starved share - its own blocked share. The highest score is the bottleneck. Idea: the constraint is rarely starved or blocked itself, holds back the stations before it and starves the ones after it. Utilization alone is not accepted as evidence (docs/kpi_definitions.md section 5).

## Evaluation protocol

The reference is `gt_machine_profile.is_structural_bottleneck`: per line, the station with the highest nominal load at ideal speed given the actual product and routing mix. It is used only to score the rules. Scores use no ground-truth column, which is tested. Hit rate is measured per line for the whole window (3 trials) and per line and month (36 trials); chance is 20% (one of five stations).

## Results (demo, from `reports/evaluation/bottleneck_demo.md`)

| Rule | Whole window | Monthly (36 line-months) |
|---|---|---|
| Highest utilization (baseline) | 3 of 3 | 100% |
| Blocking-starvation signature | 3 of 3 | 97% |

In this dataset the busiest station is also the structural bottleneck, so the baseline is not beaten and the rules cannot be separated by accuracy. In dev mode (60 orders, lightly loaded) the flow rule misses on one line and monthly hit rates are about 40%, because there is too little traffic to build queues; dev results are not evidence about either rule.

What the flow evidence adds is explanation: on Line 3, with a single assembler, the two stations before it are blocked 15% and 25% of the time and the station after it is starved 52% of the time, while the assembler is blocked less than 1% of the time (`station_table`, demo). Utilization cannot show that.

## Limitations

- The reference bottleneck comes from the same generator, so agreement shows the rules recover the planted structure, not that they would find a bottleneck in real data.
- No case in this dataset has a high-utilization station that is not the bottleneck, which is where the flow rule should help. A test bed with such a case is a backlog item.
- Starved time at the first station of a routing is lack of orders, not a flow signal; the score treats it like other starved time.
- Equipment OEE hides flow losses by design; it is reported only as a companion to OEE.
- Quantities are booked on the day a job ends, so day and month KPIs have small boundary effects; whole-window totals are exact.

## Scenario model (M4)

**What it is.** The same SimPy plant engine that generates the facts, run with changed parameters and no injected anomalies, for 12 months, 10 replications per scenario (demo). Scenarios A baseline, B changeover reduction, C reliability, D1 to D3 capacity at ASSEMBLE, MACHINE or TEST, E1 and E2 operators, F demand growth (+20%). Definitions are in `config.yaml` (`scenarios`). Replication r uses the same demand and random streams in every scenario (paired comparison); the plant (machine traits) is fixed. Output is `data_origin = scenario` and never mixes with the facts.

**Uncertainty.** Every KPI is reported as mean, standard deviation and a 95% t confidence interval over replications; differences from the baseline are paired, with their own interval. A difference counts as distinguishable only if its interval excludes zero.

**Validation.** (1) Same seed gives identical results (tested). (2) Scenario A reproduces the facts within 0.3% on OEE, availability, throughput, MTBF and setup time, and within about 5% on lead time and WIP (the facts include the injected anomalies, A does not). (3) The event log of every scenario passes the same contracts and time-partition checks as the facts. (4) The plant engine reproduces known answers on tiny plants (unit tests).

**Results (demo, `reports/evaluation/scenarios_demo.md`).** Lead time versus baseline (95% CI): D1 ASSEMBLE capacity -7.8 h (-9.1 to -6.5), on-time rate +7.3 pp; D2 MACHINE and D3 TEST not distinguishable from no change; C reliability -5.2 h; B changeover -2.5 h; E1 helper at ASSEMBLE -3.0 h; E2 (operator moved off MACHINE) +336 h because the MACHINE station then runs one machine at a time; F demand growth +54 h and on-time rate -35 pp. Plant OEE falls by 5.5 points in D1 to D3 because the added machine waits for work, so OEE cannot rank capacity options.

**Limitations.**
- B and C are not cost-equalised: B halves setup, C halves failure rate and shortens repairs by 30%. The comparison is between assumed sizes, not between investments. No cost or financial result is modelled.
- E1 rests on an assumed `helper_gain` (6% faster per extra operator per machine, capped so no machine beats its ideal cycle time). It is not calibrated to anything. E2 shows only that a labour constraint at a two-machine station is costly.
- Operators are constant across shifts; there is no skill, absence or cross-training model.
- Added machines draw their traits from their own stream; they are not copies of existing ones.
- Lead time covers finished orders only; in overloaded scenarios (E2, F) also read the share of unfinished orders and the on-time rate.
- Results describe this synthetic plant. They are not predictions for any real plant.
