# Data quality report: 01-sdl-risk

**Status:** PASS  
**Checks:** 69  **Errors:** 0  **Warnings:** 0

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_calendar | primary_key_unique | primary key unique and complete |
| pass | dim_country_risk | primary_key_unique | primary key unique and complete |
| pass | dim_country_risk | not_null | no nulls |
| pass | dim_country_risk | allowed_values | risk_tier uses allowed values |
| pass | dim_category_risk | primary_key_unique | primary key unique and complete |
| pass | dim_category_risk | not_null | no nulls |
| pass | dim_category_risk | allowed_values | risk_tier uses allowed values |
| pass | supplier | primary_key_unique | primary key unique and complete |
| pass | supplier | not_null | no nulls |
| pass | supplier | foreign_key_valid | country_code fully resolves |
| pass | supplier | foreign_key_valid | category_code fully resolves |
| pass | supplier | allowed_values | criticality_tier uses allowed values |
| pass | supplier | allowed_values | status uses allowed values |
| pass | supplier_location | primary_key_unique | primary key unique and complete |
| pass | supplier_location | not_null | no nulls |
| pass | supplier_location | foreign_key_valid | supplier_id fully resolves |
| pass | supplier_location | foreign_key_valid | country_code fully resolves |
| pass | supplier_location | allowed_values | location_type uses allowed values |
| pass | due_diligence_assessment | primary_key_unique | primary key unique and complete |
| pass | due_diligence_assessment | not_null | no nulls |
| pass | due_diligence_assessment | foreign_key_valid | supplier_id fully resolves |
| pass | due_diligence_assessment | chronological_order | completed_date <= expiry_date |
| pass | due_diligence_assessment | allowed_values | outcome uses allowed values |
| pass | due_diligence_assessment | allowed_values | risk_rating uses allowed values |
| pass | audit_event | primary_key_unique | primary key unique and complete |
| pass | audit_event | not_null | no nulls |
| pass | audit_event | foreign_key_valid | supplier_id fully resolves |
| pass | audit_event | allowed_values | audit_type uses allowed values |
| pass | audit_event | allowed_values | outcome uses allowed values |
| pass | compliance_finding | primary_key_unique | primary key unique and complete |
| pass | compliance_finding | not_null | no nulls |
| pass | compliance_finding | foreign_key_valid | supplier_id fully resolves |
| pass | compliance_finding | foreign_key_valid | audit_id fully resolves |
| pass | compliance_finding | chronological_order | identified_date <= due_date |
| pass | compliance_finding | chronological_order | identified_date <= closed_date |
| pass | compliance_finding | allowed_values | severity uses allowed values |
| pass | compliance_finding | allowed_values | source uses allowed values |
| pass | corrective_action | primary_key_unique | primary key unique and complete |
| pass | corrective_action | not_null | no nulls |
| pass | corrective_action | foreign_key_valid | finding_id fully resolves |
| pass | corrective_action | chronological_order | opened_date <= due_date |
| pass | corrective_action | chronological_order | opened_date <= closed_date |
| pass | purchase_order | primary_key_unique | primary key unique and complete |
| pass | purchase_order | not_null | no nulls |
| pass | purchase_order | foreign_key_valid | supplier_id fully resolves |
| pass | purchase_order | valid_range | amount_usd within [0.01, None] |
| pass | purchase_order | chronological_order | order_date <= due_date |
| pass | purchase_order | chronological_order | order_date <= delivered_date |
| pass | supplier_performance | primary_key_unique | primary key unique and complete |
| pass | supplier_performance | not_null | no nulls |
| pass | supplier_performance | foreign_key_valid | supplier_id fully resolves |
| pass | supplier_performance | valid_range | spend_usd within [0, None] |
| pass | supplier_performance | valid_range | po_count within [0, None] |
| pass | supplier_performance | valid_range | otd_pct within [0, 100] |
| pass | supplier_performance | valid_range | reject_rate within [0, 1] |
| pass | risk_assessment | primary_key_unique | primary key unique and complete |
| pass | risk_assessment | not_null | no nulls |
| pass | risk_assessment | foreign_key_valid | supplier_id fully resolves |
| pass | risk_assessment | valid_range | score within [0, 100] |
| pass | risk_assessment | valid_range | history_months within [0, 12] |
| pass | risk_assessment | allowed_values | band uses allowed values |
| pass | risk_assessment | allowed_values | band_raw uses allowed values |
| pass | risk_reason | primary_key_unique | primary key unique and complete |
| pass | risk_reason | not_null | no nulls |
| pass | supplier_performance | reconciliation | monthly spend vs purchase orders reconciles |
| pass | supplier_performance | reconciliation | supplier-month spend equals purchase orders |
| pass | risk_assessment | reconciliation | contributions plus override equal score |
| pass | compliance_finding | finding_has_action | every finding has a corrective action |
| pass | compliance_finding | finding_matches_audit | audit-sourced findings match their audit |
