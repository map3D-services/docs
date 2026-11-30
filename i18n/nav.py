#!/usr/bin/env python3
"""Add (or remove) a language in docs.json by mirroring the English navigation.

usage: nav.py --lang ru [--remove] [--groups-only]
Group names come from i18n/groups/<lang>.json (created and filled by the model on first run;
review it, then re-run). Landing pages for groups with a `root` are created as title-only stubs.
"""
import argparse, copy, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import LANGS, ROOT, I18N, write, llm_translate


def walk_groups(node, out):
    if isinstance(node, dict):
        if 'group' in node:
            out.append(node['group'])
        for v in node.values():
            walk_groups(v, out)
    elif isinstance(node, list):
        for v in node:
            walk_groups(v, out)


def mirror(node, d, names, stubs):
    if isinstance(node, str):
        return f'{d}/{node}'
    if isinstance(node, list):
        return [mirror(x, d, names, stubs) for x in node]
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k == 'group':
                out[k] = names[v]
            elif k == 'root':
                out[k] = f'{d}/{v}'
                stubs.append((v, names[node['group']]))
            elif k in ('pages', 'groups'):
                out[k] = mirror(v, d, names, stubs)
            else:
                out[k] = v
        return out
    return node


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', required=True)
    ap.add_argument('--remove', action='store_true')
    a = ap.parse_args()
    cfg = LANGS[a.lang]
    path = os.path.join(ROOT, 'docs.json')
    with open(path, encoding='utf-8') as f:
        raw = f.read()
    docs = json.loads(raw)
    langs = docs['navigation']['languages']
    langs[:] = [x for x in langs if x['language'].lower() != cfg['docs_code'].lower()]
    if not a.remove:
        en = next(x for x in langs if x['language'] == 'en')
        eng = []
        walk_groups(en['groups'], eng)
        gpath = os.path.join(I18N, 'groups', f'{a.lang}.json')
        names = json.load(open(gpath, encoding='utf-8')) if os.path.exists(gpath) else {}
        for g in dict.fromkeys(eng):
            if g not in names:
                names[g] = llm_translate(g, a.lang)
        os.makedirs(os.path.dirname(gpath), exist_ok=True)
        with open(gpath, 'w', encoding='utf-8') as f:
            json.dump(names, f, ensure_ascii=False, indent=2)
        stubs = []
        entry = {'language': cfg['docs_code'], 'groups': mirror(en['groups'], cfg['dir'], names, stubs)}
        langs.append(entry)
        for root, title in dict.fromkeys(stubs):
            write(f'{cfg["dir"]}/{root}.mdx', f'---\ntitle: "{title}"\n---\n\n')
    indent = 2 if raw.startswith('{\n  "') else 4
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(docs, f, indent=indent, ensure_ascii=False)
        f.write('\n')
    print(('removed ' if a.remove else 'added ') + a.lang)


if __name__ == '__main__':
    main()
