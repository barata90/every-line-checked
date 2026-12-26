-- name: Price changed after the invoice
-- question: Was the price changed after the invoice was recorded?
-- auditors call it: late price change
-- risk: The order is made to fit the invoice.
-- goal: Prices are agreed before the invoice arrives.
-- needs: price before and after the change, day the invoice was recorded
-- rule: A price change is recorded after the first invoice.
-- limit: The file says that a price was changed. It does not say from what to what, so the money cannot be worked out.
-- ask for: The change history of the order, with both prices.
-- false alarms: A price that was lowered to fit a cheaper invoice.
create or replace table p_price_change_after_invoice as
select *, 'cannot be checked' as status, 'The file does not hold the two prices' as because
from purchases where price_changed > recorded;
