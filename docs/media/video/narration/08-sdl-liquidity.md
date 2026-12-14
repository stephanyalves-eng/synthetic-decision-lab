# SDL Liquidity: narration script

Project 08 of 8 | Cash flow and stress testing | video length 1:24 | voice: ElevenLabs, "Stephany's clone", model eleven_v4 | audio: `audio/08-sdl-liquidity.mp3`

All figures come from `projects/08-sdl-liquidity/reports/executive/executive_summary.md` and the project README. Data is synthetic; simulation results are not forecasts and imply no realized business impact.

## Script

**Opening: the business question** (00:00:00)

A company can look healthy on paper and still run short of cash. This project asks one question: will cash hold if customers pay later?

**Method** (00:00:10)

SDL Liquidity builds a synthetic company with 400 customers, 300 suppliers and six bank accounts, covering 2024 and 2025. A thirteen week forecast comes from the invoice ledger, and Monte Carlo stress tests replay the next thirteen weeks four hundred times.

**Demonstration: the report pages** (00:00:30)

The report has six pages: treasury, the thirteen week forecast with a backtest, receivables and payables, stress testing, scenario comparison and methodology.

**Findings: documented results** (00:00:41)

Closing cash ends 2025 at 8.2 million currency units, with 2.4 weeks of cover. The forecast backtest error is 4.5 percent, against 13.3 and 10.4 percent for two baselines. If customers pay ten days later, mean lowest cash falls from 6.9 million to 1.9 million.

**Why it matters** (00:01:03)

The severe combined scenario opens a funding gap of 9.3 million, and all three levers together cut it to 4.2 million. Among single levers, stretching payables helps most. These are simulations on synthetic data, not forecasts.

**Closing** (00:01:19)

SDL Liquidity, project eight of Signal and Structure.

## Callouts on screen, synced to the spoken word

Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/08-sdl-liquidity.words.json`). The dashboard page outline lights up with it.

| Time | Figure | Meaning | Origin |
| --- | --- | --- | --- |
| 00:14 | 400 | customers | synthetic data |
| 00:15 | 300 | suppliers | synthetic data |
| 00:17 | 6 | bank accounts | synthetic data |
| 00:28 | 400 | Monte Carlo runs | synthetic data |
| 00:43 | 8.2 M CU | closing cash, end of 2025 | synthetic data |
| 00:46 | 2.4 weeks | of cash cover | synthetic data |
| 00:49 | 4.5% | forecast backtest error | synthetic data |
| 00:51 | 13.3% and 10.4% | error of the two baselines | synthetic data |
| 00:59 | 6.9 M to 1.9 M | mean lowest cash if customers pay 10 days later | simulation on synthetic data |
| 01:05 | 9.3 M | funding gap, severe combined scenario | simulation on synthetic data |
| 01:09 | 4.2 M | gap with all three levers | simulation on synthetic data |
| 01:12 | Payables | the single lever that helps most | simulation on synthetic data |

## Scene plan

- Method steps: Synthetic ledger, Thirteen week forecast, 400 Monte Carlo runs, Scenarios and levers
- Dashboard pages: `treasury-overview.jpg` (Treasury overview); `thirteen-week-cash-forecast.jpg` (Thirteen week forecast); `liquidity-stress-testing.jpg` (Liquidity stress testing); `scenario-comparison.jpg` (Scenario comparison)
- Result card: `projects/08-sdl-liquidity/assets/readme/result-card.png`
- Figures on screen: 1.91 M (mean lowest cash if customers pay 10 days later); 9.28 M (funding gap in the severe scenario); 4.15 M (with all three levers)
