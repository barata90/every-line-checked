-- name: Same invoice twice
-- question: Does an invoice number of a supplier come back with the same amount?
-- auditors call it: duplicate invoice
-- needs: supplier, number, amount
-- rule: Same supplier, same invoice number and same amount as an earlier line.
-- limit: A second copy with another amount is not found.
-- ask for: Both papers. If it is one invoice, ask for the money back.
-- strength: strong
select l.line, 'Same supplier, number and amount as line ' || first_value(l.line) over (same order by l.line) as because, l.amount
from lines l where l.supplier is not null and l.number is not null and l.amount > 0
window same as (partition by l.supplier, l.number, l.amount)
qualify row_number() over (same order by l.line) > 1
