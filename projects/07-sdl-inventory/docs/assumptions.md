# SDL Inventory: assumptions

Synthetic data; all are assumptions of the synthetic world, not benchmarks.

- Two years of weekly planning data; a week belongs to the month of its Monday; positions are SKUs stocked at one of four warehouses (about 8% of SKUs at two).
- Demand is seasonal by category, grows slowly and is gamma-Poisson per day; 10% of SKUs launch and 4% are discontinued during the history.
- Lost sales are not backordered; the lost margin is the selling price over the standard cost, and no demand is assumed to return.
- The legacy policy is a fixed rule (about 2 weeks of safety stock, 8 weeks of cover per order, noise) refreshed once a year.
- Suppliers have a lead-time mean and dispersion, short shipments and a quoted lead time with noise; part of them degrade late in the history.
- Costs: holding rate by category plus a 10% capital rate; supplier order cost per order; standard cost as the valuation.
- Scenarios: 30 paired replications over 364 days with common random numbers; I4 raises each fill-rate target by 2 points; I5 shortens every lead time by 20% (hypothetical).
- The planning forecast has no seasonality term.
