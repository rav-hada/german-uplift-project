-- Range checks the dbt 1.7 schema tests lack; the Python gate in
-- scripts/uplift/validation.py enforces the same five bounds. A row
-- returned here = a failed build.
select *
from {{ ref('stg_german_retail') }}
where age < 18 or age > 100
