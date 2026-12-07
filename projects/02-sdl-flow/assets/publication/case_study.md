# Case study: SDL Flow, manufacturing performance and bottleneck analytics

*DRAFT, not published. Synthetic data throughout; the plant is simulated, not a real factory.*

**Live report:** [Power BI, public link](https://app.powerbi.com/view?r=eyJrIjoiMjY4Y2M1MjktZDFmNy00MjZmLWEzZjgtNTM2ZWUwYTYxNTY4IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) (synthetic data; may lag the repository until republished).

## The problem

A plant manager sees one number, OEE, and it is low. Where is output actually lost, which station holds each line back, and what would more capacity or fewer stops change, with the uncertainty stated?

## What I built

- **A simulated three-line plant** (20 machines, 40 products, 6,000 orders, 12 months) run minute by minute with a discrete-event model (SimPy). Every machine-minute is exactly one of setup, run or a downtime category, and the quality checks test that (90 checks, no errors).
- **Seventeen KPIs** with written definitions (OEE, availability, performance, quality, MTBF, MTTR, throughput, lead time and others), all ratios of sums, tested against hand-computed fixtures.
- **Two bottleneck rules** scored against a hidden answer: highest utilization, and a blocking-and-starvation signature.
- **Nine scenarios** (changeover, reliability, capacity at each station, operators, demand growth) run with the same engine, ten paired replications each, with 95% intervals on every difference.
- **A Power BI report** (star schema, 66 DAX measures, eight pages with phone layouts) generated from specifications.

## How I checked it

- Every KPI measure in Power BI matches the Python reference for the plant, each line, each station and each month (largest difference 5e-7).
- Same seed, same data (tested). The baseline scenario reproduces the generated facts within 0.3% on OEE.
- Ground-truth labels are used only to score the bottleneck rules, never as an input.
- 353 tests pass; the report was opened and inspected in Power BI Desktop, including the phone layouts in its mobile preview.

## What it shows (demo data)

Plant OEE is 42.4%, but Equipment OEE, which leaves out time a machine spent waiting for work, is 76.4%: the machines run well when they have work. Starved time is 40.7% of planned time, so the loss is flow, not machines. Line 3 has the lowest OEE (31.6%), the longest lead time (47.0 h) and 72.3% on-time orders, against 98.0% and 97.4% on Lines 1 and 2. It has one assembler where the others have two. Its ASSEMBLE station runs at 77.6% while the two stations before it are blocked 15.2% and 24.7% of the time and PACK after it is starved 71.0% of the time. In the simulation, one more machine at ASSEMBLE shortens lead time by 7.8 h (95% interval 6.5 to 9.1) and adds 7.3 points of on-time orders; the same machine at MACHINE or TEST cannot be told from no change. Details: `reports/executive/executive_summary.md` and the A3 report.

## What I would not claim

- On this data the simple rule (highest utilization) finds the same bottleneck as my flow rule on every line. The flow evidence adds the explanation, not extra accuracy. There is no case with a busy station that is not the bottleneck, which is where the flow rule should help.
- The "right answer" comes from the same generator, so agreement shows the rules recover planted structure, not that they work on a real plant.
- Scenario sizes (halved setup, halved failures, a 6% helper gain) are assumptions, the options are not cost-equalised and no cost is modelled. Scenarios change all lines at once.
- Plant OEE falls by 5.5 points when a machine is added, so OEE is the wrong yardstick for ranking capacity; I used lead time and on-time rate.

## What I learned

- A low OEE can be a flow problem. Reading starved and blocked time together points at the constraint; reading either alone does not.
- Putting an interval on every scenario difference stopped me from reading two of three capacity options as gains.
- Comparing the dashboard with an independent calculation found a failing measure that looking at the report would not have.
- Charts with a handful of rows read better than tables, and a bar chart that scrolls hides data; checking the report on screen found both.
