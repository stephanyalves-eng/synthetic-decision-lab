# SDL Performance: narration script

Project 04 of 8 | Financial performance | video length 1:21 | voice: ElevenLabs, "Stephany's clone", model eleven_v4 | audio: `audio/04-sdl-performance.mp3`

All figures come from `projects/04-sdl-performance/reports/executive/executive_summary.md` and the project README. Data is synthetic; simulation results are not forecasts and imply no realized business impact.

## Script

**Opening: the business question** (00:00:00)

Revenue grows, yet EBITDA misses the budget every year. Why?

**Method** (00:00:06)

SDL Performance simulates a company with five business units, 80 products and three fiscal years. The ledger reconciles to the cent. It has 27 KPIs, price elasticity by segment, and an exact split of the EBITDA variance into drivers. All data is synthetic.

**Demonstration: the report pages** (00:00:25)

The eight page report covers the P and L, profitability drivers, budget and forecast variance, unit and product performance, and FY2026 scenario planning.

**Findings: documented results** (00:00:36)

Net revenue moved from 86.75 to 88.89 million, while EBITDA margin slipped from 15.1 to 13.9 percent. Against budget, EBITDA is 5.44 million short over three years, and volume explains 88.6 percent of that gap.

**Why it matters** (00:00:56)

The attribution found all nine planted events in their matching component. In a simulation of input costs rising 10 percent, FY2026 EBITDA falls by 3.76 million, and a 3 percent price increase recovers 1.30 million. The budget's volume assumption is the first suspect.

**Closing** (00:01:16)

SDL Performance, project four of Signal and Structure.

## Callouts on screen, synced to the spoken word

Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/04-sdl-performance.words.json`). The dashboard page outline lights up with it.

| Time | Figure | Meaning | Origin |
| --- | --- | --- | --- |
| 00:09 | 5 | business units | synthetic data |
| 00:10 | 80 | products | synthetic data |
| 00:11 | 3 | fiscal years | synthetic data |
| 00:16 | 27 | KPIs | synthetic data |
| 00:37 | 86.75 to 88.89 M | net revenue | synthetic data |
| 00:43 | 15.1% to 13.9% | EBITDA margin | synthetic data |
| 00:48 | 5.44 M | EBITDA short of budget over three years | synthetic data |
| 00:53 | 88.6% | of that gap is explained by volume | synthetic data |
| 00:57 | 9 of 9 | planted events found in their component | synthetic data |
| 01:06 | 3.76 M | FY2026 EBITDA falls if input costs rise 10% | simulation on synthetic data |
| 01:10 | 1.30 M | recovered by a 3% price increase | simulation on synthetic data |

## Scene plan

- Method steps: Company ledger, Twenty seven KPIs, Variance split, FY2026 scenarios
- Dashboard pages: `02-executive-overview.jpg` (Executive overview); `05-budget-forecast-variance.jpg` (Budget and forecast variance); `07-scenario-planning.jpg` (Scenario planning)
- Result card: `projects/04-sdl-performance/assets/readme/result-card.png`
- Figures on screen: 88.6% (of the EBITDA miss is volume); 3.76 M (EBITDA lost if input costs rise 10%); 1.30 M (recovered by a 3% price increase)
