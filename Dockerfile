# Start from the official Airflow image
FROM apache/airflow:2.7.1

# Switch to root to install system-level dependencies (if any needed in future)
USER root
# (Optional: Add apt-get install here if you ever need gcc/compilers)

# Switch back to airflow user for python packages (Best Practice)
USER airflow

# Copy the requirements file into the container
COPY requirements.txt /requirements.txt

# 1. Install libraries
# 2. Upgrade pip to avoid warnings
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r /requirements.txt

# CRITICAL FIX: Add the user's local bin to the global PATH
# This ensures Airflow can find 'dbt' and 'sklearn' automatically
ENV PATH="/home/airflow/.local/bin:${PATH}"