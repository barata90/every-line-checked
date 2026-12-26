-- name: One account orders and receives
-- question: Did the same account place the order and confirm the delivery?
-- auditors call it: segregation of duties, purchase order and goods receipt
-- risk: One person can order something and confirm a delivery that never came.
-- goal: The person who orders does not confirm the delivery.
-- needs: account that created the order, accounts that recorded a delivery
-- rule: The account that created the order also recorded a delivery that was not cancelled.
-- limit: The file shows accounts. It does not say whether an account belongs to one person, a team or a system.
-- ask for: The owner of the account, and proof of the delivery.
-- false alarms: Goods that go straight to the customer, where the buyer books the delivery.
create or replace table p_one_account_orders_and_receives as
select *, case when item_type in ('Third-party', 'Consignment') then 'explained' else 'open' end as status,
    case when item_type = 'Third-party' then 'Goods go straight to the customer' when item_type = 'Consignment' then 'Stock that still belongs to the supplier' else 'No record explains it' end as because
from purchases where ordered_by like 'user%' and list_contains(received_by, ordered_by) and deliveries > 0;
