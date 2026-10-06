# NexusMart Retail Analytics Pipeline

A production-grade, end-to-end ELT and analytical data warehouse pipeline for NexusMart e-commerce operations in Pakistan. Built with Python, PostgreSQL 16, and Apache Airflow 2.9.3.

---

## 1. Pipeline Architecture & Directed Acyclic Graph (DAG)

The Airflow DAG is defined in [`dags/nexusmart_etl.py`](dags/nexusmart_etl.py) following the **Thin DAG** architectural pattern (zero inline business logic inside the DAG definition; all task logic resides in modular callables under [`include/nexusmart`](include/nexusmart)).

### Task Graph
```mermaid
graph TD
    init_schema[init_schema] --> validate_raw_files[validate_raw_files]
    validate_raw_files --> clean_group
    
    subgraph clean_group [TaskGroup: clean_group]
        clean_locations[clean_locations] --> clean_sellers[clean_sellers]
        clean_sellers --> clean_customers[clean_customers]
        clean_customers --> clean_products[clean_products]
        clean_products --> clean_payments_shipping[clean_payments_shipping]
        clean_payments_shipping --> clean_orders[clean_orders]
        clean_orders --> clean_order_items[clean_order_items]
        clean_order_items --> clean_returns[clean_returns]
    end

    clean_group --> load_staging[load_staging]
    load_staging --> load_dimensions[load_dimensions]
    load_dimensions --> load_fact_sales[load_fact_sales]
    load_fact_sales --> dq_gate[dq_gate]
    dq_gate --> mark_success[mark_success]
```

### DAG Specifications
- **DAG ID**: `nexusmart_etl`
- **Schedule**: `None` (manual / event-driven trigger)
- **Catchup**: `False`
- **Max Active Runs**: `1`
- **Retries**: Default `2` retries for upstream tasks; `dq_gate` has `retries=0` (any threshold violation fails the pipeline immediately).
- **Parameters**: `force_reload` (`boolean`, default: `false`) — when set to `true`, cleans staging tables prior to ingestion.

---

## 2. Triggering the Pipeline

### Option A: Via Airflow Web UI
1. Navigate to [http://localhost:8080](http://localhost:8080) in your web browser.
2. Sign in with the administrator credentials (configured via `.env`, default `admin` / `admin_pw_123`).
3. Locate the `nexusmart_etl` DAG on the DAGs dashboard and ensure it is unpaused.
4. Click the **Trigger DAG** button (Play icon) on the right side:
   - To trigger standard execution: click **Trigger DAG**.
   - To trigger with custom configuration (e.g., force full reload): click **Trigger DAG w/ config**, check or set `force_reload: true`, and submit.

### Option B: Via Airflow CLI (Docker Compose)
Trigger a standard pipeline run directly from your terminal:
```bash
docker compose exec airflow-scheduler airflow dags trigger nexusmart_etl
```

Trigger with the `force_reload` parameter enabled:
```bash
docker compose exec airflow-scheduler airflow dags trigger nexusmart_etl --conf '{"force_reload": true}'
```

Monitor running DAG state:
```bash
docker compose exec airflow-scheduler airflow dags list-runs -d nexusmart_etl --state running
```

---

## 3. Debugging & Testing (`airflow dags test`)

To debug the pipeline locally without running background schedulers or queuing tasks, Airflow provides native testing commands that execute tasks synchronously in the foreground.

### Foreground DAG Test (`airflow dags test`)
Executes the full pipeline end-to-end within a single process and streams execution logs to stdout:
```bash
docker compose exec airflow-scheduler airflow dags test nexusmart_etl 2024-01-01
```

### Foreground Individual Task Test (`airflow tasks test`)
Tests a specific task in isolation (bypassing dependencies and upstream state) for rapid debugging:

```bash
# 1. Test schema initialization
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl init_schema 2024-01-01

# 2. Test raw file schema validation & presence check
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl validate_raw_files 2024-01-01

# 3. Test individual cleaning tasks inside clean_group
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl clean_group.clean_locations 2024-01-01
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl clean_group.clean_customers 2024-01-01
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl clean_group.clean_orders 2024-01-01

# 4. Test warehouse staging and dimension loaders
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl load_staging 2024-01-01
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl load_dimensions 2024-01-01
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl load_fact_sales 2024-01-01

# 5. Test Data Quality Gate
docker compose exec airflow-scheduler airflow tasks test nexusmart_etl dq_gate 2024-01-01
```

---

## 4. Audit & Quality Observability

### Pipeline Execution Audit Log (`audit.pipeline_run_log`)
Every task records rows read, rows rejected, and rows successfully loaded upon completion:
```sql
SELECT run_id, task_name, rows_read, rows_rejected, rows_loaded, status, started_at, completed_at
FROM audit.pipeline_run_log
ORDER BY started_at DESC
LIMIT 15;
```

### Data Quality Gate Results (`audit.dq_results`)
The `dq_gate` task evaluates 13 atomic data quality checks across referential integrity, accounting balances, and reject rates. If any check fails, the task aborts with zero retries and logs detailed rule criteria:
```sql
SELECT run_id, check_name, observed, rule, passed, checked_at
FROM audit.dq_results
ORDER BY checked_at DESC
LIMIT 13;
```

---

## 5. Docker Infrastructure & Networking

The analytical warehouse runs on PostgreSQL 16 via Docker Compose.

### Docker Compose Service & Volume Mounts
The services in [`docker-compose.yml`](docker-compose.yml) mount:
- `./dags:/opt/airflow/dags`: Airflow DAG definitions.
- `./include:/opt/airflow/include`: Core ETL modules and business logic (mounted to container `PYTHONPATH`).
- `./sql:/opt/airflow/sql`: DDL and schema SQL files.
- `./data:/opt/airflow/data`: Input batch files (`data/input/batch_01_main`).
- `./output:/opt/airflow/output`: Cleaned datasets and reject quarantine files (`OUTPUT_DIR`).
- `./sql:/docker-entrypoint-initdb.d:ro`: PostgreSQL automatic initialization scripts on empty volume.

### Warehouse Hostname & Networking
- **Airflow Containers**: Connect to PostgreSQL via the internal Docker network using `warehouse-db:5432` (`WAREHOUSE_HOST=warehouse-db`, `WAREHOUSE_PORT=5432`), never `localhost`.
- **Host Workstation / Local Tools**: Access the database via forwarded host port `5437` (`localhost:5437`).

> **CRITICAL NOTE ON DATABASE INITIALIZATION:**  
> The initialization scripts in `/docker-entrypoint-initdb.d` are **only executed by PostgreSQL on an empty data volume** (i.e. when `warehouse-data` is created for the first time).  
> If database schemas or DDL files in `./sql` are modified and you wish to re-execute initialization from scratch, you must remove the persistent volume before restarting:
> ```bash
> docker compose down -v
> docker compose up -d
> ```

---

## 6. Data Cleaning & Transformation Standards

For comprehensive cleaning rules, referential integrity policies, parsing hierarchies, and expected reject benchmarks, see [`docs/cleaning_rules.md`](docs/cleaning_rules.md).
