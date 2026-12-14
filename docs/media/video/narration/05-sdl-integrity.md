# SDL Integrity: narration script

Project 05 of 8 | Procure to pay anomaly detection | video length 1:26 | voice: ElevenLabs, "Stephany's clone", model eleven_v4 | audio: `audio/05-sdl-integrity.mp3`

All figures come from `projects/05-sdl-integrity/reports/executive/executive_summary.md` and the project README. Data is synthetic; simulation results are not forecasts and imply no realized business impact.

## Script

**Opening: the business question** (00:00:00)

In procure to pay, every alert costs analyst time. Which ones deserve an investigation?

**Method** (00:00:07)

SDL Integrity generates 252,129 invoices across two years with injected synthetic schemes. Twelve rules and an Isolation Forest model are scored against those schemes on chronological test months. All data is synthetic, and an alert is a suspicion, not a finding.

**Demonstration: the report pages** (00:00:29)

The eight page report moves from the fraud risk overview to exceptions, transaction investigation, model performance, case resolution and investigation triage.

**Findings: documented results** (00:00:39)

Alerts cover 5.4 percent of invoices. Cases on alerted invoices end with a finding 71.1 percent of the time, against 10.5 percent for the rest. On test months, the rules reach 87.3 percent recall at 23.3 percent precision, and the model reaches 53.8 and 16.8.

**Why it matters** (00:01:02)

The model adds value on ghost vendors: it flags all of them, while the rules flag 58.8 percent. In a triage simulation with a fixed team, rules ranked by severity reach 78.2 percent of the test exposure, and adding the model to the queue does not change that.

**Closing** (00:01:20)

SDL Integrity, project five of Signal and Structure.

## Callouts on screen, synced to the spoken word

Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/05-sdl-integrity.words.json`). The dashboard page outline lights up with it.

| Time | Figure | Meaning | Origin |
| --- | --- | --- | --- |
| 00:09 | 252,129 | invoices | synthetic data |
| 00:17 | 12 | rules | synthetic data |
| 00:40 | 5.4% | of invoices carry an alert | synthetic data |
| 00:45 | 71.1% | of cases on alerted invoices end with a finding | synthetic data |
| 00:48 | 10.5% | for the rest | synthetic data |
| 00:53 | 87.3% | rules recall on test months | synthetic data |
| 00:55 | 23.3% | rules precision | synthetic data |
| 00:59 | 53.8 and 16.8 | model recall and precision, percent | synthetic data |
| 01:05 | All | ghost vendors flagged by the model | synthetic data |
| 01:07 | 58.8% | of ghost vendors flagged by the rules | synthetic data |
| 01:14 | 78.2% | of test exposure reached by severity ranked rules | simulation on synthetic data |

## Scene plan

- Method steps: Synthetic invoices and schemes, Rule alerts, Isolation Forest, Triage simulation
- Dashboard pages: `02-fraud-risk-overview.jpg` (Fraud risk overview); `05-model-performance.jpg` (Model performance); `07-investigation-triage.jpg` (Investigation triage)
- Result card: `projects/05-sdl-integrity/assets/readme/result-card.png`
- Figures on screen: 100.0% (ghost vendors flagged by the model); 58.8% (flagged by the rules); 78.2% (of test exposure reached by severity triage)
