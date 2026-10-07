import tracemalloc
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "include"))

tracemalloc.start()

import time
import pandas as pd
from nexusmart.clean_orders import clean
from nexusmart.clean_payments import aggregate_payments_by_order
from nexusmart.config import INPUT_DIR, OUTPUT_DIR

df_ord = pd.read_csv(INPUT_DIR / "orders.csv", low_memory=False)
cust_map = pd.read_csv(OUTPUT_DIR / "customer_id_mapping.csv", low_memory=False)
loc_df = pd.read_csv(OUTPUT_DIR / "clean_locations.csv", low_memory=False)
df_pay = pd.read_csv(OUTPUT_DIR / "clean_payments.csv", low_memory=False)
df_shp = pd.read_csv(OUTPUT_DIR / "clean_shipping.csv", low_memory=False)
pay_summary = aggregate_payments_by_order(df_pay)
clean_ord, rej_ord, stats = clean(
    df_ord,
    customer_mapping_df=cust_map,
    locations_df=loc_df,
    payments_summary_df=pay_summary,
    shipping_df=df_shp,
    payments_df=df_pay,
    run_id="test_run_mem",
)

current, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
print(f"Peak memory: {peak / 1024 / 1024:.2f} MB")
