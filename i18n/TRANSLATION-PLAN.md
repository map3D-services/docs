# Plan: translate Map3D into all target languages

## 1. Scope

**Already done:** English, Spanish, French, German, Portuguese (Brazil), Chinese (Simplified). Together they cover about 30 of the 52 target countries.

**English-only countries (no work):** Australia, Botswana, Ghana, Ireland, Namibia, Papua New Guinea, Philippines, South Africa, Tanzania, UK, USA, Zambia, Zimbabwe. Mining professionals there work in English. Skip Swahili, Afrikaans, Tagalog, Tok Pisin and Tigrinya unless a customer asks.

**New languages, in three waves:**

| Wave | Language | Code | Countries | Notes |
|---|---|---|---|---|
| 1 (pilot) | Russian | `ru` | Russia, Kazakhstan, Mongolia, Armenia | Large mining market, strong model support |
| 1 | Japanese | `ja` | Japan | Confirms the pipeline works for CJK text |
| 2 | Korean | `ko` | Korea | |
| 2 | Turkish | `tr` | Turkey | |
| 2 | Indonesian | `id` | Indonesia | |
| 2 | Italian | `it` | Italy | |
| 2 | Arabic | `ar` | Saudi Arabia, Egypt, Morocco, Eritrea | Right to left; check Mintlify rendering first |
| 3 | Swedish, Finnish | `sv`, `fi` | Sweden, Finland | Small audiences; many readers use English |
| 3 | Greek, Bulgarian | `el`, `bg` | Greece, Bulgaria | Verify Mintlify supports the codes |
| 3 | Hindi | `hi` | India | Business use is mostly English; do last or skip |
| Optional | Portuguese (Portugal) | `pt-PT` | Portugal | Variant of pt-BR; mostly spelling and vocabulary |
| Optional | Kazakh, Mongolian, Armenian | `kk`, `mn`, `hy` | Local-language versions | Russian covers most readers; only on request |

Before each wave, confirm Mintlify accepts the language code in `docs.json` and check the TranslateGemma model card for that language. If a language is unsupported or weak in TranslateGemma, Claude translates it directly.

## 2. Approach

Local model (TranslateGemma) drafts, scripts check structure, Claude reviews and corrects, a native speaker spot-checks.

TranslateGemma is a translation-only model. It follows free-form instructions poorly, so the scripts must protect structure and terminology in code instead of relying on prompt rules.

## 3. Shared setup (build once)

1. **Glossary** (`i18n/glossary.csv`): about 150 to 200 core terms, drafted from the existing five languages and the English source. Add each wave's columns as you reach it. A native speaker reviews at least the Russian and Japanese columns.
2. **Translation script** (`i18n/translate.py`):
   - Protect image lines, code fences, links, menu paths and UI strings with placeholders, then restore them after translation.
   - Translate block by block (a paragraph or list at a time), not whole pages.
   - Swap glossary terms where possible, and flag pages where a required term is missing.
   - Call the local TranslateGemma endpoint (Ollama or LM Studio).
   - Write pages with the frontmatter title taken from the `docs.json` group names.
3. **Check script** (`i18n/check.py`):
   - Single `title` in frontmatter.
   - Image markup identical to the English source.
   - Code fences balanced.
   - Internal links carry the language prefix.
   - Length ratio sane, and not identical to English.
   - Script ratio (for example Cyrillic or kana share of characters).
   - Glossary terms present as specified.
   - `mint validate` and `mint broken-links` pass.
4. **Status file** (`i18n/status.csv`): one row per page and language, with states draft, checked, reviewed and human-reviewed. A stale-page check compares each English page's hash against the translation and flags changed pages.
5. **Navigation script:** adds a language to `docs.json` by mirroring the English tree with translated group names.

## 4. Per-language workflow (repeat for each language)

1. Add the glossary column, translate the group names, and add the language to `docs.json` on a branch `translations/<lang>`.
2. Run `translate.py` on all pages. Failed checks get one automatic retry.
3. Run `check.py`. Pages that still fail go to the review queue first.
4. **Claude review** in parallel batches of about 25 pages. Check terminology against the glossary, dropped or added content, placeholders restored in the wrong place, and unnatural phrasing. Fix the files directly. Recurring errors go into the glossary and trigger a re-run of the affected pages.
5. Run `mint validate` and `mint broken-links`, then open a PR for that language.
6. Native-speaker spot-check of 10 to 15 hard pages (analysis options, materials, strength factors). Fixes go in a follow-up PR.

## 5. Timeline and sizing

| Phase | Work | Approx. size |
|---|---|---|
| Setup | Glossary, scripts, model size test on 10 pages | Once |
| Wave 1 | Russian, then Japanese | About 100k words each |
| Wave 2 | Korean, Turkish, Indonesian, Italian, Arabic | Same each; most of the volume |
| Wave 3 | Swedish, Finnish, Greek, Bulgarian, Hindi | Same each |
| Optional | pt-PT, Kazakh, Mongolian, Armenian | pt-PT is small; the others depend on model quality |

That is roughly 1M words across 10 to 12 languages. The local model does the draft, so the main costs are its running time and the Claude review. To cut review cost, review all failing pages plus a sample (say 25%) of the rest, then widen the sample if the error rate is high.

## 6. Risks

- **Domain terms:** a translation-only model doesn't know Map3D meanings ("gouge", "closure", "backfill"). The glossary and the review pass cover this.
- **Source typos and scrambled pages** (such as the index in `global-transform-z-up.mdx`) carry through. Decide once whether to fix them in English first.
- **Right-to-left Arabic** may need theme changes. Test one page before translating the language.
- **Weak languages** (Bulgarian, Kazakh, Mongolian, Armenian): drafts may need heavy correction, in which case direct Claude translation is cheaper.
- **Staleness:** every English edit makes some translations out of date. Run the stale-page check in CI or before each release.
- **Safety:** these docs inform mine design. Label machine-translated languages until a native speaker has reviewed them, or add a short note on those pages.

## 7. Open decisions

1. Which TranslateGemma size and runtime (Ollama or LM Studio) are in use, and what is the endpoint?
2. Are there native reviewers for Russian and Japanese?
3. Should menu paths and UI strings stay in English in all new languages, as in the current ones?
4. Include the optional languages (pt-PT, Kazakh, Mongolian, Armenian)?

## 8. First steps

1. Answer the open decisions above.
2. Build the glossary and the scripts on a branch.
3. Run a 10-page test in Russian and Japanese to pick the model size.
4. Pilot Russian end to end, then Japanese.
5. Roll out waves 2 and 3, one PR per language.
