select
    cell_id,
    site_id,
    area_type,
    technology,
    latitude,
    longitude,
    count(*) over (partition by site_id) as cells_on_site
from {{ ref('stg_cells') }}