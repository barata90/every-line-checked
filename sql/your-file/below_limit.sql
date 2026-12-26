-- name: Just below the approval limit
-- question: Do amounts crowd together just below the limit?
-- auditors call it: threshold avoidance
-- needs: amount, limit
-- rule: At most 5% below the limit. Compare with the lines that are at most 5% above it.
-- limit: One such line means nothing. A crowd means something.
-- ask for: Who entered and who approved these lines.
-- strength: weak
select l.line, printf('%,.2f', l.amount::double) || ' is ' || printf('%,.2f', (s.approval_limit - l.amount)::double) || ' below the limit' as because, l.amount
from lines l, settings s where l.amount < s.approval_limit and l.amount >= 0.95 * s.approval_limit
