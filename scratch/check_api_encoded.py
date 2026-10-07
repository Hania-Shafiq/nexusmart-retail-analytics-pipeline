import urllib.request
import urllib.parse
import base64
import json

dag_id = "nexusmart_etl"
dag_run_id = urllib.parse.quote("manual__2026-10-07T09:28:00+00:00", safe="")
url = f"http://127.0.0.1:8080/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances"
print("URL:", url)

req = urllib.request.Request(url)
credentials = base64.b64encode(b"admin:admin_pw_123").decode("ascii")
req.add_header("Authorization", f"Basic {credentials}")

try:
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        for ti in data.get("task_instances", []):
            print(f"{ti['task_id']} | state={ti['state']} | try_number={ti['try_number']} | duration={ti['duration']} | start={ti['start_date']} | end={ti['end_date']}")
except Exception as e:
    print(f"Error: {e}")
