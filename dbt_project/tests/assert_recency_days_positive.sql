-- See assert_age_in_range.sql; a row returned here = a failed build.
select *
from {{ ref('stg_german_retail') }}
where recency_days < 1
