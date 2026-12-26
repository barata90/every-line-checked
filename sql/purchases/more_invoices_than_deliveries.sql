-- name: More invoices than deliveries
-- question: Are there more invoices than deliveries on the same line?
-- auditors call it: three-way match, quantity
-- risk: One delivery is paid twice.
-- goal: Each delivery is paid once.
-- needs: deliveries, invoices, payments
-- rule: The line has at least one delivery, more invoices than deliveries, and was paid.
-- limit: The file counts invoices. It does not hold the quantity on each of them.
-- ask for: The invoices of the line next to its delivery notes.
-- false alarms: One delivery that the supplier billed in two parts.
create or replace table p_more_invoices_than_deliveries as
select *, 'open' as status, 'No record explains it' as because
from purchases where needs_delivery and deliveries > 0 and invoices > deliveries and payments > 0;
