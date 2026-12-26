-- name: Paid twice
-- question: Was the same line paid before?
-- auditors call it: duplicate payment
-- risk: The fund pays two times for one month of service.
-- goal: Payments are made once for each service delivered.
-- needs: request, supplier, bill date, amount asked, amount paid, invoice number; the agreement for the explanations
-- rule: Same request, same supplier, same date and same amount as an earlier line that was paid and not taken back.
-- limit: Exactly the same amount. A second line that differs by one cent is not found.
-- ask for: Both invoices, and the supplier's bill for that month.
-- false alarms: Several equal lines on one invoice. Many equal services within the agreed cost. Money that has already come back.
-- reviewer codes: 234
create or replace table t_paid_twice as
with moves as (
    select line, invoice, sender, supplier, customer, request, state, year, rhythm, billed, delivered, received, asked, paid, reasons,
           abs(asked) as amount,
           case when paid > 0 then 1 when paid < 0 then -1 else 0 end as step                 -- a negative line takes a payment back
    from lines where request is not null and asked <> 0
), so_far as (
    select *,
           sum(step) over (same order by line rows between unbounded preceding and 1 preceding) as paid_before,
           sum(step) over (same) as paid_at_the_end,
           lag(invoice) over (same order by line) as earlier_invoice,
           lag(line) over (same order by line) as earlier_line
    from moves
    window same as (partition by request, supplier, billed, delivered, amount)
), repeats as (
    select s.*,
           a.agreed, a.per_month, a.one_time, a.months,
           t.paid - a.paid as came_back,                                                       -- invoices say more than the second system
           p.paid as paid_for_period,
           t.paid as paid_for_request,
           sum(case when s.paid > 0 then s.paid else 0 end) over (partition by s.request order by s.line) as running,
           case s.rhythm when 'monthly' then 1 when 'twice a month' then 1 when 'weekly' then 1 when 'every two weeks' then 1
                         when 'every two months' then 2 when 'quarterly' then 3 when 'semi-annually' then 6 when 'annually' then 12 end as months_per_bill
    from so_far s
    left join agreements a using (request)
    left join request_totals t using (request)
    left join period_totals p on p.request = s.request and p.supplier = s.supplier and p.billed is not distinct from s.billed and p.delivered is not distinct from s.delivered
    where s.paid_before > 0 and s.asked > 0
)
select *,
    case when paid = 0 then 'stopped'
         when explained_by = 'The money came back' then 'returned'
         when explained_by is not null then 'explained'
         when agreed is null then 'cannot be checked'
         else 'open' end as status,
    case when paid = 0 then 'The reviewer paid nothing' else coalesce(explained_by, case when agreed is null then 'No agreement on file' else 'No record explains it' end) end as because,
    paid as at_stake
from (
    -- The explanations are worked out for refused lines too, as if they had been paid. That is how they are tested in audit/score.py.
    select *,
        case when paid > 0 and (paid_at_the_end <= 1 or running <= came_back + 0.01) then 'The money came back'
             when invoice = earlier_invoice then 'Several equal lines on one invoice'
             when per_month > 0 and with_it <= per_month * months_per_bill * 1.02 then 'Within the agreed cost of that period'
             when per_month > 0 and asked > per_month * coalesce(months_per_bill, 1) * 1.02 and request_with_it <= (per_month * months + one_time) * 1.001 then 'Each line covers several months of the agreed year'
             when per_month = 0 and one_time > 0 and request_with_it <= one_time * 1.001 then 'Within the agreed one-time cost' end as explained_by
    from (select *, paid_for_period + case when paid = 0 then asked else 0 end as with_it, paid_for_request + case when paid = 0 then asked else 0 end as request_with_it from repeats)
);
