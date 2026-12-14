# SDL Quality: narration script

Project 06 of 8 | Production quality and SPC | video length 1:26 | voice: ElevenLabs, "Stephany's clone", model eleven_v4 | audio: `audio/06-sdl-quality.mp3`

All figures come from `projects/06-sdl-quality/reports/executive/executive_summary.md` and the project README. Data is synthetic; simulation results are not forecasts and imply no realized business impact.

## Script

**Opening: the business question** (00:00:00)

A plant can pass inspection and still waste money on poor quality. Which processes should be stabilized first?

**Method** (00:00:08)

SDL Quality simulates production over two years. Control charts, capability indices that appear only when stability and normality gates pass, and a cost of poor quality attribution turn inspection data into priorities. All data is synthetic.

**Demonstration: the report pages** (00:00:27)

The eight page report covers the quality overview, process stability, capability analysis, defect investigation, cost of poor quality and improvement scenarios.

**Findings: documented results** (00:00:38)

First pass yield is 98.94 percent, and cost of poor quality is 1.93 million currency units, 0.67 percent of production cost. Attribute defects account for 79.9 percent of it.

**Why it matters** (00:00:54)

Of 180 process streams, 84 pass every gate and 51 of those are capable, while 56 are unstable. Western Electric rules find 99.0 percent of planted process changes, with a 3.4 percent false alarm rate. In simulation, stabilizing unstable streams saves 119,038 currency units a year, the most of any lever.

**Closing** (00:01:21)

SDL Quality, project six of Signal and Structure.

## Callouts on screen, synced to the spoken word

Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/06-sdl-quality.words.json`). The dashboard page outline lights up with it.

| Time | Figure | Meaning | Origin |
| --- | --- | --- | --- |
| 00:39 | 98.94% | first pass yield | synthetic data |
| 00:43 | 1.93 M CU | cost of poor quality | synthetic data |
| 00:47 | 0.67% | of production cost | synthetic data |
| 00:51 | 79.9% | of it from attribute defects | synthetic data |
| 00:54 | 180 | process streams | synthetic data |
| 00:56 | 84 | pass every gate | synthetic data |
| 00:58 | 51 | of those are capable | synthetic data |
| 01:01 | 56 | streams are unstable | synthetic data |
| 01:04 | 99.0% | of planted changes found by Western Electric rules | synthetic data |
| 01:08 | 3.4% | false alarm rate | synthetic data |
| 01:15 | 119,038 CU | saved a year by stabilizing streams | simulation on synthetic data |

## Scene plan

- Method steps: Production simulation, Control charts, Gated capability, Cost of poor quality
- Dashboard pages: `02-quality-overview.jpg` (Quality overview); `04-capability-analysis.jpg` (Capability analysis); `06-cost-of-poor-quality.jpg` (Cost of poor quality)
- Result card: `projects/06-sdl-quality/assets/readme/result-card.png`
- Figures on screen: 119,038 (CU a year from stabilizing streams); 99.0% (planted changes found by the rules); 79.9% (of the cost from attribute defects)
