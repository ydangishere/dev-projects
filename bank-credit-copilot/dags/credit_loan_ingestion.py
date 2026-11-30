"""Daily ingestion of the configured loan manifest into Credit Copilot's PostgreSQL."""

from datetime import timedelta

import pendulum
from airflow.sdk import dag, get_current_context, task


@dag(
    dag_id="credit_loan_ingestion",
    description="Validate with Great Expectations, publish changed cases atomically, verify quality and storage",
    schedule="0 2 * * *",
    start_date=pendulum.datetime(2026, 11, 1, tz="Asia/Ho_Chi_Minh"),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    default_args={"owner": "credit-copilot", "retries": 2, "retry_delay": timedelta(minutes=1)},
    dagrun_timeout=timedelta(minutes=30),
    tags=["credit-copilot", "ingestion"],
)
def credit_loan_ingestion():
    @task(execution_timeout=timedelta(minutes=20))
    def ingest_documents():
        import os
        from pathlib import Path

        from airflow.exceptions import AirflowFailException

        from app.data_quality import DataQualityError
        from app.ingestion import run_ingestion

        try:
            return run_ingestion(
                Path(os.environ["INGESTION_SOURCE_DIR"]), os.environ["DATABASE_URL"],
                get_current_context()["run_id"], os.getenv("INGESTION_SOURCE_NAME", "sample-loans"),
            )
        except DataQualityError as exc:
            # Invalid data needs correction, not two automatic retries of identical input.
            raise AirflowFailException(str(exc)) from None

    @task(execution_timeout=timedelta(minutes=2))
    def verify_batch(summary):
        import os

        from app.ingestion import IngestionStore

        source_name = os.getenv("INGESTION_SOURCE_NAME", "sample-loans")
        store = IngestionStore(os.environ["DATABASE_URL"])
        with store.connect() as conn:
            row = conn.execute("""
                SELECT status, summary, source_sha256, attempts FROM ingestion_runs WHERE source_name = %s AND run_id = %s
            """, (source_name, get_current_context()["run_id"])).fetchone()
        if not row or row[0] != "success" or row[1] != summary:
            raise RuntimeError("Published batch could not be verified")
        quality = store.quality_report(source_name, get_current_context()["run_id"])
        if (not quality or not quality["report"]["passed"]
                or quality["source_sha256"] != row[2] or quality["attempt"] != row[3]):
            raise RuntimeError("Published batch has no passing quality report")
        return summary

    verify_batch(ingest_documents())


credit_loan_ingestion()
