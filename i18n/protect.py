"""Replace parts of a line that must not be translated with tokens, then restore them."""
import re

TOKEN = '⟦P{}⟧'            # ⟦P12⟧
TOKEN_RE = re.compile(r'⟦P(\d+)⟧')

# Words that can start a sentence right before a menu path, e.g. "Select Plot > Stress".
LEAD_WORDS = {'Select', 'Click', 'Choose', 'Use', 'Activate', 'See', 'Go', 'Open', 'Press', 'The', 'A',
              'An', 'In', 'Under', 'From', 'Then', 'To', 'Also', 'Note', 'Run', 'Set', 'Enable',
              'Disable', 'Turn', 'Pick', 'Toggle', 'Access', 'Via', 'Using', 'On', 'Or', 'And', 'If'}

_W = r"[A-Z0-9][\w\-/\.']*"
_SEG = rf"[A-Z][\w\-/\.']*(?: (?:(?:of|and|for|in|the|on|to) )?{_W})*"
MENU_RE = re.compile(rf"(?<![\u27e6\w]){_SEG}(?: > {_SEG})+")
PATTERNS = [
    re.compile(r'!\[[^\]]*\]\([^)]*\)'),           # image markup
    re.compile(r'`[^`\n]+`'),                      # inline code
    re.compile(r'(?<=\])\([^)]*\)'),               # link target (keeps link text translatable)
    re.compile(r'https?://[^\s)\]>]+'),            # bare URLs
    re.compile(r'</?[A-Za-z][^>\n]*>'),            # HTML / JSX tags
    re.compile(r'\{/\*.*?\*/\}'),                  # MDX comments
]


def _trim_lead(path):
    """Remove leading sentence words from a menu path; return (lead, path)."""
    lead = ''
    parts = path.split(' ')
    while parts and parts[0] in LEAD_WORDS and len(parts) > 1:
        lead += parts.pop(0) + ' '
    return lead, ' '.join(parts)


def protect(text, keep_terms=(), subst=None, upper=None):
    """Return (tokenised_text, mapping). `subst` maps an English term to its fixed target-language term."""
    mapping = []

    def put(m):
        mapping.append(m.group(0))
        return TOKEN.format(len(mapping) - 1)

    for pat in PATTERNS:
        text = pat.sub(put, text)

    def menu(m):
        lead, path = _trim_lead(m.group(0))
        if ' > ' not in path:
            return m.group(0)
        mapping.append(path)
        return lead + TOKEN.format(len(mapping) - 1)
    text = MENU_RE.sub(menu, text)

    for term in sorted(keep_terms, key=len, reverse=True):
        if term:
            text = re.sub(rf'(?<![\w⟦]){re.escape(term)}(?![\w⟧])', put, text)
    for term, target in sorted((subst or {}).items(), key=lambda kv: -len(kv[0])):
        def sub(m, target=target):
            first = m.group(0)[0]
            up = upper or str.upper
            mapping.append(up(target[0]) + target[1:] if first.isupper() and target[0].islower() else target)
            return TOKEN.format(len(mapping) - 1)
        text = re.sub(rf'(?<![\w\u27e6])({re.escape(term)})(?:s|es)?(?![\w\u27e7])', sub, text, flags=re.I)
    return text, mapping


def restore(text, mapping):
    """Put originals back. Every token must appear exactly once."""
    found = [int(i) for i in TOKEN_RE.findall(text)]
    if sorted(found) != list(range(len(mapping))):
        raise ValueError(f'token mismatch: expected {len(mapping)}, found {sorted(found)}')
    # tokens can nest (a menu path inside a protected span is not possible by construction)
    return TOKEN_RE.sub(lambda m: mapping[int(m.group(1))], text)
