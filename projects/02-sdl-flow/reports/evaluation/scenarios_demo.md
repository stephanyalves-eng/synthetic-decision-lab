# SDL Flow scenario comparison (demo)

Synthetic data and hypothetical scenarios (`data_origin = scenario`). Nothing here is a forecast or an outcome in a real plant.

10 replications per scenario, 12-month window, 95% t confidence intervals. Replication r uses the same demand and random streams in every scenario (paired). No anomalies are injected in scenario runs. Differences are scenario minus baseline A; **bold** means the interval excludes zero.

## Scenarios

| Key | Name | What changes |
|---|---|---|
| A | Baseline | Current plant, no anomalies injected. |
| B | Changeover reduction | Setup minutes halved (base and per family step), as with SMED. |
| C | Reliability investment | Failure rate halved and repairs 30% shorter at every machine. |
| D1 | Add capacity at ASSEMBLE | One more machine (and operator) at ASSEMBLE on every line. |
| D2 | Add capacity at MACHINE | One more machine (and operator) at MACHINE on every line. |
| D3 | Add capacity at TEST | One more machine (and operator) at TEST on every line. |
| E1 | Helper operator at ASSEMBLE | One extra operator per line at ASSEMBLE (+3 headcount); speeds the station by helper_gain per extra operator per machine. |
| E2 | Move one operator from MACHINE to ASSEMBLE | Headcount unchanged: one operator per line moves from MACHINE (two machines, now one operator) to ASSEMBLE as a helper. |
| F | Demand growth | Order volume up 20% (nominal load of every line x1.2). |

## Baseline A (mean and 95% CI)

| KPI | Mean | 95% CI |
|---|---|---|
| OEE | 0.426 | 0.425 to 0.426 |
| Throughput (units per line-hour) | 42.159 | 42.106 to 42.212 |
| Lead time (h) | 28.697 | 27.451 to 29.944 |
| WIP (units) | 3982.945 | 3836.637 to 4129.252 |
| On-time rate | 0.924 | 0.910 to 0.938 |

## Difference from baseline (mean, 95% CI)

| Scenario | OEE | Throughput (units per line-hour) | Lead time (h) | WIP (units) | On-time rate | Unfinished orders |
|---|---|---|---|---|---|---|
| B Changeover reduction | -0.0 pp (-0.0 to +0.0) | -0.0 (-0.0 to +0.0) | **-2.5 (-3.0 to -2.0)** | **-328 (-389.9 to -266.6)** | **+2.5 pp (+1.6 to +3.3)** | +0.0 pp |
| C Reliability investment | -0.0 pp (-0.0 to +0.0) | -0.0 (-0.0 to +0.0) | **-5.2 (-6.1 to -4.2)** | **-674 (-786.8 to -560.5)** | **+5.2 pp (+4.3 to +6.0)** | +0.0 pp |
| D1 Add capacity at ASSEMBLE | **-5.5 pp (-5.6 to -5.5)** | **+0.1 (+0.0 to +0.1)** | **-7.8 (-9.1 to -6.5)** | **-991 (-1144.0 to -838.0)** | **+7.3 pp (+5.9 to +8.7)** | +0.0 pp |
| D2 Add capacity at MACHINE | **-5.5 pp (-5.5 to -5.5)** | **+0.1 (+0.0 to +0.1)** | -0.2 (-0.8 to +0.5) | -15 (-97.9 to +67.0) | -0.1 pp (-0.9 to +0.6) | +0.0 pp |
| D3 Add capacity at TEST | **-5.6 pp (-5.6 to -5.6)** | **+0.0 (+0.0 to +0.0)** | -0.5 (-1.1 to +0.0) | **-78 (-151.2 to -5.5)** | +0.1 pp (-0.5 to +0.7) | +0.0 pp |
| E1 Helper operator at ASSEMBLE | +0.0 pp (-0.0 to +0.0) | +0.0 (-0.0 to +0.0) | **-3.0 (-4.0 to -2.1)** | **-384 (-495.9 to -271.4)** | **+3.9 pp (+3.0 to +4.9)** | +0.0 pp |
| E2 Move one operator from MACHINE to ASSEMBLE | **-4.8 pp (-4.8 to -4.7)** | **-4.5 (-4.5 to -4.4)** | **+335.8 (+317.9 to +353.7)** | **+53,176 (+51178.8 to +55173.9)** | **-54.5 pp (-56.0 to -53.1)** | +10.6 pp |
| F Demand growth | **+8.0 pp (+7.9 to +8.2)** | **+8.0 (+7.9 to +8.1)** | **+53.9 (+48.8 to +58.9)** | **+9,820 (+8986.3 to +10654.0)** | **-34.7 pp (-38.6 to -30.8)** | +1.0 pp |

## What the numbers say about the three decisions

1. **Which station gets capacity.** Largest lead-time reduction: D1 (Add capacity at ASSEMBLE), -7.8 h (95% CI -9.1 to -6.5). The other options D2 (-0.2 h), D3 (-0.5 h) are not distinguishable from no change. Plant OEE falls in all three because the added machine waits for work; do not use OEE to rank capacity.
2. **Changeover or reliability.** Lead time: B -2.5 h (CI -3.0 to -2.0), C -5.2 h (CI -6.1 to -4.2); the intervals do not overlap, so the larger reduction is distinguishable. The two interventions are not cost-equalised (halving setup versus halving failures and shortening repairs), so this compares the assumed sizes, not the investments.
3. **Operators.** A helper at ASSEMBLE (E1) changes lead time by -3.0 h (CI -4.0 to -2.1) using +3 headcount; moving an operator off MACHINE to fund it (E2) changes it by +335.8 h, because one operator cannot run both machines of the MACHINE station. The helper effect rests on an assumed gain per extra operator (helper_gain), not on data.

## Baseline A against the synthetic facts

The facts include injected anomalies, scenario A does not, so small differences are expected.

| KPI | Facts | Scenario A mean | Difference |
|---|---|---|---|
| oee | 0.4242 | 0.4257 | +0.3% |
| availability | 0.4780 | 0.4789 | +0.2% |
| throughput_per_line_hour | 42.1173 | 42.1590 | +0.1% |
| lead_time_hours | 30.1749 | 28.6975 | -4.9% |
| wip_units | 4206.1890 | 3982.9447 | -5.3% |
| on_time_rate | 0.9168 | 0.9241 | +0.8% |
| plan_adherence | 0.9224 | 0.9240 | +0.2% |
| mtbf_hours | 17.3311 | 17.3853 | +0.3% |
| avg_setup_minutes | 21.8560 | 21.8090 | -0.2% |
| scrap_rate | 0.0180 | 0.0175 | -2.6% |

Event-log checks (contracts and reconciliation) on replication 0: 9 of 9 scenarios pass.
