#!/usr/bin/env python3
"""List translated pages whose English source changed since they were drafted.

usage: stale.py [--lang ru]
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import english_pages, read, page_hash, load_status

ap = argparse.ArgumentParser()
ap.add_argument('--lang')
a = ap.parse_args()
st = load_status()
pages = {p: page_hash(read(p)) for p in english_pages()}
n = 0
for (page, lang), row in sorted(st.items()):
    if a.lang and lang != a.lang:
        continue
    if page not in pages:
        print(f'{lang} {page}: English page removed')
        n += 1
    elif pages[page] != row['en_hash']:
        print(f'{lang} {page}: English changed (state={row["state"]})')
        n += 1
print(f'{n} stale')
sys.exit(1 if n else 0)
