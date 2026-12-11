# Changelog — SwarmblyLCE

Earlier versions are described in their release notes (v0.1.0, v0.1.1) and in `docs/`.

## Unreleased

- Packaging: the licence is declared as an SPDX expression (`license = "AGPL-3.0-or-later"`, PEP 639) instead of a table plus a classifier, which newer setuptools reports as deprecated; `setuptools>=77` is required to build.
- README: how to clone without the R11 adapter weights that remain in the history (`--filter=blob:limit=1m`), why the history is kept, the C1 package in the repository map, and the test count (125).
- Recorded results no longer carry absolute paths of the machine that produced them (`results/**/*.json`): paths are relative to the repository.

## 0.2.1 — Glossaries as people write them (2026-11-17)

Released with Swarmbly App 0.6.0 and Swarmbly AI 3.3.0. The research results of 0.1.x and the C1 behaviour of 0.2.0 are unchanged, except for the glossary formats below.

- **Glossary formats.** Besides one pair per line (`term = equivalents`, also `→`, `->`), a glossary may be a Markdown table (the first column is the term, the second its equivalent; the header row is skipped), put several pairs on one line separated by `;`, write a term as code or in bold (`` `P1` ``, `**P1**`), and continue an entry's equivalents on an indented line. In the sealed banks v3 of Swarmbly AI 3.3, one glossary was a table and the other had three pairs on one line and code-formatted terms: C1 read none of their entries, and the questions that used one of their terms failed. `passages.glossary_lines` reads every format for `glossary_entries`, `glossary_avoid` and `glossary_meta`.

## 0.2.0 — Level C1 in the package (2026-11-09)

Released with Swarmbly App 0.4.0 and Swarmbly AI 3.1.0, which use it for projects, stable citations and the glossary. C1 is measured as part of the app (Swarmbly AI 3.1.0 release notes); the research results of 0.1.x are unchanged.

- **`swarmbly_lce.c1`**: retrieval over the user's own documents, moved from Swarmbly App 0.3.1 so that every client uses the same C1, unchanged in behaviour.
  - `readers`: plain text from text, Markdown, Word, HTML and PDF (with `pdftotext`).
  - `passages`: paragraphs (headings kept with the paragraph below them), tokens, BM25.
  - `index.SourceIndex`: retrieval over a set of folders, with model keywords and glossary equivalents at half weight and optional fusion with local embeddings; the personal glossary; one cache for several sets of folders (personal sources, each project).
- **Stable citations.** Every paragraph carries `doc:<sha12>#p<n>`: the first 12 hex digits of the SHA-256 of the file and the paragraph's position. A citation does not depend on where the folder lives, so a project moved or restored on another computer still resolves its old citations (`SourceIndex.resolve`). If the file changes, its old citations stop resolving, and that is reported.
- **PDF without poppler.** Where `pdftotext` is not installed (a Mac without Homebrew), PDFs are read with `pypdf` (extra `pdf`) instead of being left out; `pdftotext` stays the first choice.
- **Fusion keeps unrelated passages out.** With local embeddings, a passage that shares no word with the question enters only if its meaning is close to the best match (cosine within 0.10); before, fusion always returned *k* passages, related or not.
- **Glossary equivalents one by one.** In `term = eq1, eq2, eq3`, any single equivalent in a question now brings the term and the others (before, all of them had to appear together).
- **Corrected forms.** A glossary line `term = equivalents | no: wrong, wrong` lists forms the user corrected: they are never equivalents (they do not widen a search) and `SourceIndex.glossary_avoid` returns them as `{wrong: right}` for the application to enforce.
- **Glossary metadata.** After `|`, a glossary line may also carry `distinto: X` (a different concept the user does not want confused with this one), `wd: Q…` (the Wikidata item the user chose) and `en:`/`es:` labels. None of them is ever an equivalent; `SourceIndex.glossary_meta` returns them per term.
- Tests: `tests/test_c1.py`, on fictitious data.
