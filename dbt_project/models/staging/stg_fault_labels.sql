select
    fault_id,
    cell_id,
    fault_type,
    start_ts,
    end_ts,
    severity
from {{ source('raw', 'fault_labels') }}