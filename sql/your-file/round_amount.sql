-- name: Round amounts
-- question: Is the amount a full thousand?
-- auditors call it: round number test
-- needs: amount
-- rule: At least 1,000, and a multiple of 1,000.
-- limit: Rents and fees are often round. Look at the kinds of cost that never are.
-- ask for: The bill with its single items.
-- strength: hint
select line, printf('%,.0f', amount::double) || ' is a full thousand' as because, amount
from lines where amount >= 1000 and amount % 1000 = 0
