with ranked as (
    select
        reading_ts,
        cell_id,
        dl_throughput_mbps,
        prb_util_pct,
        drop_rate_pct,
        latency_ms,
        active_users,
        row_number() over (
            partition by reading_ts, cell_id
            order by loaded_at desc
        ) as row_num
    from {{ source('raw', 'kpi_readings') }}
)

select
    reading_ts,
    cell_id,
    dl_throughput_mbps,
    prb_util_pct,
    drop_rate_pct,
    latency_ms,
    active_users
from ranked
where row_num = 1