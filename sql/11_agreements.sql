-- One row per funding request: what was agreed, and what the second system says was paid.
create or replace table agreements as
select
    funding_request_number as request,
    try_cast(funding_year as int) as year,
    ben as customer,
    epc_organization_id as supplier,
    state,
    form_471_frn_status_name as status,
    form_471_service_type_name as service,
    contract_type_name as contract,
    try_cast(bid_count as int) as bids,
    try_cast(dis_pct as double) as discount,
    round(coalesce(try_cast(total_monthly_recurring_eligible_costs as double), 0) * try_cast(dis_pct as double), 2) as per_month,          -- the share the fund pays
    try_cast(months_of_service as double) as months,
    round(coalesce(try_cast(total_pre_discount_eligible_one_time_costs as double), 0) * try_cast(dis_pct as double), 2) as one_time,
    try_cast(funding_commitment_request as decimal(18, 2)) as agreed,
    coalesce(try_cast(total_authorized_disbursement as decimal(18, 2)), 0) as paid,
    try_cast(left(service_start_date, 10) as date) as starts,
    try_cast(left(contract_expiration_date, 10) as date) as ends,
    try_cast(left(fcdl_letter_date, 10) as date) as decided
from read_csv('{cache}/agreements/part_*.csv', all_varchar = true, header = true);
