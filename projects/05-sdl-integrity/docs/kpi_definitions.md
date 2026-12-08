# SDL Integrity: definitions, alert taxonomy and evaluation rules

_Synthetic data for portfolio demonstration. Nothing here describes a real organization._

Written before the generator (M1, 2026-12-08). The SQL in `sql/`, the Python reference in
`src/analytics/kpis.py`, the DAX in `powerbi/dax/measures.dax` and the tests follow this file. When
they disagree, this file is corrected first and the change is recorded in DECISIONS.md.

## 1. Wording: suspicion is not fraud

- An **alert** is a rule or model output that says a document deserves a look. It is a suspicion,
  never a finding. Reports say "alert", "flagged", "suspicious", "exception"; they never say an alert
  "is fraud" or "was fraud".
- The generator plants **injected anomaly schemes** (duplicates, overbilling, bank diversion and
  others, section 6). They are the ground truth used to score the detection, and they live only in
  `data/ground_truth`. They are labels of a synthetic world, not regulatory or legal findings.
- The synthetic company's **investigation cases** (raw table `investigation_case`) have outcomes
  `no_issue`, `error_corrected`, `recovery_requested` and `referred`. "Referred" means sent to a
  further review; nothing in the data says what that review concluded.
- A model score is a ranking, not a probability of fraud.

## 2. Scope, units and time attribution

- Window: 2024-01-01 to 2025-12-31 (24 months). Money in CU (generic currency unit), two decimals.
- Each fact is attributed to one month:

| Fact | Month from |
|---|---|
| Invoice | `posted_ts` (AP posting), not the supplier's invoice date |
| Purchase order | `po_date` |
| Payment | `payment_date` |
| Alert | `alert_date`: posting date (invoice rules), PO date (PO rules), payment date (payment rules) |
| Investigation case | opened: `opened_date`; resolution time: `closed_date` |

- Selections: a month, a year or the whole window, optionally a spend category, a department (POs
  and their invoices) or a supplier. Every aggregate is a count, a sum or a ratio of sums over the
  rows of the selection (never an average of ratios).

## 3. Process rules (causal order of the synthetic company)

1. A requester raises a **purchase order** (PO). Its required approval level is the smallest level
   whose `max_amount` covers the PO amount (levels 1 to 4: 10,000, 50,000, 250,000 CU, no limit).
2. An approver with at least that level approves it before release (`approval` table). An employee
   who is not an approver has level 0.
3. The supplier delivers; each delivery is a **goods receipt** (for services: a service entry sheet,
   same table). A PO has one or two receipts; a few close short (70% to 95% received).
4. The supplier bills each receipt in one or more **invoices** after the receipt date. A small share
   of legitimate invoices carry a 2% to 6% surcharge, and a few service invoices arrive before the
   entry sheet (both legitimate; both can trip the matching rules).
5. Non-PO invoices (rent, utilities, part of services) need an approver with the level of their amount.
6. AP posts the invoice (`posted_ts`). Due date = invoice date + the supplier's payment terms.
7. A **payment run** every second Friday pays each supplier's invoices that are due within three days,
   in one payment per supplier, to the supplier's bank account valid on the run date.
8. Vendor master changes (`vendor_change_event`) record bank, address, contact and payment-term
   changes with who made and who approved them.

Rules 1 to 7 are applied before any noise or anomaly (INTG-04): amounts, dates and links of the
normal process agree by construction, and the contracts check it (section 9).

### Three-way match (per PO invoice, as of its posting date)

- `cum_invoiced` = amount of this invoice plus every earlier-posted invoice on the same PO
  (order: `posted_ts`, then `invoice_id`).
- `received_asof` = receipts on the PO with `receipt_date` on or before the posting date.
- `excess` = `cum_invoiced - received_asof`.
- `match_status`:
  - `no_po`: the invoice has no PO;
  - `no_receipt`: `received_asof = 0`;
  - `price_variance`: `excess > price_tolerance x received_asof` and `excess >= 100 CU`
    (`price_tolerance` = 5%);
  - `matched`: otherwise.

