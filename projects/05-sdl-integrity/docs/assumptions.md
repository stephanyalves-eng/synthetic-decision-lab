# SDL Integrity: assumptions

_Synthetic data. Every parameter below is an assumption of the synthetic world, chosen to make the
detection problem realistic in shape (rare positives, benign look-alikes, policy and money schemes),
not calibrated to any real organization or published fraud statistic._

## World

- One company, one currency (CU), 2024 and 2025, eight spend categories, six departments, a
  four-level delegation of authority (10,000, 50,000, 250,000 CU, unlimited).
- Supplier activity is log-normal: a few suppliers receive most orders. 10% of suppliers are
  onboarded inside the window.
- Purchase orders follow a mild year-end seasonality. Amounts are log-normal by category.
- Each PO has one receipt (two for 8%); 4% close short. Each receipt is billed in one or more
  invoices after it; 2.5 invoices per PO on average.
- Non-PO invoices: rent (fixed monthly amount), utilities (monthly, varying amount), and the non-PO
  share of services.
- AP posts invoices a few days after the supplier's date, in office hours, except a quarter of the
  postings in the last three days of each month, which can fall on a weekend (close).
- Payment runs every second Friday; an invoice is paid in the first run on or after three days
  before its due date. Invoices due after the window stay unpaid.

## Benign look-alikes (deliberate false-positive sources, not labelled)

- 3% of PO invoices carry a legitimate surcharge of 2% to 6%; above 5% and 100 CU they trip R06.
- 2% of service invoices arrive before the service entry sheet; they trip R07.
- 6% of suppliers change bank account once, with an approver; payments in the next 30 days trip R08.
- Month-end weekend postings of non-PO invoices trip R11.
- Fixed monthly rent repeats the same amount (outside the 14-day duplicate window).

## Schemes (ground truth)

See kpi_definitions.md section 6 for the nine classes and their demo counts. About 2% of invoices
are touched by a scheme in the demo draw (the exact figure is reported by the build). Exposure is
the money at risk if nobody looked; policy breaches (split purchases, approval bypass) have none.

## Investigation cases

The synthetic company's legacy process opens 1,200 cases in two years (sample audits and hotline
tips). 15% of cases fall on a document touched by a scheme; a case finds the scheme with probability
0.85. Durations are log-normal (median 14 days).

## Known simplifications

- No taxes, credit notes, currencies, partial payments or payment reversals.
- One approval step per document (no multi-step workflow).
- Account numbers and names are tokens; there is no personal data.
- The schemes are independent of one another and of the investigation process; real schemes adapt
  to the controls they meet.
- Ground truth comes from the same generator that made the data, so detection results show that
  the methods find planted patterns, not that they would work on a real ledger.
