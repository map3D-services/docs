#!/usr/bin/env python3
"""Build glossary.csv candidates from the existing translations.

Pairs are taken from page titles split on ' > ' (equal segment counts) and from docs.json group names.
The most frequent translation per language wins. Empty columns for new languages are left for review.
"""
import collections, csv, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import CONFIG, LANGS, ROOT, I18N, english_pages, read, split_frontmatter, get_title

DONE = CONFIG['done_languages']
NEW = [l for l in LANGS if l not in DONE]
votes = {l: collections.defaultdict(collections.Counter) for l in DONE}


def add(lang, en, tr):
    en, tr = en.strip(), tr.strip()
    if en and tr and en != tr and len(en) < 60:
        votes[lang][en][tr] += 1


for p in english_pages():
    et = get_title(split_frontmatter(read(p))[0] or '')
    if not et:
        continue
    for l in DONE:
        tp = os.path.join(LANGS[l]['dir'], p)
        if not os.path.exists(os.path.join(ROOT, tp)):
            continue
        tt = get_title(split_frontmatter(read(tp))[0] or '')
        if not tt:
            continue
        es, ts = et.split(' > '), tt.split(' > ')
        if len(es) == len(ts):
            for a, b in zip(es, ts):
                add(l, a, b)

with open(os.path.join(ROOT, 'docs.json'), encoding='utf-8') as f:
    nav = json.load(f)['navigation']['languages']
by = {x['language'].lower(): x for x in nav}


def groups(node, out):
    if isinstance(node, dict):
        if 'group' in node:
            out.append(node['group'])
        for v in node.values():
            groups(v, out)
    elif isinstance(node, list):
        for v in node:
            groups(v, out)


en_groups = []
groups(by['en']['groups'], en_groups)
for l in DONE:
    code = LANGS[l]['docs_code'].lower()
    tg = []
    groups(by[code]['groups'], tg)
    if len(tg) == len(en_groups):
        for a, b in zip(en_groups, tg):
            add(l, a, b)

with open(os.path.join(I18N, 'core_terms.json'), encoding='utf-8') as f:
    CORE = json.load(f)
terms = sorted({t for l in DONE for t in votes[l]} | set(CORE), key=str.lower)
with open(os.path.join(I18N, 'glossary.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['term', 'keep_en'] + DONE + NEW)
    for t in terms:
        row = [t, '']
        for l in DONE:
            c = votes[l].get(t)
            row.append(c.most_common(1)[0][0] if c else '')
        w.writerow(row + [CORE.get(t, {}).get(l, '') for l in NEW])
print(len(terms), 'terms')