## 4. Alert taxonomy (rule IDs)

Every alert row carries its `rule_id`; every rule is listed here, in `config.yaml`
(`detection.rules`) and in `sql/30_alerts.sql`. Severity weights: high 3, medium 2, low 1.

| Rule | Code | Level | Severity | Fires when |
|---|---|---|---|---|
| R01 | DUP-EXACT | invoice | high | An earlier-posted invoice of the same supplier has the same normalized number (upper case, letters and digits only), the same amount and the same invoice date |
| R02 | DUP-NEAR | invoice | medium | Not R01, and an earlier-posted invoice of the same supplier has the same amount and an invoice date at most 14 days apart, with a different normalized number |
| R03 | SPLIT-PO | PO | medium | The PO amount is in [70%, 100%) of a level limit L (levels 1 to 3), and another PO of the same requester and supplier, dated at most 7 days apart, is in the same band |
| R04 | APPR-LIMIT | PO | high | The approver's level is below the PO's required level |
| R05 | SELF-APPR | PO | high | The approver is the requester |
| R06 | PRICE-VAR | invoice | medium | `match_status = price_variance` |
| R07 | NO-RECEIPT | invoice | medium | `match_status = no_receipt` |
| R08 | BANK-CHANGE | payment | high | The paid bank account became valid for the supplier at most 30 days before the payment and the supplier had an earlier account |
| R09 | SHARED-BANK | payment | high | The paid account number also belongs to another supplier or to an employee's payroll account |
| R10 | NEW-VENDOR | invoice | low | Non-PO invoice posted less than 90 days after the supplier's onboarding |
| R11 | OFF-HOURS | invoice | low | Non-PO invoice posted at 20:00 or later, before 06:00, or on a Saturday or Sunday |
| R12 | BELOW-LIMIT | invoice | low | Non-PO invoice with amount in [90%, 100%) of the level 1 limit (9,000 to 9,999.99 CU) |

- An **alert** is one row per (rule, document). Invoice-level rules raise on the invoice, PO-level
  rules on the PO, payment-level rules on the payment.
- An invoice **inherits** the alerts of its PO and of its payment (`invoice_rule_hit`: one row per
  invoice and rule). The invoice's **rule score** is the sum of the severity weights of its distinct
  rules; its **risk tier** is high if any hit is high, medium if any is medium, else low, and none
  without hits.
- Alerts use only information available at their date: invoice rules look at earlier postings and
  receipts up to the posting date; payment rules look at the vendor master as of the payment date.
  (Payment rules reach an invoice later than its posting; section 7 explains how evaluation handles it.)

## 5. KPIs

| Key | KPI | Formula | Grain |
|---|---|---|---|
| `invoice_count` | Invoices | count of invoices | invoice |
| `invoice_value` | Invoice Value | sum of invoice amount | invoice |
| `alert_count` | Alerts | count of alert rows | alert |
| `duplicate_invoice_alerts` | Duplicate Invoice Alerts | alerts with rule R01 or R02 | alert |
| `alerted_invoice_count` | Alerted Invoices | invoices with at least one rule hit (own, PO or payment) | invoice |
| `alerted_invoice_value` | Alerted Invoice Value | sum of amount of alerted invoices | invoice |
| `alert_rate` | Alert Rate | Alerted Invoices / Invoices | invoice |
| `unmatched_invoice_value` | Unmatched Invoice Value | sum of amount, `match_status` in (price_variance, no_receipt) | invoice |
| `unmatched_invoice_rate` | Unmatched Invoice Rate | Unmatched Invoice Value / value of PO invoices | invoice |
| `po_count` | Purchase Orders | count of POs | PO |
| `policy_exception_rate` | Policy Exception Rate | POs with an R03, R04 or R05 alert / POs | PO |
| `payment_value` | Payment Value | sum of payment amount | payment |
| `high_risk_payment_exposure` | High-Risk Payment Exposure | sum of amount of payments whose own alerts or whose invoices' hits include a high-severity rule | payment |
| `cases_opened` | Cases Opened | cases with `opened_date` in the selection | case |
| `exception_resolution_time` | Exception Resolution Time | mean of (`closed_date - opened_date`) in days over cases closed in the selection | case |
| `investigation_backlog` | Investigation Backlog | cases opened on or before the last day of the selection and not closed by then | case |
| `case_finding_rate` | Case Finding Rate | closed cases with outcome other than `no_issue` / closed cases | case |
| `model_precision` | Model Precision | TP / (TP + FP) | method x split |
| `model_recall` | Model Recall | TP / (TP + FN) | method x split |
| `false_positive_rate` | False Positive Rate | FP / (FP + TN) | method x split |
| `exposure_capture` | Exposure Capture | injected exposure on flagged invoices / all injected exposure | method x split |

