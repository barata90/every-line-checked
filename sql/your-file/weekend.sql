-- name: Dated on a weekend
-- question: Was the line written on a day when the office is closed?
-- auditors call it: unusual posting date
-- needs: day
-- rule: The day falls on one of the two weekend days that you chose.
-- limit: Many systems work at the weekend, so this is a hint and nothing more.
-- ask for: Who works on these days, and why.
-- strength: hint
select l.line, dayname(l.day) || ', ' || l.day as because, l.amount
from lines l, settings s where dayofweek(l.day) in (s.weekend_1, s.weekend_2)
