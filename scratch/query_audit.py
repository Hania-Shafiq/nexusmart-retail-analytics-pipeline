import psycopg2

conn = psycopg2.connect(
    host="127.0.0.1",
    port=5437,
    dbname="nexusmart",
    user="warehouse",
    password="warehouse_pw_123",
    connect_timeout=5,
)
cur = conn.cursor()
cur.execute("""
    SELECT run_id, task_name, status, rows_read, rows_rejected, rows_loaded, 
           started_at, finished_at, duration_seconds, error_message
    FROM audit.pipeline_run_log
    ORDER BY started_at ASC;
""")
rows = cur.fetchall()
for r in rows:
    print(r)
conn.close()
