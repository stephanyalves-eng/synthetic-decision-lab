# LinkedIn post draft, SDL Quality (English)

*DRAFT for the owner to edit. Not posted. All numbers are from synthetic demo data.*

---

A plant reports a Cpk for every part and machine. Almost nobody asks whether the process behind each number is stable.

I built SDL Quality to see what that hides, on a synthetic machining plant: 20 machines, 30,000 batches, 480,000 measurements, and 116 special causes I planted myself (shifts, drifts, gauge bias, defect spikes).

In the second half of 2025, 56 of 180 streams were unstable. Only 84 passed the stability and normality gates, and 51 of those were capable. The gated Cpk was much closer to the truth than the Cpk I withheld.

Control charts with the Western Electric rules found 99.0% of the planted causes, and drifts after 7 subgroups instead of 12 with the 3-sigma rule alone. Waiting for parts outside the specification found 7.7%.

In a 2026 simulation, stabilizing the unstable streams saved more than any other lever: 119,038 CU a year. But attribute defects such as surface damage and burrs carried 79.9% of the cost of poor quality, out of reach of any control chart on a dimension.

A signal is a reason to look, not a defect, and the causes and the methods have the same author, so these numbers are an upper bound on what the charts could do on a real line.

Live report (synthetic data): https://app.powerbi.com/view?r=eyJrIjoiN2U0M2YxNzUtYTljMi00YTg5LTkyM2MtYTYzOTBhOGU2ZmE3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

#StatisticalProcessControl #QualityEngineering #SixSigma #PowerBI #SyntheticData

---

*Image: Process Stability page (`powerbi/screenshots/03-process-stability.jpg`) or the Capability Analysis page.*
