"""Narration and storyboard of the eight project videos (Signal & Structure).

Every figure in a narration comes from the project's generated executive summary or README
(tests/integration/test_media_storyboards.py checks the quoted figures). Spoken text avoids dashes.
A scene covers a run of sentences; its length on screen is the length of that narration.

Scene kinds: title (the question), method (pipeline steps), shots (dashboard pages with a zoom region),
card (the result card of docs README images), benefit (three figures), close.
Zoom regions are fractions (x0, y0, x1, y1) of the cropped report page.
"""

from __future__ import annotations

BRAND = "Signal & Structure"

PROJECTS: dict[str, dict] = {
    "01": {
        "dir": "01-sdl-risk",
        "slug": "sdl-risk",
        "name": "SDL Risk",
        "domain": "Supplier risk and compliance",
        "question": "Which suppliers deserve a closer look first?",
        "sentences": [
            "Supplier risk hides in volume. With two thousand suppliers, which ones deserve attention first?",
            "SDL Risk answers with an explainable score. Five weighted dimensions, reason codes and clear bands turn 100,000 purchase orders, 12,000 findings and 7,500 audits into a ranked review list. The data is synthetic, and a high score is a reason to look closer, not proof of misconduct.",
            "A seven page Power BI report walks from the executive overview to the supplier risk matrix, due diligence monitoring, audit and remediation, and a drill through for any single supplier.",
            "On the demo data, open critical findings grew from 25 in January 2024 to 59 in December 2025. The average risk score moved from 22.1 to 23.1, and 11.2 percent of suppliers sit in the High or Critical bands. Risk weighted spend exposure is 65.4 million dollars, 22.9 percent of trailing twelve month spend.",
            "For procurement and compliance teams, that means due diligence and audits can start with the oldest critical findings, instead of treating every supplier alike.",
            "SDL Risk, project one of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Synthetic suppliers and orders",
                    "Explainable risk score",
                    "Ten KPIs",
                    "Power BI report",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("02-executive-risk-overview.jpg", "Executive overview", (0, 0, 1, 0.55)),
                    ("03-supplier-risk-matrix.jpg", "Supplier risk matrix", (0, 0.1, 1, 1)),
                    (
                        "06-supplier-detail-drillthrough.jpg",
                        "Supplier drill through",
                        (0, 0, 1, 0.8),
                    ),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("59", "open critical findings, from 25"),
                    ("11.2%", "suppliers in High or Critical"),
                    ("22.9%", "of spend carries risk weight"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
    "02": {
        "dir": "02-sdl-flow",
        "slug": "sdl-flow",
        "name": "SDL Flow",
        "domain": "Manufacturing performance",
        "question": "Where does a plant actually lose its time?",
        "sentences": [
            "A plant can run all day and still miss orders. Where does it actually lose its time?",
            "SDL Flow simulates a three line plant for a year, with 15 stations, 20 machines and 6,000 orders. Seventeen KPIs, from OEE to lead time, are checked against a bottleneck analysis and paired scenarios with 95 percent intervals. All data is synthetic.",
            "The eight page report moves from the executive overview to OEE and losses, bottleneck investigation, downtime, capacity simulation and line detail.",
            "Plant OEE is 42.4 percent, and equipment OEE, without starved and blocked time, is 76.4 percent. Starved time is the largest loss, at 40.7 percent of planned production time. Line 3 is the weak line, with 31.6 percent OEE and 72.3 percent of orders on time, while Lines 1 and 2 deliver more than 97 percent.",
            "ASSEMBLE is the constraint on Line 3, with one machine where the other lines have two. In simulation, adding capacity at ASSEMBLE shortens lead time by 7.8 hours and lifts on time orders by 7.3 points, the largest effect of any scenario. It shows operations where capacity spending would matter first.",
            "SDL Flow, project two of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Plant simulation",
                    "Seventeen KPIs",
                    "Bottleneck analysis",
                    "Paired scenarios",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("02-executive-overview.jpg", "Executive overview", (0, 0.1, 1, 0.6)),
                    ("03-oee-and-losses.jpg", "OEE and losses", (0, 0.2, 1, 0.65)),
                    ("04-bottleneck-investigation.jpg", "Bottleneck investigation", (0, 0.1, 1, 1)),
                    ("06-capacity-simulation.jpg", "Capacity simulation", (0, 0.1, 1, 1)),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("ASSEMBLE", "the constraint on Line 3"),
                    ("7.8 h", "shorter lead time from ASSEMBLE capacity"),
                    ("7.3 pts", "more orders on time (simulated)"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
    "03": {
        "dir": "03-sdl-control",
        "slug": "sdl-control",
        "name": "SDL Control",
        "domain": "Supply chain control tower",
        "question": "Why are deliveries late, and where?",
        "sentences": [
            "When deliveries run late, is it a few suppliers, one warehouse, or the whole network?",
            "SDL Control simulates 500 suppliers, 3,000 products and four distribution centers over 52 weeks, with planted disruptions that the analytics have to find. It has 21 KPIs, supplier segments, a late delivery model, a demand forecast and disruption scenarios. The data is synthetic.",
            "The eight page control tower report covers supplier delivery, logistics exceptions, inventory health, forecasting and scenarios.",
            "Purchase order OTIF is 74.0 percent, with 79.2 percent on time and 93.4 percent in full. Chronically late and erratic suppliers, an estimated segment, make up 31.6 percent of received lines and 68.0 percent of the late ones. DC South is the weakest center, but all four are within 3.4 points.",
            "A late delivery model reached an AUC of 0.784, against 0.783 for supplier history alone, so it adds almost nothing. In an outage simulation, three extra days of safety stock lift fill rate by 2.1 points.",
            "SDL Control, project three of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Supply simulation",
                    "Twenty one KPIs",
                    "Segments and models",
                    "Disruption scenarios",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("02-control-tower.jpg", "Global control tower", (0, 0, 1, 0.6)),
                    ("03-suppliers.jpg", "Supplier delivery", (0, 0.1, 1, 1)),
                    ("07-scenarios.jpg", "Disruption scenarios", (0, 0.1, 1, 1)),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("68.0%", "of late lines from 31.6% of lines"),
                    ("0.784", "model AUC, against 0.783 for history"),
                    ("2.1 pp", "fill rate from three safety days"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
    "04": {
        "dir": "04-sdl-performance",
        "slug": "sdl-performance",
        "name": "SDL Performance",
        "domain": "Financial performance",
        "question": "Why does EBITDA miss the budget every year?",
        "sentences": [
            "Revenue grows, yet EBITDA misses the budget every year. Why?",
            "SDL Performance simulates a company with five business units, 80 products and three fiscal years. The ledger reconciles to the cent. It has 27 KPIs, price elasticity by segment, and an exact split of the EBITDA variance into drivers. All data is synthetic.",
            "The eight page report covers the P and L, profitability drivers, budget and forecast variance, unit and product performance, and FY2026 scenario planning.",
            "Net revenue moved from 86.75 to 88.89 million, while EBITDA margin slipped from 15.1 to 13.9 percent. Against budget, EBITDA is 5.44 million short over three years, and volume explains 88.6 percent of that gap.",
            "The attribution found all nine planted events in their matching component. In a simulation of input costs rising 10 percent, FY2026 EBITDA falls by 3.76 million, and a 3 percent price increase recovers 1.30 million. The budget's volume assumption is the first suspect.",
            "SDL Performance, project four of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Company ledger",
                    "Twenty seven KPIs",
                    "Variance split",
                    "FY2026 scenarios",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("02-executive-overview.jpg", "Executive overview", (0, 0, 1, 0.6)),
                    (
                        "05-budget-forecast-variance.jpg",
                        "Budget and forecast variance",
                        (0, 0.1, 1, 1),
                    ),
                    ("07-scenario-planning.jpg", "Scenario planning", (0, 0.1, 1, 1)),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("88.6%", "of the EBITDA miss is volume"),
                    ("3.76 M", "EBITDA lost if input costs rise 10%"),
                    ("1.30 M", "recovered by a 3% price increase"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
    "05": {
        "dir": "05-sdl-integrity",
        "slug": "sdl-integrity",
        "name": "SDL Integrity",
        "domain": "Procure to pay anomaly detection",
        "question": "Which alerts deserve an investigation?",
        "sentences": [
            "In procure to pay, every alert costs analyst time. Which ones deserve an investigation?",
            "SDL Integrity generates 252,129 invoices across two years with injected synthetic schemes. Twelve rules and an Isolation Forest model are scored against those schemes on chronological test months. All data is synthetic, and an alert is a suspicion, not a finding.",
            "The eight page report moves from the fraud risk overview to exceptions, transaction investigation, model performance, case resolution and investigation triage.",
            "Alerts cover 5.4 percent of invoices. Cases on alerted invoices end with a finding 71.1 percent of the time, against 10.5 percent for the rest. On test months, the rules reach 87.3 percent recall at 23.3 percent precision, and the model reaches 53.8 and 16.8.",
            "The model adds value on ghost vendors: it flags all of them, while the rules flag 58.8 percent. In a triage simulation with a fixed team, rules ranked by severity reach 78.2 percent of the test exposure, and adding the model to the queue does not change that.",
            "SDL Integrity, project five of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Synthetic invoices and schemes",
                    "Rule alerts",
                    "Isolation Forest",
                    "Triage simulation",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("02-fraud-risk-overview.jpg", "Fraud risk overview", (0, 0, 1, 0.6)),
                    ("05-model-performance.jpg", "Model performance", (0, 0.1, 1, 1)),
                    ("07-investigation-triage.jpg", "Investigation triage", (0, 0.1, 1, 1)),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("100.0%", "ghost vendors flagged by the model"),
                    ("58.8%", "flagged by the rules"),
                    ("78.2%", "of test exposure reached by severity triage"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
    "06": {
        "dir": "06-sdl-quality",
        "slug": "sdl-quality",
        "name": "SDL Quality",
        "domain": "Production quality and SPC",
        "question": "Which processes should be stabilized first?",
        "sentences": [
            "A plant can pass inspection and still waste money on poor quality. Which processes should be stabilized first?",
            "SDL Quality simulates production over two years. Control charts, capability indices that appear only when stability and normality gates pass, and a cost of poor quality attribution turn inspection data into priorities. All data is synthetic.",
            "The eight page report covers the quality overview, process stability, capability analysis, defect investigation, cost of poor quality and improvement scenarios.",
            "First pass yield is 98.94 percent, and cost of poor quality is 1.93 million currency units, 0.67 percent of production cost. Attribute defects account for 79.9 percent of it.",
            "Of 180 process streams, 84 pass every gate and 51 of those are capable, while 56 are unstable. Western Electric rules find 99.0 percent of planted process changes, with a 3.4 percent false alarm rate. In simulation, stabilizing unstable streams saves 119,038 currency units a year, the most of any lever.",
            "SDL Quality, project six of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Production simulation",
                    "Control charts",
                    "Gated capability",
                    "Cost of poor quality",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("02-quality-overview.jpg", "Quality overview", (0, 0, 1, 0.6)),
                    ("04-capability-analysis.jpg", "Capability analysis", (0, 0.1, 1, 1)),
                    ("06-cost-of-poor-quality.jpg", "Cost of poor quality", (0, 0.1, 1, 1)),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("119,038", "CU a year from stabilizing streams"),
                    ("99.0%", "planted changes found by the rules"),
                    ("79.9%", "of the cost from attribute defects"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
    "07": {
        "dir": "07-sdl-inventory",
        "slug": "sdl-inventory",
        "name": "SDL Inventory",
        "domain": "Inventory and working capital",
        "question": "Where can stock fall without hurting service?",
        "sentences": [
            "Inventory protects service, but every extra unit ties up cash. Where can stock fall without hurting service?",
            "SDL Inventory combines a safety stock formula with lead time variance, order quantities that respect minimum order and pack size, and a daily simulator where stock never goes negative. All data is synthetic.",
            "The report walks through the overview, segmentation, replenishment, scenarios and working capital.",
            "In 2025 the service level was 98.8 percent with 5.0 inventory turns. Working capital exposure is 653,402 currency units, 5.7 percent of inventory value, up from 2.4 percent in the first year.",
            "The optimized policy lowers simulated annual total cost by 413,100 currency units, against 4.35 million, mostly through fewer orders, and it costs 0.8 points of fill rate. The demand forecast is weak for intermittent items, with a holdout error of 86.7 percent, and the report says so.",
            "SDL Inventory, project seven of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Synthetic stock and demand",
                    "Safety stock formula",
                    "Replenishment simulator",
                    "Savings, two ways",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("02-overview.jpg", "Overview", (0, 0, 1, 1)),
                    ("04-replenishment.jpg", "Replenishment", (0, 0, 1, 1)),
                    ("06-working-capital.jpg", "Working capital", (0, 0, 1, 1)),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("413,100", "CU lower simulated annual cost"),
                    ("98.8%", "service level in 2025"),
                    ("86.7%", "forecast error, intermittent demand"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
    "08": {
        "dir": "08-sdl-liquidity",
        "slug": "sdl-liquidity",
        "name": "SDL Liquidity",
        "domain": "Cash flow and stress testing",
        "question": "Will cash hold if customers pay later?",
        "sentences": [
            "A company can look healthy on paper and still run short of cash. This project asks one question: will cash hold if customers pay later?",
            "SDL Liquidity builds a synthetic company with 400 customers, 300 suppliers and six bank accounts, covering 2024 and 2025. A thirteen week forecast comes from the invoice ledger, and Monte Carlo stress tests replay the next thirteen weeks four hundred times.",
            "The report has six pages: treasury, the thirteen week forecast with a backtest, receivables and payables, stress testing, scenario comparison and methodology.",
            "Closing cash ends 2025 at 8.2 million currency units, with 2.4 weeks of cover. The forecast backtest error is 4.5 percent, against 13.3 and 10.4 percent for two baselines. If customers pay ten days later, mean lowest cash falls from 6.9 million to 1.9 million.",
            "The severe combined scenario opens a funding gap of 9.3 million, and all three levers together cut it to 4.2 million. Among single levers, stretching payables helps most. These are simulations on synthetic data, not forecasts.",
            "SDL Liquidity, project eight of the Synthetic Decision Lab.",
        ],
        "scenes": [
            {"kind": "title", "s": [0]},
            {
                "kind": "method",
                "s": [1],
                "steps": [
                    "Synthetic ledger",
                    "Thirteen week forecast",
                    "400 Monte Carlo runs",
                    "Scenarios and levers",
                ],
            },
            {
                "kind": "shots",
                "s": [2],
                "shots": [
                    ("treasury-overview.jpg", "Treasury overview", (0, 0.1, 1, 0.55)),
                    ("thirteen-week-cash-forecast.jpg", "Thirteen week forecast", (0, 0.1, 1, 1)),
                    ("liquidity-stress-testing.jpg", "Liquidity stress testing", (0, 0.1, 1, 1)),
                    ("scenario-comparison.jpg", "Scenario comparison", (0, 0.1, 1, 1)),
                ],
            },
            {"kind": "card", "s": [3]},
            {
                "kind": "benefit",
                "s": [4],
                "tiles": [
                    ("1.91 M", "mean lowest cash if customers pay 10 days later"),
                    ("9.28 M", "funding gap in the severe scenario"),
                    ("4.15 M", "with all three levers"),
                ],
            },
            {"kind": "close", "s": [5]},
        ],
    },
}


# ----------------------------------------------------------------------------------- sync data
# MARKS: figures that get an on-screen callout at the exact word where the narration says them.
# (spoken phrase as written in the narration, value shown, label, kind) with kind "s" for synthetic
# facts and "sim" for simulation results. SHOT_AT: the spoken phrase that brings in each dashboard page.
MARKS: dict[str, list[tuple[str, str, str, str]]] = {
    "01": [
        ("two thousand suppliers", "2,000", "suppliers", "s"),
        ("Five weighted dimensions", "5", "weighted risk dimensions", "s"),
        ("100,000 purchase orders", "100,000", "purchase orders", "s"),
        ("12,000 findings", "12,000", "findings", "s"),
        ("7,500 audits", "7,500", "audits", "s"),
        ("25 in January 2024", "25", "open critical findings, January 2024", "s"),
        ("59 in December 2025", "59", "open critical findings, December 2025", "s"),
        ("22.1 to 23.1", "22.1 to 23.1", "average risk score", "s"),
        ("11.2 percent of suppliers", "11.2%", "of suppliers in the High or Critical bands", "s"),
        ("65.4 million dollars", "$65.4 M", "risk weighted spend exposure", "s"),
        ("22.9 percent of trailing", "22.9%", "of trailing twelve month spend", "s"),
    ],
    "02": [
        ("15 stations", "15", "stations", "s"),
        ("20 machines", "20", "machines", "s"),
        ("6,000 orders", "6,000", "orders", "s"),
        ("Seventeen KPIs", "17", "KPIs", "s"),
        ("95 percent intervals", "95%", "intervals on the paired scenarios", "s"),
        ("42.4 percent", "42.4%", "plant OEE", "s"),
        ("76.4 percent", "76.4%", "equipment OEE, without starved and blocked time", "s"),
        ("40.7 percent", "40.7%", "of planned time lost as starved time", "s"),
        ("31.6 percent OEE", "31.6%", "OEE on Line 3", "s"),
        ("72.3 percent of orders", "72.3%", "of Line 3 orders on time", "s"),
        ("more than 97 percent", "Over 97%", "orders on time, Lines 1 and 2", "s"),
        ("ASSEMBLE is the constraint", "ASSEMBLE", "the constraint on Line 3", "s"),
        ("7.8 hours", "7.8 h", "shorter lead time", "sim"),
        ("7.3 points", "7.3 pts", "more orders on time", "sim"),
    ],
    "03": [
        ("500 suppliers", "500", "suppliers", "s"),
        ("3,000 products", "3,000", "products", "s"),
        ("four distribution centers", "4", "distribution centers", "s"),
        ("52 weeks", "52", "weeks simulated", "s"),
        ("21 KPIs", "21", "KPIs", "s"),
        ("74.0 percent", "74.0%", "purchase order OTIF", "s"),
        ("79.2 percent on time", "79.2%", "on time", "s"),
        ("93.4 percent in full", "93.4%", "in full", "s"),
        ("31.6 percent of received", "31.6%", "of received lines", "s"),
        ("68.0 percent of the late", "68.0%", "of the late lines", "s"),
        ("within 3.4 points", "3.4 pts", "spread between the four centers", "s"),
        ("AUC of 0.784", "0.784", "late delivery model AUC", "s"),
        ("0.783 for supplier", "0.783", "AUC of supplier history alone", "s"),
        ("lift fill rate by 2.1 points", "2.1 pts", "fill rate from three safety days", "sim"),
    ],
    "04": [
        ("five business units", "5", "business units", "s"),
        ("80 products", "80", "products", "s"),
        ("three fiscal years", "3", "fiscal years", "s"),
        ("27 KPIs", "27", "KPIs", "s"),
        ("86.75 to 88.89 million", "86.75 to 88.89 M", "net revenue", "s"),
        ("15.1 to 13.9 percent", "15.1% to 13.9%", "EBITDA margin", "s"),
        ("5.44 million short", "5.44 M", "EBITDA short of budget over three years", "s"),
        ("88.6 percent", "88.6%", "of that gap is explained by volume", "s"),
        ("all nine planted events", "9 of 9", "planted events found in their component", "s"),
        ("3.76 million", "3.76 M", "FY2026 EBITDA falls if input costs rise 10%", "sim"),
        ("1.30 million", "1.30 M", "recovered by a 3% price increase", "sim"),
    ],
    "05": [
        ("252,129 invoices", "252,129", "invoices", "s"),
        ("Twelve rules", "12", "rules", "s"),
        ("5.4 percent of invoices", "5.4%", "of invoices carry an alert", "s"),
        ("71.1 percent", "71.1%", "of cases on alerted invoices end with a finding", "s"),
        ("10.5 percent", "10.5%", "for the rest", "s"),
        ("87.3 percent recall", "87.3%", "rules recall on test months", "s"),
        ("23.3 percent precision", "23.3%", "rules precision", "s"),
        ("53.8 and 16.8", "53.8 and 16.8", "model recall and precision, percent", "s"),
        ("flags all of them", "All", "ghost vendors flagged by the model", "s"),
        ("58.8 percent", "58.8%", "of ghost vendors flagged by the rules", "s"),
        ("78.2 percent", "78.2%", "of test exposure reached by severity ranked rules", "sim"),
    ],
    "06": [
        ("98.94 percent", "98.94%", "first pass yield", "s"),
        ("1.93 million currency units", "1.93 M CU", "cost of poor quality", "s"),
        ("0.67 percent", "0.67%", "of production cost", "s"),
        ("79.9 percent", "79.9%", "of it from attribute defects", "s"),
        ("180 process streams", "180", "process streams", "s"),
        ("84 pass every gate", "84", "pass every gate", "s"),
        ("51 of those", "51", "of those are capable", "s"),
        ("56 are unstable", "56", "streams are unstable", "s"),
        ("99.0 percent", "99.0%", "of planted changes found by Western Electric rules", "s"),
        ("3.4 percent false alarm", "3.4%", "false alarm rate", "s"),
        ("119,038 currency units", "119,038 CU", "saved a year by stabilizing streams", "sim"),
    ],
    "07": [
        ("98.8 percent", "98.8%", "service level in 2025", "s"),
        ("5.0 inventory turns", "5.0", "inventory turns", "s"),
        ("653,402 currency units", "653,402 CU", "working capital exposure", "s"),
        ("5.7 percent of inventory", "5.7%", "of inventory value", "s"),
        ("2.4 percent in the first year", "2.4%", "in the first year", "s"),
        ("413,100 currency units", "413,100 CU", "lower simulated annual total cost", "sim"),
        ("4.35 million", "4.35 M", "annual total cost, current policy", "sim"),
        ("0.8 points of fill rate", "0.8 pts", "of fill rate given up", "sim"),
        ("86.7 percent", "86.7%", "holdout error, intermittent items", "s"),
    ],
    "08": [
        ("400 customers", "400", "customers", "s"),
        ("300 suppliers", "300", "suppliers", "s"),
        ("six bank accounts", "6", "bank accounts", "s"),
        ("four hundred times", "400", "Monte Carlo runs", "s"),
        ("8.2 million currency units", "8.2 M CU", "closing cash, end of 2025", "s"),
        ("2.4 weeks of cover", "2.4 weeks", "of cash cover", "s"),
        ("4.5 percent", "4.5%", "forecast backtest error", "s"),
        ("13.3 and 10.4 percent", "13.3% and 10.4%", "error of the two baselines", "s"),
        (
            "6.9 million to 1.9 million",
            "6.9 M to 1.9 M",
            "mean lowest cash if customers pay 10 days later",
            "sim",
        ),
        ("9.3 million", "9.3 M", "funding gap, severe combined scenario", "sim"),
        ("4.2 million", "4.2 M", "gap with all three levers", "sim"),
        ("stretching payables helps most", "Payables", "the single lever that helps most", "sim"),
    ],
}

SHOT_AT: dict[str, list[str | None]] = {
    "01": [None, "supplier risk matrix", "drill through"],
    "02": [None, "OEE and losses", "bottleneck investigation", "capacity simulation"],
    "03": [None, "supplier delivery", "and scenarios"],
    "04": [None, "budget and forecast variance", "FY2026 scenario planning"],
    "05": [None, "model performance", "investigation triage"],
    "06": [None, "capability analysis", "cost of poor quality"],
    "07": [None, "replenishment", "working capital"],
    "08": [None, "thirteen week forecast", "stress testing", "scenario comparison"],
}
for _pid, _p in PROJECTS.items():
    _p["marks"] = MARKS[_pid]
    for _sc in _p["scenes"]:
        if _sc["kind"] == "shots":
            _sc["at"] = SHOT_AT[_pid]


# METHOD_STEPS: the cards of the method scene. (title, what happens, icon, spoken phrase that brings the card in).
# Every description restates the narration of that project; nothing is added.
METHOD_STEPS: dict[str, list[tuple[str, str, str, str]]] = {
    "01": [
        (
            "Explainable score",
            "Every supplier gets a score that traces back to reasons.",
            "gauge",
            "explainable score",
        ),
        (
            "Five weighted dimensions",
            "Reason codes and clear bands show why a supplier ranks high.",
            "layers",
            "Five weighted dimensions",
        ),
        (
            "Synthetic data at scale",
            "100,000 purchase orders, 12,000 findings and 7,500 audits.",
            "grid",
            "100,000 purchase orders",
        ),
        (
            "Ranked review list",
            "A high score is a reason to look closer, not proof of misconduct.",
            "ranked",
            "ranked review list",
        ),
    ],
    "02": [
        (
            "Plant simulation",
            "A three line plant for a year: 15 stations, 20 machines, 6,000 orders.",
            "nodes",
            "three line plant",
        ),
        ("Seventeen KPIs", "From OEE to lead time.", "bars", "Seventeen KPIs"),
        (
            "Bottleneck analysis",
            "The KPIs are checked against a bottleneck analysis.",
            "target",
            "bottleneck analysis",
        ),
        (
            "Paired scenarios",
            "Scenario effects come with 95 percent intervals.",
            "branch",
            "paired scenarios",
        ),
    ],
    "03": [
        (
            "Supply network",
            "500 suppliers, 3,000 products and four distribution centers over 52 weeks.",
            "nodes",
            "500 suppliers",
        ),
        (
            "Planted disruptions",
            "Known events that the analytics have to find.",
            "target",
            "planted disruptions",
        ),
        (
            "21 KPIs and models",
            "Supplier segments, a late delivery model and a demand forecast.",
            "bars",
            "21 KPIs",
        ),
        (
            "Disruption scenarios",
            "Scenarios test how the network reacts to a disruption.",
            "branch",
            "disruption scenarios",
        ),
    ],
    "04": [
        (
            "Company simulation",
            "Five business units, 80 products and three fiscal years.",
            "grid",
            "five business units",
        ),
        (
            "Ledger to the cent",
            "The ledger reconciles exactly.",
            "ledger",
            "reconciles to the cent",
        ),
        ("27 KPIs", "Plus price elasticity by segment.", "bars", "27 KPIs"),
        (
            "Exact variance split",
            "The EBITDA variance is divided into drivers.",
            "layers",
            "exact split",
        ),
    ],
    "05": [
        ("Synthetic invoices", "252,129 invoices across two years.", "grid", "252,129 invoices"),
        (
            "Injected schemes",
            "Synthetic schemes act as the answer key.",
            "target",
            "injected synthetic schemes",
        ),
        (
            "Twelve rules and a model",
            "Rules and an Isolation Forest model raise the alerts.",
            "nodes",
            "Twelve rules",
        ),
        (
            "Chronological test months",
            "Scored on later months. An alert is a suspicion, not a finding.",
            "line",
            "chronological test months",
        ),
    ],
    "06": [
        ("Production simulation", "Two years of inspection data.", "grid", "simulates production"),
        ("Control charts", "Show which processes are stable.", "line", "Control charts"),
        (
            "Gated capability",
            "Capability indices appear only when stability and normality gates pass.",
            "gate",
            "capability indices",
        ),
        (
            "Cost of poor quality",
            "Attribution turns inspection data into priorities.",
            "bars",
            "cost of poor quality attribution",
        ),
    ],
    "07": [
        (
            "Safety stock formula",
            "Includes the variance of lead time.",
            "gauge",
            "safety stock formula",
        ),
        (
            "Order quantities",
            "Respect the minimum order and the pack size.",
            "grid",
            "order quantities",
        ),
        ("Daily simulator", "Stock never goes negative.", "line", "daily simulator"),
        (
            "Synthetic data",
            "Stock, demand and orders are generated, not real.",
            "ledger",
            "All data is synthetic",
        ),
    ],
    "08": [
        (
            "Synthetic company",
            "400 customers, 300 suppliers and six bank accounts, 2024 and 2025.",
            "grid",
            "400 customers",
        ),
        (
            "Thirteen week forecast",
            "Built from the invoice ledger.",
            "line",
            "thirteen week forecast",
        ),
        (
            "Monte Carlo stress tests",
            "Replay the next thirteen weeks four hundred times.",
            "branch",
            "Monte Carlo",
        ),
    ],
}
for _pid, _p in PROJECTS.items():
    for _sc in _p["scenes"]:
        if _sc["kind"] == "method":
            _sc["steps"] = METHOD_STEPS[_pid]


# BENEFIT_TILES: the three figure tiles of the last content scene, in the order the narration
# says them. (value, caption, spoken phrase that brings the tile in). Each phrase is in paragraph 4.
BENEFIT_TILES: dict[str, list[tuple[str, str, str]]] = {
    "01": [
        ("11.2%", "suppliers in High or Critical", "due diligence"),
        ("22.9%", "of spend carries risk weight", "audits"),
        ("59", "open critical findings, from 25", "oldest critical findings"),
    ],
    "02": [
        ("ASSEMBLE", "the constraint on Line 3", "ASSEMBLE is the constraint"),
        ("7.8 h", "shorter lead time from ASSEMBLE capacity", "7.8 hours"),
        ("7.3 pts", "more orders on time (simulated)", "7.3 points"),
    ],
    "03": [
        ("0.784", "late delivery model AUC", "AUC of 0.784"),
        ("0.783", "AUC of supplier history alone", "against 0.783"),
        ("2.1 pp", "fill rate from three safety days", "by 2.1 points"),
    ],
    "04": [
        ("9 of 9", "planted events found in their matching component", "all nine planted events"),
        ("3.76 M", "EBITDA lost if input costs rise 10%", "falls by 3.76 million"),
        ("1.30 M", "recovered by a 3% price increase", "recovers 1.30 million"),
    ],
    "05": [
        ("100.0%", "ghost vendors flagged by the model", "flags all of them"),
        ("58.8%", "flagged by the rules", "flag 58.8 percent"),
        ("78.2%", "of test exposure reached by severity triage", "78.2 percent"),
    ],
    "06": [
        ("51", "capable streams, of 84 that pass every gate", "51 of those are capable"),
        ("99.0%", "planted changes found by the rules", "99.0 percent of planted"),
        ("119,038", "CU a year from stabilizing streams", "119,038 currency units"),
    ],
    "07": [
        ("413,100", "CU lower simulated annual cost", "413,100"),
        ("0.8 pts", "of fill rate given up", "0.8 points"),
        ("86.7%", "forecast error, intermittent demand", "86.7 percent"),
    ],
    "08": [
        ("9.28 M", "funding gap in the severe scenario", "gap of 9.3 million"),
        ("4.15 M", "with all three levers", "to 4.2 million"),
        ("Payables", "the single lever that helps most", "stretching payables"),
    ],
}
for _pid, _p in PROJECTS.items():
    for _sc in _p["scenes"]:
        if _sc["kind"] == "benefit":
            _sc["tiles"] = [(v, c) for v, c, _a in BENEFIT_TILES[_pid]]
            _sc["tile_at"] = [a for _v, _c, a in BENEFIT_TILES[_pid]]
