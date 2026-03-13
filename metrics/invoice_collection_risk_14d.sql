SELECT SUM(invoice_amount) AS invoice_collection_risk_14d
FROM finance.invoices
WHERE payment_status != 'paid'
  AND due_date <= CURRENT_DATE + 14;
