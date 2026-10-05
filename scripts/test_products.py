import sys
sys.path.insert(0, 'include')
import pandas as pd
import re
from nexusmart.vocab import canon_lookup, CATEGORY_MAP
from nexusmart.parsing import parse_money

df = pd.read_csv('data/input/batch_01_main/products.csv')

def norm_pname(name):
    if not isinstance(name, str):
        return ''
    s = name.lower().strip()
    s = re.sub(r'\s+', ' ', s)
    s = re.sub(r'\s*(-\s*new|\(2024\)|pro|original)\s*$', '', s)
    return s.strip()

df['name_n'] = df['product_name'].apply(norm_pname)
groups = df.groupby('name_n').filter(lambda x: len(x) > 1).groupby('name_n')
print(f'Total groups with len > 1: {len(groups)}')
for i, (name, g) in enumerate(groups):
    if i >= 10:
        break
    print(f'\n--- Group {i+1}: norm_name="{name}" ---')
    for _, row in g.iterrows():
        print(f"  ID={row['product_id']} | RawName='{row['product_name']}' | Brand='{row['brand']}' | Cat='{row['category']}' | Price='{row['list_price']}' | Seller={row['seller_id']}")
