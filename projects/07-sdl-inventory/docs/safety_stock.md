# SDL Inventory: safety stock and order quantity

Synthetic data. Implemented in `src/analytics/policy.py`; checked by `tests/unit/test_inv_analytics.py` and, by simulation, in `reports/evaluation/evaluation_<env>.md`.

## Inputs per position (history only; no ground truth)

- mu: forecast weekly demand (SES, or Croston-SBA for intermittent and lumpy classes; `src/analytics/forecast.py`).
- sigma_e: RMSE of the one-step weekly forecast errors over the last 52 active weeks.
- L and sigma_L: mean and standard deviation of the supplier's order-to-receipt lead time, in weeks, from the last 52 weeks of received orders (all received orders if fewer than 8, configured defaults if none).
- beta: fill-rate target of the position's service policy (Critical 99%, Standard 97%, Low priority 94%).

## Formulas

1. Demand during the lead time has standard deviation `sigma_LT = sqrt( L * sigma_e^2 + mu^2 * sigma_L^2 )`. The second term is the lead-time variance term: a variable lead time adds uncertainty even when weekly demand is steady.
2. Order quantity `Q`: `EOQ = sqrt( 2 * D * S / (c * h) )` with D = 52 * mu, S the supplier order cost, c the unit cost, h the holding plus capital rate; then `Q = ceil( max(EOQ, MOQ) / pack ) * pack`, so Q is a whole number of packs and at least the MOQ.
3. Safety factor `z` for a fill-rate target: solve `G(z) = (1 - beta) * Q / sigma_LT`, with `G(z) = phi(z) - z * (1 - Phi(z))` the standard normal loss function (bisection). When `(1 - beta) * Q / sigma_LT` is at least `G(0)`, z = 0: the order quantity alone meets the target.
4. Reorder point `s = ceil( mu * L + z * sigma_LT )`; positions with mu below 0.02 units a week are not reordered.

## Limits

The normal approximation is weak for intermittent and lumpy demand; the simulation (negative-binomial daily demand, gamma lead times, short shipments, MOQ and pack lots, lost sales) is the check on service, not the formula. Safety stock is a policy parameter of a scenario, not a validated risk probability.
