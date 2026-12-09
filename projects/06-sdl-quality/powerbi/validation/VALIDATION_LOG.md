# SDL Quality: Power BI validation log

Only what was actually run is recorded.

## 2026-12-08: static checks (no Desktop)

- `tests/integration/test_qual_powerbi_spec.py`: columns exist in the generated data, types and nullability, keys, sort-by columns, relationships resolve (many-to-one), every dimension reaches every fact by at most one path, filter columns match `kpis.select`, generated files equal the generators, measures reference real fields, all 25 registry KPIs have one measure with the registry name, capability measures follow the gates, control-limit and specification measures never share a visual, the DAX label filters match the Power Query labels, no text presents a signal as a defect, DS 2.0 tokens only and text contrast, bounds and overlaps, alt text, estimate labels, tab order, phone layouts, parity queries equal the generator.

## 2026-12-08: Power BI Desktop (demo build, seed 20260106)

Power BI Desktop 2.160.1233.0 (Store package). Local copy generated with `build_tmdl.py --out C:\Claude\SDLQuality_pbip_local --data-root <repo>\projects\06-sdl-quality\data`, opened, Refresh now, Apply changes. The local copy was deleted and regenerated before each of the three reopenings below.

### Refresh and row counts

Every query loads without error on the first refresh. Row counts in the model (DAX `COUNTROWS`) against the parquet files (pandas `len`):

| Table | Model | Data | | Table | Model | Data |
|---|---:|---:|---|---|---:|---:|
| Month | 24 | 24 | | Calibration | 163 | 163 |
| Process | 4 | 4 | | AttributePoint | 30,000 | 30,000 |
| Family | 4 | 4 | | SpcPoint | 114,000 | 114,000 |
| Machine | 20 | 20 | | SpcSignal | 11,481 | 11,481 |
| Product | 40 | 40 | | ControlLimit | 360 | 360 |
| Characteristic | 12 | 12 | | Specification | 120 | 120 |
| Stream | 180 | 180 | | Capability | 180 | 180 |
| BatchQuality | 30,000 | 30,000 | | CapabilityHistogram | 3,600 | 3,600 |
| Defect | 15,850 | 15,850 | | RuleEvaluation | 18 | 18 |
| ScenarioKpi | 30 | 30 | | ScenarioDelta | 24 | 24 |

The static tables (Method, Scenario, ScenarioMetric) were not counted in Desktop; their rows are checked by the spec test.

### DAX parity

`validation/run_parity.ps1 -Port <port> -AdomdDll <SSMS 22 AdomdClient.dll>` on the refreshed model. `Add-Type` prints a `ReflectionTypeLoadException` warning for unrelated types in the SSMS DLL; the connection and every query still run.

| Query | Rows | Counts and money | Largest difference on a ratio, PPM or index |
|---|---:|---|---:|
| year | 2 | 0 (money below 1.4e-9) | 4.9e-7 |
| month | 24 | 0 (money below 5.1e-11) | 5.0e-7 |
| window (2025-H2) | 1 | 0 (money below 2.9e-10) | 4.6e-7 |
| machine | 20 | 0 (money below 4.4e-10) | 5.0e-7 |
| stream | 180 | 0 | 5.0e-7 (stream Cpk and Ppk) |

The reference values are rounded to six decimals, which is the whole remaining difference. Stream Cpk and Ppk are 0 difference at plant level (the `-999` markers match a blank where a stream is not assessed).

### Pages (desktop, 1280 x 720)

Defects found by looking at the pages, fixed in the generators, and checked again after regeneration:

- Overview: first pass yield (about 99%) drawn from a zero baseline was a flat line; the trend is now the defect rate by month, with first pass yield in the tooltip.
- Process Stability: the location chart from zero squeezed the subgroups, centre line and limits into one line (values near 36.1 mm). The location control chart now scales to its data (`axis: data`, ADR-039); every other line chart keeps the zero baseline, and the spec test allows the exception for that visual only. The dispersion chart keeps zero.
- Process Stability and Capability: the notes beside the stream slicer and the specification note overflowed with a scrollbar; shortened. The chart description card cut its text; shortened to "Xbar-R, n = 5, natural units; Phase I: 398 subgroups, 2 excluded".
- Capability: the Ppk card title wrapped and cut the value; now "Ppk (overall)".
- Defect Investigation: the defect type and root cause charts cut their labels as rotated columns; now horizontal bars (5 and 6 categories fit). The monthly defect rate duplicated the Overview; replaced by return PPM by month, titled "late months incomplete" because customers report 7 to 60 days after the batch and returns after December 2025 are not in the data.
- Money cards rounded 1.93M to "2M": COPQ and defect cost cards show millions with two decimals (1,93M; 0,94M under 2025).
- Home: the model line wrapped with a scrollbar; measurements removed from it (they are in the hero text).

Interactions checked: Year = 2025 on Cost of Poor Quality carried to Defect Investigation and the Overview (sync group); the capability chart of the Overview is blank under the year, as designed; the Stream slicer opens on the first stream (P-001 | Outer diameter | M-01) on both stream pages. Selecting another stream was not tried in Desktop.

Card values agree with the Python outputs: first pass yield 98.94%, defect rate 1.06%, return PPM 441, COPQ 1.93M CU (scrap 740K, rework 699K, external 487K), COPQ rate 0.67%, stability alert rate 6.9%; stream P-001 | Outer diameter | M-01: 1,244 monitored subgroups, 24 alerts, Cpk 1.38, Ppk 1.37, normality p 0.766, capable; scenarios: Q1 COPQ 960K, savings Q2 119K, Q3 11K, Q4 68K, Q5 21K (`reports/evaluation/scenarios_demo.md`).

### Phone layout

Checked in the mobile layout view, first pass: Process Stability, Capability Analysis and Cost of Poor Quality. On Capability the specification card clipped its value and the specification note left a large empty box; heights fixed in `build_pages.py` (`p_spec` 96 px, `m_specnote` 150 px). Second pass on the regenerated report, all eight pages: titles, slicers, KPI cards and charts readable with no inner scroll, and the Capability fix holds. The Home page shows the title, intro, the three data-origin boxes, the seven page cards and the data lines. Known limit: charts with 20 machines show about 12 at phone width and scroll sideways (Overview stability alert rate, Defect cost by machine).

Home cover image (supplied by the owner, added after the passes above): the PBIP was regenerated and Home reopened and refreshed in Desktop. Desktop layout: the image sits right of the title and hero text, no overlap, origin boxes and page cards unchanged. Phone layout: the image shows whole between the intro and the data-origin boxes, not clipped. The other pages were not reopened (only Home changed).

Screenshots of the final desktop pages: `powerbi/screenshots/01-home.jpg` to `08-methodology.jpg`.
