# Case study: SDL Quality, production quality and statistical process control

*DRAFT, not published. Synthetic data throughout; the plant, its machines and its products are simulated. Money is in currency units (CU). A control-chart signal is a reason to look, not a defect.*

**Live report:** [Power BI, public link](https://app.powerbi.com/view?r=eyJrIjoiN2U0M2YxNzUtYTljMi00YTg5LTkyM2MtYTYzOTBhOGU2ZmE3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9)

## The problem

A machining plant reports a Cpk for every product, characteristic and machine, but nobody checks whether the processes behind those numbers are stable. Which processes need stabilizing first? Can the capability report be trusted? And how much of the cost of poor quality can work on the dimensions actually reach?

## What I built

- **A simulated machining plant:** 20 machines in four processes, 40 products, 30,000 batches, 480,000 measurements and 15,850 defect events over 2024 and 2025, with tool wear, coolant temperature, humidity and machine age moving the results. Hidden in it: 116 injected special causes (shifts, drifts, variance increases, gauge bias, recording errors and attribute spikes), kept in a separate ground-truth table. The quality checks run 110 tests with no errors.
- **Control charts chosen from the sampling plan:** I-MR, Xbar-R or Xbar-S by subgroup size, one-sided form errors on the log scale, p or Laney p' charts for attribute defects. Limits come from a Phase I period with iterative exclusion; Phase II is monitored with the Western Electric rules.
- **Gated capability:** Cp and Cpk only for streams with enough data that are stable and normal; the others get Pp and Ppk, marked provisional. Control limits and specification limits never share a chart.
- **Twenty-five KPIs** with written definitions, from first pass yield and return PPM to the cost of poor quality, stability alert rate and capable share, computed in one Python registry.
- **Association models:** regressions of the dimensions and the attribute defects on the process parameters, fitted on 2024 and checked on 2025, scored against the effects the generator planted.
- **Improvement scenarios for 2026:** four levers (stabilize, centre, reduce variation, fix the worst attribute machines) against the current process, 200 paired replications with 95% intervals.
- **A Power BI report** generated from specifications: 23 tables, 77 DAX measures, seven pages plus Home with phone layouts, on my design system.

## How I checked it

- In Power BI, the KPI measures match the Python reference by year, month, the capability window, machine and stream; counts and money exactly, ratios and Cpk within 5e-7. Row counts match for every loaded table.
- The special-cause labels score the methods and never reach the limits, the gates or the models (a leakage guard fails on a planted label); the models use a chronological split.
- I opened every page in Power BI Desktop, on the desktop and phone layouts. That found what the specification tests passed over: a control chart that was a flat line from a zero baseline, a flat yield trend, notes and card titles that overflowed, and a return trend that falls only because recent returns have not arrived yet.

## What it shows (demo data)

- **The capability report:** of 180 streams, 84 pass every gate and 51 of those are capable; 56 are unstable. Gated Cpk is closer to the truth (error 0.064) than the Cpk that is withheld (0.134).
- **The control charts:** the zone rules find 99.0% of the planted causes and catch drifts after 7 subgroups, against 12 for the 3-sigma rule alone, at a false alarm rate of 3.4%. Waiting for parts outside the specification finds 7.7%.
- **The cost of poor quality:** 1,926,308 CU over two years, 0.67% of production cost. Attribute defects carry 79.9% of it, out of reach of control charts on dimensions.
- **The levers for 2026 (simulated):** stabilizing the unstable streams saves 119,038 CU a year (12.4%), reducing variation 68,085 CU, centring 10,543 CU.

Details: `reports/executive/executive_summary.md` and the A3 report.

## What I would not claim

- A signal is not a defect and a planted cause is a synthetic label; none of this describes a real plant.
- The special causes and the methods have the same author, so detection rates are an upper bound.
- Capability indices are estimates, not validated capability; the scenarios use a normal approximation; the association models show directions, not causes.

## What I learned

- Gating capability on stability changed the answer more than any index formula.
- Waiting for out-of-specification parts is a poor alarm: processes move long before they make bad parts.
- The biggest cost was outside the SPC programme; the dimensional levers reach about a fifth of it.
- A control chart needs an axis that shows its own variation; a design rule that is right for every other line chart made it unreadable.
