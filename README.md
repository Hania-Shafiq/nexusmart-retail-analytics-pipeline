# NexusMart Retail Analytics Pipeline

A production-grade, end-to-end ELT and analytical data warehouse pipeline for NexusMart e-commerce operations in Pakistan. Built with Python, PostgreSQL, and Apache Airflow.

---

## Architecture & Database Infrastructure

The analytical warehouse runs on PostgreSQL 16 via Docker Compose.

### Docker Compose Service & Volume Mounts
The `warehouse-db` service defines the following volume mounts in [`docker-compose.yml`](docker-compose.yml):
```yaml
    volumes:
      - warehouse-data:/var/lib/postgresql/data
      - ./sql:/docker-entrypoint-initdb.d:ro
      - ./sql:/sql:ro
```
* `./sql:/docker-entrypoint-initdb.d:ro`: PostgreSQL automatic initialization scripts.
* `./sql:/sql:ro`: Read-only access to all SQL scripts directly inside the container filesystem.

> **CRITICAL NOTE ON DATABASE INITIALIZATION:**  
> The initialization scripts in `/docker-entrypoint-initdb.d` are **only executed by PostgreSQL on an empty data volume** (i.e. when `warehouse-data` is created for the first time).  
> If database schemas or DDL files in `./sql` are modified and you wish to re-execute initialization from scratch, you must remove the persistent volume before restarting:
> ```bash
> docker compose down -v
> docker compose up -d
> ```

---

## Data Cleaning & Transformation Standards

For comprehensive cleaning rules, referential integrity policies, parsing hierarchies, and expected reject benchmarks, see [`docs/cleaning_rules.md`](docs/cleaning_rules.md).
