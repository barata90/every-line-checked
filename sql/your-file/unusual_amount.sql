-- name: Unusual amount for this supplier
-- question: Is one invoice far larger than the others of the same supplier?
-- auditors call it: outlier
-- needs: supplier, amount
-- rule: More than ten times the middle amount of that supplier, if it has at least five lines.
-- limit: A supplier with few lines is not checked.
-- ask for: The order, and whether a decimal point is in the wrong place.
-- strength: weak
select line, printf('%,.1f', (amount / median(amount) over (partition by supplier))::double) || ' times the middle amount of this supplier' as because, amount
from lines where supplier is not null and amount > 0
qualify count(*) over (partition by supplier) >= 5 and amount > 10 * median(amount) over (partition by supplier)
