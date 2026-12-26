-- name: First digits
-- question: Do the first digits of the amounts look natural?
-- auditors call it: Benford's law
-- needs: amount
-- rule: In many lists of amounts about 30% begin with a 1, and fewer than 5% begin with a 9. Compare this file with that.
-- limit: It needs at least 500 amounts of very different sizes. It says something about the list, and nothing about a single line.
-- ask for: The amounts that begin with the digits that are too frequent.
-- strength: hint
select left(ltrim(replace(amount::varchar, '.', ''), '0'), 1)::int as digit, count(*) as n
from lines where amount >= 1 group by 1 order by 1
