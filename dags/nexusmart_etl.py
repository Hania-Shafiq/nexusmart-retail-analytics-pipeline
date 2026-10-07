"""
DAG: dags/nexusmart_etl.py
Description: NexusMart End-to-End Retail Analytics ELT Pipeline.
Orchestration:
    init_schema -> validate_raw_files -> clean_group -> load_staging ->
    load_dimensions -> load_fact_sales -> dq_gate -> mark_success

Compliance:
    - AGENT_RULES.md (Rule 1, 3, 5, 6, 8, 10, 11)
    - Thin DAG pattern: No business logic in this DAG file; all tasks invoke
      callables from include.nexusmart.etl_tasks.
    - Default retries=2, dq_gate retries=0.
    - schedule=None, catchup=False, max_active_runs=1.
    - Parameter: force_reload (boolean).
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.models.param import Param
from airflow.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup

from nexusmart.etl_tasks import (
    task_init_schema,
    task_validate_raw_files,
    task_clean_locations,
    task_clean_sellers,
    task_clean_customers,
    task_clean_products,
    task_clean_payments_shipping,
    task_clean_orders,
    task_clean_order_items,
    task_clean_returns,
    task_load_staging,
    task_load_dimensions,
    task_load_fact_sales,
    task_build_marts,
    task_dq_gate,
    task_mark_success,
)

default_args = {
    "owner": "nexusmart",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
}

with DAG(
    dag_id="nexusmart_etl",
    default_args=default_args,
    description="NexusMart End-to-End Retail Analytics ELT Pipeline",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    params={
        "force_reload": Param(
            default=False,
            type="boolean",
            description="Force clean staging and reload data from scratch",
        ),
    },
    tags=["nexusmart", "retail", "elt"],
) as dag:

    init_schema = PythonOperator(
        task_id="init_schema",
        python_callable=task_init_schema,
    )

    validate_raw_files = PythonOperator(
        task_id="validate_raw_files",
        python_callable=task_validate_raw_files,
    )

    with TaskGroup("clean_group", tooltip="Clean raw input data and quarantine rejects") as clean_group:
        clean_locations = PythonOperator(
            task_id="clean_locations",
            python_callable=task_clean_locations,
        )
        clean_sellers = PythonOperator(
            task_id="clean_sellers",
            python_callable=task_clean_sellers,
        )
        clean_customers = PythonOperator(
            task_id="clean_customers",
            python_callable=task_clean_customers,
        )
        clean_products = PythonOperator(
            task_id="clean_products",
            python_callable=task_clean_products,
        )
        clean_payments_shipping = PythonOperator(
            task_id="clean_payments_shipping",
            python_callable=task_clean_payments_shipping,
        )
        clean_orders = PythonOperator(
            task_id="clean_orders",
            python_callable=task_clean_orders,
        )
        clean_order_items = PythonOperator(
            task_id="clean_order_items",
            python_callable=task_clean_order_items,
        )
        clean_returns = PythonOperator(
            task_id="clean_returns",
            python_callable=task_clean_returns,
        )

        # Documented cleaning order:
        # locations -> sellers -> customers -> products -> payments_shipping -> orders -> order_items -> returns
        (
            clean_locations
            >> clean_sellers
            >> clean_customers
            >> clean_products
            >> clean_payments_shipping
            >> clean_orders
            >> clean_order_items
            >> clean_returns
        )

    load_staging = PythonOperator(
        task_id="load_staging",
        python_callable=task_load_staging,
    )

    load_dimensions = PythonOperator(
        task_id="load_dimensions",
        python_callable=task_load_dimensions,
    )

    load_fact_sales = PythonOperator(
        task_id="load_fact_sales",
        python_callable=task_load_fact_sales,
    )

    build_marts = PythonOperator(
        task_id="build_marts",
        python_callable=task_build_marts,
    )

    dq_gate = PythonOperator(
        task_id="dq_gate",
        python_callable=task_dq_gate,
        retries=0,
    )

    mark_success = PythonOperator(
        task_id="mark_success",
        python_callable=task_mark_success,
    )

    # End-to-end task graph
    (
        init_schema
        >> validate_raw_files
        >> clean_group
        >> load_staging
        >> load_dimensions
        >> load_fact_sales
        >> build_marts
        >> dq_gate
        >> mark_success
    )
