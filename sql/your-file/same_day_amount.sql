-- name: Same day, same amount
-- question: Was the same amount paid to a supplier two times on one day?
-- auditors call it: possible duplicate
-- needs: supplier, day, amount
-- rule: Same supplier, same day and same amount, but another invoice number.
-- limit: Equal services for several places look like this too, so expect false alarms.
-- ask for: What each line pays for.
-- strength: weak
select line, 'Same day and amount as line ' || first_value(line) over (same order by line) as because, amount
from lines where supplier is not null and day is not null and amount > 0
window same as (partition by supplier, day, amount)
qualify row_number() over (same order by line) > 1 and coalesce(number, '') <> coalesce(first_value(number) over (same order by line), '')
