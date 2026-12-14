# SDL Control: narration script

Project 03 of 8 | Supply chain control tower | video length 1:25 | voice: ElevenLabs, "Stephany's clone", model eleven_v4 | audio: `audio/03-sdl-control.mp3`

All figures come from `projects/03-sdl-control/reports/executive/executive_summary.md` and the project README. Data is synthetic; simulation results are not forecasts and imply no realized business impact.

## Script

**Opening: the business question** (00:00:00)

When deliveries run late, is it a few suppliers, one warehouse, or the whole network?

**Method** (00:00:07)

SDL Control simulates 500 suppliers, 3,000 products and four distribution centers over 52 weeks, with planted disruptions that the analytics have to find. It has 21 KPIs, supplier segments, a late delivery model, a demand forecast and disruption scenarios. The data is synthetic.

**Demonstration: the report pages** (00:00:28)

The eight page control tower report covers supplier delivery, logistics exceptions, inventory health, forecasting and scenarios.

**Findings: documented results** (00:00:37)

Purchase order OTIF is 74.0 percent, with 79.2 percent on time and 93.4 percent in full. Chronically late and erratic suppliers, an estimated segment, make up 31.6 percent of received lines and 68.0 percent of the late ones. DC South is the weakest center, but all four are within 3.4 points.

**Why it matters** (00:01:03)

A late delivery model reached an AUC of 0.784, against 0.783 for supplier history alone, so it adds almost nothing. In an outage simulation, three extra days of safety stock lift fill rate by 2.1 points.

**Closing** (00:01:19)

SDL Control, project three of Signal and Structure.

## Callouts on screen, synced to the spoken word

Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/03-sdl-control.words.json`). The dashboard page outline lights up with it.

| Time | Figure | Meaning | Origin |
| --- | --- | --- | --- |
| 00:08 | 500 | suppliers | synthetic data |
| 00:10 | 3,000 | products | synthetic data |
| 00:12 | 4 | distribution centers | synthetic data |
| 00:14 | 52 | weeks simulated | synthetic data |
| 00:19 | 21 | KPIs | synthetic data |
| 00:39 | 74.0% | purchase order OTIF | synthetic data |
| 00:41 | 79.2% | on time | synthetic data |
| 00:44 | 93.4% | in full | synthetic data |
| 00:51 | 31.6% | of received lines | synthetic data |
| 00:54 | 68.0% | of the late lines | synthetic data |
| 01:00 | 3.4 pts | spread between the four centers | synthetic data |
| 01:04 | 0.784 | late delivery model AUC | synthetic data |
| 01:07 | 0.783 | AUC of supplier history alone | synthetic data |
| 01:16 | 2.1 pts | fill rate from three safety days | simulation on synthetic data |

## Scene plan

- Method steps: Supply simulation, Twenty one KPIs, Segments and models, Disruption scenarios
- Dashboard pages: `02-control-tower.jpg` (Global control tower); `03-suppliers.jpg` (Supplier delivery); `07-scenarios.jpg` (Disruption scenarios)
- Result card: `projects/03-sdl-control/assets/readme/result-card.png`
- Figures on screen: 68.0% (of late lines from 31.6% of lines); 0.784 (model AUC, against 0.783 for history); 2.1 pp (fill rate from three safety days)
