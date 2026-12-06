select
    site_id,
    reading_ts::date as reading_date,
    avg(prb_util_pct) as avg_prb_util_pct,
    max(prb_util_pct) as peak_prb_util_pct,
    avg(dl_throughput_mbps) as avg_throughput_mbps,
    avg(latency_ms) as avg_latency_ms,
    avg(drop_rate_pct) as avg_drop_rate_pct,
    max(drop_rate_pct) as worst_drop_rate_pct,
    100.0 * count(*) filter (where prb_util_pct >= 85)
        / nullif(count(prb_util_pct), 0) as pct_intervals_congested
from {{ ref('fct_cell_kpi_15min') }}
group by site_id, reading_ts::date