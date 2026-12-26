-- name: Paid without a delivery
-- question: Was it paid although no delivery is on record?
-- auditors call it: three-way match, missing goods receipt
-- risk: The company pays for something that never arrived.
-- goal: Goods are paid after they have arrived.
-- needs: whether a delivery must be recorded, deliveries, payments
-- rule: A delivery must be recorded, none is left on record, and the invoice was closed as paid.
-- limit: Deliveries after 18 January 2019 are not in the file.
-- ask for: The delivery note.
-- false alarms: A delivery that was recorded on another line of the same order.
create or replace table p_paid_without_delivery as
select p.*, case when o.id is not null then 'explained' else 'open' end as status,
    case when o.id is not null then 'Another line of the same order has one delivery too many' else 'No record explains it' end as because
from purchases p
left join (select document, min(id) as id from purchases where needs_delivery and deliveries > invoices and invoices >= 0 and payments > 0 group by document) o on o.document = p.document and o.id <> p.id
where p.needs_delivery and p.payments > 0 and p.deliveries <= 0;