- Ratios are NaN (blank in Power BI) when the denominator is 0.
- Model KPIs are read from the evaluation table (section 7) for one method and one split; with no
  method selected they are NaN. They are the only KPIs that use ground truth, and they use it as
  aggregate counts only.
- High-Risk Payment Exposure counts each payment once, whatever the number of hits.
- The backlog for a month is at its last day; for a year, at 31 December; for the whole window,
  at 2025-12-31.

## 6. Injected anomaly schemes (ground truth)

Counts are demo counts and scale with the mode (minimum 2). Each scheme has a `scheme_id`; every
touched document is listed in `gt_document_label` with its class; `gt_scheme` holds one row per
scheme with its exposure (the money at risk if nobody looked).

| Class | What is planted | Touches | Exposure |
|---|---|---|---|
| duplicate_exact | A paid or open invoice posted again 1 to 25 days later: same number, amount and date | the copy | copy amount |
| duplicate_near | A copy with an altered number (suffix, transposed digits, dropped prefix) and the date moved 0 to 7 days | the copy | copy amount |
| split_purchase | One need just above a level limit raised as 2 to 4 POs of 80% to 99% of the limit, same requester and supplier, within 5 days | the POs, their receipts and invoices | 0 (policy breach; money is delivered) |
| approval_bypass | A PO approved by an approver below the required level, or by the requester (40%) | the PO and its invoices | 0 (policy breach) |
| overbilling | An invoice inflated 8% to 30% above what was received | the invoice | the inflation |
| billing_without_receipt | An extra invoice on a PO for goods or services never received | the invoice | its amount |
| bank_diversion | The supplier's bank account changed 1 to 10 days before a payment run by an AP user, without an approver, and changed back 5 to 30 days later | the change events, the payment, its invoices | payment amount |
| ghost_vendor | A supplier onboarded in the window with only non-PO invoices (5 to 20, 4,000 to 9,500 CU); half of them use an employee's payroll account | the supplier, its invoices and payments | invoice amounts |
| off_hours_posting | A non-PO invoice for 90% to 99.5% of the level 1 limit posted at night or on a weekend | the invoice | its amount |

An invoice is **labelled** (y = 1) when it is touched by a scheme directly, through its PO or through
its payment. Benign look-alikes are generated on purpose and are not labelled: monthly rent of a fixed
amount, approved bank changes, month-end weekend postings, small surcharges, service invoices before
the entry sheet, partial and short receipts.

## 7. Detection evaluation (INTG-16)

- **Unit:** the invoice. **Label:** section 6. Ground truth enters only the evaluation functions
  (`assert_no_label_leakage` guards the model features, INTG-17).
- **Split by posting date:** train 2024-01-01 to 2024-12-31, validation 2025-01-01 to 2025-06-30,
  test 2025-07-01 to 2025-12-31. No shuffling.
- **Methods:** `rules_any` (any rule hit), `rules_high` (a high-severity hit), `iforest` (Isolation
  Forest score above the threshold), `combined` (rules_any or iforest), and two baselines:
  `random` (the same number of invoices as rules_any, drawn at random with a fixed stream) and
  `top_amount` (the same number of the largest invoices).
