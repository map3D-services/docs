#!/usr/bin/env python3
"""Structural and glossary checks for translated pages.

usage: check.py --lang ru [--pages GLOB] [--queue FILE] [--mint]
Exit code 1 if any page fails.
"""
import argparse, fnmatch, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from protect import MENU_RE
from common import (CONFIG, LANGS, ROOT, SCRIPTS, english_pages, read, split_frontmatter, get_title,
                    load_glossary)

IMG = re.compile(r'!\[[^\]]*\]\(([^)]*)\)')   # captures the image path only
TOK = re.compile(r'⟦P\d+⟧')


def words(s):
    # \w misses Devanagari vowel signs and splits Hindi words; include that range so word counts are right
    return len(re.findall(r'[\w\u0900-\u097F]+', s))


def check_page(path, lang, glossary):
    cfg = LANGS[lang]
    tpath = os.path.join(cfg['dir'], path)
    if not os.path.exists(os.path.join(ROOT, tpath)):
        return ['missing']
    en, tr = read(path), read(tpath)
    efm, ebody = split_frontmatter(en)
    tfm, tbody = split_frontmatter(tr)
    probs = []
    if tfm is None or tfm.count('title:') != 1 or not get_title(tfm):
        probs.append('frontmatter')
    if 'i18n:untranslated' in tr:
        probs.append('placeholder-marker')
    if TOK.search(tr):
        probs.append('leftover-token')
    if IMG.findall(tbody) != IMG.findall(ebody):
        probs.append('images')
    if tbody.count('```') % 2:
        probs.append('fence')
    if len(re.findall(r'^```', tbody, re.M)) != len(re.findall(r'^```', ebody, re.M)):
        probs.append('fence-count')
    if re.search(r'\]\(/(menu-commands|appendix|map3d-overview|model-[a-z\-]+)/', tbody):
        probs.append('link-no-lang-prefix')
    for m in re.finditer(r'(?<!!)\[[^\]]*\]\(/([^)#]*)', ebody):
        if f'](/{cfg["dir"]}/{m.group(1)}' not in tbody:
            probs.append('link-missing')
            break
    if tbody.strip() == ebody.strip() and len(ebody.strip()) > 40:
        probs.append('identical-to-english')
    # length: compare word counts (CJK counted by characters)
    if lang == 'cn' or cfg.get('script') in ('japanese', 'han'):
        pass
    elif words(ebody) > 30 and not 0.5 <= words(tbody) / words(ebody) <= 2.2:
        probs.append('length-ratio')
    script = cfg.get('script')
    if script and words(ebody) > 60:
        letters = re.findall(r'[^\W\d_]', re.sub(r'`[^`]*`|\]\([^)]*\)|!\[[^\]]*\]\([^)]*\)', '', tbody))
        hits = re.findall(SCRIPTS[script], tbody)
        thr = 0.12 if script in ('han', 'japanese', 'hangul') else 0.3
        if letters and len(hits) / len(letters) < thr:
            probs.append('script-ratio')
    # glossary: when an English term occurs in the source, the target term should occur in the page
    ebody_prose = MENU_RE.sub(' ', ebody)   # terms inside English menu paths stay in English
    miss = []
    for row in ([] if lang in CONFIG['done_languages'] else glossary):
        t, target = row['term'], (row.get(lang) or '').strip()
        if not target or (row.get('keep_en') or '').strip():
            continue
        if LANGS[lang].get('script') == 'hangul':   # tolerate verb/particle endings: keep the stem of each word
            stems = [w if len(w) <= 2 else w[:len(w) - 2] for w in target.split()]
        elif LANGS[lang].get('script') in ('han', 'japanese'):
            stems = [target.lower()]
        else:   # tolerate inflection: every word of the term must appear, minus its last 3 letters
            stems = [w[:max(3, len(w) - 3)] for w in target.lower().split()]
        low = tbody.lower()
        if re.search(rf'\b{re.escape(t)}\b', ebody_prose, re.I) and not all(x in low for x in stems):
            miss.append(t)
    if miss:
        probs.append('glossary:' + ','.join(sorted(miss)[:5]))
    return probs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', required=True)
    ap.add_argument('--pages', default='*')
    ap.add_argument('--queue', help='write failing pages to this file')
    ap.add_argument('--mint', action='store_true', help='also run mint validate and broken-links')
    ap.add_argument('--only', help='comma list of problem prefixes to report (default all)')
    a = ap.parse_args()
    glossary = load_glossary()
    bad, total = {}, 0
    for p in english_pages():
        if not fnmatch.fnmatch(p, a.pages):
            continue
        fm, body = split_frontmatter(read(p))
        if len(body.strip()) < 5:
            continue
        total += 1
        pr = check_page(p, a.lang, glossary)
        if a.only:
            keep = tuple(a.only.split(','))
            pr = [x for x in pr if x.startswith(keep)]
        if pr:
            bad[p] = pr
    for p, pr in bad.items():
        print(f'FAIL {p}: {", ".join(pr)}')
    print(f'{a.lang}: {total - len(bad)}/{total} pages pass')
    if a.queue:
        with open(a.queue, 'w') as f:
            f.write('\n'.join(bad))
    rc = 1 if bad else 0
    if a.mint:
        for cmd in (['npx', '-y', 'mint@latest', 'validate'], ['npx', '-y', 'mint@latest', 'broken-links']):
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            print(' '.join(cmd[2:]), 'OK' if r.returncode == 0 else 'FAILED')
            rc = rc or r.returncode
    sys.exit(rc)


if __name__ == '__main__':
    main()
