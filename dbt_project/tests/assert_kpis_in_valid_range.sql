select *
from {{ ref('fct_cell_kpi_15min') }}
where prb_util_pct not between 0 and 100
   or drop_rate_pct < 0
   or latency_ms <= 0
   or dl_throughput_mbps < 0
   or active_users < 0