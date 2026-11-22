# Data Governance: Synthetic Data Policy

1. **All data is synthetic.** No real company, supplier, customer, employee or financial record is used. Names produced by Faker are fictional; any resemblance to real entities is coincidental.
2. **Labelling.** Every dataset ships a `provenance.json` containing the synthetic notice, seed, mode, dataset version, config fingerprint and per-table row counts and SHA-256. Dashboards must show the notice from `sdl.reporting_utils.SYNTHETIC_BANNER`.
3. **Three kinds of numbers, never mixed:** synthetic facts (generated observations), analytical estimates (model outputs), scenarios (hypothetical interventions). Use `DataOrigin` / `tag_origin`.
4. **Ground truth** (anomaly, risk and fraud labels) is stored apart from model inputs and is never a feature.
5. **Claims.** Synthetic risk labels are not regulatory findings. Suspicious items are not confirmed fraud. Simulation probabilities are not externally validated risk probabilities. No result may be presented as an outcome achieved at a real company.
6. **Reproducibility.** Same config + seed => identical content. Seeds are recorded in project `config.yaml`.
7. **Secrets and personal data.** None are required. `.env` is git-ignored; `.env.example` holds placeholders only.
8. **Storage.** Generated data is git-ignored; regenerate from code.
