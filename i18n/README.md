# i18n pipeline

Local model (TranslateGemma via Ollama) drafts, scripts check structure, Claude reviews, a native speaker spot-checks.
See `TRANSLATION-PLAN.md` and `IMPLEMENTATION-PLAN.md`. Standard library only, Python 3.

| File | Purpose |
|---|---|
| `config.json` | endpoint, model, language table (`dir`, `docs_code`, `script`, `glossary_mode`) |
| `glossary.csv` | term, keep_en, one column per language. Rebuilt by `glossary_extract.py` from the five finished languages plus `core_terms.json` |
| `core_terms.json` | hand-curated domain terms (ru, ja) merged into the glossary. Edit this, not the CSV |
| `protect.py` | swaps links, images, code, menu paths and fixed terms for `⟦P#⟧` tokens, and restores them |
| `translate.py` | drafts pages (`--lang ru --pages 'glob' --limit N --force`) |
| `check.py` | structural and glossary checks (`--lang ru --queue failing.txt --mint`) |
| `nav.py` | adds or removes a language in `docs.json`, creates landing stubs |
| `stale.py` | lists translations whose English source changed |
| `status.csv` | per page and language: `draft`, `reviewed` or `human-reviewed` (reviewed pages are skipped by `translate.py`) |
| `groups/<lang>.json` | translated nav group names (model-drafted; **review before shipping**) |
| `tests/` | `python3 i18n/tests/test_protect.py` |

## Run a language

1. Add a column for the language in `config.json` (and fill `core_terms.json` if possible), then `python3 i18n/glossary_extract.py`.
2. `python3 i18n/translate.py --lang ru` (about 1 s per sentence on the 4B model; use `--limit` to test).
3. `python3 i18n/check.py --lang ru --queue /tmp/fail.txt`; re-translate failures with `--pages`.
4. Claude review of the drafts against the glossary, then set the page state to `reviewed` in `status.csv`.
5. `python3 i18n/nav.py --lang ru`, review `groups/ru.json`, run `check.py --mint`, open a PR.

## Notes

- `glossary_mode`: `tokens` replaces glossary terms with fixed translations before the model runs (good for ja, ko, cn, which don't inflect); `check` only reports missing terms (use for ru, tr, ar, which inflect).
- Menu paths such as `Plot > Stress > S1` stay in English, like the existing translations.
- Regression: `check.py` passes the five finished languages (`for l in es fr de pt-br cn; do python3 i18n/check.py --lang $l; done`).
- The 4B model mistranslates domain terms and short UI strings (for example "Stress" became "Стресс"), so the Claude review pass is required.

## Running several languages at once

`translate.py` merges each finished page into `status.csv` under a file lock, so runs for different languages can share one working tree. The local model serves one request at a time by default; to get a real speedup set `OLLAMA_NUM_PARALLEL=4` (macOS app: `launchctl setenv OLLAMA_NUM_PARALLEL 4`, then restart Ollama). A 4-slot setup measured about 2.5x on short sentences, but long pages dominate the run time (one page can take minutes to hours), so expect far less in practice. `.gitattributes` marks `status.csv` as `merge=union` so parallel language branches rebase without conflicts (GitHub's web merge ignores this; rebase locally first).
