-- Daily view: of the devices seen on a day, how many visited two or more stores that same day.
with daily as (
    select date(timestamp) as visit_date, deviceid, count(distinct storeid) as stores_that_day
    from {{ source('geopulse_raw', 'ping_to_store') }}
    where deviceid is not null and storeid is not null
    group by 1, 2
)
select
    visit_date,
    count(*)                                         as unique_devices,
    count_if(stores_that_day >= 2)                   as multi_store_devices,
    round(100.0 * count_if(stores_that_day >= 2) / nullif(count(*), 0), 2) as multi_store_pct
from daily
group by visit_date
order by visit_date
