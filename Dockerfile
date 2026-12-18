# Start from the official Airflow image
FROM apache/airflow:2.7.1

COPY requirements.txt /requirements.txt

RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r /requirements.txt

# Put dbt on the PATH for the Airflow tasks
ENV PATH="/home/airflow/.local/bin:${PATH}"
