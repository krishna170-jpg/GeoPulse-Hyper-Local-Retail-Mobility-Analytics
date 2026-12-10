-- One row per device and store.
select
    deviceid,
    storeid,
    count(*)                       as ping_count,
    count(distinct date(timestamp)) as visit_days,
    min(timestamp)                 as first_seen,
    max(timestamp)                 as last_seen
from {{ source('geopulse_raw', 'ping_to_store') }}
where deviceid is not null and storeid is not null
group by deviceid, storeid
