-- name: Wrong sum
-- question: Is the amount paid higher than cost times discount?
-- auditors call it: recalculation
-- risk: The fund pays more than its share of the bill.
-- goal: The fund pays the approved share of the cost, and no more.
-- needs: cost before discount, discount rate, amount paid
-- rule: The amount asked is more than one dollar above cost times discount.
-- limit: The older system left the discount empty on many lines. Those lines cannot be tested.
-- ask for: The bill, and the discount rate that applied on that day.
-- false alarms: A discount rate that was corrected after the payment.
-- reviewer codes: 48, 355, 232
create or replace table t_cost_times_discount as
select *,
    case when paid <= cost * discount + 1 then 'stopped' else 'open' end as status,
    case when paid = 0 then 'The reviewer paid nothing' when paid <= cost * discount + 1 then 'The reviewer corrected the amount' else 'No record explains it' end as because,
    case when paid > cost * discount + 1 then round(paid - cost * discount, 2) else 0 end as at_stake
from lines where discount is not null and cost > 0 and asked > cost * discount + 1;
