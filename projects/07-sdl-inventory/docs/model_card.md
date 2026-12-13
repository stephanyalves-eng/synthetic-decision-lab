# SDL Inventory: model card

Synthetic data. Models are analytical estimates or simulations; none is a validated risk probability or a real-world result.

## Forecast

Syntetos-Boylan classification (ADI 1.32, CV2 0.49); SES with alpha fitted on the train weeks for smooth and erratic demand; Croston-SBA for intermittent and lumpy demand. Chronological split: train weeks 1 to 78, holdout 79 to 104. Result (demo): holdout WAPE about 31% overall, near 29% for smooth and about 87% for intermittent demand; a fitted method beats last week (40%). No seasonality; weak where demand is sporadic.

## Safety stock and policy

See [safety_stock.md](safety_stock.md). Calibration: the optimized policy targets about 96% fill and the simulation delivers about 98.5%; the normal approximation is conservative for smooth demand and closest to target for irregular classes.

## Scenarios

Daily simulation of 2026 from parameters estimated on history: gamma-Poisson demand with the forecast-error spread, gamma lead times per supplier, short shipments, MOQ and pack lots, lost sales. Paired replications share random draws, so differences between scenarios are paired. Frontier: one fill-rate target for every position.

## Evaluation against planted events

Supplier degradation flags (last 26 weeks above 1.25 times the earlier mean) and obsolescence flags (slow-moving or excess stock) are scored against the generator's labels in `reports/evaluation/evaluation_<env>.md`; slow-moving also holds SKUs that are slow by nature, so its precision is modest.

## Limitations

One seed, one synthetic world. The simulated current policy serves more demand than the history did, so absolute savings are optimistic; the lost-margin assumption makes high service cheap, and order quantities and MOQs, not safety stock, set most of the service. Theoretical and simulated savings differ and are never added.
