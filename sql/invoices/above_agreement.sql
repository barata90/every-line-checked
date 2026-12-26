-- name: Paid above the approval
-- question: Was more paid than is approved today?
-- auditors call it: budget overrun, missing approval
-- risk: Money stays out after its approval was cut or withdrawn.
-- goal: The total paid for a request never exceeds its approved amount.
-- needs: approved amount, total paid, both from the second system
-- rule: Paid in total is more than one dollar above the amount approved today.
-- limit: The file shows today's approval only. It does not say when or why an approval changed.
-- ask for: The decision that changed the approval, and the letter that asks for the money back.
-- false alarms: Money that has been asked back and is on its way.
-- reviewer codes: 1200, 1201, 287
create or replace table t_above_agreement as
select a.request, a.supplier, a.customer, a.state, a.year, a.agreed, a.paid, t.last_line as received,
    'open' as status,
    case when a.agreed < 1 then 'Nothing is approved any more' else 'More paid than approved' end as because,
    a.paid - a.agreed as at_stake
from agreements a left join request_totals t using (request)
where a.paid > a.agreed + 1;
