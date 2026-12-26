-- Sums that several tests need.
create or replace table request_totals as
select request, count(*) as lines, sum(asked) as asked, sum(paid) as paid, min(received) as first_line, max(received) as last_line from lines where request is not null group by request;

create or replace table period_totals as    -- everything paid for one request, one supplier and one bill date
select request, supplier, billed, delivered, sum(paid) as paid from lines where request is not null group by all;
