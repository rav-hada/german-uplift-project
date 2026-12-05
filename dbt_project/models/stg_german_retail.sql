with source as (
    select * from {{ source('german_retail', 'raw_retail_data') }}
),

renamed as (
    select
        -- Identity
        cast(user_id as text) as user_id,
        cast(name as text) as user_name,
        cast(city as text) as city,

        cast(age as integer) as age,

        -- Flags (0/1)
        cast(is_bavaria as integer) as is_bavaria,
        cast(treatment_group as integer) as treatment_group,
        cast(conversion as integer) as has_converted,

        -- Metrics
        cast(recency_days as integer) as recency_days,
        cast(history_orders as integer) as history_orders,
        cast(history_value_eur as numeric) as history_value_eur,
        cast(spend_eur as numeric) as spend_eur

    from source
)

select * from renamed
