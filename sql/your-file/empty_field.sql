-- name: Something is missing
-- question: Is an important field empty?
-- auditors call it: completeness of fields
-- needs: supplier, number, day, amount
-- rule: Supplier, invoice number, date or amount is empty, or cannot be read.
-- limit: A field with a wrong value counts as filled.
-- ask for: The missing value. Until then the other tests cannot see this line.
-- strength: hint
select line, 'No ' || concat_ws(', no ', case when supplier is null then 'supplier' end, case when number is null then 'invoice number' end, case when day is null then 'date' end, case when amount is null then 'amount' end) as because, amount
from lines where supplier is null or number is null or day is null or amount is null
