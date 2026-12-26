-- name: Another supplier
-- question: Was somebody other than the approved supplier paid?
-- auditors call it: vendor match
-- risk: Money goes to a company that was not chosen.
-- goal: Only the approved supplier is paid.
-- needs: supplier on the invoice, supplier on the agreement
-- rule: The supplier on the invoice differs from the supplier on the agreement.
-- limit: The agreement shows today's supplier only. A lawful change of supplier looks like an error.
-- ask for: The approval of the change of supplier.
-- false alarms: Four of five lines it finds were paid for a good reason, so it is not used every month.
-- reviewer codes: 24, 304
create or replace table t_other_supplier as
select l.*, case when l.paid = 0 then 'stopped' else 'cannot be checked' end as status,
    case when l.paid = 0 then 'The reviewer paid nothing' else 'Earlier suppliers are not in the file' end as because,
    l.paid as at_stake
from lines l join agreements a using (request) where a.supplier <> l.supplier and l.asked > 0;
