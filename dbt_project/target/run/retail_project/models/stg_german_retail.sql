
  create view "airflow"."public"."stg_german_retail__dbt_tmp"
    
    
  as (
    with source as (
    select * from "airflow"."public"."raw_retail_data"
),

renamed as (
    select
        -- Cast IDs to text just to be safe
        cast(user_id as text) as user_id,
        cast(name as text) as user_name,
        cast(city as text) as city,
        
        -- ADD THIS LINE HERE:
        cast(age as integer) as age,
        
        -- Boolean/Integer Flags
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
  );