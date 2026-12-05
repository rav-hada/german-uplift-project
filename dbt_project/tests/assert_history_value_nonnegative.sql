-- See assert_age_in_range.sql; a row returned here = a failed build.
select *
from {{ ref('stg_german_retail') }}
where history_value_eur < 0
