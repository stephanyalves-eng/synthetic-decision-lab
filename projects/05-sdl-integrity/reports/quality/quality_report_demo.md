# Data quality report: unnamed

**Status:** PASS  
**Checks:** 109  **Errors:** 0  **Warnings:** 0

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_period | primary_key_unique | primary key unique and complete |
| pass | dim_period | not_null | no nulls |
| pass | dim_period | valid_range | month within [1, 12] |
| pass | dim_period | valid_range | quarter within [1, 4] |
| pass | dim_period | chronological_order | period_start <= period_end |
| pass | dim_category | primary_key_unique | primary key unique and complete |
| pass | dim_category | not_null | no nulls |
| pass | dim_category | foreign_key_valid | department_id fully resolves |
| pass | dim_category | valid_range | po_share within [0.0, 1.0] |
| pass | dim_category | allowed_values | recurring uses allowed values |
| pass | dim_department | primary_key_unique | primary key unique and complete |
| pass | dim_department | not_null | no nulls |
| pass | dim_employee | primary_key_unique | primary key unique and complete |
| pass | dim_employee | not_null | no nulls |
| pass | dim_employee | foreign_key_valid | department_id fully resolves |
| pass | dim_employee | valid_range | approval_level within [0, 4] |
| pass | dim_employee | allowed_values | role uses allowed values |
| pass | dim_supplier | primary_key_unique | primary key unique and complete |
| pass | dim_supplier | not_null | no nulls |
| pass | dim_supplier | foreign_key_valid | category_id fully resolves |
| pass | dim_supplier | allowed_values | payment_terms_days uses allowed values |
| pass | vendor_bank_account | primary_key_unique | primary key unique and complete |
| pass | vendor_bank_account | not_null | no nulls |
| pass | vendor_bank_account | foreign_key_valid | supplier_id fully resolves |
| pass | vendor_bank_account | chronological_order | valid_from <= valid_to |
| pass | vendor_change_event | primary_key_unique | primary key unique and complete |
| pass | vendor_change_event | not_null | no nulls |
| pass | vendor_change_event | foreign_key_valid | supplier_id fully resolves |
| pass | vendor_change_event | foreign_key_valid | changed_by fully resolves |
| pass | vendor_change_event | foreign_key_valid | approved_by fully resolves |
| pass | vendor_change_event | foreign_key_valid | new_bank_account_id fully resolves |
| pass | vendor_change_event | allowed_values | change_type uses allowed values |
| pass | purchase_order | primary_key_unique | primary key unique and complete |
| pass | purchase_order | not_null | no nulls |
| pass | purchase_order | foreign_key_valid | supplier_id fully resolves |
| pass | purchase_order | foreign_key_valid | requester_id fully resolves |
| pass | purchase_order | foreign_key_valid | buyer_id fully resolves |
| pass | purchase_order | foreign_key_valid | department_id fully resolves |
| pass | purchase_order | foreign_key_valid | category_id fully resolves |
| pass | purchase_order | valid_range | po_amount within [0.01, None] |
| pass | approval | primary_key_unique | primary key unique and complete |
| pass | approval | not_null | no nulls |
| pass | approval | foreign_key_valid | approver_id fully resolves |
| pass | approval | allowed_values | document_type uses allowed values |
| pass | goods_receipt | primary_key_unique | primary key unique and complete |
| pass | goods_receipt | not_null | no nulls |
| pass | goods_receipt | foreign_key_valid | po_id fully resolves |
| pass | goods_receipt | valid_range | received_amount within [0.01, None] |
| pass | invoice | primary_key_unique | primary key unique and complete |
| pass | invoice | not_null | no nulls |
| pass | invoice | foreign_key_valid | supplier_id fully resolves |
| pass | invoice | foreign_key_valid | po_id fully resolves |
| pass | invoice | foreign_key_valid | posted_by fully resolves |
| pass | invoice | foreign_key_valid | payment_id fully resolves |
| pass | invoice | valid_range | amount within [0.01, None] |
| pass | invoice | chronological_order | invoice_date <= due_date |
| pass | payment | primary_key_unique | primary key unique and complete |
| pass | payment | not_null | no nulls |
| pass | payment | foreign_key_valid | supplier_id fully resolves |
| pass | payment | foreign_key_valid | bank_account_id fully resolves |
| pass | payment | foreign_key_valid | released_by fully resolves |
| pass | payment | valid_range | amount within [0.01, None] |
| pass | payment | valid_range | invoice_count within [1, None] |
| pass | investigation_case | primary_key_unique | primary key unique and complete |
| pass | investigation_case | not_null | no nulls |
| pass | investigation_case | foreign_key_valid | document_id fully resolves |
| pass | investigation_case | foreign_key_valid | analyst_id fully resolves |
| pass | investigation_case | chronological_order | opened_date <= closed_date |
| pass | investigation_case | allowed_values | document_type uses allowed values |
| pass | investigation_case | allowed_values | source uses allowed values |
| pass | invoice | po_invoice_supplier | every PO invoice is from the PO's supplier |
| pass | invoice | invoice_after_po | every PO invoice is dated on or after its PO |
| pass | goods_receipt | receipt_after_po | every receipt is on or after its PO date |
| pass | invoice | posted_after_invoice_date | every invoice is posted on or after its date |
| pass | invoice | posted_ts_in_window | every posted_ts is inside the window |
| pass | purchase_order | po_date_in_window | every po_date is inside the window |
| pass | payment | payment_date_in_window | every payment_date is inside the window |
| pass | goods_receipt | receipt_date_in_window | every receipt_date is inside the window |
| pass | payment | payment_equals_invoices | every payment equals the sum of its invoices to the cent |
| pass | payment | payment_invoice_count | invoice_count matches the invoices paid |
| pass | payment | payment_one_supplier | every payment pays invoices of its own supplier only |
| pass | payment | paid_after_posting | every invoice is paid on or after its posting date |
| pass | payment | payment_account_valid | every payment goes to an account of its supplier valid on the payment date |
| pass | vendor_bank_account | one_valid_account_per_day | each supplier has exactly one valid account on every day from onboarding |
| pass | vendor_change_event | bank_change_has_account | bank changes and only bank changes point to a new account |
| pass | approval | one_approval_per_document | one approval per PO and per non-PO invoice |
| pass | approval | po_approved_before_release | every PO approval precedes the PO date |
| pass | investigation_case | case_outcome_when_closed | closed cases have an outcome, open cases none |
| pass | gt_document_label | labels_point_to_documents | every labelled document exists in the raw tables |
| pass | gt_document_label | labels_have_schemes | every label belongs to a scheme |
| pass | gt_scheme | scheme_classes | every scheme has a known class |
| pass | gt_scheme | schemes_touch_documents | every scheme touches at least one document |
| pass | raw | no_label_columns_in_raw | no raw table carries a label column |
| pass | purchase_order | volume_target | 80,437 rows against a target of 80,000 (tolerance 5%) |
| pass | invoice | volume_target | 252,129 rows against a target of 250,000 (tolerance 5%) |
| pass | payment | volume_target | 25,916 rows against a target of 25,000 (tolerance 25%) |
| pass | dim_supplier | volume_target | 2,015 rows against a target of 2,000 (tolerance 5%) |
| pass | investigation_case | volume_target | 1,194 rows against a target of 1,200 (tolerance 25%) |
| pass | invoice | labelled_invoice_share | 1.76% of invoices are touched by a scheme (expected 0.5% to 5%) |
| pass | invoice_match | one_row_per_invoice | one row per raw invoice |
| pass | invoice_risk | one_row_per_invoice | one row per raw invoice |
| pass | invoice_features | one_row_per_invoice | one row per raw invoice |
| pass | invoice_match | match_amount_reconciles | amounts sum to the raw invoices to the cent |
| pass | invoice_match | match_status_consistent | no_po exactly for invoices without a PO |
| pass | alert | alerts_follow_taxonomy | every alert has a known rule at the rule's level |
| pass | alert | alerts_point_to_documents | one alert per rule and existing document |
| pass | invoice_risk | risk_counts_hits | rule_count equals the invoice's distinct rule hits |
| pass | payment_risk | payment_risk_reconciles | one row per payment, amounts to the cent |
| pass | invoice_features | features_without_labels_or_alerts | features hold no label, alert or case column |
