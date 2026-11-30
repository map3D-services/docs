# Implementation plan: translation pipeline

Scope: build the shared setup from `TRANSLATION-PLAN.md` and pilot Russian. Everything lives under `i18n/` on branch `i18n/pipeline`. Python 3 with the standard library plus `requests`, and no other dependencies.

## 1. Layout

```
i18n/
  TRANSLATION-PLAN.md      (exists)
  IMPLEMENTATION-PLAN.md   (this file)
  config.yaml              endpoint, model, languages, paths
  glossary.csv             term, keep_en, es, fr, de, pt-br, cn, ru, ja, ...
  status.csv               page, lang, en_hash, state
  translate.py             draft pages with the local model
  check.py                 structural and glossary checks
  protect.py               placeholder protect/restore (shared module)
  nav.py                   add a language to docs.json
  stale.py                 flag pages whose English changed
  tests/                   unit tests and fixture pages
  README.md                how to run each step
```

## 2. Tasks in order

### Task 1: Config and model connection
- `config.yaml` holds the endpoint URL (OpenAI-compatible `/v1/chat/completions`, which both Ollama and LM Studio serve), the model name, temperature 0, timeout and the language table (code, directory, name).
- Write a tiny client with retries and a connection test.
- Check the TranslateGemma model card for its exact prompt format and language codes, and build the prompt to match.
- Done when: a one-sentence English to Russian call returns text.

### Task 2: Protect and restore (`protect.py`)
- Split a page into frontmatter, then blocks: headings, paragraphs, list items, table rows, code fences, image lines.
- Replace image markup, inline code, URLs and link targets, menu paths (`A > B > C`), UI strings listed in the glossary as `keep_en`, numbers with units and math with tokens such as `⟦P12⟧`.
- Restore tokens after translation. Fail loudly if a token is missing or duplicated. Allow reordering, since a language may move a token within a sentence.
- Done when: unit tests round-trip every existing English page unchanged (protect then restore with no model call gives identical text).

### Task 3: Glossary
- Extract candidate terms from English headings and menu names, and the term pairs already used in the five translated languages (align by file path between English and translated pages).
- Claude drafts about 150 to 200 terms with the existing five columns filled, and `keep_en` set where UI strings stay in English.
- A native speaker adds and reviews the `ru` and `ja` columns.
- Done when: the CSV loads, has no empty cells in the five existing columns, and a reviewer signs off the `ru` and `ja` columns.

### Task 4: Translation script (`translate.py`)
- Usage: `translate.py --lang ru [--pages glob] [--limit N] [--resume]`.
- For each English page: protect, translate each text block (batching short blocks to save calls), apply glossary substitution, restore, assemble, write `<dir>/<path>.mdx`.
- Title comes from `docs.json` (the translated group name) or, for leaf pages, a translated English title.
- Skip pages whose `status.csv` state is reviewed or human-reviewed. Update `status.csv` to `draft`.
- Log each page's time and any failed blocks.
- Done when: five fixture pages translate to Russian and the output passes `check.py`.

### Task 5: Check script (`check.py`)
- Checks per page: single `title`, images identical, fences balanced, internal links have the language prefix, no leftover tokens, length ratio within range, not identical to English, script ratio for the language, glossary terms present.
- Output a table and a non-zero exit code on failures. A `--fix-queue` option writes failing pages to a list for retry.
- Also runs `mint validate` and `mint broken-links` when asked.
- Done when: it passes all 545 appendix files from the last translation round (a regression test) and fails on deliberately broken fixtures.

### Task 6: Nav and status tooling
- `nav.py --lang ru`: mirrors the English tree under a new language entry in `docs.json` with the glossary's group-name translations, and creates the title-only landing stubs.
- `stale.py`: hashes each English page, compares with `status.csv`, prints pages that need a refresh.
- Done when: adding and removing a test language leaves `docs.json` unchanged.

### Task 7: Model size test
- Run 10 representative pages (a short menu page, a long analysis page, a table-heavy materials page, a page with formulas) in Russian and Japanese on each model size available.
- Score by `check.py` pass rate, speed and Claude's review of the drafts. Pick the size.
- Done when: a size is chosen and the numbers are recorded in the README.

### Task 8: Russian pilot
1. Add `ru` with `nav.py`.
2. Run `translate.py --lang ru` on everything, then `check.py`, then one retry round for failures.
3. Claude review in parallel batches of about 25 pages. Fixes go straight into the files, and recurring errors go into the glossary and re-run the affected pages.
4. `mint validate`, `mint broken-links`, then a PR `translations/ru`.
5. Native-speaker spot-check of 10 to 15 pages.
- Done when: the PR is merged and the review notes list the error categories found.

### Task 9: Japanese, then retrospective
- Repeat Task 8 for Japanese. Use the results from both languages to adjust the prompt, chunking and glossary, and update the README.

## 3. Acceptance criteria for the pipeline

- Every step is repeatable from the README with one command.
- The regression test passes on the existing 5 languages.
- A new language needs only a glossary column, the config entry and the run commands.
- No English source file is modified by any script.

## 4. Risks in the build itself

- **Placeholder reordering:** a language may move a token to a different position in the sentence. Allow reordering but require every token exactly once.
- **Long pages:** very long blocks (the index in `global-transform-z-up.mdx`) can exceed the context window. Chunk by line and skip pages above a size limit for manual handling.
- **Model drift between runs:** pin the model version and temperature 0, and record the model name in `status.csv`.
- **Runtime throughput:** estimate pages per hour after Task 7 and plan the batch schedule from it.

## 5. What is needed to start

1. The runtime (Ollama or LM Studio), endpoint, and which TranslateGemma sizes are installed.
2. Whether Claude can run the model from the session, or whether the user runs `translate.py` and Claude only reviews the output.
3. Whether UI strings and menu paths stay in English in new languages.
