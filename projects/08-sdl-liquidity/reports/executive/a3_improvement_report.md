# A3 improvement report: liquidity headroom under delayed collections (demo)

*Synthetic data for portfolio demonstration. The company, its customers and its bank accounts are simulated; money is in currency units (CU). The forecast and its backtest errors are analytical estimates (`data_origin = analytical_estimate`); every stress-test result is a simulation (`data_origin = scenario`), not a forecast and not a validated risk probability. A funding gap is a shortfall against the minimum cash policy, not a loss.*

| | |
|---|---|
| **1. Background** | The company closes 2025 with 8,219,773 CU in the bank (2.4 weeks of cover), 37,279,412 CU of receivables of which 21.0% is overdue, a DSO of 62.9 days and a DPO of 46.4 days. |
| **2. Current condition** | The minimum cash policy is 3,367,930 CU; the baseline simulation keeps the mean lowest cash at 6,878,355 CU and breaches the policy in 0.2% of the replications. |
| **3. Goal** | Keep cash above the policy minimum for the next 13 weeks when customers pay later and suppliers are paid sooner. |
| **4. Root-cause analysis** | Cash depends on when customers pay: Enterprise customers pay 14.4 days late on average and hold most of the receivables. Ten days of delay take the mean lowest cash to 1,910,352 CU; -723,785 CU at 15 days. |
| **5. Countermeasures (simulated)** | L1 accelerate collections, L2 defer capex, L3 stretch payables, L4 all three, each applied to the severe scenario S5 (mean lowest cash -5,913,992 CU, funding gap 9,281,922 CU). |
| **6. Expected effect** | L3 adds 2,824,924 CU of lowest cash, L1 1,774,543 CU, L2 478,324 CU; all three together 5,128,703 CU and the funding gap falls to 4,153,219 CU, so the shortfall against the 3,367,930 CU policy is reduced but not closed. |
| **7. Plan** | Agree early-payment terms with the largest Enterprise customers, review supplier terms with the revolver in view, and keep capex deferrable. |
| **8. Follow-up** | Track the thirteen-week forecast against actual cash weekly (backtest error 4.5%), DSO, overdue share and the funding gap in the Power BI report; re-estimate customer delays monthly. |

Limitations: simulated results from one synthetic world and one seed; breach frequencies are simulated, not validated risk probabilities; the funding gap is not capped by the undrawn revolver.
