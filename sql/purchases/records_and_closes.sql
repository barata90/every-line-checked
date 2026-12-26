-- name: One person records and closes
-- question: Did the person who recorded the invoice also close it as paid?
-- auditors call it: segregation of duties, invoice entry and clearing
-- risk: One person can record an invoice and mark it as settled.
-- goal: Recording and paying are done by different people.
-- needs: accounts that recorded the invoice, accounts that closed it, credit notes
-- rule: One account did both on the same purchase line.
-- limit: The file does not hold the bank payment itself.
-- ask for: The payment run, and the approval of the manual entry.
-- false alarms: An invoice that was set off against a credit note or cancelled.
create or replace table p_records_and_closes as
select *, list_intersect(recorded_by, closed_by)[1] as person,
    case when credits > 0 then 'explained' else 'open' end as status,
    case when credits > 0 then 'Set off against a credit note or a cancelled invoice' else 'No record explains it' end as because
from purchases where len(list_intersect(recorded_by, closed_by)) > 0;
