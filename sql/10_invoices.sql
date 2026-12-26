-- One row per invoice line, in the order in which the lines arrived. "line" is the number used everywhere else.
create or replace table lines as
select
    row_number() over (order by inv_received_date, invoice_id, inv_line_num::double)::int as line,
    invoice_id as invoice,
    left(invoice_type, 1) as sender,                                     -- S: the supplier sent it, A: the customer did
    inv_service_provider_id_number_spin as supplier,
    funding_request_number as request,
    billed_entity_number as customer,
    billed_entity_state as state,
    applicant_type as customer_type,
    try_cast(funding_year as int) as year,                               -- a funding year runs from 1 July to 30 June
    service_type as service,
    chosen_category_of_service as category,
    lower(bill_frequency) as rhythm,
    try_cast(left(inv_received_date, 10) as date) as received,
    try_cast(left(customer_billed_dt, 10) as date) as billed,
    try_cast(left(shipping_date_to_customer, 10) as date) as delivered,
    try_cast(left(invoice_delivery_deadline_dt, 10) as date) as last_day,
    try_cast(left(inv_line_completion_date, 10) as date) as decided,
    inv_tot_undiscounted_amt::decimal(18, 2) as cost,
    case when discount_rate::double > 1 then discount_rate::double / 100 else discount_rate::double end as discount,
    requested_inv_line_amt::decimal(18, 2) as asked,
    approved_inv_line_amt::decimal(18, 2) as paid,                       -- approved for payment by the official reviewer
    string_split(coalesce(reimb_request_decision_codes, ''), '|') as reasons
from read_csv('{cache}/invoices/part_*.csv', all_varchar = true, header = true);
