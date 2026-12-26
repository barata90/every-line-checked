-- name: Almost the same number
-- question: Is it the same invoice with a slightly different number?
-- auditors call it: near duplicate
-- needs: supplier, number, amount
-- rule: Same supplier and same amount. The numbers are equal once signs, leading zeros and look-alikes (the letter O for a zero, I or L for a one) are left out.
-- limit: Two digits that changed places are not found.
-- ask for: Both papers. Look at the logo, the date and the bank account.
-- strength: strong
with bare as (
    select *, upper(regexp_replace(number, '[^A-Za-z0-9]', '', 'g')) as n from lines where supplier is not null and number is not null and amount > 0
), digits as (                                        -- O next to a digit is a zero, I or L between digits is a one
    select *, regexp_replace(regexp_replace(regexp_replace(n, 'O([0-9])', '0\1', 'g'), '([0-9])O', '\10', 'g'), '([0-9])[IL]([0-9])', '\11\2', 'g') as d from bare
), short as (                                         -- INV00569 and INV569 are the same number
    select *, regexp_replace(d, '(^|[A-Z])0+', '\1', 'g') as plain from digits
)
select line, number || ' looks like ' || first_value(number) over (same order by line) || ' on line ' || first_value(line) over (same order by line) as because, amount
from short
window same as (partition by supplier, plain, amount)
qualify number <> first_value(number) over (same order by line)
