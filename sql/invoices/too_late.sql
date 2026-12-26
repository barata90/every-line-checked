-- name: Paid after the last day
-- question: Did the invoice arrive after the last day for invoices?
-- auditors call it: cut-off
-- risk: Late invoices are paid although the rules close the request.
-- goal: Only invoices that arrive in time are paid.
-- needs: day received, last day for invoices, amount paid
-- rule: Received after the last day.
-- limit: The file holds the last day as it stands today, so an extension that was granted and later removed is not seen.
-- ask for: The letter that extends the deadline.
-- false alarms: In April 2020 the regulator gave 120 more days to every request that closed between 11 March and 28 October 2020.
-- reviewer codes: 80, 12
create or replace table t_too_late as
select *,
    case when paid = 0 then 'stopped'
         when last_day between date '2020-03-11' and date '2020-10-28' and received <= last_day + 120 then 'explained'
         else 'open' end as status,
    case when paid = 0 then 'The reviewer paid nothing'
         when last_day between date '2020-03-11' and date '2020-10-28' and received <= last_day + 120 then 'Deadline extended by the regulator, order DA 20-364'
         else 'No record explains it' end as because,
    paid as at_stake
from lines where received > last_day and asked > 0;
