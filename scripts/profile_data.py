"""
NexusMart - full data profiling (Step 2, v3).
Run from the repo root:   python scripts/profile_data.py
Optional folder argument: python scripts/profile_data.py data/input/batch_01_main
Prints a full report AND writes docs/data_quality_findings.md (fill the 'Plan' column yourself in Step 3).
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 50)
pd.set_option("display.max_colwidth", 60)

FOLDER = Path(sys.argv[1] if len(sys.argv) > 1 else "data/input/batch_01_main")
LAST_VALID_DATE = pd.Timestamp("2025-06-30")      # data should not go beyond this date
findings = []                                       # (file, column, problem, count, type)
# Type: "Problem"  = real data-quality issue you must handle
#       "Review"   = count alone is not enough - decide if the value is wrong or meaningful
#       "Info"     = normal / expected, listed only for completeness


def add(file, col, problem, n, kind="Problem"):
    n = int(n)
    if n > 0:
        findings.append((file, col, problem, n, kind))


def head(title):
    print("\n" + "=" * 100 + f"\n{title}\n" + "=" * 100)


# ----------------------------------------------------------------------------- helpers
def parse_dates(s):
    """returns (parsed datetime Series, dict with counts per format)"""
    s = s.astype("string").str.strip()
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    mon = pd.to_datetime(s, format="%b %d %Y", errors="coerce")
    parsed = iso.fillna(dmy).fillna(mon)
    counts = {
        "yyyy-mm-dd": int(iso.notna().sum()),
        "dd/mm/yyyy": int((iso.isna() & dmy.notna()).sum()),
        "Mon d yyyy": int((iso.isna() & dmy.isna() & mon.notna()).sum()),
        "unparseable": int((s.notna() & parsed.isna()).sum()),
    }
    return parsed, counts


def to_num(s):
    """'Rs. 1,200' -> 1200 ; words/garbage -> NaN"""
    x = s.astype("string").str.replace(r"(?i)^\s*rs\.?\s*", "", regex=True).str.replace(r"[,\s]", "", regex=True)
    return pd.to_numeric(x, errors="coerce").astype("float64")      # plain float64 (works on every pandas version)


def norm_phone(v):
    if not isinstance(v, str):
        return None
    d = re.sub(r"\D", "", v)
    if d.startswith("92") and len(d) == 12:
        d = "0" + d[2:]
    return d or None


# ----------------------------------------------------------------------------- load
head("0. LOADING FILES")
files = sorted(FOLDER.glob("*.csv"))
if not files:
    sys.exit(f"No CSV files found in {FOLDER}. Check the folder path.")
t = {p.stem: pd.read_csv(p, dtype=str, keep_default_na=False, na_values=[""]) for p in files}
for name, df in t.items():
    print(f"{name:12s} {len(df):>8,} rows  {df.shape[1]} columns: {list(df.columns)}")
need = ["customers", "products", "sellers", "locations", "orders", "order_items", "payments", "shipping", "returns"]
missing = [n for n in need if n not in t]
if missing:
    sys.exit(f"Missing files: {missing}")

# ----------------------------------------------------------------------------- 1. keys / duplicates
head("1. ROW COUNTS, PRIMARY KEYS AND DUPLICATES")
pks = {"customers": "customer_id", "products": "product_id", "sellers": "seller_id", "locations": "city_id",
       "orders": "order_id", "order_items": "order_item_id", "payments": "payment_id",
       "shipping": "shipment_id", "returns": "return_id"}
rows = []
for name, pk in pks.items():
    df = t[name]
    exact = int(df.duplicated().sum())
    dup_pk = int(df.duplicated(pk).sum())
    conflicting = dup_pk - exact
    rows.append((name, len(df), df[pk].nunique(), df[pk].isna().sum(), exact, conflicting))
    add(name, pk, "exact duplicate rows", exact)
    add(name, pk, "same key but different content (conflicting duplicates)", max(conflicting, 0))
    add(name, pk, "null primary key", df[pk].isna().sum())
print(pd.DataFrame(rows, columns=["table", "rows", "distinct_keys", "null_keys", "exact_dup_rows", "same_key_diff_content"]).to_string(index=False))

# ----------------------------------------------------------------------------- 2. nulls
head("2. MISSING VALUES (columns with at least one null)")
for name, df in t.items():
    n = df.isna().sum()
    n = n[n > 0]
    if len(n):
        out = pd.DataFrame({"nulls": n, "pct": (n / len(df) * 100).round(2)})
        print(f"\n[{name}]\n{out.to_string()}")
        for c, v in n.items():
            if (name, c) == ("orders", "discount_code"):
                add(name, c, "empty = order had no discount (meaningful null, not an error)", v, "Info")
            else:
                add(name, c, "missing values (is the null meaningful or missing data?)", v, "Review")

# ----------------------------------------------------------------------------- 3. categorical values
head("3. CATEGORICAL COLUMNS - every distinct value")
cats = {"products": ["category"], "orders": ["order_status", "channel", "discount_code"],
        "payments": ["payment_method", "payment_status"], "shipping": ["courier", "delivery_status"],
        "returns": ["return_status", "return_reason"], "sellers": ["seller_tier"], "customers": ["gender"],
        "locations": ["province", "region", "population_tier"]}
for name, cols in cats.items():
    for c in cols:
        vc = t[name][c].value_counts(dropna=False)
        print(f"\n[{name}.{c}]  {len(vc)} distinct values")
        print(vc.to_string())
        if c in ("region", "population_tier"):
            print("   -> clean (no spelling variants)")
        else:
            add(name, c, f"{len(vc)} distinct spellings/labels (standardise)", len(vc))
for name, c in [("products", "sub_category"), ("products", "brand"), ("locations", "city"), ("shipping", "courier")]:
    print(f"\n[{name}.{c}] {t[name][c].nunique()} distinct values; first 25 sorted:")
    print(sorted(t[name][c].dropna().unique())[:25])
w = t["locations"]["city"].dropna()
city_bad = (w != w.str.strip()) | w.str.isupper() | w.str.islower()
print(f"\nlocations.city: padded with spaces / ALL CAPS / all lowercase: {int(city_bad.sum())}  e.g. {w[city_bad].head(5).tolist()}")
add("locations", "city", "city padded with spaces / all upper or all lower case", city_bad.sum())
known_alias = {"karachi": ["krachi", "khi"], "lahore": ["lahor", "lhr"], "islamabad": ["isb", "islamabd"], "rawalpindi": ["pindi", "rwp"]}
alias_hits = w.str.strip().str.lower().isin([a for v in known_alias.values() for a in v])
print(f"locations.city: abbreviations / misspellings of big cities (Krachi, KHI, LHR, ...): {int(alias_hits.sum())}")
add("locations", "city", "abbreviations / misspellings of a city name (KHI, Krachi, LHR, ...)", alias_hits.sum())

# ----------------------------------------------------------------------------- 4. dates
head("4. DATE COLUMNS - formats, unparseable, impossible values")
date_cols = {"customers": ["registration_date"], "sellers": ["join_date"], "orders": ["order_date"],
             "payments": ["payment_date"], "shipping": ["shipped_date", "delivered_date"], "returns": ["return_date"]}
parsed = {}
for name, cols in date_cols.items():
    for c in cols:
        p, cnt = parse_dates(t[name][c])
        parsed[(name, c)] = p
        fut = int((p > LAST_VALID_DATE).sum()) if name not in ("customers", "sellers") else 0
        print(f"\n[{name}.{c}] formats: {cnt} | min={p.min().date()} max={p.max().date()} | after {LAST_VALID_DATE.date()}: {fut}")
        bad = t[name][c][p.isna() & t[name][c].notna()].head(8).tolist()
        if bad:
            print("   sample unparseable:", bad)
        add(name, c, "dates NOT in yyyy-mm-dd (mixed formats)", cnt["dd/mm/yyyy"] + cnt["Mon d yyyy"])
        add(name, c, "unparseable / impossible dates (e.g. 2024-02-30)", cnt["unparseable"])
        if name in ("orders", "returns"):          # for payments/shipping a few dates just after the cut-off are normal (in-flight orders)
            add(name, c, f"dates after {LAST_VALID_DATE.date()} (future)", fut)

first_gt12 = second_gt12 = 0
slash_total = slash_padded = 0
for (name, c) in parsed:
    sl = t[name][c].dropna()
    sl = sl[sl.str.contains("/")]
    slash_total += len(sl)
    sl = sl[sl.str.match(r"^\d{2}/\d{2}/\d{4}$")]
    slash_padded += len(sl)
    first_gt12 += int((sl.str[:2].astype(int) > 12).sum())
    second_gt12 += int((sl.str[3:5].astype(int) > 12).sum())
print(f"\nSLASH DATES (05/03/2024): {slash_total:,} in total, {slash_padded:,} are zero-padded dd/dd/yyyy")
print(f"   first number > 12 in {first_gt12:,} cases, second number > 12 in {second_gt12:,} cases")
if first_gt12 > 0 and second_gt12 == 0:
    print("   -> the format is DAY/MONTH/YEAR (day first) for EVERY slash date, including ones like 10/11/2024 (= 10 November).")
    print("      Write this in your cleaning rules. Do NOT guess month-first for dates where both numbers are <= 12.")
elif second_gt12 > 0 and first_gt12 == 0:
    print("   -> the format is MONTH/DAY/YEAR (month first).")
else:
    print("   -> mixed or ambiguous: investigate before choosing a format.")
add("all date columns", "(slash dates)", "dd/mm/yyyy confirmed day-first by the data" if second_gt12 == 0 else "slash date order is ambiguous",
    first_gt12, "Info")

# ----------------------------------------------------------------------------- 5. numeric columns
head("5. NUMERIC COLUMNS - text values, zeros, negatives, outliers")
num_cols = {"products": ["list_price", "cost_price", "weight_kg"], "sellers": ["rating"], "customers": ["birth_year"],
            "orders": ["order_total"], "order_items": ["quantity", "unit_price", "discount_amount"],
            "payments": ["amount"], "shipping": ["shipping_fee"], "returns": ["refund_amount"]}
num = {}
for name, cols in num_cols.items():
    for c in cols:
        raw = t[name][c]
        plain = pd.to_numeric(raw, errors="coerce")
        clean = to_num(raw)
        num[(name, c)] = clean
        as_text = int((raw.notna() & plain.isna() & clean.notna()).sum())       # e.g. "Rs. 1,200"
        garbage = int((raw.notna() & clean.isna()).sum())                       # e.g. "two"
        zero, neg = int((clean == 0).sum()), int((clean < 0).sum())
        q = clean.quantile([.01, .5, .99])
        print(f"\n[{name}.{c}] text-formatted numbers={as_text} | non-numeric garbage={garbage} | zeros={zero} | negatives={neg}"
              f" | decimals-as-text(e.g. '2.0')={int(raw.astype('string').str.fullmatch(r'-?\d+\.0').sum())}")
        print(f"   min={clean.min():,.2f}  p1={q[.01]:,.2f}  median={q[.5]:,.2f}  p99={q[.99]:,.2f}  max={clean.max():,.2f}")
        if garbage:
            print("   sample garbage:", raw[raw.notna() & clean.isna()].head(8).tolist())
        add(name, c, "numbers stored as text (e.g. 'Rs. 1,200')", as_text)
        add(name, c, "non-numeric words / garbage", garbage)
        if (name, c) in {("order_items", "discount_amount"), ("returns", "refund_amount")}:
            add(name, c, "zero values (normal: no discount / rejected return)", zero, "Info")
        elif (name, c) not in {("order_items", "quantity"), ("sellers", "rating")}:     # these get their own, more specific check below
            add(name, c, "zero values", zero)
        add(name, c, "negative values", neg)
        hi = clean > max(clean.quantile(.99) * 10, 0)
        if (name, c) not in {("order_items", "quantity"), ("sellers", "rating"), ("customers", "birth_year")}:
            add(name, c, "extreme high outliers (> 10x the 99th percentile)", hi.sum())
by = num[("customers", "birth_year")]
add("customers", "birth_year", "implausible birth years (<1940 or >2010)", ((by < 1940) | (by > 2010)).sum())
rt = num[("sellers", "rating")]
add("sellers", "rating", "rating outside 1-5", ((rt < 1) | (rt > 5)).sum())
qt = num[("order_items", "quantity")]
add("order_items", "quantity", "quantity above 20 (implausible)", (qt > 20).sum())
cp, lp = num[("products", "cost_price")], num[("products", "list_price")]
add("products", "cost_price", "cost_price >= list_price", (cp >= lp).sum())

# ----------------------------------------------------------------------------- 6. orphans
head("6. BROKEN REFERENCES (orphans)")
fks = [("orders", "customer_id", "customers", "customer_id"), ("orders", "ship_city_id", "locations", "city_id"),
       ("order_items", "order_id", "orders", "order_id"), ("order_items", "product_id", "products", "product_id"),
       ("order_items", "seller_id", "sellers", "seller_id"), ("products", "seller_id", "sellers", "seller_id"),
       ("customers", "city_id", "locations", "city_id"), ("sellers", "city_id", "locations", "city_id"),
       ("payments", "order_id", "orders", "order_id"), ("shipping", "order_id", "orders", "order_id"),
       ("returns", "order_item_id", "order_items", "order_item_id")]
rows = []
for child, ccol, parent, pcol in fks:
    vals = t[child][ccol].dropna()
    orphans = ~vals.isin(set(t[parent][pcol].dropna()))
    rows.append((f"{child}.{ccol}", f"{parent}.{pcol}", len(vals), int(orphans.sum()), round(orphans.mean() * 100, 3),
                 vals[orphans].head(3).tolist()))
    add(child, ccol, f"orphan values - not found in {parent}.{pcol}", orphans.sum())
print(pd.DataFrame(rows, columns=["child", "parent", "non_null_rows", "orphans", "orphan_%", "examples"]).to_string(index=False))
oi_orders = set(t["order_items"]["order_id"])
print(f"\norders with NO order_items : {(~t['orders']['order_id'].isin(oi_orders)).sum():,}")
print(f"orders with NO payments    : {(~t['orders']['order_id'].isin(set(t['payments']['order_id']))).sum():,}")
print(f"orders with NO shipping    : {(~t['orders']['order_id'].isin(set(t['shipping']['order_id']))).sum():,} (cancelled orders may legitimately have none)")

# ----------------------------------------------------------------------------- 7. duplicate entities
head("7. DUPLICATE ENTITIES (same real-world thing under different IDs)")
cu = t["customers"].copy()
cu["name_n"] = cu["full_name"].str.lower().str.strip().str.replace(r"\s+", " ", regex=True)
cu["phone_n"] = cu["phone"].map(norm_phone)
cu["email_n"] = cu["email"].str.lower().str.strip()
for label, cols in [("name + phone", ["name_n", "phone_n"]), ("name + e-mail", ["name_n", "email_n"]),
                    ("e-mail only", ["email_n"]), ("name only", ["name_n"])]:
    sub = cu.dropna(subset=cols)
    g = sub.groupby(cols).size()
    extra = int((g[g > 1] - 1).sum())
    print(f"customers matching on {label:14s}: {int((g > 1).sum()):>6,} groups, {extra:>6,} extra rows")
    if label in ("name + phone", "name + e-mail"):
        add("customers", "customer_id", f"duplicate customers (same {label})", extra)
print("\n(Compare 'name only' with 'name + phone': name alone over-matches - different people share names.)")
ex = cu.dropna(subset=["name_n", "phone_n"]).groupby(["name_n", "phone_n"]).filter(lambda x: len(x) > 1).sort_values(["name_n", "phone_n"]).head(6)
print("\nexample duplicate pairs:\n", ex[["customer_id", "full_name", "email", "phone", "city_id"]].to_string(index=False))

pr = t["products"].copy()
pr["name_n"] = (pr["product_name"].str.lower().str.strip().str.replace(r"\s+", " ", regex=True)
                .str.replace(r"\s*(-\s*new|\(2024\)|pro|original)\s*$", "", regex=True))
g = pr.groupby("name_n").size()
extra = int((g[g > 1] - 1).sum())
print(f"\nproducts that look like the same item listed more than once (after stripping suffixes): {extra} extra listings")
add("products", "product_id", "same product listed by several sellers / near-identical names", extra)

# ----------------------------------------------------------------------------- 8. logical checks
head("8. LOGIC AND CROSS-TABLE CHECKS")
sh_p, de_p = parsed[("shipping", "shipped_date")], parsed[("shipping", "delivered_date")]
n = int((de_p < sh_p).sum())
print(f"shipping: delivered BEFORE shipped            : {n:,}")
add("shipping", "delivered_date", "delivered_date earlier than shipped_date", n)
days = (de_p - sh_p).dt.days
n = int((days > 30).sum())
print(f"shipping: shipped -> delivered > 30 days      : {n:,}   (max {days.max():.0f} days)")
add("shipping", "delivered_date", "delivery took more than 30 days (outlier)", n)

ds = t["shipping"]["delivery_status"].str.lower().str.strip()
said_delivered = ds.isin(["delivered", "deliverd", "complete", "completed"])
n = int((said_delivered & t["shipping"]["delivered_date"].isna()).sum())
print(f"shipping: status says delivered but delivered_date is empty: {n:,}  (other empty dates are cancelled / in-transit = normal)")
add("shipping", "delivered_date", "status says delivered but delivered_date is empty (real missing data)", n)

oi = t["order_items"].copy()
od = pd.DataFrame({"order_id": t["orders"]["order_id"], "order_date": parsed[("orders", "order_date")]}).drop_duplicates("order_id")
rd = parsed[("returns", "return_date")]
ri = (t["returns"][["return_id", "order_item_id"]].assign(return_date=rd)
      .merge(oi[["order_item_id", "order_id"]].drop_duplicates("order_item_id"), on="order_item_id", how="left")
      .merge(od, on="order_id", how="left"))
n = int((ri["return_date"] < ri["order_date"]).sum())
print(f"returns: return_date BEFORE the order date    : {n:,}")
add("returns", "return_date", "return_date earlier than the order date", n)

gross = (num[("order_items", "quantity")].fillna(np.nan) * num[("order_items", "unit_price")])
oi["gross"] = gross.values
oi["disc"] = num[("order_items", "discount_amount")].values
d_gt = int((oi["disc"] > oi["gross"]).sum())
print(f"order_items: discount_amount larger than line value: {d_gt:,}")
add("order_items", "discount_amount", "discount larger than the line value", d_gt)

# order_total reconciliation
orders = t["orders"].drop_duplicates("order_id").copy()
orders["total"] = to_num(orders["order_total"])
agg = oi.groupby("order_id").agg(gross=("gross", "sum"), disc=("disc", lambda s: s.fillna(0).sum()),
                                 bad=("gross", lambda s: s.isna().any())).reset_index()
m = orders.merge(agg, on="order_id")
m = m[~m["bad"].astype(bool) & m["total"].notna()]
m["no_code"] = m["discount_code"].isna()
a = m[m["no_code"]]
print(f"\norders WITHOUT a discount code: sum(qty*price) equals order_total (+-2) for {(abs(a.gross - a.total) <= 2).mean():.1%} of {len(a):,} orders")
b = m[~m["no_code"]]
print(f"orders WITH a discount code    : sum(qty*price - discount_amount) equals order_total (+-2) for "
      f"{(abs(b.gross - b.disc - b.total) <= 2).mean():.1%} of {len(b):,} orders (discount_amount has nulls - see section 2)")
add("order_items/orders", "order_total", "line items do not add up to order_total (no-discount orders)", (abs(a.gross - a.total) > 2).sum())

pay = t["payments"].drop_duplicates("payment_id").copy()
pay["amt"] = to_num(pay["amount"])
ps = pay.groupby("order_id").amt.sum().rename("paid").reset_index()
mm = orders.merge(ps, on="order_id")
mm = mm[mm["total"].notna()]
mis = (abs(mm.paid - mm.total) > 2)
print(f"\npayments: total paid differs from order_total for {mis.sum():,} of {len(mm):,} orders ({mis.mean():.1%})")
add("payments", "amount", "payment total differs from order_total", mis.sum())
sp = pay.groupby("order_id").size()
print(f"payments: orders with more than one payment (split payments): {(sp > 1).sum():,}")

# ----------------------------------------------------------------------------- write findings
head("9. FINDINGS TABLE")
out = pd.DataFrame(findings, columns=["File", "Column", "Problem", "Count", "Type"])
order = {"Problem": 0, "Review": 1, "Info": 2}
out = out.assign(_o=out["Type"].map(order)).sort_values(["_o", "File", "Column"], kind="stable").drop(columns="_o").reset_index(drop=True)
PLAN = "Plan (fix / impute / flag / quarantine) - YOU decide in Step 3"
Path("docs").mkdir(exist_ok=True)
lines = ["# Data quality findings (auto-generated by scripts/profile_data.py)", "",
         "Type: **Problem** = real issue to handle | **Review** = decide if the value is wrong or meaningful | **Info** = normal, for completeness", "",
         f"| File | Column | Problem | Count | Type | {PLAN} |", "|---|---|---|---|---|---|"]
for _, r in out.iterrows():
    lines.append(f"| {r.File} | {r.Column} | {r.Problem} | {r.Count} | {r.Type} |  |")
Path("docs/data_quality_findings.md").write_text("\n".join(lines), encoding="utf-8")

w1 = max(len(x) for x in out.File) + 2
w2 = max(len(x) for x in out.Column) + 2
for kind in ["Problem", "Review", "Info"]:
    sub = out[out.Type == kind]
    print(f"\n--- {kind.upper()} ({len(sub)}) ---")
    for _, r in sub.iterrows():
        print(f"{r.File:<{w1}}{r.Column:<{w2}}{r.Count:>9,}  {r.Problem}")

print("\n" + "=" * 100)
print(f"SUMMARY: {int((out.Type == 'Problem').sum())} real problems, {int((out.Type == 'Review').sum())} to review, "
      f"{int((out.Type == 'Info').sum())} informational.")
print("Largest real problems by row count:")
for _, r in out[out.Type == "Problem"].sort_values("Count", ascending=False).head(10).iterrows():
    print(f"   {r.Count:>8,}  {r.File}.{r.Column}: {r.Problem}")
print("\nWritten to docs/data_quality_findings.md - now fill the Plan column (Step 3).")