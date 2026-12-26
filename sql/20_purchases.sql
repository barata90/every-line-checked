-- One row per purchase line with the days and the people of its main steps. Days follow the clock of the owner (Amsterdam).
create or replace table steps as
select id, n, step, account, account like 'user%' as is_user, value, ("at"::timestamptz at time zone 'Europe/Amsterdam') as moment
from read_parquet('{cache}/purchases/steps.parquet');

create or replace table purchases as
select l.id, l.document, l.company, l.document_type, l.item_type, l.flow, l.supplier, nullif(trim(l.area), '') as area, l.needs_delivery = 'true' as needs_delivery, s.* exclude (id)
from read_parquet('{cache}/purchases/lines.parquet') l join (
    select id,
        count(*) as steps,
        last(value order by n) as value,                                                                -- the value at the last step on file
        min(moment) filter (step = 'Create Purchase Order Item') as ordered,
        min(account) filter (step = 'Create Purchase Order Item') as ordered_by,
        min(moment) filter (step = 'Vendor creates invoice') as billed,                                     -- the day the supplier wrote on the invoice
        count(*) filter (step = 'Vendor creates invoice') as bills,
        min(moment) filter (step = 'Record Goods Receipt') as received,
        count(*) filter (step = 'Record Goods Receipt') - count(*) filter (step = 'Cancel Goods Receipt') as deliveries,
        min(moment) filter (step = 'Record Invoice Receipt') as recorded,
        count(*) filter (step = 'Record Invoice Receipt') - count(*) filter (step = 'Cancel Invoice Receipt') as invoices,
        count(*) filter (step in ('Cancel Invoice Receipt', 'Vendor creates debit memo', 'Cancel Subsequent Invoice')) as credits,
        min(moment) filter (step = 'Clear Invoice') as closed,
        count(*) filter (step = 'Clear Invoice') as payments,
        max(moment) filter (step = 'Change Price') as price_changed,
        coalesce(list_distinct(list(account) filter (step = 'Record Goods Receipt' and is_user)), []) as received_by,
        coalesce(list_distinct(list(account) filter (step = 'Record Invoice Receipt' and is_user)), []) as recorded_by,
        coalesce(list_distinct(list(account) filter (step = 'Remove Payment Block' and is_user)), []) as released_by,
        coalesce(list_distinct(list(account) filter (step = 'Clear Invoice' and is_user)), []) as closed_by
    from steps group by id
) s using (id);
