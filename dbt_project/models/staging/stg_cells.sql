select
    cell_id,
    site_id,
    area_type,
    technology,
    latitude,
    longitude
from {{ source('raw', 'cells') }}