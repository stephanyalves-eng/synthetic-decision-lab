# A3 improvement report: working capital and service in the distribution network (demo)

*Synthetic data for portfolio demonstration. The network, its SKUs and its suppliers are simulated; money is in currency units (CU). Forecast errors are analytical estimates (`data_origin = analytical_estimate`); the policy recommendation and every 2026 result are simulations (`data_origin = scenario`), not forecasts and not validated risk probabilities. Excess and slow-moving stock are exposure, not a loss.*

| | |
|---|---|
| **1. Background** | The network holds 11,367,741 CU of stock with 5.0 turns and a 98.8% fill rate. Exposure to excess and slow-moving stock reached 5.7% of inventory value. |
| **2. Current condition** | 4,347,158 CU simulated annual cost of the current policy (holding, ordering and lost margin). On-time rate 68.8%, OTIF 61.5%. |
| **3. Goal** | Lower the total cost of the replenishment policy without giving up more than one point of fill rate. |
| **4. Root-cause analysis** | Reorder points and order quantities were set by a fixed rule (about 2 weeks of safety stock, 8 weeks of cover per order), blind to each position's demand variability, supplier lead-time variability and fill-rate target. Tooling carries the most exposure (136,056 CU). |
| **5. Countermeasures (simulated)** | I2: fill-rate-based safety stock with the lead-time variance term and EOQ lots under MOQ and pack size. I5: suppliers 20% faster (hypothetical). I3 and I4 were tested as alternatives. |
| **6. Expected effect** | I2 lowers total cost by 413,100 CU (399,500 to 426,700, 95%) and fill rate by 0.8 pt. I5 adds 498,544 CU. Reducing stock only (I3) changes cost by -16,536 CU: it does not pay. |
| **7. Plan** | Pilot I2 on the A and B classes of one warehouse; review the weekly service and the order count; extend if the fill rate stays above target. |
| **8. Follow-up** | Track service level, turnover, exposure share, on-time rate and orders placed monthly in the Power BI report; re-estimate lead-time statistics quarterly. |

Limitations: simulated results from one synthetic world and one seed; the simulated current policy is more generous than the 2025 history, so absolute savings are optimistic.
