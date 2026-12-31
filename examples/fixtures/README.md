# Feature-test fixtures

Self-contained documents that exercise one feature the canonical module
templates don't. Unlike the visual packs in [`../scenarios/`](../scenarios/)
(local-only, pixel-diffed), these are **registered in `smoke_test.py`'s `MODULES`
list**, so they build on every push alongside the real modules and assert their
expected text via `EXPECT_TEXT`.

## Layout

```
examples/fixtures/
  <Module>/                 # capitalized like the module it builds on
    <entry>.tex             # the file named in MODULES
    coursemeta.tex          # optional — ship one to control metadata
    <siblings>.tex          # optional — banks, includes (copied into the build dir)
```

`build_one` copies every sibling file into the isolated build dir and pulls in
the root `.sty`/`.lua` plus each module's `.cls`, so a fixture can `\loadbank` a
sibling or use any module's class.

## Current fixtures

| Module | Entry | Exercises |
|--------|-------|-----------|
| `Exams` | `fix-test.tex` (+ `fix-bank.tex`) | the `\problem{id}[a=1,b=2]` fix-overrides syntax |
| `Exams` | `cols-test.tex` | `{cols}` around `{parts}`, the one tagged `{cols}` the accessible gate builds; `test_cols_tagged_layout.py` asserts that the tagged copy keeps the two columns |
| `Metadata` | `metadata-test.tex` (+ `coursemeta.tex`) | `course-metadata.sty`'s arbitrary-key catch-all + `\Get<Key>` derivation |
| `Notes` | `theorem-numbering.tex` | didactic's shared-counter, section-based theorem numbering (`Theorem 1.1`, `Definition 1.2`, … resetting per `\section`) |
| `Notes` | `solution-numbering.tex` | repeated `\solution` / `\answer` / `\pf` lead-ins and `{solution}` / `{answer}` boxes in one problem numbered "Solution 1.", "Solution 2.", …, a lone one left "Solution."; `test_solution_numbering.py` also builds it after one pass |
| `Notes` | `challenge-solution-display.tex` | a gated `\solution` / `\answer` / `\pf` in `{challenge}`, `{challenge*}` or `{exercise}` whose body ends on `align*` or `\[…\]`; the tagged build must log no tagpdf error, and the student copy must still drop every gated body |
| `Notes` | `tasks-tagging.tex` | nine `{tasks}` grids in the accessible build: veraPDF for the nesting, `tagged=` counts for the list structure (one item per task, label before body) |
| `Schedule` | `quiz-canceled.tex` | `\quizcanceled` in the plain and the tagged build: the word "(canceled)" is in the text beside the struck title, and only there |
| `MathML` | `nth-root-mathml.tex` | two or more `\sqrt[n]{…}` in ONE formula — the shape that aborts a tagged build under `mathml-SE` |
| `MathML` | `nth-root-toc.tex` | the same abort in a document whose table of contents adds a page (5 pages on a pass with no `.toc`, 6 after), which a tagged build needs a third pass to settle |

## Adding a fixture

Drop `examples/fixtures/<Module>/<entry>.tex` (self-contained, with any siblings
it needs), then add an entry to `EXAMPLES` in `examples/manifest.py` — with
`expect=` single-token markers if it should assert rendered text
(`smoke_test.py` derives its module list and `EXPECT_TEXT` from the manifest).
Run `python smoke_test.py examples/fixtures/<Module>` to check it.

A fixture about the tagged PDF can also declare `tagged=`, the exact number of
structure elements of each standard type its accessible build must carry, for
example `tagged={"L": 11, "LI": 27}`. veraPDF checks that a structure tree is
legal; `tagged=` checks that it is the tree the page calls for. It is read only
by `python smoke_test.py --accessible`.

A directory may hold **several** fixtures: expectations are keyed by
`(module, template)`, so each one keeps its own `expect`/`absent`/`artifact`/`tagged`
list. Put a fixture in the directory of the module it builds on, and reach for a
new `<Module>` directory only when it genuinely builds on a different class —
not to dodge a name collision. (Until 2026-08-31 those lists were keyed by
module alone and the second fixture in a directory silently erased the first
one's assertions, so the guidance used to be the opposite.)
