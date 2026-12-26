-- name: One person records and releases
-- question: Did the person who recorded the invoice also remove its payment block?
-- auditors call it: segregation of duties, invoice entry and block release
-- risk: The second pair of eyes is missing at the moment the money leaves.
-- goal: A blocked invoice is released by somebody else.
-- needs: accounts that recorded the invoice, accounts that removed the block
-- rule: One account did both on the same purchase line.
-- limit: The file does not say why an invoice was blocked.
-- ask for: The reason of the block, and what was checked before it was removed.
-- false alarms: A block for a missing cost centre, which the clerk may correct.
create or replace table p_records_and_releases as
select *, list_intersect(recorded_by, released_by)[1] as person, 'open' as status, 'No record explains it' as because
from purchases where len(list_intersect(recorded_by, released_by)) > 0;
