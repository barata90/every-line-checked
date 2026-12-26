-- How much money could be lost? One row for each funding request with an open repeated line, and three amounts.
-- repeated:     every repeated line was a mistake.                          The highest answer.
-- above_month:  only the part above the agreed cost of that month counts.    Without an agreed monthly cost the whole line counts.
-- above_year:   only the part above the agreed cost of the whole year counts. The lowest answer.
create or replace table open_requests as
with bill as (                                                              -- one bill date of one supplier
    select request, supplier, billed, delivered, count(*) as lines, sum(paid) as repeated, any_value(paid_for_period) as paid_for_period,
           any_value(per_month) as per_month, any_value(months_per_bill) as months_per_bill, any_value(rhythm) as rhythm
    from t_paid_twice where status = 'open' group by 1, 2, 3, 4
), part as (
    select request, sum(lines) as lines, sum(repeated) as repeated, arg_max(rhythm, repeated) as rhythm,                    -- the rhythm of the largest bill
           sum(case when per_month > 0 and months_per_bill is not null then least(repeated, greatest(0, paid_for_period - per_month * months_per_bill)) else repeated end) as above_month
    from bill group by 1
), paid_months as (                                                         -- calendar months for which something was paid
    select request, count(*) as months_paid from (
        select l.request, date_trunc('month', coalesce(l.billed, l.delivered)) as m from lines l join part using (request) group by 1, 2 having sum(l.paid) > 0) group by 1
), whole as (
    select p.*, a.supplier, a.customer, a.state, a.year, a.agreed, a.per_month, a.months, t.paid, coalesce(m.months_paid, 0) as months_paid,
           least(p.repeated, greatest(0, t.paid - a.agreed)) as above_year
    from part p join agreements a using (request) join request_totals t using (request) left join paid_months m using (request)
)
select *, greatest(0, months - months_paid) as empty_months,
    case when paid > agreed * 1.001 then 'More was paid than agreed for the whole year'
         when rhythm = 'monthly' and per_month > 0 and months > months_paid and above_month <= (months - months_paid) * per_month * 1.02 then 'Another month was never paid'
         when per_month > 0 and above_month > 0 and rhythm in ('monthly', 'quarterly', 'semi-annually', 'annually', 'every two months', 'twice a month', 'weekly', 'every two weeks') then 'The month is above the agreement, the year is not'
         else 'The bill is not for a month' end as pattern
from whole;
