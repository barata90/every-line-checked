-- name: Outside the funding year
-- question: Is the bill dated outside the year that the request pays for?
-- auditors call it: period test
-- risk: A request pays for services of another year.
-- goal: Each request pays for its own year.
-- needs: bill date, funding year
-- rule: The bill date is before 1 July or after 30 June of the funding year.
-- limit: Equipment and installation may be delivered after the year ends. The invoice file does not say which lines have this right.
-- ask for: The delivery date that was approved.
-- false alarms: Most of what it finds is paid for a good reason, so it is not used every month.
-- reviewer codes: 285, 76
create or replace table t_outside_year as
select *, case when paid = 0 then 'stopped' else 'cannot be checked' end as status,
    case when paid = 0 then 'The reviewer paid nothing' else 'The approved delivery date is not in the file' end as because,
    paid as at_stake
from lines where asked > 0 and (billed < make_date(year, 7, 1) or billed > make_date(year + 1, 6, 30));
