-- name: Impossible date
-- question: Can the date on the supplier's invoice be right?
-- auditors call it: data accuracy
-- risk: Payment terms and discounts are worked out from a wrong date.
-- goal: Dates on invoices are correct when they are recorded.
-- needs: date on the supplier's invoice, day the order was created
-- rule: The invoice is dated more than a year before the order, or after the file was closed.
-- limit: A wrong date that looks possible is not found.
-- ask for: A copy of the invoice.
-- false alarms: Very old invoices that were found again.
create or replace table p_impossible_date as
select *, 'open' as status, 'No record explains it' as because
from purchases where ordered::date - billed::date > 365 or billed > timestamp '2019-01-31';
