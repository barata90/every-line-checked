-- name: Order after the invoice
-- question: Was the order written after the supplier's invoice?
-- auditors call it: retrospective purchase order
-- risk: Money was promised before anybody approved it.
-- goal: Every purchase is approved before the supplier starts.
-- needs: day the order was created, date on the supplier's invoice
-- rule: The invoice is dated 2 to 365 days before the order was created.
-- limit: One day is ignored. More than a year is treated as a typing error and goes to another test.
-- ask for: The first request to the supplier, and who approved it.
-- false alarms: A new order that replaces an older one.
create or replace table p_order_after_invoice as
select *, ordered::date - billed::date as days, 'open' as status, 'No record explains it' as because
from purchases where ordered::date - billed::date between 2 and 365;
