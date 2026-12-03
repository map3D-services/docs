#!/usr/bin/env python3
"""Draft translations of English pages with the local model.

usage: translate.py --lang ru [--pages 'menu-commands/file-menu/*'] [--limit N] [--force]
"""
import argparse, fnmatch, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from common import (load_glossary, CONFIG, LANGS, english_pages, read, write, split_frontmatter, get_title,
                    page_hash, llm_translate, keep_terms, load_status, save_status, update_status)
from protect import protect, restore

HEAD = re.compile(r'^(\s*#{1,6}\s+)(.*)$')
LIST = re.compile(r'^(\s*(?:[-*+]|\d+[.)])\s+)(.*)$')
CELL_SEP = re.compile(r'^\s*\|?\s*:?-{2,}')


UPPER = {'tr': lambda c: {'i': '\u0130', '\u0131': 'I'}.get(c, c.upper())}   # Turkish dotted/dotless i


CJK_GAP = re.compile(r'(?<=[\u3040-\u9FFF\uFF00-\uFFEF]) (?=[\u3040-\u9FFF\uFF00-\uFFEF])')


MAX_LINE_CHARS = 3000


def has_letters(s):
    return re.search(r'[A-Za-z]{2,}', re.sub(r'\u27e6P\d+\u27e7', '', s)) is not None


def tr_text(text, lang, kt, subst=None):
    """Translate one fragment; returns it unchanged when there is nothing to translate."""
    lead = re.match(r'\s*', text).group(0)
    trail = re.search(r'\s*$', text).group(0)
    core = text.strip()
    if not core:
        return text
    if len(core) > MAX_LINE_CHARS:   # e.g. a 16k-character list: the model times out; keep English for the reviewer
        return text
    tok, mapping = protect(core, kt, subst, UPPER.get(lang))
    if not has_letters(tok):
        return lead + restore(tok, mapping) + trail   # only fixed terms / protected parts: no model call
    res = None
    for _ in range(2):   # the model occasionally drops or duplicates a placeholder; retry once
        out = llm_translate(tok, lang)
        try:
            res = restore(out, mapping)
            break
        except ValueError:
            continue
    if res is None:      # give up on this fragment: keep the English with fixed terms applied
        res = restore(tok, mapping)
    if LANGS[lang].get('script') in ('japanese', 'han'):
        res = CJK_GAP.sub('', res)
    return lead + res + trail


def tr_line(line, lang, kt, subst=None):
    m = HEAD.match(line)
    if m:
        return m.group(1) + tr_text(m.group(2), lang, kt, subst)
    m = LIST.match(line)
    if m:
        return m.group(1) + tr_text(m.group(2), lang, kt, subst)
    if line.lstrip().startswith('|'):
        if CELL_SEP.match(line):
            return line
        cells = line.split('|')
        return '|'.join(tr_text(c, lang, kt, subst) if 0 < i < len(cells) - 1 else c for i, c in enumerate(cells))
    return tr_text(line, lang, kt, subst)


def tr_title(title, lang, kt, subst=None):
    return ' > '.join(tr_text(seg, lang, kt, subst) for seg in title.split(' > '))


LINK_RE = re.compile(r'(?<!!)(\[[^\]]*\]\()/(?!images/|logo/|favicon)')


def prefix_links(text, lang):
    """Internal page links need the language directory: ](/a/b) -> ](/<dir>/a/b)."""
    d = LANGS[lang]['dir']
    return LINK_RE.sub(lambda m: m.group(1) + '/' + d + '/', text) if d else text


def glossary_subst(lang):
    return {r['term']: r[lang].strip() for r in load_glossary()
            if (r.get(lang) or '').strip() and not (r.get('keep_en') or '').strip()}


def translate_page(path, lang, kt, subst=None, title_subst=None):
    fm, body = split_frontmatter(read(path))
    title = get_title(fm)
    new_title = ''
    if title:
        try:
            new_title = tr_title(title, lang, kt, title_subst if title_subst is not None else subst).replace('"', "'")
        except Exception:
            new_title = title   # keep the English title; the reviewer fixes it
    out, in_fence, failed = [], False, 0
    for line in body.split('\n'):
        if line.lstrip().startswith('```'):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        try:
            out.append(tr_line(line, lang, kt, subst))
        except Exception as e:  # keep English for this line; flagged by check.py
            failed += 1
            out.append(line)
    head = f'---\ntitle: "{new_title}"\n---\n' if title else ''
    return head + prefix_links('\n'.join(out), lang), failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', required=True)
    ap.add_argument('--pages', default='*')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--force', action='store_true', help='also redo reviewed pages')
    a = ap.parse_args()
    if a.lang not in LANGS:
        sys.exit(f'unknown language {a.lang}')
    kt = keep_terms()
    subst = glossary_subst(a.lang) if LANGS[a.lang].get('glossary_mode') == 'tokens' else None
    st = load_status()
    todo = [p for p in english_pages() if fnmatch.fnmatch(p, a.pages)]
    done = 0
    for p in todo:
        key = (p, a.lang)
        if key in st and st[key]['state'] in ('reviewed', 'human-reviewed') and not a.force:
            continue
        en = read(p)
        if key in st and st[key]['en_hash'] == page_hash(en) and not a.force:
            continue   # already drafted from this English version (resume)
        if len(en.strip().split('---')[-1].strip()) < 5 and not a.force:
            continue   # title-only stubs are handled by nav.py
        t0 = time.time()
        try:
            text, failed = translate_page(p, a.lang, kt, subst, glossary_subst(a.lang))
        except Exception as e:
            print(f'{p}  FAILED: {e}', flush=True)   # leave it for a re-run
            continue
        write(os.path.join(LANGS[a.lang]['dir'], p), text)
        st[key] = {'page': p, 'lang': a.lang, 'en_hash': page_hash(en), 'state': 'draft', 'model': CONFIG['model']}
        update_status(st[key])
        print(f'{p}  {time.time()-t0:5.1f}s  failed_lines={failed}', flush=True)
        done += 1
        if a.limit and done >= a.limit:
            break


if __name__ == '__main__':
    main()
