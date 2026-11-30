FROM apache/airflow:3.3.1
COPY --chown=airflow:root deploy/airflow/requirements.txt /tmp/ingestion-requirements.txt
RUN pip install --no-cache-dir "apache-airflow==3.3.1" -r /tmp/ingestion-requirements.txt
COPY --chown=airflow:root app /opt/credit-copilot/app
ENV PYTHONPATH=/opt/credit-copilot
