-- name: A date that cannot be right
-- question: Is a date in the future, or more than ten years old?
-- auditors call it: invalid date
-- needs: day
-- rule: After today, or more than ten years before today.
-- limit: A wrong date inside these ten years is not found.
-- ask for: The date on the paper.
-- strength: weak
select l.line, case when l.day > s.today then 'The date is in the future: ' else 'The date is very old: ' end || l.day as because, l.amount
from lines l, settings s where l.day > s.today or l.day < s.today - interval 10 year
