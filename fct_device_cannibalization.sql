-- Share of devices linked to two or more distinct stores.
-- A multi-store device = pings mapped to at least two distinct stores in the analysis period.
with device_totals as (
    select deviceid, count(distinct storeid) as stores_visited
    from {{ ref('fct_device_store_visits') }}
    group by deviceid
),
overall as (
    select
        'ALL STORES'                                   as scope,
        count(*)                                       as unique_devices,
        count_if(stores_visited = 1)                   as single_store_devices,
        count_if(stores_visited >= 2)                  as multi_store_devices
    from device_totals
),
per_store as (
    select
        v.storeid                                      as scope,
        count(*)                                       as unique_devices,
        count_if(t.stores_visited = 1)                 as single_store_devices,
        count_if(t.stores_visited >= 2)                as multi_store_devices
    from {{ ref('fct_device_store_visits') }} v
    join device_totals t using (deviceid)
    group by v.storeid
)
select *, round(100.0 * multi_store_devices / nullif(unique_devices, 0), 2) as multi_store_pct
from (select * from overall union all select * from per_store)
