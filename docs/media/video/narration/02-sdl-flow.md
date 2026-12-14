# SDL Flow: narration script

Project 02 of 8 | Manufacturing performance | video length 1:30 | voice: ElevenLabs, "Stephany's clone", model eleven_v4 | audio: `audio/02-sdl-flow.mp3`

All figures come from `projects/02-sdl-flow/reports/executive/executive_summary.md` and the project README. Data is synthetic; simulation results are not forecasts and imply no realized business impact.

## Script

**Opening: the business question** (00:00:00)

A plant can run all day and still miss orders. Where does it actually lose its time?

**Method** (00:00:07)

SDL Flow simulates a three line plant for a year, with 15 stations, 20 machines and 6,000 orders. Seventeen KPIs, from OEE to lead time, are checked against a bottleneck analysis and paired scenarios with 95 percent intervals. All data is synthetic.

**Demonstration: the report pages** (00:00:27)

The eight page report moves from the executive overview to OEE and losses, bottleneck investigation, downtime, capacity simulation and line detail.

**Findings: documented results** (00:00:37)

Plant OEE is 42.4 percent, and equipment OEE, without starved and blocked time, is 76.4 percent. Starved time is the largest loss, at 40.7 percent of planned production time. Line 3 is the weak line, with 31.6 percent OEE and 72.3 percent of orders on time, while Lines 1 and 2 deliver more than 97 percent.

**Why it matters** (00:01:03)

ASSEMBLE is the constraint on Line 3, with one machine where the other lines have two. In simulation, adding capacity at ASSEMBLE shortens lead time by 7.8 hours and lifts on time orders by 7.3 points, the largest effect of any scenario. It shows operations where capacity spending would matter first.

**Closing** (00:01:25)

SDL Flow, project two of Signal and Structure.

## Callouts on screen, synced to the spoken word

Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/02-sdl-flow.words.json`). The dashboard page outline lights up with it.

| Time | Figure | Meaning | Origin |
| --- | --- | --- | --- |
| 00:11 | 15 | stations | synthetic data |
| 00:12 | 20 | machines | synthetic data |
| 00:13 | 6,000 | orders | synthetic data |
| 00:15 | 17 | KPIs | synthetic data |
| 00:22 | 95% | intervals on the paired scenarios | synthetic data |
| 00:38 | 42.4% | plant OEE | synthetic data |
| 00:43 | 76.4% | equipment OEE, without starved and blocked time | synthetic data |
| 00:48 | 40.7% | of planned time lost as starved time | synthetic data |
| 00:53 | 31.6% | OEE on Line 3 | synthetic data |
| 00:56 | 72.3% | of Line 3 orders on time | synthetic data |
| 01:01 | Over 97% | orders on time, Lines 1 and 2 | synthetic data |
| 01:03 | ASSEMBLE | the constraint on Line 3 | synthetic data |
| 01:13 | 7.8 h | shorter lead time | simulation on synthetic data |
| 01:16 | 7.3 pts | more orders on time | simulation on synthetic data |

## Scene plan

- Method steps: Plant simulation, Seventeen KPIs, Bottleneck analysis, Paired scenarios
- Dashboard pages: `02-executive-overview.jpg` (Executive overview); `03-oee-and-losses.jpg` (OEE and losses); `04-bottleneck-investigation.jpg` (Bottleneck investigation); `06-capacity-simulation.jpg` (Capacity simulation)
- Result card: `projects/02-sdl-flow/assets/readme/result-card.png`
- Figures on screen: ASSEMBLE (the constraint on Line 3); 7.8 h (shorter lead time from ASSEMBLE capacity); 7.3 pts (more orders on time (simulated))
