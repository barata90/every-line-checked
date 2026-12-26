-- name: Entered and approved by one person
-- question: Did one person enter and approve the same line?
-- auditors call it: segregation of duties
-- needs: entered_by, approved_by, amount
-- rule: The two names are equal, whatever the capital letters.
-- limit: Two accounts of one person are not found.
-- ask for: The reason, and a second look at the largest lines.
-- strength: strong
select line, 'Entered and approved by ' || entered_by as because, amount
from lines where entered_by is not null and lower(trim(entered_by)) = lower(trim(approved_by))
