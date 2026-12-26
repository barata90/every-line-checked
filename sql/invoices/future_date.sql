-- name: Bill from the future
-- question: Is the bill dated after the invoice that asks for it?
-- auditors call it: date validity
-- risk: Money is paid for a service that has not been delivered yet.
-- goal: Only services already delivered are paid.
-- needs: bill date, day received, amount paid
-- rule: The bill date is more than three days after the day the invoice arrived.
-- limit: Three days are allowed because invoices sent at the end of a month often carry the first day of the next.
-- ask for: The bill itself.
-- false alarms: Typing errors in the year, such as 5019.
-- reviewer codes: 32
create or replace table t_future_date as
select *, case when paid = 0 then 'stopped' else 'open' end as status,
    case when paid = 0 then 'The reviewer paid nothing' else 'No record explains it' end as because,
    paid as at_stake
from lines where billed > received + 3 and asked > 0;
