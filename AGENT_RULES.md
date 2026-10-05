# NexusMart Analytics Pipeline - Agent Operating Rules

These rules govern every task performed in this repository. The agent must strictly follow them in every step.

---

### Rule 1: CHECK FIRST (Inspection & Status Table)
* **Inspect before action**: Before undertaking any task, inspect the repository (files, git log, DB tables if the warehouse is running) and verify whether the task or parts of it are already implemented.
* **Mandatory Status Table**: Start **every** response with a status table:
  | Item | Status (`DONE` / `PARTIAL` / `MISSING`) | Evidence (file path, line, or query result) |
  |---|---|---|
* **Preserve existing work**: Do **NOT** rewrite things that are `DONE`. Only fix `PARTIAL` implementations and build what is `MISSING`.

---

### Rule 2: COMMENTS & DOCUMENTATION
* **Python Docstrings**: Every Python function must have a complete docstring covering **what**, **why**, **inputs**, and **outputs**.
* **Inline Teaching Comments**: Every non-obvious line, decision, or cleaning rule must have an inline comment explaining **WHY** in clear, simple English—as if teaching a beginner who must explain this code to judges.
* **SQL Comments**: SQL files must include top-level header comments describing the file's purpose and per-block comments explaining each query, DDL definition, and transformation logic.

---

### Rule 3: NO HARD-CODING
* **Dynamic Configuration**: File paths, database hosts/ports/credentials, and business logic thresholds must come from environment variables, `.env`, or Airflow Variables & Connections.
* **Environment Templates**: Always provide and maintain `.env.example` with dummy values.
* **Secrets Security**: `.env` must always be listed in `.gitignore` and never committed.

---

### Rule 4: NEVER SILENTLY DROP ROWS
* **Audit Trail**: Any row that cannot be repaired must be routed to a dedicated reject/quarantine table or file containing `source_file`, `row_id`, `reason_code`, and `raw_payload`.
* **Cleaning Invariant**: For every dataset/table cleaned, enforce the invariant:
  $$\text{rows\_read} = \text{rows\_clean} + \text{rows\_rejected}\; (+\, \text{rows\_merged\_as\_duplicates, logged separately})$$

---

### Rule 5: IDEMPOTENT PIPELINES
* Re-running the pipeline or any individual task must produce **identical** row counts, consistent state, and deterministic surrogate keys without creating duplicate records.

---

### Rule 6: COMPREHENSIVE LOGGING
* Every pipeline task must explicitly log:
  * Number of rows read
  * Number of rows rejected/quarantined (with reason codes)
  * Number of rows repaired/merged
  * Number of rows successfully loaded

---

### Rule 7: NO MANUAL DATA EDITS
* All data cleaning, formatting, imputation, and deduplication must be executed purely via version-controlled code inside the pipeline. No manual spreadsheet or raw file modifications.

---

### Rule 8: NO INVENTED INSIGHTS
* Every number, KPI, metric, or calculation reported in documentation or summaries must originate from an executable SQL query against the warehouse.
* Always save the exact SQL query directly adjacent to the reported metric/result.

---

### Rule 9: STANDARDIZED METRIC DEFINITIONS
All financial and operational KPIs must strictly adhere to the following definitions:
* **NMV (Net Merchandise Value)**: $\sum(\text{quantity} \times \text{unit\_price} - \text{discount})$ for **NON-cancelled** order lines.
* **Net Revenue**: $\text{NMV} - \text{refunds on valid (status } \neq \text{'Rejected') returns}$.
* **Return Rate**: $\frac{\text{lines with a valid return}}{\text{delivered lines}}$.
* **Cancellation Rate**: $\frac{\text{cancelled orders}}{\text{all orders}}$, evaluated after removing duplicate order entries.
* **Margin**: $\text{Net Revenue} - (\text{cost\_price} \times \text{quantity})$ on kept lines.
* **Return Validation**: A return record with status `Rejected` is **NOT** a real return.
* **Currency**: All monetary figures are in Pakistani Rupees (**PKR**).

---

### Rule 10: DIMENSIONAL SCHEMA CONSTRAINTS
* **Single Star Schema**: Exactly **ONE** star schema centered on **ONE** fact table:
  * **Fact Table**: `FactSales` (Grain: $1 \text{ row} = 1 \text{ order\_item}$).
  * **Dimension Tables (5)**:
    1. `DimDate`
    2. `DimCustomer`
    3. `DimProduct`
    4. `DimSeller`
    5. `DimLocation`
* **No `FactReturns`**: Return information is aggregated into `FactSales` per order line.
* **No Dimension-to-Dimension Foreign Keys**: Pure star schema design with no snowflakes.

---

### Rule 11: COMPLETION DELIVERABLES
Upon completing any task, always conclude with:
1. **Files created / changed** (with clickable links)
2. **How to run it**
3. **How to verify it**
4. **Any assumptions made**
