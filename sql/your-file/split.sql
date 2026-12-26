-- name: One purchase in several parts
-- question: Were several invoices of one day kept below the approval limit?
-- auditors call it: split purchase
-- needs: supplier, day, amount, limit
-- rule: Same supplier, same day and same entity. Each line is below the limit, and together they reach it.
-- limit: Parts on different days are not found.
-- ask for: The order behind the lines, and who chose to split it.
-- strength: strong
select l.line, count(*) over (same) || ' lines of one day add up to ' || printf('%,.2f', sum(l.amount) over (same)::double) as because, l.amount
from lines l, settings s where l.supplier is not null and l.day is not null and l.amount > 0 and l.amount < s.approval_limit
window same as (partition by l.supplier, l.day, l.entity)
qualify count(*) over (same) > 1 and sum(l.amount) over (same) >= any_value(s.approval_limit) over () and max(l.amount) over (same) >= 0.2 * any_value(s.approval_limit) over ()
