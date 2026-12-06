select cell_id, reading_ts, count(*) as n
from {{ ref('fct_cell_kpi_15min') }}
group by cell_id, reading_ts
having count(*) > 1