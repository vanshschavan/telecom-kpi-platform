select
    k.reading_ts,
    k.cell_id,
    c.site_id,
    c.area_type,
    c.technology,
    k.dl_throughput_mbps,
    k.prb_util_pct,
    k.drop_rate_pct,
    k.latency_ms,
    k.active_users
from {{ ref('stg_kpi_readings') }} k
inner join {{ ref('dim_cell') }} c on k.cell_id = c.cell_id