- **Isolation Forest:** fitted on training invoices only, without labels; the threshold is set on
  validation so that the model flags as many validation invoices as `rules_any` does (equal alert
  budget), then applied unchanged to test.
- **Metrics per method and split:** TP, FP, TN, FN; precision, recall, false positive rate, F1;
  exposure capture; average precision (area under the precision-recall curve, for scored methods);
  recall by anomaly class. Prevalence is reported next to precision, because with about 2% positives
  a precision of 10% is five times better than chance.
- **Rule hits that arrive after posting** (payment rules) count for the invoice in evaluation: the
  question is whether the system flags the invoice before the money leaves or at the latest when it
  leaves. The Isolation Forest sees only the invoice at posting.

### Triage scenarios (INTG-14)

Investigation queues over the test months, 200 paired replications (common random numbers: the same
weekly capacity draws and find draws in every scenario). Weekly capacity is Poisson with mean 60; an
investigated scheme invoice is found with probability 0.9; an alert not worked within 8 weeks
expires. A rule alert joins the queue on its alert date (posting, or payment when only payment rules
hit); a model alert on posting.

| Scenario | Queue | Order | Capacity |
|---|---|---|---|
| T1 (baseline) | rules_any | rule score, then amount | 1x |
| T2 | iforest | anomaly score | 1x |
| T3 | combined | expected exposure: the best validation exposure yield among the invoice's rules and the model, times the amount | 1x |
| T4 | combined | as T3 | 1.5x |
| T5 | rules_any | as T1 | 1.5x |

T5 separates the effect of more capacity from the effect of adding the model (T4 against T5).
Exposure yield of a source = injected exposure on the validation invoices it flags / their amount
(`rule_precision`). A first version ordered T3 by precision x amount; it pushed the policy schemes
(precision 100%, exposure zero) to the top and was corrected (DECISIONS.md).

## 8. Investigation cases

- Opened by sample audits and hotline tips of the synthetic company, independent of the rules here.
- `exception_resolution_time` uses closed cases only; open cases count in the backlog.
- Case outcomes are facts of the synthetic company; they are never a model feature (they are close
  to labels).

## 9. Reconciliation identities (checked by the contracts)

1. Every PO invoice's supplier is the PO's supplier.
2. Normal process: an invoice is dated on or after the PO date; a receipt on or after the PO date.
3. A payment's amount equals the sum of the invoices it pays (to the cent); all are of its supplier.
4. A paid invoice's payment date is on or after its posting date.
5. A payment's bank account belongs to its supplier and is valid on the payment date.
6. Each supplier has exactly one valid bank account on any day of the window after onboarding.
7. Approvals of POs precede the PO release; an approval's document exists.
8. Case `closed_date >= opened_date`; open cases have no outcome.
9. Ground-truth documents exist in the raw tables; no raw table has a label column.
10. Curated: `invoice_match` has one row per invoice and its amounts sum to the raw invoices;
    alert counts per rule equal an independent pandas rebuild (tests).

## 10. Worked examples (unit-test fixtures)

**Three-way match.** PO 1 (1,000 CU) has a receipt of 1,000 on 10 March. Invoice A (600) posted
12 March: cum 600, received 1,000, matched. Invoice B (460) posted 15 March: cum 1,060, excess 60,
5% x 1,000 = 50 < 60 but 60 < 100 CU, so matched. Invoice C (200) posted 16 March: cum 1,260,
excess 260 >= 100 and > 50: price_variance. An invoice on PO 2 posted before its first receipt: no_receipt.

**Split purchase.** Requester 7 raises POs of 9,200 and 9,500 CU to supplier 3 on 4 and 8 March:
both in [7,000, 10,000), 4 days apart, so both get R03. A third PO of 6,500 the same week is below
the band and does not.

**Rates.** Ten invoices, three alerted (values 100, 200, 300 of a total 2,000): Alert Rate 0.3,
Alerted Invoice Value 600. Model counts TP 2, FP 3, FN 2, TN 93: precision 0.4, recall 0.5,
false positive rate 3/96 = 0.03125.
