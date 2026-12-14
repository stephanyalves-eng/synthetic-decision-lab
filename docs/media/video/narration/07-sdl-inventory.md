# SDL Inventory: narration script

Project 07 of 8 | Inventory and working capital | video length 1:16 | voice: ElevenLabs, "Stephany's clone", model eleven_v4 | audio: `audio/07-sdl-inventory.mp3`

All figures come from `projects/07-sdl-inventory/reports/executive/executive_summary.md` and the project README. Data is synthetic; simulation results are not forecasts and imply no realized business impact.

## Script

**Opening: the business question** (00:00:00)

Inventory protects service, but every extra unit ties up cash. Where can stock fall without hurting service?

**Method** (00:00:09)

SDL Inventory combines a safety stock formula with lead time variance, order quantities that respect minimum order and pack size, and a daily simulator where stock never goes negative. All data is synthetic.

**Demonstration: the report pages** (00:00:24)

The report walks through the overview, segmentation, replenishment, scenarios and working capital.

**Findings: documented results** (00:00:30)

In 2025 the service level was 98.8 percent with 5.0 inventory turns. Working capital exposure is 653,402 currency units, 5.7 percent of inventory value, up from 2.4 percent in the first year.

**Why it matters** (00:00:48)

The optimized policy lowers simulated annual total cost by 413,100 currency units, against 4.35 million, mostly through fewer orders, and it costs 0.8 points of fill rate. The demand forecast is weak for intermittent items, with a holdout error of 86.7 percent, and the report says so.

**Closing** (00:01:11)

SDL Inventory, project seven of Signal and Structure.

## Callouts on screen, synced to the spoken word

Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/07-sdl-inventory.words.json`). The dashboard page outline lights up with it.

| Time | Figure | Meaning | Origin |
| --- | --- | --- | --- |
| 00:33 | 98.8% | service level in 2025 | synthetic data |
| 00:35 | 5.0 | inventory turns | synthetic data |
| 00:39 | 653,402 CU | working capital exposure | synthetic data |
| 00:42 | 5.7% | of inventory value | synthetic data |
| 00:46 | 2.4% | in the first year | synthetic data |
| 00:52 | 413,100 CU | lower simulated annual total cost | simulation on synthetic data |
| 00:56 | 4.35 M | annual total cost, current policy | simulation on synthetic data |
| 01:00 | 0.8 pts | of fill rate given up | simulation on synthetic data |
| 01:07 | 86.7% | holdout error, intermittent items | synthetic data |

## Scene plan

- Method steps: Synthetic stock and demand, Safety stock formula, Replenishment simulator, Savings, two ways
- Dashboard pages: `02-overview.jpg` (Overview); `04-replenishment.jpg` (Replenishment); `06-working-capital.jpg` (Working capital)
- Result card: `projects/07-sdl-inventory/assets/readme/result-card.png`
- Figures on screen: 413,100 (CU lower simulated annual cost); 98.8% (service level in 2025); 86.7% (forecast error, intermittent demand)
