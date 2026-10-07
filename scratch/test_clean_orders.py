import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "include"))

import time
import pandas as pd
from nexusmart.clean_orders import clean
from nexusmart.clean_payments import aggregate_payments_by_order
from nexusmart.config import INPUT_DIR, OUTPUT_DIR

print(f"INPUT_DIR: {INPUT_DIR}")
print(f"OUTPUT_DIR: {OUTPUT_DIR}")

t0 = time.time()
df_ord = pd.read_csv(INPUT_DIR / "orders.csv", low_memory=False)
cust_map = pd.read_csv(OUTPUT_DIR / "customer_id_mapping.csv", low_memory=False)
loc_df = pd.read_csv(OUTPUT_DIR / "clean_locations.csv", low_memory=False)
df_pay = pd.read_csv(OUTPUT_DIR / "clean_payments.csv", low_memory=False)
df_shp = pd.read_csv(OUTPUT_DIR / "clean_shipping.csv", low_memory=False)

print(f"Loaded files in {time.time() - t0:.2f}s")

t1 = time.time()
pay_summary = aggregate_payments_by_order(df_pay)
print(f"Aggregated payments in {time.time() - t1:.2f}s")

t2 = time.time()
clean_ord, rej_ord, stats = clean(
    df_ord,
    customer_mapping_df=cust_map,
    locations_df=loc_df,
    payments_summary_df=pay_summary,
    shipping_df=df_shp,
    payments_df=df_pay,
    run_id="test_run",
)
print(f"clean_orders took {time.time() - t2:.2f}s")
print(f"Stats: {stats}")
