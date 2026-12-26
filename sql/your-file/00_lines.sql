-- Turns the columns of any payment list into the names that the tests use. Every value arrives as text.
-- {supplier}, {number} and so on are replaced by the column that a person chose, or by null.
create or replace table lines as
with picked as (
    select row_number() over () as line, nullif(trim({supplier}), '') as supplier, nullif(trim({number}), '') as number, nullif(trim({day}), '') as day, nullif(trim({amount}), '') as amount,
           nullif(trim({entered_by}), '') as entered_by, nullif(trim({approved_by}), '') as approved_by, nullif(trim({entity}), '') as entity
    from raw
)
select line, supplier, number,
       try_strptime(regexp_replace(day, '[T ]\d{1,2}:\d{2}.*$', ''), ['%Y-%m-%d', '%Y/%m/%d', '%Y%m%d', '%d %b %Y', '%d-%b-%Y', '%d-%b-%y', '%d %B %Y', '%b %d, %Y', '%B %d, %Y', {day_formats}])::date as day,
       (case when regexp_matches(amount, '^\(.*\)$|-$|^[^0-9]*-') then -1 else 1 end * try_cast(regexp_replace({amount_text}, '[^0-9.]', '', 'g') as decimal(18, 2)))::decimal(18, 2) as amount,
       entered_by, approved_by, entity
from picked;
create or replace table settings as select {limit}::decimal(18, 2) as approval_limit, date '{today}' as today, {weekend_1} as weekend_1, {weekend_2} as weekend_2;
