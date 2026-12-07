# SDL Flow bottleneck evaluation (demo)

Synthetic data. The reference is the hidden structural bottleneck (highest nominal station load per line); it is used only to score the rules, never as an input.

Chance level for picking one of five stations: 20%.

| Rule | Whole-window hit rate (3 lines) | Monthly hit rate (36 line-months) |
|---|---|---|
| Highest utilization (baseline) | 100% | 100% |
| Blocking-starvation signature | 100% | 97% |

Whole-window picks:

| Line | Reference | Utilization rule | Flow rule |
|---|---|---|---|
| 1 | ASSEMBLE | ASSEMBLE | ASSEMBLE |
| 2 | ASSEMBLE | ASSEMBLE | ASSEMBLE |
| 3 | ASSEMBLE | ASSEMBLE | ASSEMBLE |

Reading: The utilization baseline is at least as accurate as the flow rule here: the busiest station is also the structural bottleneck, so the baseline is not beaten. Flow evidence still shows which stations are held back (blocked) or waiting (starved) because of the bottleneck, which utilization cannot. Small datasets (dev mode) give noisy results. See docs/model_card.md for limits.
