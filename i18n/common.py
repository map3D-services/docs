"""Shared helpers: config, page discovery, frontmatter, local-model client."""
import hashlib, json, os, re, time, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
I18N = os.path.join(ROOT, 'i18n')
with open(os.path.join(I18N, 'config.json'), encoding='utf-8') as _f:
    CONFIG = json.load(_f)
LANGS = CONFIG['languages']
NON_EN_DIRS = {v['dir'] for v in LANGS.values()}
SKIP_TOP = NON_EN_DIRS | {'i18n', 'node_modules', '.git'}

# UTF-8 ranges used by the script-ratio check
SCRIPTS = {
    'cyrillic': r'[Ѐ-ӿ]', 'han': r'[一-鿿]',
    'japanese': r'[぀-ヿ一-鿿]', 'hangul': r'[가-힯]',
    'arabic': r'[؀-ۿ]', 'greek': r'[Ͱ-Ͽἀ-῿]', 'devanagari': r'[ऀ-ॿ]',
}


def english_pages():
    """Repo-relative paths of English .mdx pages, sorted."""
    out = []
    for d, dirs, files in os.walk(ROOT):
        rel = os.path.relpath(d, ROOT)
        top = rel.split(os.sep)[0]
        if top in SKIP_TOP:
            dirs[:] = []
            continue
        for f in files:
            if f.endswith('.mdx'):
                out.append(os.path.normpath(os.path.join(rel, f)))
    return sorted(out)


def read(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as f:
        return f.read()


def write(path, text):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(text)


def split_frontmatter(text):
    m = re.match(r'---\n(.*?)\n---\n?(.*)', text, re.S)
    return (m.group(1), m.group(2)) if m else (None, text)


def get_title(fm):
    m = re.search(r'^title:\s*"(.*)"\s*$', fm or '', re.M)
    return m.group(1) if m else None


def page_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]


def prompt_for(text, lang):
    src, sc = 'English', 'en'
    tgt, tc = LANGS[lang]['name'], LANGS[lang].get('code', lang)
    return (f"You are a professional {src} ({sc}) to {tgt} ({tc}) translator. Your goal is to accurately "
            f"convey the meaning and nuances of the original {src} text while adhering to {tgt} grammar, "
            f"vocabulary, and cultural sensitivities.\nProduce only the {tgt} translation, without any "
            f"additional explanations or commentary. Please translate the following {src} text into "
            f"{tgt}:\n\n\n{text}")


def llm_translate(text, lang):
    # tokens never exceed characters, so len(text)+64 is a generous cap that stops runaway generation
    body = json.dumps({"model": CONFIG['model'], "temperature": CONFIG['temperature'],
                       "max_tokens": len(text) + 64,
                       "messages": [{"role": "user", "content": prompt_for(text, lang)}]}).encode()
    last = None
    for attempt in range(CONFIG['retries'] + 1):
        try:
            req = urllib.request.Request(CONFIG['endpoint'], body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=CONFIG['timeout']) as r:
                choice = json.load(r)['choices'][0]
            if choice.get('finish_reason') == 'length':
                raise RuntimeError('output hit the length cap (runaway generation)')
            return choice['message']['content'].strip()
        except Exception as e:  # noqa
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f'model call failed: {last}')


def load_glossary():
    """Return list of dict rows from glossary.csv (empty list if missing)."""
    import csv
    path = os.path.join(I18N, 'glossary.csv')
    if not os.path.exists(path):
        return []
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def keep_terms():
    return [r['term'] for r in load_glossary() if (r.get('keep_en') or '').strip().lower() in ('1', 'y', 'yes', 'true')]


STATUS_PATH = os.path.join(I18N, 'status.csv')
STATUS_FIELDS = ['page', 'lang', 'en_hash', 'state', 'model']


def load_status():
    import csv
    if not os.path.exists(STATUS_PATH):
        return {}
    with open(STATUS_PATH, newline='', encoding='utf-8') as f:
        return {(r['page'], r['lang']): r for r in csv.DictReader(f)}


def update_status(row):
    """Merge one (page, lang) row into status.csv under a file lock, so parallel runs for different languages cannot overwrite each other."""
    import csv, fcntl
    with open(STATUS_PATH + '.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        st = load_status()
        st[(row['page'], row['lang'])] = row
        tmp = STATUS_PATH + '.tmp'
        with open(tmp, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, STATUS_FIELDS)
            w.writeheader()
            for k in sorted(st):
                w.writerow(st[k])
        os.replace(tmp, STATUS_PATH)


def save_status(st):
    import csv
    with open(STATUS_PATH, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, STATUS_FIELDS)
        w.writeheader()
        for k in sorted(st):
            w.writerow(st[k])
