# Changelog

All notable changes to TeXLib are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions correspond to git tags.

## [Unreleased]

### Added

- **`\term{word}` marks the word a definition defines.** It sets the word in
  bold, and `\texlibtermstyle` restyles every term at once. Defined in
  `texlib-utilities.sty`, so `didactic`, `pset` and `report-card` have it; a
  document that defines its own `\term` keeps it.

- **`\scorepage*` puts a blank grading table in the instructor's copy
  only.** It is `\scorepage`'s page, left out of the student copy and the
  `solutions` key, and it counts as a rubric for the variant planner, so a
  default build makes the instructor's copy that carries it. The page parity
  check (`\TeXLibGhostInk`) skips it, since it is a page the student copy does
  not have.

- **Reading aids for lecture notes (`texlib-pedagogy.sty`, loaded by
  `didactic`).** `{slogan}` states a result in words, in its own box numbered
  with the theorems like a proposition (`{slogan*}` unnumbered; also in
  `pset`, which has no off switch for it). Three boxes
  open a section: `{ataglance}` (its results), `{whycare}` (what it is for) and
  `{inarush}` (what a reader in a hurry cannot skip), with `\keyitem{label}{text}`
  for a linked list of results and `\skipto{label}` for a one-line skip.
  `\why{key}` prints a small "(why?)" link into a `{whyappendix}` of
  `{whyentry}` answers; an appendix prints only the entries its document asks
  for, each with links back to the pages that asked. Each aid has a key in
  `texlib-coursemeta.sty` (`slogans`, `at-a-glance`, `why-care`, `in-a-rush`,
  `why-links`), on unless set to `false` as a class option or in
  `coursemeta.tex`; an aid that is off prints nothing.

- **An exam can write its students' "what to expect" handout.** With
  `exam-overview = true`, a default `autoexam` build also writes
  `<base>_overview.pdf`: the exam's date, its problem and page count, the
  sections it covers, one row per problem (section, description, points, where
  to study) and the exam's instructions, with no problem statement. It is read
  from the exam's body, so it cannot drift from the exam, and its rows follow
  `\shuffle[pages]` (by page) or `\shuffle` (unnumbered).
  `\problemoverview{id}{summary = ..., study = ...}` describes a problem for one
  exam; a bank's `summary` and `study` keys do it for every exam, and its
  `topic` is the fallback (`\overviewtopic{ibp}{Integration by parts}` names a
  topic once for a course). It is the new `overview` build variant
  (`\ShowOverview`), planned only when the key is on, and build mode `overview`
  writes it alone. Bank header values may now hold a comma inside braces. A
  problem's `section` may be a range (`2.1--2.2`) or a braced list
  (`{R.12, 5.6}`); "Sections covered" counts each section it names once and
  joins consecutive sections of a chapter with a dash ("2.1--2.3, 2.5").

- **Exam and review aids (`texlib-examaids.sty`, loaded by `autoexam`, `quiz`,
  `bank` and `didactic`).** `\checkanswer[prompt]` asks for a check after a
  part, with no points; `check-answers = false` drops every prompt, so a bank
  problem can carry one for the review and print without it on the exam.
  `\recallblank[width]{answer}` is a blank to fill from memory, the same size in
  every copy, with the answer on it in a key. `\essaylines[spacing]{n}` rules
  `n` lines for an answer in sentences; a compact key drops them.

- **The default exam instructions say that answers do not propagate between
  parts.** `autoexam-instructions.tex` has the line "Answers will not
  propagate for multipart questions." after the partial-credit item. A course
  with its own `exam-instructions-file` is unchanged.

- **`show-section = false` keeps the section number off a document.** A set
  `course-section` is still printed by default, on the exam cover, the quiz
  header and every `\GetTermSection` header. Given as a class option, the new
  key hides it for one document, such as a common final written for every
  section; set in `coursemeta.tex`, it hides it for a whole course. The quiz
  header now asks the same question, so a quiz with no `course-section` no
  longer prints a bare "Section". `\IfShowSectionTF{yes}{no}` is the test, for
  a document that prints the section itself.

- **`header-depth` sets how deep the lecture-notes header follows the
  outline.** `header-depth = section` keeps the top-right header on the
  current section, and `subsection` stops it there. Unset, or
  `subsubsection`, keeps the header as it was. A value the class does not know
  is reported and treated as unset. Set it as a class option for one set of
  notes or in `coursemeta.tex` for a course.

- **`\shuffle[choices]`: shuffle the multiple-choice options, not the
  problems.** Every problem stays where it was authored in every version, and
  each multiple-choice problem's options are shuffled (and `[choose=m]`
  selects) as under `\shuffle`. Problem order and option order can now be
  switched apart: `\shuffle` for both, `\shuffle[pages]` for pages and options,
  `\shuffle[choices]` for options alone, no `\shuffle` for neither.

- **An instructor's copy is the student copy with ink added.** In an
  inline-key document (`\keylayout{inline}`, the default) the grading footer,
  the rubric and common errors under an answer, now has its room in every
  copy: the student copy and the `solutions` key keep it blank, and the
  instructor's copy draws into it. It used to be left out of the student copy,
  so the instructor's copy made room for it and moved what followed. The
  cover keeps the name line and the postscript in a key, and writes the copy's
  label ("Instructor Version") on the name line, so the cover is the student's
  too. A `{partsolution}` gets the same footer as a `{solution}`, its common
  errors beside its rubric, where it used to print a bare rubric box and set
  `{commonerrors}` wherever it was written. The footer goes beside the
  worked answer, at the right of the solution's box, when the answer's lines
  leave room for it (`texlib_keyfit.work_right` reads how far right their ink
  reaches), and under it otherwise: a worked answer written line by line
  leaves most of the box empty, and set beside it the footer usually costs no
  height.

- **`\award{n}`: the points a line of the answer earns.** Written at the end
  of a line of a worked solution, it prints "+n" in the right margin of an
  instructor's copy, beside that line, and nothing elsewhere. In a display it
  is the equation's tag, and in an `{align*}` it is counted once although
  amsmath sets each row twice. The awards of a solution must add up to the
  points of the problem or part it answers; a build that shows rubrics stops
  with an error naming it when they do not.

- **`\TeXLibGhostInk`, a parity check.** Defined ahead of an instructor or key
  build, it typesets every answer, footer, mark and `{sketchaxes}` answer and
  draws none of them, nor the header's page points or the cover's label. The
  result must be the student copy pixel for pixel.
  `test_rubric_inline_parity.py` (run by `smoke.yml`) holds an instructor copy
  and a key to that, cover included.

- **`\shuffle[pages]` — permute whole PAGES between versions, not individual
  problems.** Plain `\shuffle` preserves the authored per-page *counts* and
  refills them from a permutation of every problem in the section, so a page
  authored as "two short problems" can receive two full-page ones and overflow.
  The new grain permutes the page **blocks**: each page keeps the problems
  authored on it, in their authored order, and only its position in the paper
  changes. A paper that fits in one version therefore fits in all of them, which
  is what a page-laid-out exam needs. Under `[pages]` the `\newpage`s in the
  driver become structure rather than layout — they define the blocks that
  travel. MC option shuffling is on either way, and `\shuffle` with no argument
  is unchanged. Written for a twelve-version exam whose two graph-bearing
  problems each own a page.

- **A key's center header reads the points on each page.** On a copy that
  shows solutions (`solutions`, `instructor`), every numbered exam page of an
  `autoexam` document is headed "14 points" or "1 point": the total of the
  questions and parts that begin on that page. A page where no pointed item
  begins has an empty center, and so do the cover, `\blankpage` leaves and
  every page of a student copy. A value counts where its own question or part
  begins, so a compact key that breaks a problem across two pages splits its
  part points between them; a `\keylayout{inline}` key has the student copy's
  pages and therefore that paper's totals. Extra credit is not counted. The
  totals are recorded per copy against `autoexamabspage`, which never resets.
  `exam.cls`'s own `\pointsonpage` is keyed on `\thepage`, which every copy
  restarts at 1, so it would add the copies of a versioned exam together.
  Checked on a twelve-version `\shuffle[pages]` exam (50 points on four pages,
  14 + 14 + 10 + 12): all 48 key pages carry the total of the problems printed
  on them, and no word on any student page moved. New fixture
  `pagepoints-test.tex`, asserted by `test_engine_correctness.py`.

- **`{sketchaxes}` — the grid a graphing problem is answered on, with the answer
  as its body.** `\begin{sketchaxes}[<scale>]{xmin}{xmax}{ymin}{ymax}` …
  `\end{sketchaxes}` prints a blank labeled grid on a student copy and the same
  grid with its body drawn on it on every copy that shows solutions. A bank that
  put a blank grid in the stem and a second, filled grid inside `{partsolution}`
  printed both in a key: on a twelve-version Math 126 exam the key ran 9 pages a
  version against the student copy's 7, and with `{sketchaxes}` it runs 7. The
  body is TikZ in grid units; `\sketchwindow` is the grid's rectangle, for
  `\clip`; the star drops the y tick labels. A student copy discards the body
  unread, and `test_mode_effects.py` checks that in every mode of `autoexam` and
  `quiz`. Defined in `texlib-problembank.sty`, so every class that draws from a
  bank has it. On a three-problem probe the tagged student copy passes PDF/UA-2
  with 0 failed checks, and the tagged solutions copy reports the same 10 failed
  checks with the grids as without them: a shown `{partsolution}` already fails
  four Table 5 rules there, and `{sketchaxes}` adds none.

  The grid lines are stroked in `\sketchgridcolor` at width `\sketchgridwidth`,
  `black!40` and `0.3pt` by default, and a course changes either with
  `\renewcommand`. The first draft of the environment hardcoded `black!18` at
  TikZ's 0.2pt help-line width, and printed Math 126 exams came back with some
  of those lines missing (reported 2026-10-07). The default is the weight that course
  then overlaid on the grid from its preamble, and `\graph` in `autoexam`
  already draws its dashed grid in `black!40`. No template, fixture or scenario
  draws a `{sketchaxes}`, so no visual reference changes.

- **`\texlibpartsolheader` — a `{partsolution}`'s header, set apart from
  `{solution}`'s.** It defaults to `\texlibsolheader`, so no document changes
  until one sets it. `\renewcommand{\texlibpartsolheader}{}` removes the line:
  the tint and the accent still mark each answer, and a page of one-line part
  answers gets a line back per part. A sixteen-page Math 126 review whose key
  ran eighteen pages runs sixteen with it. The headerless box keeps the header
  box's shape (one line of height, the rest depth), which the inline key relies
  on to hang an answer below its question.

- **`\keylayout{inline}` — a document says once that its keys keep the student
  copy's page.** Every answer-bearing copy the builder makes of that document
  (`_solutions`, `_instructor`) is then laid out with the inline layout: the
  answer space stays, each solution is drawn into it, and every problem prints
  where the student copy prints it. The plain build is still the student copy,
  pixel for pixel, cover included. The tagged twins keep the compact layout:
  they are read through their structure, and on a probe of whole-problem
  solutions the compact tagged key passes PDF/UA-2 with 0 failed rules where
  the inline one fails four. The layout existed
  only as the `solutions-inline` build mode, chosen by hand at each build and
  never planned by the default fan-out; a preference in the source needs no
  builder change, and the key lands under the names every tool already reads.
  autoexam and quiz make it the default, so a key always keeps its student
  copy's page; a document that wants the layout keys had says
  `\keylayout{compact}`, and the space closes and the solutions flow. A review
  whose key left its `\workbox` blanks out moved every part after the first
  answer up the page, out of line with the student copy.

- **The inline key makes room for a solution taller than its blank.** The
  overlay was unbounded: a solution taller than the answer space it was drawn
  into printed over the next question, and nothing reported it. Whether it fits
  cannot be known where the solution is typeset, because the blank is `\stretch`
  glue and is sized when the page is. Each overlay now ends in a marker box
  carrying how far below it the ink reaches, and `texlib_keyfit.lua`, called
  from the kernel's `build/page/before` hook, checks the finished page. Where a
  solution is short of room, the space after it is raised to what it needs and
  the page's other stretchable spaces give that up in proportion to their
  stretch; the page height does not change. A page on which everything fits is
  not touched, so it stays identical to the student copy. Measured on five exams
  (181 pages) with every solution set solid red: before, black ink inside a
  solution block on one page of each of six versions of one exam and on two
  pages of another; after, none on any page.

  A page that cannot hold its solutions however the space is shared is split.
  Each solution's reach becomes real depth on the box that owns it, the list is
  cut at the column height with `\vsplit`, the part that fits is shipped, and
  the rest is returned to the main vertical list from `build/page/after`
  followed by a page break. The key is one page longer there, a part stays with
  its own answer, and the log carries a warning: `Page N cannot hold its
  solutions … the key continues on an added page`. On two quizzes whose pages
  are 94pt and 189pt short, every line of every solution is on the paper and
  nothing is printed over.

  A page of several problems is cut between two of them. Left to `\vsplit`, the
  cut falls at the last break that fits, and on both quizzes that was the line
  under the second problem's stem: the stem stayed at the foot of the page and
  its graph went to the next. Inside `{problems}` the separator between
  problems now carries an attribute (`\pbank@sep@marked`; no node is added, so
  the page is the same page), and the page is cut at the last separator that
  leaves each side a page's worth. The separator is dropped there, as it is
  before a problem that starts a page. With no such separator `\vsplit`
  chooses, as before. `test_solution_inline_fit.py` asserts all four cases on
  word positions from `pdftotext -bbox`.

- **An inline key solution taller than its answer space is reported by name.**
  Where the fit pass made room, the key's page stopped matching the student
  copy's and the log said only `made room for N tall solution(s)`; on a Math
  126 review a part answer longer than its `\workbox` moved the parts after it
  and pushed a page over, and nothing in the build said so. It is now a
  `Package texlib-solutions Warning` that names the page (and the version, in a
  document of several), each solution that ran over by the label the student
  copy prints (`15b`), how many points it ran over, how far that moved what
  follows it, and what to change: more stretch on the `\problem` line, a bigger
  `\workbox`, or a shorter solution. The warning for a page that cannot hold its
  solutions names them too. The label rides on a second attribute of each
  overlay's marker box, an index into a table in `texlib_keyfit.lua` filled
  when the solution is typeset. The build reads both warnings back out of each
  key compile's final log (`keyfit_notices` in `texlib_buildspec.py`) and ends
  the summary with one line per page, a page found in several keys printed once
  with every PDF named. The CLI repeats the block on stderr, under `--quiet`
  too; Sublime shows it in the build panel and the status bar, the one warning
  a successful build opens the panel for. A key whose solutions all fit prints
  nothing extra.

- **A student copy reserves the room its key's answers need.** In a document
  whose keys are inline (autoexam's and quiz's default), the student copy now
  typesets each hidden `{solution}` and `{partsolution}` the way the key draws
  it, measures it, and leaves the same zero-size marker the key leaves, with
  the answer's height on it as a floor. When a page is finished, in both
  copies, `texlib_keyfit.lua` (`floors()`) checks those floors. A page whose
  blanks already hold their answers is left as TeX set it. On any other page,
  each short blank (the `\workbox` after the answer, or the `\problem` stretch
  after a whole-problem solution) gets its answer's height, and the other
  blanks share what is left in proportion to their stretch. Both copies do the
  same arithmetic on the same list, so the key is the student page with the
  answers drawn in, and fit() finds nothing to move. On 2026-10-30 the five
  Math 126 review keys took hours of hand-tuned `\workbox` weights, `\problem`
  stretches and page breaks to match their student pages. Built from the same
  sources on the branch this one stacks on, they still had 22 key pages off
  their student pages and 31 solutions reported too tall. With this change,
  no solution is reported, every page count holds, and every word of each
  student page prints at the same place in its key. The exceptions are
  `{sketchaxes}` tick labels on three graph pages, which the key's grid places
  apart from the student's. The student copies keep their page counts, and the
  text moves on 10 of their 65 pages.
  Shapes that ran over on those reviews are handled. A blank set *before* its
  solution (a body that ends in `\workbox`, whose `{solution}` the engine emits
  after it) has the answer moved up to the top of that blank, in both copies;
  the moved nodes have no size, so only the ink moves. An answer in a `{cols}`
  column or a `\splitpage` minipage, whose closing `\vspace` the column drops,
  gets its room after the columns. A whole-problem solution gets its room from
  the `\problem` stretch. A page that cannot hold its floors keeps TeX's layout
  in the student copy, and its key splits with the existing warning. An
  instructor's key draws a rubric its student copy leaves out: the floor omits
  the rubric, and where the rubric does not fit, the key makes room and warns
  against the student page, naming only that solution. Unchanged: compact keys
  and their student copies, multiple-choice keys, tagged twins (no floors; a
  tagged key is compact), and a key drawn inline with the `solutions-inline`
  mode from a `compact` document, which still makes its own room and warns.

- **A one-line part answer goes on its header's line.** In an inline key,
  `{partsolution}` sets a body of one line of text after `\texlibpartsolheader`
  ("Solution. $x = 3$") when the two fit across the part
  (`texlib_keyfit.runin`). A longer answer keeps the stacked header. A stacked
  one-line answer is two lines tall, and that second line ran every short
  answer on the Math 126 reviews 4–9pt past its blank. Compact keys keep the
  stacked header. `test_solution_inline_parity.py` builds a second exam whose
  answers are taller than their weighted blanks, in each of those shapes, and
  requires its key to equal the student page pixel for pixel, with no warning
  and with its one-line answers run in. `test_solution_inline_fit.py` runs its
  room-making cases on a `compact` document built with the `solutions-inline`
  mode, and checks that the inline default needs none.

- **The viewer opens on `<base>.pdf` as soon as the base compile ends, not when
  the fan-out does.** That PDF is final at that moment — everything after it
  writes *other* files (the tagged twins, the variant copies, the per-version
  slices), so waiting for them is waiting on work you are not looking at. On a
  twelve-version exam the page is up at **7.4s of a 128s build**, and the rest
  continues behind it. The core offers the file through an optional
  `preview_ready` hook and the host decides whether to act, so the LaTeXTools
  adapter and the CLI are unaffected; the Sublime host declines when
  `preferred_pdf` points at a different copy, rather than swapping the viewer
  out from under you mid-build. The SyncTeX map goes out with the PDF, already
  decompressed to the plain `<base>.synctex` SumatraPDF prefers; holding it
  back until `_finalize_synctex` left inverse search on the previous build's
  map for the rest of the fan-out (46s on a quiz with two tagged lanes). A
  `.spl` split build is skipped, since `<base>.pdf` does not survive that one. New setting:
  `open_pdf_early` (default on).

- **The accessible gate builds a tagged `{cols}` and asserts its two columns.**
  No workflow built one. `accessible.yml` builds the documents registered in
  `examples/manifest.py`, none of which used the environment, and CI builds
  its one user in the repository, the scenario `examples/scenarios/exam/cols`,
  untagged. `{cols}` has wrapped its parts in `multicols` in every build since
  v0.7.4, and the comment above it in `Exams/texlib-autoexam.cls` keeps the
  earlier single-column guard for a toolchain whose multicol breaks under
  tagging. Neither that breakage nor the guard coming back would have turned a
  check red.

  `examples/fixtures/Exams/cols-test.tex` is a `{cols}` around four `{parts}`,
  registered with the `smoke` tag, so `smoke_test.py --accessible` builds it
  tagged and veraPDF 1.30.2 validates it: 2586 checks, 0 failed. veraPDF
  validates the structure tree and does not read where the text sits. With the
  guard restored in a scratch copy of the class, the tagged fixture is set in
  one column and veraPDF reports the same 2586 checks and 0 failed. So
  `accessible.yml` also runs a new `test_cols_tagged_layout.py`, which builds
  the fixture as a normal copy and as a tagged copy, reads the word boxes with
  `pdftotext -bbox`, and requires parts a and b at least 72 pt to the left of
  parts c and d in each. On TeX Live 2026 they start at 166.61 and 407.28 pt in
  the normal copy and at 164.79 and 405.46 pt in the tagged copy. With the
  guard restored all four start at 164.79 pt in the tagged copy and the test
  fails. The test soft-skips without poppler's `pdftotext`, so the workflow
  checks for it before the test runs.

  The comment above `{cols}` and the header of the scenario name the fixture
  and the test. Restoring the guard turns the test red, and the comment says
  so: the test's expectation for the tagged copy has to change with it.

- **`tagged_twins` / `TEXLIB_TAGGED_TWINS` — keep the write loop off the PDF/UA
  path.** Tagging is where a build's time actually goes. Measured on a
  twelve-version exam: an untagged pass is 6.8s, a tagged one ~20s, and the
  tagged twins were **118s of a 126s build**. They are the copies that reach an
  LMS, so they stay on by default; turning them off takes that build to **22s**.
  A build with them off produces no `<base>_accessible.pdf`, so the stale sweep
  removes the ones a previous build left, rather than leaving a tagged PDF that
  no longer matches its source.

- **`\IfExamVersioned{versioned}{unversioned}` — ask whether the document
  declares versions.** `\theExamVersion` cannot say. `autoexam` defines it as
  `A` when no `\versions` is declared, and `quiz` does not define it. A course
  macro that picked content by comparing a section label with
  `\theExamVersion`, falling back to the first label when the macro did not
  exist, printed nothing in an exam with no versions: `A` matched no label and
  the fallback never ran. A final exam or a review sheet that drew such a
  problem printed it as a stem with no content, with exit code 0 and no
  warning. The query takes its first branch in a document that calls
  `\versions` and its second everywhere else. `texlib-problembank.sty` defines
  it, so `quiz`, `didactic` and `bank` answer it too and a problem in a shared
  bank can call it whichever class draws it. It is expandable, so it works
  inside `\setvar`.
  `\theExamVersion` keeps its `A`: the label seeds the engine, and changing it
  would redraw every existing exam that declares no versions. The idiom is
  under "Versions" in `Exams/README.md`. Tests: `versions-none-test` and
  `versions-none-quiz` in `test_engine_correctness.py`.

- **`texlib-thesis` takes `bibstyle=alphabetic`.** The class loaded biblatex
  with `style=numeric` and no way to change it, so a document could not have
  `[Lur09]`-style labels: biblatex fixes its style when it loads, and an
  option passed to it beforehand is overridden by the class's own. The new
  option selects `style=alphabetic` with `sorting=anyt`, biblatex's own
  default for that style; `bibstyle=numeric` is the default and leaves the
  class as it was. In either style an entry's `shorthand` field replaces its
  label, so `shorthand = {HTT}` prints `[HTT]`. Documented in
  `Thesis/README.md`.

- **Repeated solutions and answers in one problem are numbered.** A lone
  label is unchanged ("Solution.", "Answer.", "Proof."); two or more of one
  kind in one problem read "Solution 1.", "Solution 2.", and so on, in order.
  Only `\solution` in a worked environment was numbered before, and every
  `{solution}` box in a problem was headed "Solution.".
  - Inline lead-ins (`\solution`, `\answer`/`\ans`, `\pf`) number within
    their worked environment, each kind on its own count; `\answer` and `\ans`
    share one.
  - `{solution}` boxes number within the problem: the worked environment they
    follow in `didactic` (`{answer}` boxes on their own count), the `{problem}`
    in `pset`, the `\question` in `autoexam` and `quiz`, counted again in each
    copy of a versioned exam, and the entry in a `bank` catalogue.
    `{partsolution}` is not numbered.

  A problem's total is known only after its last box, so it goes to the
  `.aux` and the numbers appear on the second pass, like a cross-reference.
  The box header reads the number from `\texlibsolnumber` (empty, or " 2"),
  which the default `\texlibsolheader` includes. A box steps the count in
  every copy, shown or not, so a student copy reserves the header the key
  prints. Ported from `f54ccfe` on `fix/pset-solution-tab-gotcha`, which never
  reached `main`. Tests: `test_solution_numbering.py` (`didactic`, `pset`,
  `quiz`, a two-version `autoexam`, and the first pass) and the smoke fixture
  `examples/fixtures/Notes/solution-numbering.tex`.

### Changed

- **A final exam is titled "Final Exam".** The title was "Exam <number>" for
  every exam, so `exam-number = Final` printed "Exam Final" on the cover, in the
  running header and on the "what to expect" handout. An exam whose
  `exam-number` is `final` in any case now has the title "Final Exam"; other
  exams keep "Exam <number>". `exam-title` still sets the title outright for any
  exam (`exam-title = {Cumulative Final}`), and the `final-date` fallback now
  matches `final` in any case too, by the same test. `test_engine_correctness.py`
  builds four titles and reads each off the cover and the header.

- **A build checks every tagged PDF it writes, and reports each one.** A build
  ran veraPDF over `<base>_accessible.pdf` and no other file. The builder gave
  its reason: a variant is the same document with different content revealed,
  so its tag structure is the base copy's, and one run per build keeps a JVM
  launch per variant out of the edit loop. A key has structure the base copy
  never has, its solutions. Every shown `{partsolution}` failed five checks in
  `<base>_solutions_accessible.pdf` while `<base>_accessible-report.html` said
  `PASSED` (the part-solution entry under Fixed), and a Math 126 review key
  failed 315 checks with nothing in the build output to say so.

  Every tagged PDF is validated now: the base twin, each variant's twin, and
  the accessible pair's. Each gets a report beside it, named after its PDF
  (`<base>_solutions_accessible-report.html`), and the build summary ends with
  one line per tagged PDF: its name, `PASSED` or `FAILED`, the number of failed
  checks, and the report. `texlib_cli.py build` on a two-page exam with three
  part solutions, compiled against `texlib-solutions.sty` as it stood before
  the part-solution fix, ends with
  `exam1_accessible.pdf  PASSED, 0 failed checks`,
  `exam1_solutions_accessible.pdf  FAILED, 17 failed checks` and
  `exam1_instructor_accessible.pdf  FAILED, 17 failed checks`. veraPDF's XML
  report gives the same three totals, and with the fix all three lines read
  `PASSED, 0 failed checks`. Every tagged PDF the build wrote has a line: one
  veraPDF could not read says `NOT CHECKED` and the reason.

  A report is written for every copy, pass or fail. The cost of a check is the
  veraPDF launch, and the verdict needs that launch whether or not the report
  is kept: the HTML is the launch's own output, and the failed-check count is
  read from it. Keeping a report only for a copy that fails would save no time,
  and "no report" would then mean either a copy that passed or a copy nothing
  checked.

  The launches run at once, `build_jobs` wide, after the last copy has landed.
  On 12 logical cores one copy took 5.0 s (1.6 s of it validation, the rest
  the JVM starting), and that exam's three copies took 8.0 s together and
  15.8 s in turn. With a dozen other TeX and Java processes running, the same
  three measurements were 6.7 s, 9.4 s and 21.2 s. A build with three tagged
  PDFs therefore ends about 3 s later than it did, and `build_jobs: 1` checks
  them in turn. One veraPDF launch does take several files (three in 4.8 s, as
  XML), but its HTML for a batch is a summary table with no rule in it, and the
  HTML is the report.

  The stale sweep follows the reports: a twin's report is removed with its PDF
  when a build stops producing it, where the base report alone was removed
  before. The rest is as it was. `accessible_report: false` runs nothing, a
  missing veraPDF is a soft skip said once per build, no verdict changes a
  build's exit status, and exit 1 from veraPDF is a non-conforming file.

  That switch did not work where it is documented. The Sublime build command
  copies the build settings out of `TeXLib.sublime-settings` by name, and its
  list held seven of the nine the builder reads. `accessible_report` and
  `accessible_report_full` were the two missing, so setting either in the
  editor did nothing, and the report could be switched off only with
  `TEXLIB_A11Y_REPORT=0`. Both are passed now. `test_texlib_runner.py` reads
  the builder's keys off its source and fails when the editor's list lacks
  one.

- **A report no longer outlives the PDF it was written for.** A build that
  replaced a tagged PDF and wrote no report for the new copy left the earlier
  build's report beside it. That happened three ways: `accessible_report:
  false` (or `TEXLIB_A11Y_REPORT=0`), veraPDF not installed, and a veraPDF
  tool error (an exit above 1, or a launch that raises). Each ended with this
  build's `<base>_accessible.pdf` beside an earlier build's
  `<base>_accessible-report.html`, and nothing in the build output said the
  report was about another file. The stale sweep already deleted a report
  whose PDF a build stopped producing. It did not cover a PDF the build wrote
  again.

  The earlier report is now deleted as its PDF is replaced, for every tagged
  PDF a build copies out. A check that runs writes the new report as before,
  passing or failing. A build that writes none ends with no report beside
  that PDF and says what it removed, once per build:
  `TeXLib: removed a stale accessibility report (its PDF was rebuilt without
  a new report): exam1_solutions_accessible-report.html`. A report that cannot
  be deleted is named as still there, and the report of a tagged PDF the build
  did not write is left alone.

  The deletion is at the copy and not at the check, so it holds for a build
  that never reaches the check. A serial build cancelled after a tagged PDF
  landed used to leave the old report beside it, and now leaves none. Nothing
  is printed in that case.

  `accessible_report: false` deletes the earlier report too. The switch means
  "do not check", and the PDF that report described has been overwritten. The
  line then reads `rebuilt with accessible_report off`. It is the only line
  about reports that a build prints with the switch off, and only a build that
  removes one prints it.

  Run as real builds of the `pset` template through `texlib_cli.py build`. A
  default build with the check on wrote three reports. The same build with
  `TEXLIB_A11Y_REPORT=0` rebuilt the three tagged PDFs, left no report, and
  printed one line naming the three. In `--mode accessible`, a stand-in
  veraPDF that exits 2 and a veraPDF lookup that finds nothing each ended with
  a new `ps3_accessible.pdf`, no report, and that line, and the next build
  with the check on wrote the report again.

  No verdict and no removal changes a build's exit status, a missing veraPDF
  is still said once per build, and exit 1 from veraPDF still writes its
  report.

- **A document with one problem-section is no longer headed "Part I".** The
  `Part N —` prefix now appears only when there really are two or more headed
  sections — in the body heading and the running header both — so a quiz, a
  review sheet or a free-response-only exam reads "Free Response", while a
  two-section exam still reads Part I / Part II. The section count round-trips
  through the `.aux`; nothing has to request a rerun, because the builder's
  convergence check fingerprints the `.aux` and a changed count *is* the
  request. Starred sections do not count (they emit no heading), and the count
  is a per-copy maximum, since a multi-version exam restarts the counter for
  every copy.

- **The `instructor` variant is not built when it would only differ by its
  badge.** It exists to carry the rubric and the common-error notes; with
  neither in the document it is the solutions copy with one different word on
  the cover. `has-rubric` and `has-commonerrors` are already in the `.buildmeta`
  the base compile writes, so the decision happens before any lane is spawned.
  On a twelve-version exam that was 13 near-duplicate PDFs. `full` builds it
  regardless, and the omission is reported like every other.

- **The UNR thesis front pages follow the Graduate School's filing guidelines
  (read 2026-10-30).** The committee approval page printed any title of two or
  more lines on top of the word "entitled" (its `minipage` was centered on the
  line above; the generic page had the same fault). It also drew a signature
  rule under every member, where UNR says "NO SIGNATURES", and had no entry for
  the Dean of the Graduate School, which UNR reserves the last line for. It now
  sets each role on an italic line under the name, as UNR's 2023 sample pages
  do, and ends with `\graddean{...}`, warning when that is unset. With six
  members and a three-line title the old page had no room left: adding the
  Dean pushed the date onto a new page printed "3". The page is now built in a
  box and measured, so a page that is too full warns and stays one page; seven
  members, the Dean and a three-line title fit. The copyright notice gains the
  © symbol and the year (from `\graddate`, or `\copyrightyear{...}`), and the
  contents page is headed "Table of Contents". A comma in `\title` split the
  PDF's `dc:title` into fragments with duplicate `x-default` entries, so
  viewers showed "... Operads" for a title that continued; the title is now
  passed braced unless the author set `pdftitle`. Where UNR's instructions and
  its sample pages disagree, the profile follows the instructions and a key
  selects the other reading: `committee-roles`, `committee-author`,
  `committee-degree`, and `committee-page=pdf` with `committee-pdf=<file>` to
  merge the Graduate School's template. The keys go in `\thesisset{...}` or as
  class options, through the `thesis` wrapper too; `theorem-font=upright` sets
  theorem statements upright. All builds pass veraPDF PDF/UA-2 and PDF/A-4f
  except `committee-page=pdf` given a file that does not embed its fonts.

- **An `exam-date` the author wrote is authoritative even when empty.** A review
  sheet or a take-home has no date, and `exam-date = {}` is how a document says
  so. That used to be indistinguishable from never setting the key, so the cover
  printed the red `\todo` placeholder meant for the exam whose date nobody
  remembered. The cover line is emitted conditionally too, so an absent date
  leaves no blank strut behind.

- **An exam problem with no parts lines its solution up with the parts'.** In
  an autoexam key, a part's solution starts at the part's text, but a problem
  with no parts had its `{solution}` pulled back to the text margin, about 42pt
  further left. It now starts where a part's solution would and still ends at
  the right margin. Quiz and bank keep the full-width box. `\splitpage` gave its
  parts a margin 1pt wider than every other `{parts}`, so it now keeps
  exam.cls's; on a student copy only a `\splitpage` problem moves, 1pt left.

- **A quiz problem with no parts lines its solution up as an exam's does.** A
  quiz key still drew a part-less problem's `{solution}` from the text margin,
  left of its "Problem 1." label, while the part solutions below it started
  under the part text. The quiz now places it the way autoexam does: where a
  part's solution would start, still ending at the right margin. The rule moved
  from `texlib-autoexam.cls` into `texlib-solutions.sty`
  (`\texlib@sol@partlessinset`), which both classes now use; bank keeps the
  full-width box. Nothing moves vertically, so an inline key still matches the
  student copy line for line.

### Fixed

- **`\byversion` left its conditional open after the text it picked.** It
  typeset the chosen argument inside its `\ifcsname`, with `\else ... \fi`
  still to come, so whatever read the next token got `\else`. A `\foreach`
  in an argument took it as the loop body ("Extra \else", "Extra \fi"), and
  an `&` in an `align*` row ended the cell inside the conditional
  ("Incomplete \ifcsname"), which dropped the rest of the row. It now closes
  the conditional first and expands to exactly the chosen argument, so a
  version can switch a whole `\foreach` or a row of an alignment.
  `test_engine_correctness.py` builds versions A to D of a document doing
  both.

- **The student copies of an exam that declared `\solutions` and `\rubrics`
  carried rubric material.** `\solutions` makes one build typeset a blank copy
  and a key of every version, and the version loop hid the answers in the blank
  copies, but `\ifrubric` stayed on in them. A bare `{commonerrors}` block and
  `\award` marks both read `\ifrubric` alone, so they printed on the students'
  paper, and every blank cover said "Rubrics" in red under the date. Each copy
  the loop sets now gets `\ifrubric` to match: off in a blank copy, the
  source's request in a key. A document that asks for rubrics without
  `\solutions` is unchanged. `test_engine_correctness.py` builds such an exam
  and counts both in each copy.

- **A test build no longer takes over the desktop shortcut to a real schedule
  or syllabus.** The shortcut in `Course Materials` is named for the course and
  term, so building a scratch copy of a course repointed the real shortcut at
  the copy and put the copy's path on the clipboard. A document in a temporary
  folder, or in the `examples/` or `tests/` folder of a TeXLib checkout, now
  leaves both alone, and the build says so. The shareable PDFs are still made
  beside the source.

- **A `\problem[...]` points list was checked against `\ppart` alone.** A
  bank written with the exam class's own `\part[n]` logged "has 0 part(s) but
  3 point value(s) given" for every multi-part problem, which buried any
  warning that meant something. Both kinds of part are now counted. Since
  `\part` never receives the list, the check also says so when the list
  cannot be what prints: a `\part` with no `[n]` of its own prints no points,
  and a `\part[n]` whose points differ from the list prints its own. `\ppart`
  alone still takes the list's points and stretch, so no layout changes.
  `test_part_points.lua` covers it.

- **An exam's cover ignored `exam-title`.** The running header, and now the
  exam overview, used `\GetExamTitle`, but `\maketitle` set "Exam <number>" by
  hand, so `exam-number = {Final}` with `exam-title = {Final Exam}` still put
  "Exam Final" on the cover. The cover now uses `\GetExamTitle`, which is
  "Exam <number>" when no title is set.

- **`texlib_cli.py` crashed on output its console encoding could not hold.**
  Redirected to a file or a pipe on Windows, stdout is cp1252 with a strict
  error handler, and a build echoes the engine's log. The University of
  Hawaiʻi at Mānoa thesis profile prints U+02BB on its title page, so every
  such build died mid-run with a `UnicodeEncodeError`: exit 1, no summary and
  no conformance line, with the PDF already written. Any path outside cp1252
  did the same to `install`, `uninstall` and `overleaf`. `main()` now sets both
  streams to `backslashreplace`, keeping their encoding, so the character
  prints as `ʻ` and the build carries on. `test_texlib_cli.py` runs the
  CLI in a child process with `PYTHONIOENCODING=cp1252`, because the suite
  reconfigures its own stdout and could not see this from inside.

- **A key that is a page longer than its student copy is reported.** A
  multiple-choice key sets the choices in a narrower column, a choice that
  wraps makes its row taller, and the last problem of a page moves to the next.
  No solution is too tall for its blank then, so the build said nothing: Math
  182's Exam 1, version B, had a key of 13 pages for a paper of 12. The build
  now counts every copy's pages, from each compile's log and `.vmap`, and the
  key block of the summary names each inline key whose count is not the student
  copy's, with both counts. Compact and tagged keys are not compared, a page
  the fit pass already reported as added is not reported again, and the pages
  `\scorepage*` adds are allowed for. The block's heading is now "inline keys
  that do not match the student copy".

- **Grading notes that did not fit cost the `solutions` key its layout.** The
  room a student copy reserves was all or nothing and included the
  instructor's grading footer. On a page that could hold the answers but not
  the notes, nothing was reserved, so the `solutions` key ran over as well. Each
  blank now has two sizes, with and without the footer, and a page that cannot
  hold the first uses the second. The student copy and the `solutions` key match
  there, and the instructor's copy makes room for its notes alone. Its warning
  says so ("room for grading notes").

- **A tall solution with nothing after it printed through the footer.** The
  room above it was computed with the page's other blanks at the size TeX had
  stretched them to, and then those blanks were shrunk, so the page came out
  short of the room it had counted. In Math 182's Exam 3 the instructor's notes
  on the last problem ran 97pt past the bottom margin. The room is now computed
  from the blanks' natural sizes. A solution that still does not fit continues
  on an added page, like any other. One that is over by no more than its
  closing padding (12pt) stays where it is.

- **A `\newpage` straight before a `\section*` in `{problems}` was dropped.**
  The heading cleared the pending break and started no page of its own. It now
  carries the break, and the heading starts the new page. The tagged copy, which
  reopens its question list after a heading, spaces the problem under it as
  the untagged copy does.

- **The multiple-choice key's two columns left a fifth of the line empty.**
  Their widths were computed when `texlib-solutions.sty` loaded, from the exam
  class's default 360pt line, before the page geometry was set. They are now
  42% and 54% of the line each problem is set on (about 449pt). A document that
  sets `\@mc@choicew` or `\@mc@solw` itself keeps its own widths. Every
  side-by-side multiple-choice key changes, and its solutions wrap less.

- **A tall one-line part answer covered the question above it.** In an inline
  key, a `{partsolution}` set on its header's line (`texlib_keyfit.runin`) kept
  its natural height, so a boxed answer or a fraction rose past the one line of
  height the overlay assumes, and its tint painted over the lower edge of the
  question. `\@partsol@stack` now lowers that line as it lowers a body with no
  header. `test_solution_inline_parity.py` draws a fraction under a question
  with descenders: the key lost 52 px of the question before this fix.

- **A tagged notes build logged two tagpdf errors for every challenge whose
  hidden solution ends on a display.** In `{challenge}`, `{challenge*}` and
  `{exercise}` a `\solution`, `\answer` or `\pf` opens a box that takes the
  rest of the environment, and the student copy drops the box. A display that
  ends that body (`align*`, `\[...\]`) sets the kernel's global `@endpe` flag,
  which tells the next paragraph that it continues the one before the display,
  and the flag outlived the dropped box. With tagging resumed,
  `\end{challenge}` read it in vertical mode and closed a `<text>` that was
  never opened, so `\end{document}` reported "The number of automatic begin
  (N) and end (N+1) text para hooks differ" and "there is no open structure on
  the stack". The PDF was still written and passed veraPDF; Math 126 Units
  0–2 and Math 182 Units 1, 2 and 4 hit it. `\texlib@wrk@close` now puts
  `@endpe` back as it was when the box opened. `{example}` binds the same
  lead-in without a box and was never affected. The fixture
  `examples/fixtures/Notes/challenge-solution-display.tex` is built by
  `smoke_test.py --accessible` (`accessible.yml`) with `-halt-on-error`, so the
  errors fail the gate.

- **`\cref` to an exercise, challenge or procedure printed "??".** cleveref
  names theorem, definition, example and a few more on its own, and the theorem
  catalog never named the rest, so `\cref{exer:x}` gave "??" and a "reference
  format undefined" warning in every untagged build. Every catalog environment
  now has its `\crefname`. Tagged builds were already right (zref-clever).

- **A tagged pass that crashed was copied out as the accessible PDF, and the
  luamml sidecar it left truncated broke every later build.** A lualatex fatal
  leaves the `<jobname>.pdf` of the shipout it died inside: a `%PDF-2.0`
  header, no `%%EOF`, and no reader can open it. `_copy_back_variant` and
  `_copy_back_accessible` copied it over the last good
  `<base>[_<variant>]_accessible.pdf` with a fresh mtime, and on a publishable
  class the publish step then cloned it to the shareable names that go to
  WebCampus. Seven tagged lanes in one machine's aux dirs had ended this way
  (the base, student and solutions twins of two Math 126 units, and a paper
  whose log stops mid-line), and none of the seven PDFs had a trailer. A
  lane's PDF is now copied out only when it ends in `%%EOF` and the lane's
  log, if there is one, has the `Output written on` line that LuaTeX and
  pdfTeX print once the PDF is written. The log settles a pass that died
  before its first shipout, which leaves the previous pass's complete PDF in
  the lane. `log_reports_error` is not the test: 30 of 136 tagged logs there
  recorded a recoverable error beside a good PDF. A lane that did not finish
  is skipped like one that produced nothing, so the earlier copy and its
  report stay, and the build names the reason. The publish step clones the
  tagged PDF only when this build copied it out (`_tagged_base_copied`), and
  says when the shareable copies are untagged.

  luamml writes `<jobname>-luamml-mathml.html` as it typesets and reads the
  previous pass's copy back at `\begin{document}`. A crash leaves it cut
  inside an element (four were on disk, one at exactly 8192 bytes), and every
  later build then stops at `\begin{document}` with "File ended while
  scanning use of `\__math_AF_html_reader_verb:w`" and cascades to the
  100-error limit, with nothing in the trace pointing at the sidecar. The
  sidecars were removed only before the mathml-SE retry. Every tagged pass
  now starts by removing a truncated one (no `</html>` in its last 512 bytes)
  from the lane, the aux dir and the source dir. A complete one is the
  previous pass's MathML and stays. A parallel lane runs both its passes
  inside the host, so it is swept before each wave.
  `Sublime/test_texlib_builder.py` has 32 new checks (581 to 613), 23 of
  which fail against the builder as it was. Fixtures that wrote a PDF with no
  trailer, or a lane log with no `Output written on` line, now write whole
  ones.

- **A tagged exam with a `\section*` inside `{problems}` logged four TeX
  errors and failed PDF/UA-2.** A review sheet heads its runs of problems with
  its own headings (`\begin{problems}*` then `\section*{Chapter 5: ...}`), and
  `pbank_emit_section` replays each one inside the exam-class `{questions}`
  list. In a tagged copy a heading before the section's first problem logged
  "Something's wrong--perhaps a missing \item", "Missing number", "Illegal
  unit of measure" and tagpdf's "automatic begin (80) and end (81) text para
  hooks differ" at `\end{problems}`, and a heading between problems nested its
  `<Sect>` in the list's `<L>` and every later item in an `<LI>`: veraPDF
  failed Table 5 L-Sect and LI-LI, 25 checks per tagged copy of Math 182's
  Summer 26 Exam 1 review and 2 per copy of Winter 27's Exam 2 review. The
  untagged copy was never affected. A tagged build now opens the list at the
  first problem after the section's start or a heading and closes it ahead of
  each heading (`\pbank@qlist@open` and `\pbank@qlist@close` in
  `texlib-problembank.sty`), and sets the heading, the rule under it and the
  problem after it with the margin and spacing the list gives them untagged:
  an `\hspace*` of the list's margin, the list's `\parsep` as `\parskip`, and
  `\itemsep` in place of the reopened list's `\topsep`. Both reviews now build
  with no error and no failed check. Their untagged copies (student, key and
  instructor) are pixel-identical to `main`'s at 100 dpi, and every page of
  the tagged Exam 1 review with a heading on it is now pixel-identical to the
  untagged page. The bisect found no commit to blame: the tagged copy fails
  the same way back to `665d968`, before accessible mode was merged. Since
  v0.8.0's build variants (#107) a default build makes a tagged twin of every
  copy, so the errors now reach every build of such a document, and no
  template or fixture had such a heading, so no gate built one tagged. `test_problems_heading_tagged.py`, run by `accessible.yml`,
  builds an exam with five headings normal and tagged and asserts no TeX
  error, no failed veraPDF check, no `<Sect>` child of an `<L>` and no `<LI>`
  child of an `<LI>`, and each heading, problem label and the bonus at the
  same page, x and y in both copies.

- **An inline key page with a `\splitpage` answer stopped the fit pass.** When
  a page could not hold one of its solutions and also carried an answer whose
  ink ends inside its own row (a `\splitpage` part beside a taller column),
  the warning in `texlib_keyfit.lua` read the room after that row, which the
  fit pass never measures for an answer that needs none, and stopped on a Lua
  error. The key was left as the overlay drew it, and the build summary did
  not name the page. Such answers are now passed over, since none of their ink
  is below their row. `test_solution_inline_fit.py` builds that page (SPLIT).
  Found building Math 126's Exam 3 instructor keys.

- **Six switches and fields that a document set and the page ignored.** Found
  by an audit of `main`, each reproduced with a one-page document and now
  checked by `test_class_render.py`:
  - The exam cover printed "Math" before the course number whatever
    `course-subject` said, so a STAT 152 exam read "Math 152" on the cover and
    "STAT 152" in its footer. The cover now uses `\GetCourse`, as the footer
    does.
  - A problem set with no `pset-due` printed a bare "Due:" line. The test
    compared the getter's name with `\\` and was never true.
  - `\drafts` in the preamble, and didactic's `draft=true` option, drew no
    watermark. Only the command-line `\ShowDraft` did, because `\ifdraft` was
    read once when `texlib-build` loaded, before either could set it.
  - `\rubrics` in an exam's source gave a key cover reading "Solutions", not
    "Solutions and Rubrics". `\if@autoexam@rubric` was a `\let` copy of
    `\ifrubric` taken at class load. The class now reads `\ifrubric`, and the
    alias is re-taken at `\begin{document}` for code that still uses it.
  - `\IfSyllSet` answered "set" for every field. It tested a `g__syll_…`
    store the move to coursemeta removed; it now asks `\IfMetaSet`.
  - `texlib-tikzexternal` stopped at load under LuaLaTeX on
    `\pdfshellescape`, a pdfTeX primitive. It now reads `\pdf@shellescape`
    from `pdftexcmds`, which every engine defines.

- **A tagged PDF listed every formula's MathML file as an attachment.** Under
  `mathml-AF` LaTeX writes one MathML file per distinct formula into the `/AF`
  entry of its Formula structure element, and by default (`viewer/pane/mathml`,
  latex-lab-math) it also adds each file to the document's `EmbeddedFiles` name
  tree, which viewers show as the attachment list. SumatraPDF shows that list in
  its bookmarks pane, one top-level row per file after the outline: 4,036 rows
  under a 241-page document built with the thesis class, 4,035 of them
  `mathml-N.xml`. `ACCESSIBLE_DOCMETA` (and with it the AF-only fallback) and
  both thesis templates now set `viewer/pane/mathml=false`. On that document the
  name tree went from 4,036 entries to its one real attachment, all 7,700
  Formula elements kept their `/AF` (4,035 distinct MathML files, as before),
  and veraPDF still passes PDF/UA-2 and PDF/A-4f; the Notes template's tagged
  twin keeps all 18 of its Formula `/AF`s and passes both. A document with no
  attachment of its own now carries LaTeX's PDF/A-4f placeholder,
  `pdf-A4f.txt`, as the tree's one entry, as a document without mathematics
  already did. `test_texlib_builder.py` asserts the key in both prefixes and
  both templates.

- **Every variant and tagged twin of a biblatex document had no
  bibliography.** Each lane of the fan-out — every variant, every tagged twin,
  and the `accessible` mode's tagged half — compiles into its own output
  directory, and that is where the engine looks for `<base>.bbl`: there and
  beside the source, never in the base build's aux dir. So the lane found
  none. biblatex logged `No file <base>.bbl.`, asked for Biber, set every
  citation as undefined and the bibliography as nothing — and the PDF/UA-2
  gate passed, because an absent bibliography is perfectly well-formed. The
  tagged twin of a 247-page paper with 61 references came out at 241 pages,
  the copy committed with it a week earlier was short the same way, and only
  the base PDF was ever right. Each lane is now seeded with the base build's
  `.bbl` before its first pass. That file is the right one for every lane: a
  hidden solution is still typeset into a discarded box, so its `\cite`
  reaches every variant's `.bcf`, and a tagged twin is the same source — the
  `.bcf` Biber consumed is byte-identical across the fan-out — so the copy
  costs nothing and spares each lane a Biber run and the third pass that
  would force. The build now **fails** when a lane that produced a PDF has no
  `.bbl` while the base build does, when its log says the engine did not read
  it, or when its last pass still asks for Biber (the lane cites something the
  base did not). Those are the core's own findings rather than engine output,
  so both hosts read a new `build_errors` list when the coroutine ends: the
  CLI exits 1 and lists them, and the Sublime panel reports them as errors. A
  document with no bibliography is untouched.

- **A lane kept asking for Biber forever after the citations changed.** When
  biblatex requests Biber it records the request and the `.bbl` checksum in the
  `.aux`, and re-requests on the next run unless that checksum has changed. A
  lane never runs Biber: it is seeded with the base `.bbl`, which Biber
  regenerates byte-identical while the `.bib` and the citations stand still. So
  the first build after a citation change left the flag in every lane's
  `.aux`, and every later build ended with "still asks for Biber after its
  last pass" and a build error, with a complete bibliography in hand; deleting
  the lane's directory was the only way out (a 213-page biblatex paper,
  2026-09-24). Seeding now strips the two bookkeeping lines beside the
  seeded `.bbl`; they were never document state (`STATE_NOISE_RE` already
  ignores them when fingerprinting), and a genuine request still reaches the
  builder through the log. Test: `lane aux: seeding strips biblatex's rerun
  request, keeps the rest`.

- **A failed build stamped itself as current, so the NEXT build did nothing.**
  The freshness stamp is written only after a clean pass, and "clean" was
  decided by scanning the log for a line starting with `!`. Every TeXLib pass
  carries `-file-line-error`, which writes the error's origin *instead* of the
  bang — `./doc.tex:12: Undefined control sequence.` — so a broken document
  logs no such line at all (verified against TL2026 pdflatex: a two-error
  document, zero bangs). The guard never fired. Pressing Ctrl+B again after a
  failed build therefore ran no engine, reported `doc.pdf is already current --
  nothing to rebuild`, and opened the stale PDF; the error was simply gone. It
  could also strand a genuinely stale PDF, since a failing pass may never reach
  an `\input` and its `.fls` is then an incomplete dependency list — the exact
  case the guard exists for. Error detection now lives in `LOG_ERROR_RE` /
  `log_reports_error()` and recognises both shapes, and an unreadable log is no
  longer treated as clean.

- **A failed fan-out build still raised the viewer, on the previous build's
  PDF.** `default`/`full` — plain Ctrl+B — offer `<base>.pdf` the moment the
  base compile ends, and that offer was made with no check that the compile had
  succeeded. The host's own classification is correct and withholds the
  post-build open on an error, but it is reached at the *end* of the build,
  while the preview fires in the middle: SumatraPDF came forward showing a
  document that compiled while the panel reported the one that did not. The
  preview now reads the base compile's log (same helper as above) and declines.
  Single-compile modes were never affected — they offer no preview.

- **An unchanged rebuild pulled the viewer off the copy `preferred_pdf` had
  chosen.** `"solutions"` and `"student"` are resolved by searching the PDFs the
  build produced, and a skipped build produces none, so they fell back to the
  combined `<base>.pdf` — and `_remember_preferred` then stored that, sending
  the standalone *View PDF* command after it. The stamp now carries the
  producing build's output list and the skip restores it, so a no-op rebuild
  answers exactly as the build that wrote the stamp did. Each name is still
  checked against the disk, a slice deleted since falls back as before, and a
  stamp written by an older version restores nothing rather than failing.

  All three are covered by a new suite, `Sublime/test_texlib_viewer.py`, whose
  fake engine writes a `.log` holding what it printed — two of the three are
  invisible to a harness whose engine leaves none behind.

- **A `{tasks}` grid failed PDF/UA-2 in an accessible build.** The `tasks`
  package (1.4a, 2022) is not tagging-aware. It sets each task, and each label,
  as a paragraph in a box of its own and puts a row's boxes on one line. The
  first task of a row is boxed between paragraphs. Every later one is boxed
  after the row's line has begun, so its paragraphs are recorded inside the
  row's open paragraph, and veraPDF rejects each of them twice, on ISO 32005
  Table 5: `<P> shall not contain <Part>` and `<P> shall not contain <P>`. Six
  tasks in three columns fail 16 checks; the ten grids of a real lecture unit
  (Math 126 Unit 1, 27 pages) fail 84. A one-column grid passed, as loose
  paragraphs with every label placed after its task. The defect is upstream: a
  bare `article` with `\DocumentMetadata{tagging=on}` and one `{tasks}` list
  fails with the same 16 checks. The LaTeX Team tracks it as
  [latex3/tagging-project#370](https://github.com/latex3/tagging-project/issues/370),
  open since 2024-07-30.

  The new `texlib-tasks.sty` wraps four functions of `tasks` and calls each
  original, so `tasks` still does all of the typesetting. In the tagged PDF a
  grid is one `<L>`, each task is an `<LI>` holding its `<Lbl>` and then its
  `<LBody>`, and a row carries no structure. `texlib-build.sty` loads the
  package in an accessible build whenever `tasks` is loaded, by a class or by
  the document. Both documents above now report 0 failed checks.

  A normal build does not read the file. Measured on the fixture below (2
  pages) and on the lecture unit (27 pages), built against the library before
  and after: 0 differing pixels on every page (ImageMagick AE, no fuzz), in the
  normal PDF and in the tagged twin.

  Three details hold the structure together.

  - `tasks` wraps its grid in `\list{}{}\item` for the margins, and the tagged
    block code makes that a one-item list around the real one. For the length
    of that scaffold its structure names are reassigned: list, item and body
    to `NonStruct`, the empty label to `Artifact`. The label is empty on the
    page and still carries marked content (the item's link target). As
    `NonStruct` it puts that content directly under the enclosing section, and
    veraPDF answers `<Sect> shall not contain content items`.
  - `tasks` typesets a task's text before its label, and a structure element's
    children are recorded in the order they are created. The `<LBody>` is
    opened stashed and attached after the `<Lbl>`. Typesetting the label early
    gives the same tree and changes the page: a label reads its counter, and a
    grid nested in the task has moved the counter by then.
  - `tasks` typesets every label a second time, into a box it measures and
    discards. Tagging is suspended between tasks. With tagging live there, a
    label that holds a formula leaves an empty `<Formula>` under the `<L>` for
    every task, and veraPDF fails `<L> shall not contain <Formula>`.

  Guarded by `examples/fixtures/Notes/tasks-tagging.tex`, nine grids in the
  accessible gate. veraPDF passing shows that the nesting is legal. It does not
  show that a grid is a list, so a manifest entry can now declare `tagged=`:
  exact counts of structure elements by standard type, read from the tagged
  PDF with pypdf (`check_tagged_structure` in `smoke_test.py`), together with
  the order of every list item's children. Against the library without the
  package the fixture fails both ways: `Table 5. P-Part, Table 5. P-P` (50
  checks), and `LI x13 (expected 27)`.

  The package installs nothing, and says so in the log, when the `tasks`
  functions it wraps or the tagging interfaces it calls are missing. It was
  written against `tasks` 1.4a and LaTeX 2026-06-01.

- **A tagged build never settled for a document that trips the luamml
  mathml-SE abort and gains a page from its table of contents.** Every build
  kept a tagged PDF that failed PDF/UA-2 on its last page (ISO 14289-2:2024
  clause 8.2.2), printed the previous pass's page total in its footer and listed
  every contents entry one page low. Measured on a 38-page Math 126 unit built
  three times in a row: 37 pages then 38 on every build, 20 failed checks of
  that clause, all on page 38, and a last footer reading "38 of 37". Both tagged
  paths were affected, `accessible` mode and the fan-out's base tagged twin, by
  two defects in the builder core.

  **Lane state across the abort.** LaTeX reopens `<jobname>.aux` for writing at
  `\begin{document}` and `\tableofcontents` reopens `<jobname>.toc`, so the
  probe that dies on the abort leaves the `.aux` cut short, with no
  `\@abspage@last` record, and the `.toc` empty (on a settled 6-page lane:
  `.aux` 112 lines → 95, `.toc` 48 lines → 0). The AF-only retry started from
  that. The mathml-SE verdict is held per build, so the next build aborted and
  emptied the lane again, and no number of rebuilds helped. The builder now
  reads the lane's cross-pass state (the `STATE_EXTS` files in its output
  directory) before the probe and puts it back after the abort. State files the
  aborted pass created are removed, so a cold lane retries from nothing.

  **Settling the tagged half.** tagpdf numbers the parent tree from the page
  count the previous pass recorded: pages take the keys below it, annotations
  the keys from it up. A pass that ships a page more gives that page and the
  first link one key (`/Nums` held key 5 twice in a 6-page reproduction), and
  the kernel reports `Hook 'shipout/lastpage' executed on wrong page (5 not
  6)`. Two fixed passes kept that PDF whenever the second pass was the first to
  read a complete table of contents. A tagged lane now runs again while its last
  pass carries that message, or the one the kernel prints when the document has
  shrunk (`Temporary extra page added at the end`), to a ceiling of `MAX_RERUNS`
  passes. In a parallel fan-out the verdict is read from each lane's log and the
  unsettled lanes run again as one more wave. A lane whose second pass is clean
  keeps its two passes: the 19 other documents of the `accessible` corpus, built
  through the builder core, take the same two tagged passes as before on cold
  and on warm lanes.

  Measured on the reproduction (`examples/fixtures/MathML/nth-root-toc.tex`, 6
  pages), three builds from a cold lane: 5 then 6 pages and 54 failed checks on
  every build before; 5, 6, 6 pages on the first build and 6, 6 on the next two
  after, with none failed. Restoring the lane alone still fails the first build,
  and settling alone pays the third pass on every build. The Math 126 unit has
  no failed check of clause 8.2.2 on its first build after the change, and
  "38 of 38" in its last footer.

  Two kinds of lane that never run the probe had the same failure on a first
  build, and the settle rule fixes both. A document with the same table of
  contents and no nth-root pair failed 48 checks on its first build and none on
  its second. A variant's tagged twin (`<base>_student_accessible.pdf`) failed
  54, with no report to say so, because veraPDF is run on the base twin only.

  The mathml-SE verdict is still not kept between builds. With the lane's state
  preserved the probe costs time only, about a fifth of the build on the 38-page
  unit (22 s of 97 s). A stored verdict is sound only if its key covers every
  file the probe read, and an edit to any of those discards it, so it would save
  the pass only on builds where nothing read before the abort has changed.
  `smoke_test.py`'s own retry is unchanged: it builds in a fresh directory, and
  its rerun loop already spends the third pass (5, 6, 6 pages on the fixture).

  Covered by 40 checks in `Sublime/test_texlib_builder.py` (401 → 441: of the
  34 that drive the core, 23 fail against the old one and 11 pin what must not
  change; 6 cover the new helpers), by
  `Sublime/test_accessible_settle_integration.py`, which drives the real core
  through two builds of a bare `article` of the same shape and runs in
  `tests.yml` (18 checks, 12 failing against the old core), and by the fixture
  in the smoke and accessible gates.

- **The inline key was only half inline: a full-problem `{solution}` still
  displaced the page.** `\ShowKeyInline` exists so a key page *is* its student
  page with the answers drawn into the blanks — same pagination, same problem
  positions. `{partsolution}` has honored that since it was written (zero
  declared height and depth, lowered one `\baselineskip`); `{solution}` never
  had an `\ifsolinline` branch at all, so it always emitted its two 10pt outer
  separations and a full-size box. Any problem answered by a whole-problem
  `{solution}` therefore pushed everything printed after it down the page, and a
  long enough exam re-paginated: measured on a real twelve-version Math 126
  exam, the key ran **7 pages against the student copy's 6**. The box is now
  assembled into `\@sol@outer` once and emitted either normally or, under
  `\ifsolinline`, raised to zero size the way `{partsolution}` already was.

  Zeroing the box was not sufficient on its own. A zero-height box still *ends a
  line*, which resets `\prevdepth`, and TeX then computes the next interline
  glue from 0 rather than from the real previous line — so the content after a
  solution moved **up** by about 6pt instead of not moving at all. The overlay
  now saves `\prevdepth` across itself (`\@sol@prevdepth`), which is what makes
  it genuinely invisible to the vertical list.

  The non-inline key is untouched: the same fixture built with `\ShowSolutions`
  alone renders pixel-for-pixel identically before and after (0 differing pixels
  on every page). The frame is held in a **macro**, `\@sol@frame`, and boxed
  only on the inline branch, so the ordinary key still emits the token stream it
  always did. Boxing it for both layouts renders the same pixels but adds a
  structure level, and that costs PDF/UA-2 on any document that renders
  solutions — the Bank template, whose catalogue builds with `\solutionstrue`,
  failed `Table 5 StructTreeRoot-Div / P-P / P-Part` until the box was confined
  to the branch that needs it.

  Guarded by a new `test_solution_inline_parity.py`, which rasterizes the
  student copy and the inline key and requires every dark pixel of the student
  page to survive in the key — the key may add ink, it may not move any. It
  scores 100% on both problem pages with this fix and 83% without it. Two
  details of that test are deliberate and worth not "simplifying" away: the
  fixture puts a second problem *after* the `{solution}` one, because a
  displaced box at the bottom of an otherwise empty page only eats its own
  stretch and the unfixed library scores 100% on it; and the cover is excluded,
  because the key's red "Solutions" badge is supposed to reflow it.

- **A `{solution}` or `{partsolution}` ending in a figure broke PDF/UA tagging
  for every problem after it.** In a build that does not render solutions, both
  environments open a discard box and suspend tagging. The opening branch has
  `\par`ed since the para-hook fix, so a body that *starts* in horizontal mode is
  handled; the closing branch never did. A body that *ends* in vertical mode —
  which is precisely what a solution whose last content is a `\begin{center}`
  figure looks like — therefore left the enclosing `{problems}` list open across
  the `\egroup`, and every later `\problem` emitted its `<LI>` as a sibling of
  the `<L>` instead of a child. veraPDF fails that as ISO 32005 Table 5,
  *"`<Sect>` shall not contain `<LI>`"*, once per following problem; a
  twelve-version exam with one such solution drew 40. Both discard branches now
  mirror the opening `\par`.

  Three things make this expensive to find, and they are the reason for the
  length of this entry. The **ordinary PDF is flawless** — only the tagged twin
  is wrong. The symptom lands on the problems *after* the offending one and
  never on it, so on a shuffled exam the versions where that problem fell last
  passed and the rest did not, which reads like a shuffle bug. And the obvious
  suspect — a nested `enumerate` inside a `\ppart` — is **innocent**: verified by
  putting one back after this fix (0 failures). Do not rewrite authoring idioms
  to chase it. To isolate one of these, build a two-problem probe (suspect,
  `\newpage`, anything) with `--mode accessible`: it reproduces in seconds
  instead of minutes, and the failure count moves as you strip the suspect line
  by line.

- **An inline `{partsolution}` moved what followed it.** The layout's contract
  is that a key page is its student page with the answers drawn in, and for a
  part solution it did not hold. Two causes. The overlay ended with
  `\nointerlineskip`, which left `\prevdepth` at −1000pt, so the line after the
  answer space got no interline glue and sat about 3pt high, once per part
  solution. And an overlay that was the last thing in its list (a part answer
  ending a `{cols}` column) changed the enclosing box's depth, because the
  question line's depth was no longer the list's last depth. Both inline
  solutions now go through one macro, `\@sol@overlay`, which carries
  `\prevdepth` across the overlay and closes the list with an empty box of the
  depth it had. On a twelve-version exam the key's 48 problem pages kept between
  70.3% and 97.2% of the student page's ink in place (1px tolerance at 100 dpi);
  they now keep 100.000%, every page. `test_solution_inline_parity.py` gained
  the two pages that tell the cases apart: one fails on the old code at 81.6%,
  the other on the `\prevdepth` fix alone at 86.9%.

- **A tagged key raised TeX errors when a solution ended in a display.** A
  shown solution's body is collected into a box, and the closing brace ends its
  last paragraph without the `\par` token, so the tagging code's
  end-of-paragraph hook never ran. After running text the next `\par` outside
  closed the structure. After `\[ … \]` nothing did, and tagpdf stopped with
  `there is no open structure on the stack`: twelve errors for a
  `{partsolution}` in either layout, two for a `{solution}` in the inline
  layout, a PDF written anyway, exit 0. Both render branches now end the body
  with a real `\par` in an accessible build, under the guard the discard
  branches already use. `test_solution_tagged_key.py` reads the log for it.

- **A luaotfload cache-path race cost roughly one parallel build in five.** The
  lane died before LaTeX started, with a traceback and no PDF:
  `"no writeable cache path, quiting"`. luaotfload decides whether a
  `$TEXMFCACHE` entry is usable by writing a probe file into it, closing it and
  deleting it — and the probe's name is a constant, `m_t_x_t_e_s_t.tmp`
  (LuaTeX's `lfs` has no `iswritablefile`, so the probe *is* the
  implementation). Every concurrent engine writes and deletes the same path in
  the same directory, and on Windows a delete leaves that name briefly
  unopenable, so another process's `io.open` returns nil, luaotfload reads "not
  writable", runs off the end of the cache list and exits. Measured at ~11% of
  probes under eight-way contention. The paths cannot be separated — an engine
  pointed at a private `$TEXMFCACHE` fails the same check outright — so both
  hosts recognise the abort and spend the pass again. It is a startup failure,
  so the retry costs a startup and nothing else.

- **A versioned exam with no cover page numbered straight through its copies.**
  Three things restart when a copy starts: the Part counter, the question
  number carried from one problem-section to the next, and the flag that lets a
  section run on from an `{mcproblems}` without a page break. `\maketitle`
  restarted them and nothing else did, so a document that never called it kept
  all three from one copy to the next. Two versions of a one-problem exam with
  keys read Problem 1, 2, 3, 4 on their four copies, headed "Part I" to
  "Part IV" although each copy has one section, with footers "1 of 4" to
  "4 of 4". With text before the first section and an `{mcproblems}` last,
  every copy after the first also set its first section on the page that
  carried the text. The version loop is what knows where a copy starts, and
  `\AutoExamBeginCopy`, which it runs before each copy's body, now makes the
  three resets through a macro it shares with `\maketitle`. `\maketitle` keeps
  them because the loop does not reach every cover: a document with no
  `\versions` is never looped, and a document may set a second cover to open a
  second exam.

  Measured before and after at 150 dpi (ImageMagick AE, no fuzz) on 100
  builds: the five exam scenario packs, the exam template and the Math 181 and
  TeXam example exams in eight build modes each, the Math 181 quiz, and the
  engine fixtures. All 76 builds of a document that calls `\maketitle` are
  pixel-identical on every page (378 pages, AE = 0), as are the 8 single-copy
  builds of a fixture with no cover page. The 16 that differ are the fixtures
  with no cover page in the builds that typeset more than one copy. Each of the
  four copies of `vmap-test` is now pixel-identical to a forced `\Version`
  build of that copy; before, each was 3,863 to 4,515 pixels away.

  Tests: `nocover-test` in `test_engine_correctness.py` reads the problem
  numbers, Part headings and footers on all four copies of a two-version exam
  with keys, and fails 20 of its 27 checks on the unchanged class.
  `twocover-test` reads a document with two covers, which sets its second
  exam's first problem on the cover page if the resets are moved out of
  `\maketitle`.

- **A copy with no cover page started with the page number, header, footer and
  marks that the copy before it left.** While it sets a copy the class changes
  the page number, six header and footer slots, the first-page head rule and
  the marks. The first problem-section sets the page number to 1 and redefines
  the slots, `\blankpage` and `\scorepage` empty two of them, and every
  section heading and every `\blankpage` sets a mark. `\maketitle` put all of
  that back, for its cover and the pages before the first section, and nothing
  else did. In a versioned exam that never calls `\maketitle`:

  - Text before the first section printed, on every copy after the first,
    under the previous copy's running header and page count. On a two-page
    exam the first copy's page of text has no header and reads "1 of 2"; the
    others read "Exam 1" and "Part II — Multiple Choice" above the text and
    "3 of 2" below it.
  - After a copy that ended in `\blankpage`, that text had no page number and
    was headed "Scratch Work".
  - So was the problem page of a copy that opens on an unheaded section
    (`\begin{problems}*`), which sets no mark of its own.
  - A centre header set in the preamble printed on the first copy and on no
    other.

  The class now records the page number and those slots when
  `\begin{document}` ends, and `\AutoExamBeginCopy` puts them back and clears
  the marks before each copy. A copy with no cover page starts as the first
  copy does, with what the document had at the end of its preamble.
  `\maketitle` is unchanged: it still empties the slots, so a cover and the
  pages after it carry no page number.

  The marks are cleared in the kernel's record of the page
  (`\mark_clear_structure:n`, and LuaTeX's `\clearmarks` for a kernel older
  than 2025-06-01, where `\rightmark` reads TeX's `\firstmark`). They are not
  cleared with `\markboth{}{}`, which is what `\maketitle` uses. A mark is a
  node and ships with the next page that has something on it. When a copy
  opens on a section, an empty mark set at the start of the copy lands on that
  section's first page ahead of the section's own mark, and `\rightmark` reads
  the first mark on a page: built that way, all four copies of `vmap-test`
  lose the section label from their header.

  Measured before and after at 150 dpi (ImageMagick AE, no fuzz) on 166
  builds: the five exam scenario packs, the exam template, the Math 181 and
  TeXam example exams and the twelve exam fixtures in eight build modes each
  (default, student, key, dual, instructor, rubric, a forced `\Version`, its
  key), and two quizzes in three. Two builds of the unchanged library agree on
  all 736 pages, so a difference is the change. All 94 builds of a document
  that calls `\maketitle` are pixel-identical on every page (492 pages,
  AE = 0, same extracted text). So are 60 of the 72 builds of a fixture with
  no cover page: every build that sets one copy, and every build of the seven
  fixtures whose copies open on a headed section. The 12 that differ are
  `nocover-test` and `nocover-front-test` in the six modes that set more than
  one copy. They differ on 48 of their 136 pages, each a page of a copy after
  the first: the text before the first section and, in `nocover-front-test`,
  the problem page that was headed "Scratch Work". Every copy of the collated
  `nocover-test`, `nocover-front-test` and `vmap-test` is now pixel-identical
  to a forced `\Version` build of that copy; before, the later copies of the
  first two were 827 to 3,921 pixels away on those pages.

  Not changed: what the pages before the first section read on the first
  copy, and so in a document with no `\versions`. They are numbered apart
  from the problem pages ("1 of 2" on the text and again on the first problem
  page), their count is `exam.cls`'s `\numpages`, and a `\blankpage` that
  opens a copy is page 1 of it and prints the first-page header and footer,
  with no "Scratch Work" label. Every copy now reads that way; "Notes &
  gotchas" in `Exams/README.md` lists the three. On a copy after the first
  such a leaf used to be a labelled scratch page, because it was not page 1.

  Tests: `test_engine_correctness.py` goes from 164 checks to 195.
  `nocover-test` reads the page of text on all four copies: no header,
  "1 of 2", and the same text as on the first copy. 6 of those 8 checks fail
  on the unchanged class. `nocover-front-test` is a new fixture with two pages
  of text, an unheaded section, `\chead` in the preamble and `\blankpage`
  last, read page by page on both copies; 5 of its 19 checks fail on the
  unchanged class. `vmap-test` checks that each copy's header carries its
  section label, which passes on the unchanged class and fails on all four
  copies with `\markboth{}{}` as the clearing step.

- **A versioned exam's part labels ran on from one copy to the next.** `{parts}`
  resumes its lettering when the question number equals the one it last saw,
  which is how a second list in the same question (`{cols}`, `\splitpage`)
  continues the first. Neither the tracked number nor the stored count was
  cleared between copies, and every copy numbers its questions from 1, so the
  first `{parts}` of a copy resumed the last list of the copy before it
  whenever the two questions shared a number. An exam whose only problem with
  parts was Problem 1 printed 1a, 1b on its first version, 1c, 1d on its second
  and 1k, 1l on its sixth, and a build that typeset the keys in the same pass
  carried the lettering on through them. An exam was unaffected whenever the
  last question with parts on one copy and the first on the next had different
  numbers, which is why an exam with two such problems never showed it. The
  version loop now runs `\AutoExamBeginCopy` before it reads each copy's body,
  and that macro clears both counters. Measured on a six-version exam: the
  first copy and all six covers are pixel-identical before and after
  (ImageMagick AE = 0), and each later copy differs on the one page that
  carries the parts, by 203 to 311 pixels at 110 dpi. Test: `versions-test` in
  `test_engine_correctness.py` reads the labels on all twelve copies of a
  six-version exam with keys, including a `{cols}` list that has to continue at
  1c on every copy.

- **Two `{questions}` lists in one exam ran their part labels together.**
  `\begin{questions}` restarts the question number at 1, and `{parts}` decides
  whether to resume its lettering by comparing question numbers, so the first
  `{parts}` of the second list's Problem 1 resumed the first list's Problem 1:
  1a, 1b in the first list and 1c, 1d in the second. An exam built on
  `{problems}` did the same after a second `\maketitle` in one copy, because
  `\maketitle` restarts its numbering. The stored count is now cleared on every
  step of the question counter (`\@addtoreset{global_partno_storage}{question}`
  in `texlib-autoexam.cls`), so a question's first `{parts}` starts at a. A
  second list inside the same question (`{cols}`, `\splitpage`) still continues
  the first, because nothing steps the counter between the two. The step also
  restarts the lettering on every copy of a versioned exam, which leaves
  `\AutoExamBeginCopy` one case: a list that a copy opens before its first
  question. Measured on the repository's seventeen `autoexam` documents, each
  built five ways (default, student, key, instructor and the tagged copy): all
  85 builds are pixel-identical before and after (ImageMagick AE = 0 on 355
  pages at 110 dpi). Test: `question-lists-test` in
  `test_engine_correctness.py` reads 1a, 1b from each of two lists in one copy,
  then 1c, 1d from a `{cols}` list in the second list's question.

- **A tagged instructor copy printed `2=0 [0 pts]` for a common error's
  `[-2 pts]`, and no instructor copy has printed a bare `\item`'s bullet.** In a
  tagged copy every `{commonerrors}` entry was wrong. In an untagged one a bare
  `\item` printed `=0 [0 pts]` where its square bullet belongs, and has since
  the deduction labels arrived in v0.6.1. Each entry cost three TeX errors
  (`Missing number, treated as zero`, `Missing = inserted for \ifnum`, and the
  first again). The run recovered and wrote its PDF, and veraPDF had nothing to
  fail, so the log and the page were the only places it showed.

  The panel's `\makelabel` read its argument. It ran `\ifnum#1=0` to choose
  between a deduction and the muted `[0 pts]`, and it compared the argument
  with a default label of `\relax` to recognise a bare `\item`. That argument
  is not the label the author wrote. The kernel's `\item` hands over a bare
  item's label as the unexpanded `\@itemlabel`, which never compared equal, so
  the bullet was unreachable and the `\ifnum` ran on `\relax`. The tagged list
  code (latex-lab-testphase-block, the `item` template) hands over
  `\MakeLinkTarget[..]{}` and then a token list that holds the label, and the
  `\ifnum` met `\MakeLinkTarget`.

  `\makelabel` now typesets what it is handed and reads nothing. Inside the
  panel's list `\item` is `\@cerr@item` (`texlib-solutions.sty`), which takes
  the number where the author wrote it and passes the kernel's `\item` the
  deduction already formatted, `\item[\@cerr@pts{2}]`. A bare `\item` goes
  through unchanged and gets the list's default label, which is the bullet.
  `\@cerr@item` acts only while `\@itemlabel` is that default label. Every list
  sets its own, so an `itemize`, an `enumerate` or a `description` nested in an
  entry keeps its own labels, in a tagged copy and an untagged one.

  TeX errors in the instructor copy, before and after: one panel with one
  `\item[2]`, tagged 3 → 0; five panels with eight labelled entries, tagged
  24 → 0, and the same under `quiz`; three panels with five bare entries and a
  labelled one, tagged 18 → 0 and untagged 15 → 0. veraPDF reports no failed
  check before or after. In each of these the panels of the tagged and the
  untagged copy now print the same text, entry for entry. On the `autoexam`
  pages that carry a panel, the two renders (`pdftoppm`, 200 dpi) differ only
  on the heading lines that print a point value and on the footer line, and on
  no row of a panel.

  An untagged copy whose entries are all labelled does not change. Two
  fixtures' four copies (student, `solutions`, `solutions-inline`,
  `instructor`) and the `quiz` instructor copy have the same page content
  streams byte for byte before and after, and the same renders at 200 dpi. An
  untagged copy with a bare `\item` changes, which is the fix: the bullet,
  where `=0 [0 pts]` was.

  `test_solution_tagged_conformance.py` covers it. Its fixture now carries two
  `{commonerrors}` blocks, one in a whole-problem solution and one in a part
  solution, and the test reads the labels off the page: `[-2 pts]`, `[-1 pt]`,
  `[0 pts]`, and nothing ahead of a bare entry. It reads them in the tagged
  instructor copy and in an untagged one that it builds for the comparison, and
  requires the other three copies to print no common error. Run on the package
  as it was, four of its checks fail.

- **A tagged key failed PDF/UA-2 at every part solution it showed.** veraPDF
  reported four ISO 32005 Table 5 rules for each shown `{partsolution}`: `LI-P`
  (two checks), `LI-Part`, `P-P` and `P-Part`, five failed checks, in the
  `solutions` and `instructor` twins and in the inline layout. A Math 126 review
  key with 63 part solutions failed 315. The student copies passed and no build
  raised a TeX error. Nothing reported it: the accessible gate builds each
  document's default copy, a build writes its veraPDF report for the base
  tagged copy only, and no template here uses `{partsolution}`.

  The frame around a solution (the tint and the left accent) is a `\parbox`,
  and the kernel's tagging code for `\parbox` assumes a paragraph is open. It
  ends the innermost structure, taking it for that paragraph's, opens a `<Div>`,
  and afterwards opens a new paragraph structure. `{partsolution}` assembles its
  frame in a box register with no paragraph open, which is what lets SyncTeX
  stamp it. The structure that was ended there is the part's `<LBody>`, so the
  `<Div>`, the paragraph after it and anything the part went on to say became
  children of the `<LI>`. A bare `article` reproduces it with
  `\sbox0{\parbox{1cm}{x}}\noindent\box0` inside a list item: the same four
  rules, five checks, and none with the `\parbox` in an artifact group.
  Upstream has it open as latex3/tagging-project issues 54 and 345.

  The frame is one artifact now. `\texlib@acc@artifactbegin` and
  `\texlib@acc@artifactend` in `texlib-solutions.sty` put it in tagpdf's
  artifact group: the tint and the accent are marked as layout decoration, the
  `\parbox` opens no structure, and the solution's header and body, which were
  tagged when they were typeset, stay in the `<LBody>`. `{solution}` draws its
  frame the same way in both layouts. Its compact layout sets the frame in a
  live paragraph, and passed. Its inline layout boxes it, and a tagged inline
  key of whole-problem solutions failed the same four rules. The
  inline-key entry above met this in the Bank template and put it down to "a
  structure level". The cause there was this `\parbox`, set into a box with no
  paragraph open: with the compact frame boxed the way that draft boxed it, the
  Bank template fails 27 checks on `origin/main` and none with the frame an
  artifact.

  Failed checks, before and after. The regression fixture (three part solutions
  and three whole-problem solutions, one in the side-by-side multiple-choice
  key): `solutions` 17 → 0, `solutions-inline` 31 → 0, `instructor` 17 → 0,
  student copy 0 → 0, and the same exam under `quiz` 17, 29 and 17 → 0. The
  Math 126 review key, rebuilt from a copy of the course with this change
  applied: 315 → 0.

  Nothing moves on the page. The pair is empty in a normal build: the fixture's
  four untagged copies are the same PDFs byte for byte before and after, apart
  from the trailer `/ID`, with `SOURCE_DATE_EPOCH` fixed. In a tagged build the
  pair sets node attributes and adds no node: the four tagged copies differ on
  0 pixels (`pdftoppm` at 150 dpi, compared exactly), and so do all four PDFs
  of the 16-page review at 100 dpi.

  Guarded by a new `test_solution_tagged_conformance.py`, which `accessible.yml`
  runs ahead of the module suite. It builds one exam's tagged student copy and
  its three tagged keys and requires, of each, no TeX error in the log, no
  failed veraPDF check, and a label and a body in every list item. The last is
  read off the structure tree with pypdf, so the defect is still caught where
  veraPDF is not installed.

  Not fixed here: a solution whose body ends in a display or a list fails in
  the student copy as well. That is the missing `\par` before the box closes,
  with its own fixes in PR #182 (a hidden solution) and PR #281 (a shown one).
  Built with those two and this one together, every construct tried (thirteen,
  in four tagged copies each) has no failed check.

- **A tagged key read a solution's answer before its "Solution." header.** In
  the structure tree, which is the order a screen reader follows, a shown
  `{solution}` or `{partsolution}` had its answer first and its header after
  it. The page drew the header above the answer. Both environments typeset the
  body into a box before the header exists, so that the SyncTeX harvest can
  run on it first, and a structure element lists its
  children in the order they are created. veraPDF checks which element may hold
  which and says nothing about their order, so it passed every key. A part
  solution with no header line (`\renewcommand{\texlibpartsolheader}{}`) had
  nothing out of order.

  A shown solution is one `<Div>` now, and the header is its first child.
  `\texlib@acc@solbegin` in `texlib-solutions.sty` opens the `<Div>` before the
  body is boxed and `\texlib@acc@solend` closes it once header and body are
  assembled, so the body's paragraphs are its children as they stand. The
  header paragraph is set inside a `<NonStruct>` that carries tagpdf's
  `firstkid` key, which puts an element at the front of its parent's children.
  The kernel's float code puts a caption first with the same key. A rubric
  stays after its answer, as on the page: under a part solution's, and in the
  footer of a whole-problem solution's (the next entry). The `<Div>` also
  keeps the grouping that the frame shows: the frame is an artifact (the entry
  above), and without the `<Div>` nothing in the tree says which paragraphs are
  one solution.

  The other way to reorder is to open the body's element with `stash` and
  attach it after the header with `\tag_struct_use_num:n`. That needs a second
  `<Div>`, around the body, and tagpdf 1.0e warns twice for every paragraph
  inside a stashed `<Div>` (`Parent-Child 'STASHED' --> 'Part'`, and the same
  for `'P'`), because it cannot check them against a parent it does not know
  yet. `firstkid` raises no warning, and has been in tagpdf since 0.99f.

  Headers read after their answer, before and after, on the regression fixture
  (three part solutions and three whole-problem solutions, one in the
  side-by-side multiple-choice key): 6 → 0 in each of `solutions`,
  `solutions-inline` and `instructor`, under `autoexam` and under `quiz`. No
  copy has a failed veraPDF check, a TeX error or a tagpdf warning, before or
  after. Fifteen solutions of other shapes (a body that ends in a display, a
  centered table or a list, one that is only a display, one that holds a table
  or an `align*`, the inline and the stacked multiple-choice key, a
  whole-problem solution after part solutions): 15 → 0 in each key, no failed
  check in a key before or after, and the same pages.

  Nothing moves on the page. The four commands are empty in a normal build: the
  fixture's four untagged copies, under `autoexam` and under `quiz`, are the
  same PDFs byte for byte before and after, apart from the trailer `/ID`, with
  `SOURCE_DATE_EPOCH` fixed. In a tagged build they add no node: the eight
  tagged copies differ on 0 pixels (`pdftoppm` at 150 dpi, compared exactly),
  and a tagged student copy is the same file apart from the `/ID` and the
  random UUID tagpdf gives its namespace.

  Two Math 126 documents, built from a copy of the course before and after: the
  Exam 1 review (16 pages; 63 part solutions with no header line and two
  whole-problem solutions) and Quiz 3 (three solutions). In their tagged keys
  the headers read after their answer go 2 → 0 and 3 → 0. veraPDF reports no
  failed check and the logs no error and no tagpdf warning, before or after,
  and all eight PDFs match on every page at 100 dpi.

  `test_solution_tagged_conformance.py` asserts the order. veraPDF cannot, so
  the test reads the text of every marked-content sequence out of the page
  content streams with pypdf, decoding it with each font's `/ToUnicode` map,
  and requires the innermost `<Div>` around each answer to hold that one
  solution and to start with "Solution.". It builds a fifth copy as well, a
  `solutions` key with `\texlibpartsolheader` emptied, where a part solution's
  `<Div>` starts at its answer. On the code before this change the new
  assertion fails in all four keys.

  Not changed: a paragraph that holds only a box leaves an empty `<P>`, as it
  did. There is one after each solution, for its frame, and one inside a part
  solution, for its body.

- **An instructor copy printed a whole-problem solution's rubric twice.** A
  `{solution}` with `\rubric` lines showed the teal "Rubric:" box straight
  after its "Solution." header and again in the grading footer under the
  answer, and the first box pushed the answer down by its own depth. A
  `{partsolution}` printed its rubric once. `autoexam`, `quiz` and a `bank`
  catalogue built with `\rubrics` all did it, tagged or not, and a tagged copy
  read the solution as "Solution.", rubric, answer, rubric.

  The first box is the placement that the grading footer replaced in v0.6.1
  (the entry "The grading rubric moved out from over the solution and under
  it", under 0.7.0 below). The footer's commit (`f87ee55`) deleted the header
  line's call to `\@emit@rubric@overlay`. The day before, `main` had moved the
  header line, call included, into a new `\vtop` (`0661da3`). `main` was merged
  into the footer's branch eight minutes after that commit (`8fd4f92`), and the
  `\vtop` merged in with no conflict: the conflict was over the lines the
  footer's commit had edited, and it could only be settled for main's
  `\box\@sol@vtop`. So the call came back without a conflict marker ever
  touching it, and v0.6.1 shipped both boxes. `\end{solution}` no longer makes
  the call. `\@emit@rubric@overlay` stays for `{partsolution}`, which sets it
  under the part's answer.

  What changes is a whole-problem solution with a rubric, in a copy that shows
  rubrics: the first box is gone and the answer starts under the header, as it
  does in a `solutions` key. Seven fixtures were built before and after in 31
  copies (`autoexam`, `quiz` and `bank`; compact and inline layouts; tagged and
  untagged). The eleven copies that print such a rubric changed. The other
  twenty render identically at 150 dpi, an instructor copy whose only rubric is
  a part solution's among them: the thirteen untagged ones are byte-identical
  apart from the trailer `/ID`, and the seven tagged ones differ in three
  objects, which are the namespace UUID that the tagging code mints on every
  run, the object stream that holds it and the cross-reference stream. All
  twelve tagged copies have 0 failed veraPDF checks before and after. An
  instructor copy under `\keylayout{inline}` went from five pages to three,
  against the student copy's two: a shorter solution overruns its blank by
  less. `test_solution_tagged_conformance.py` asserts that the copy that shows
  rubrics prints each rubric line once and that no other copy prints one. On
  the code before this change that is its one failing check of 34: "Rubric:"
  printed three times for the fixture's two rubrics.

- **The stale sweep missed two whole classes of artifact.** It walked
  `VARIANT_MACROS`, which does not contain `base`, so `<base>_accessible.pdf`
  outlived any build that stopped producing it; and it only ever considered the
  *combined* name, so a versioned exam's twelve `<base>_1A_instructor.pdf`
  slices stayed in the folder looking current — the exact failure the sweep
  exists to prevent, twelve times over. Slice names are built from the version
  labels in the build's own `.vmap`, never globbed: `<base>_*_instructor.pdf` is
  the obvious pattern and is wrong, because `exam1`'s sweep matches
  `exam1_review_instructor.pdf`, a different document that merely starts with
  the same characters.

- **`Sublime/test_texlib_build.py` had failed on `main` since 2026-09-05, and no
  workflow ran it.** PR #120 put the deferral prefix (`\def\TeXLibNo<Name>{}`,
  one per package the scanner defers) at the front of the engine argument and
  added `without_defer()` to `test_texlib_builder.py` to strip it. This file
  kept comparing against the old argument, so `autoexam/base: bare \input arg`
  and `pset/key: \ShowKey macro injected before \input` failed. Both now strip
  the prefix with the same helper, which moved to `Sublime/_testkit.py` so the
  two suites share one copy; the first is relabelled `autoexam/base: no mode
  macro before \input`, since the argument is no longer bare. Against
  deliberately broken builders, the base check fails when base mode injects a
  macro, and the key check fails when the macro is dropped or lands ahead of
  the deferral prefix. The file now runs in the `builder-logic` job of
  `tests.yml`. It holds the only tests of the A → B → A oscillation stop, the
  filter for biblatex's own rerun flags, and the `TEXLIB_STATE_RERUN=0` opt-out.

  It also switches the format cache off, as `test_texlib_builder.py` already
  did. With the cache on, the quick-mode case started `pdftex -ini` to dump a
  format wherever TeX was on `PATH`; the `builder-logic` job installs no TeX, so
  a local run and CI took different paths. The file took 1.3s with the cache on
  and 0.3s with it off, measured locally.

- **Two test guards passed without checking anything.** Both now fail on a
  planted fault.

  `test_engine_emit_edges.py` feeds the engine-emitted `.vmap` through the
  builder's real slicer, and printed `SKIP  slicer sub-check (TexlibBuilder /
  pypdf unavailable)` on every run, with pypdf installed. Its `_load_builder()`
  kept a private LaTeXTools stub that never registered the `TeXLib` package, so
  `from texlib_builder import TexlibBuilder` raised `ModuleNotFoundError: No
  module named 'TeXLib'` and a bare `except Exception` turned that into the
  skip. It now calls `install_native_builder()` from `_testkit.py`, as
  `test_synctex_integration.py` and `test_biber_integration.py` do. A missing
  pypdf is the only soft skip, the message names it, and the summary line
  counts it; a builder that does not import is a FAIL. The suite goes from 34
  checks to 52, all passing: emitter and slicer agree. With the sidecar's A and
  B labels swapped before slicing, 8 of the 18 new checks fail; with every
  marker moved one page late, 9 do.

  `test_texlib_builder.py`'s "no module redefines the shared constants" scan
  skipped a directory when `.git` or `.claude` appeared anywhere in its
  *absolute* path. A checkout under `.claude/worktrees/<name>`, where agent
  sessions run, had every directory skipped, the repo root included, and the
  check passed having read 0 files. The walk now prunes those two names below
  the root, and a companion check requires the scan to have reached
  `smoke_test.py`, `Sublime/texlib/texlib_build.py` and the test file itself.
  From such a worktree, a scratch `.py` holding a literal redefinition of
  `LUALATEX_CLASSES` passed the old scan and fails the new one; restoring the
  old prune fails the companion check with "0 files scanned". 401 checks
  become 402.

- **Fifteen more test files ran in no workflow.** No workflow globs for tests:
  a file runs in CI only when a workflow names it. Of the 44 tracked
  `test_*.py` and `test_*.lua` files, fifteen were named by none. Twelve were
  added between 2026-07-10 and 2026-07-12, the newest on 2026-08-24. The
  workflows now name all 44.

  Thirteen need no TeX and run in the `builder-logic` job of `tests.yml`, in
  three steps: `test_texlib_modes.py`; the plugin-module files
  `test_texlib_complete.py`, `test_texlib_doctor.py`, `test_texlib_editor.py`,
  `test_texlib_gallery.py`, `test_texlib_locate.py`, `test_texlib_scaffold.py`,
  `test_texlib_texmf.py` and `test_texlib_tools.py`; and the course-tool files
  `test_bank_report.py`, `test_collate_keys.py`, `test_coursemeta_lint.py` and
  `test_version_diff.py`. `Schedule/test_schedule_schedmeta.lua` and
  `Sublime/test_engine_emit_edges.py` run in `biber-integration`, the job with
  `texlua`, `lualatex`, poppler and pypdf. That job runs on every push; the
  Schedule file's two siblings stay in `smoke.yml`, which runs for `main` only.

  With the entry above, `test_engine_emit_edges.py` runs its slicer sub-check in
  that job, where pypdf is installed and a builder that does not import is a
  failure.

  `test_texlib_doctor.py` had one check tied to the machine. `N3: no texinputs
  -> no warning` called the real `shadows_checkout()`, which asks `kpsewhich`
  for `TEXMFHOME`. With a TeXLib copy under its `tex/latex/texlib` the file
  exited 1, and with none the check passed whatever the gate did: removing the
  gate from `_shadow_warning_line`, or gating on the `texinputs` setting alone,
  left all 12 checks passing. Every N3 check now sets the derived TEXINPUTS and
  the shadow state itself. Each of those two faults fails one check, a copy
  planted under a throwaway `TEXMFHOME` no longer changes the result, and a new
  check fails if any N3 check consults the machine's `TEXMFHOME`. 12 checks
  become 14.

  A new `test_workflow_coverage.py` runs last in `builder-logic` and fails when
  a tracked `test_*.py` or `test_*.lua` is not run by a workflow: an
  interpreter, then the file's path from the repo root, on a line that is not a
  comment. It also fails when a workflow runs a test path that is not tracked.
  Each of these fails it: a run line deleted, a run line commented out, a file
  named only in a job's comment block, and a new tracked file that nothing
  names. A test that must stay out of CI goes in the file's `EXEMPT` table with
  the reason.

- **Five content suites soft-skipped from Git Bash on a machine with TeX Live
  2026, and `version_diff.py` could not run there.** `test_mode_effects.py`,
  `test_engine_correctness.py`, `test_bank_catalog.py`, `test_class_render.py`,
  `test_mc_schedule_render.py` and `version_diff.py` each carried a private copy
  of the poppler lookup: `shutil.which("pdftotext")`, then the literal
  `C:\texlive\2025\bin\windows\pdftotext.exe`. In Git Bash the first resolves to
  Git's xpdf build (4.06, whose banner does not say poppler), and with TeX Live
  2026 installed the second does not exist. Each suite printed its `SKIP` line
  and exited 0, so the build-mode leakage guard and four other content checks
  verified nothing; `version_diff.py` reported `no poppler pdftotext` for every
  version.

  The lookup is now `find_poppler` in `Sublime/texlib/texlib_buildspec.py`,
  declared once and imported by all six. `Sublime/_testkit.py`, which had
  already moved to a year glob, calls it too. Candidates are tried in this
  order, and the first whose `-v` banner says poppler wins: the tool on PATH;
  the directory of the `lualatex` or `pdflatex` on PATH, since TeX Live for
  Windows ships poppler's tools beside the engines; then
  `C:\texlive\*\bin\windows`, newest year first.

  Run from Git Bash with PATH untouched, on TeX Live 2026 with poppler 25.02.0:
  `test_mode_effects.py` 72 passed, `test_engine_correctness.py` 53,
  `test_bank_catalog.py` 6, `test_class_render.py` 17,
  `test_mc_schedule_render.py` 12, each of which printed `SKIP` before.
  `test_texlib_builder.py` gains eight checks on the candidate order, one of
  which fails if any `.py` file in the repo names a TeX Live year in a `bin`
  path.

- **A comment that names `\begin{document}` put the preamble into every copy of
  a versioned exam.** The version loop typesets each copy from text it reads
  back out of the source file, from the line after `\begin{document}` to
  `\end{document}`, and it took the first `\begin{document}` in the file whether
  or not a `%` stood before it. A header comment above `\documentclass` that
  mentions the marker therefore started the body: every copy input the rest of
  the header and the whole preamble ahead of the real body, with
  `! LaTeX Error: Can be used only in preamble.` at `\documentclass` and again
  at the real `\begin{document}`, and the class name typeset on a page of its
  own at the front of the copy. The search for `\end{document}` already passed
  over a mention that follows an unescaped `%` on its line. Both searches now
  go through one helper (`find_uncommented` in `problem_engine.lua`), so the
  body runs from the first `\begin{document}` outside a comment to the first
  `\end{document}` outside one. A build of a single copy with no `\shuffle`
  printed correctly before and after: there TeX reads the body itself, and the
  engine's reading of it feeds only the point check and the score sheet.

  Measured on the new fixture `commented-begin-test.tex`, two versions of a
  one-problem exam with four comments that name a marker: 4 errors and 4 pages
  before, no error and 2 pages after. For each of the other 161 `.tex` files in
  the repository the old and the new reader return the same body, so no
  document that built correctly reads different text. `test_read_body.lua`
  (new, runs under `texlua`) checks the reader on 15 sources, and
  `test_engine_correctness.py` builds the fixture and reads both copies back.

## [0.9.0] — 2026-09-08

### Fixed

- **Concurrent variant lanes overwrote each other's engine scratch.** Shipped in
  0.9.0 but described here after the fact, because it was folded into the
  release commit rather than landing on its own. Every lane of a fan-out was
  handed the *same* `TEXLIB_AUX_DIR` — the build-wide aux root — while only its
  `-output-directory` was per-lane. The Lua engines write their scratch
  (`<jobname>_synctex.tex`, `<jobname>_prob_*.tex`, `.sco`, `.srcmap`,
  `<jobname>_autoexam_body.tex`) into `TEXLIB_AUX_DIR` by raw `io.open`, named
  from `\jobname`, which every lane shares — so lanes overwrote each other's
  served problem bodies between the write and the `\@@input` that read them.
  The result was a solutions or instructor PDF spliced out of two variants, with
  errors like `\end{parts}` without a `\begin{parts}` that pointed at
  source that was perfectly correct, while the serial base compile stayed clean.
  Each lane now gets its own output directory as its aux dir — what the env var
  was always meant to mirror.

### Fixed

- **`didactic` and `pset` are off the tikz deferral list again — it never did
  anything.** They were added on the strength of a 0.12s measurement. Auditing
  the four remaining classes for the same treatment turned the stopwatch into a
  package probe, and the probe says the measurement was noise. On a bare stub of
  every class, in a clean directory:

  | class | tikz eager | tikz with `\TeXLibNoTikz` | tcolorbox |
  |---|---|---|---|
  | texlib-thesis | N | **N** | N |
  | didactic | Y | **Y** | Y |
  | pset | Y | **Y** | Y |
  | report-card | Y | **Y** | N |
  | quiz | Y | **Y** | N |
  | autoexam | Y | **Y** | Y |
  | bank | Y | **Y** | N |

  Every teaching class reaches tcolorbox — directly, or through `texlib-thmenv`
  → `texlib-theorems` — and tcolorbox loads tikz itself, *after* the bundle's
  deferral has correctly skipped its own `\RequirePackage{tikz}`. The flag is
  honoured and changes nothing: the same packages end up in memory either way,
  so there is no work to save and no timing difference that is not noise.

  `texlib-thesis` remains the one class where it works, because it is the one
  class that loads no tcolorbox.

  The right test is "is tikz still loaded", not "did the build get faster" or
  even "does the build still work" — all seven classes build fine with the flag
  set, which is exactly why the earlier check passed something it should not
  have. The scanner now documents the probe table, and a test pins the list so a
  future timing difference cannot quietly put a class back on it.

  So the audit of `report-card`, `quiz`, `autoexam` and `bank` is complete and
  its answer is: none of them qualifies, and neither did two of the classes
  already on the list.

### Changed

- **`didactic` and `pset` defer tikz too, and the benchmark now reports what a
  real build actually pays.** Two findings from auditing the two heaviest
  teaching classes, one larger than the other.

  The larger one is a measurement gap. `benchmark.py` priced the class *eagerly*
  — the figure a document pays only if the preamble scanner defers nothing —
  while every real build goes through that scanner. For the heavy classes the
  difference is about half:

  | class | eager | fully deferred |
  |---|---|---|
  | pset | 2.30s | **1.17s (−49%)** |
  | didactic | 2.29s | **1.18s (−48%)** |
  | thesis | 2.54s | **1.66s (−35%)** |

  The harness now measures both and reports a `min` column: the eager figure is
  the ceiling, `min` is the floor a document of that class can reach, and a real
  document sits between them. The regression gate still runs on the eager
  number, which is the one that moves when a package creeps back into the
  bundle.

  The accompanying attempt to defer tikz for these two classes was **reverted in
  the same release** — see the Fixed entry above. It changed nothing, because
  tcolorbox loads tikz regardless.

  `texlib-theorems.sty` calls `\pgfqkeys` at load time and never required
  pgfkeys — it works because its own declared tcolorbox dependency supplies it.
  Now declared explicitly, at a measured cost of +0.00s.

### Fixed

- **`benchmark.py` will not write a baseline from a run it cannot trust.**
  `min` (everything deferred) cannot exceed `class` (nothing deferred) — deferring
  cannot cost more than not deferring. A run where it does is not a result; it is
  the machine reporting that it is too loaded or too throttled to measure on.
  Seen for real while regenerating: autoexam, bingo and syllabus all came back
  with `min > class` in one run, while the pdflatex floor ranged 1.25–1.81s
  *within that same run*. Such rows now report no floor, the run is flagged, and
  `--update-baseline` refuses. A baseline written from that run would have
  silently loosened the gate to whatever the day's interference happened to be,
  which is worse than having no baseline at all.

  The committed baseline is therefore unchanged by this branch; regenerate it
  deliberately, on a quiet machine.

- **`benchmark.py` divided every class by a stale engine floor.** The floor was
  measured once per engine and reused for the rest of the run, on the reasoning
  that it is a property of the toolchain. The harness caught the consequence
  itself: in one run the *same class* priced **3.42s under the Notes staging and
  6.54s under Perf**, because the machine had drifted between the first document
  and the last, and every later class was being divided by a floor from a faster
  moment.

  Reporting a ratio only cancels machine speed if numerator and denominator are
  measured under the same conditions, so a cached floor quietly destroyed that
  property on exactly the long runs a baseline is generated from. The floor is
  now re-measured for every document, adjacent to the class measurement it feeds.

- **`benchmark.py` was measuring the search path as if it were the class.** It
  inherited `smoke_test`'s recursive `TEXINPUTS` (`<root>//`). A correctness
  harness is right to use that — it finds a class wherever it moves and costs
  that harness nothing it measures — but a benchmark cannot: kpathsea walks every
  directory the pattern covers, and this repo has **512** of them against 99 real
  ones, the rest being `.git` and `.claude/worktrees`.

  Measured on the thesis class, `//` added **+1.41s to a 2.17s class load** (a
  65% overstatement) while adding only +0.06s to the engine floor — so it did not
  even cancel in the ratio the gate uses. Every figure in the first baseline was
  inflated, unevenly. The harness now builds the explicit, non-recursive path
  `CLAUDE.md` prescribes, and the baseline is regenerated: didactic **3.80 →
  2.75** floors, thesis **2.84 → 1.98**, and so on down the table.

- **A failing build could be reported as a fast one.** The harness took its
  pass/fail signal from the return code, and under `-interaction=nonstopmode` the
  engine recovers from most errors and exits 0 — so a document that was quietly
  failing still produced a timing, and a failing build is *faster*, which is the
  worst direction for a benchmark to be wrong in. It now reads the log for error
  lines, the same way the freshness stamp does. It immediately caught a quiz
  build the return code had called clean.

### Added

- **Thesis profiles for the twenty largest US research universities, and three
  class hooks they turned out to need.** The institutions are the top twenty by
  FY2024 R&D expenditure (NSF NCSES HERD, report NSF 26-304, Table 4); every
  figure in every profile comes from a URL opened on 2026-09-02 and recorded in
  that profile's header, per `Thesis/profiles/RESEARCHING.md`.

  Researching twenty at once surfaced three rules that recur and that a profile
  had no way to state, so it noted them in a comment and filed out of spec:

  - `\thesissetchapteropening{2in}` — a deeper top margin on the first page of
    each chapter and major section. Michigan, UNC-Chapel Hill and Georgia Tech
    all require it while the body runs at 1in. It takes the **total** margin the
    requirements name, not the difference, and subtracts the geometry's own
    `top` key, so restating the geometry cannot leave the openings behind.
  - `\thesisnoapprovalpage` — for schools whose filed document may not contain
    a committee page. Washington says so outright and Johns Hopkins prescribes
    none; both collect approval on a separate form, and emitting the class's
    default leaf there is a filing error rather than a harmless extra.
  - Accessibility declarations: `\thesisrequiretagging`,
    `\thesisrequiredocumentlanguage`, `\thesisrequirepdfstandard{...}` warn at
    build time when the document does not satisfy a rule the school actually
    published; `\thesisaccessibilityrequirement{label}{text}` records one that
    cannot be checked, and `\thesisaccessibilityreport` prints them as a
    front-matter page — the accessibility statement several graduate schools
    have begun asking for at filing.

  Accessibility is where these twenty diverge most. UNC names WCAG 2.2 Level AA
  and calls it a legal obligation; Michigan lists document title, headings,
  language, structure and alt text as individually "(required)"; Wisconsin names
  the ADA Title II date and states plainly that "LaTeX alone does not create an
  accessible PDF"; Georgia Tech names an earlier Title II date than Wisconsin
  and both are right, because the DOJ rule phases by public-entity size; Duke's
  2020 guide still calls accessibility discretionary. Where a school publishes
  nothing, the profile records the absence rather than borrowing a neighbour's
  rule.

- **`thesis_institutions.py next` serves a ranked queue first.**
  `Thesis/profiles/priority.csv` (provenance in `priority.source`) is the HERD
  ranking; alphabetical order remains the fallback once it is exhausted, so
  nothing is skipped, only reordered. Alphabetical alone started at "A T Still
  University of Health Sciences" and did not reach the institutions that
  graduate the most doctorates for some 1,900 rows.
- **`texlib-defer.sty` — the deferral mechanism, with no dependencies of its
  own.** `\TeXLibDefer` began inside `texlib-corepkg.sty`, which is the right
  home for the classes that load that bundle. `texlib-thesis.cls` does not:
  it deliberately loads no TeXLib package at all, and pulling corepkg in to reach
  one macro would have handed it lmodern, the wrong geometry, pgfplots and a
  different `\hypersetup` — a far larger change than the one being made, and one
  that would make the class slower rather than faster. The macro moved here;
  corepkg requires it, thesis requires it, and neither acquires the other.
  `\TeXLibDeferOff` is the same mechanism with the opposite default, for a
  component that should load only when someone asks.

- **The thesis class no longer loads tikz for twenty-one institutions to serve
  one.** Nothing in `texlib-thesis.cls` draws: the only tikz in the entire Thesis
  tree is the decorative committee-page frame in `profiles/unr.tex`, and
  `tikzpagenodes` exists solely to give that frame the current page's text area.
  Both are now `\TeXLibDeferOff`, and `unr` asks for them itself with
  `\TeXLibLoadTikz` — profiles are input at the very end of the class, still in
  the preamble, so `\RequirePackage` is legal there.

  Measured: the generic profile goes **3.78s → 3.43s per pass (−9%)**; `unr` is
  unchanged, as it must be. A thesis whose own body draws still gets tikz, from
  the build tooling — `texlib_preamble_scan.py` now auto-defers tikz for this
  class *only*, because both of the usual objections are false here (no tcolorbox
  pulling pgf in regardless, and no library internals reaching tikz where a
  source scan cannot follow). The profile's request wins over the tooling's
  deferral, so the committee frame cannot be lost.

  `biblatex` (+0.78s, the largest single load in the class) and `caption` became
  deferrable in the same pass. Bib nearly always loads — a thesis cites — but the
  flag earns its place while a single chapter is being drafted.

- **`benchmark.py` — the library had no benchmarks, for any class.** The only
  timing code in the repository was in the galleries. That was survivable while
  nothing here claimed to manage build time, and stopped being survivable the
  moment the deferral scanner and the format cache landed: those exist purely to
  make builds faster, and nothing would have noticed a later change putting the
  cost back.

  It does not time whole builds, because a whole-build number measures the class
  and calls it the document. It times three documents per class — a near-empty
  `article` (the engine floor), a near-empty document *of that class*, and the
  real example — and reports `class_load = class − floor` alongside
  `content = full − class`.

  The regression gate is a **ratio**, `(class − floor) / floor`: "how many engine
  floors does loading this class cost". Absolute seconds are a property of the
  machine, so a threshold in seconds is either flaky on CI or so loose it catches
  nothing. The baseline lives in `tests/benchmark-baseline.json`; `--check` fails
  on a drift past 25%, which catches a package creeping back into the bundle
  without policing noise.

  Staging is `smoke_test`'s, imported rather than reimplemented — the
  comma-in-`TEXINPUTS` workaround and the class-home fallback are subtle enough
  that a second copy would drift and start measuring a build nobody performs.

  **The blind spot that caveat named is now covered.**
  `examples/fixtures/Perf/picture-density.tex` carries twelve ordinary
  lecture-notes pictures, and the harness reports **ms per picture** alongside
  the class figures — currently 82 ms each. That is the half of the workload the
  class numbers cannot see: `examples/` otherwise contains one `tikzpicture`
  against a real teaching tree's thousand, so a regression in picture handling
  would have been invisible to CI.

  The fixture is tagged `bench` **alone** in `examples/manifest.py`, a tag
  nothing else reads, so `smoke.yml`, `visual.yml`, `accessible.yml` and the
  class gallery never build it: it showcases nothing, and adding twelve pictures
  to every CI build to serve one benchmark would be a poor trade. It is also
  exempt from the one-document-per-class de-duplication, since it is there for
  its content and its class (didactic) is already priced by the Notes template.
  `--corpus DIR` still points the harness at real documents for a local run.

- **`texlib-tikzexternal.sty` — compile each `tikzpicture` once, then reuse it.**
  Every picture is otherwise re-typeset on every pass. Opt in per document with
  `\usepackage{texlib-tikzexternal}`; cached figures land in `texlib-figures/`
  and a picture is rebuilt only when its own code changes.

  **Whether it pays turns on cost per picture, not picture count** — and
  counting gets it backwards. Inline, a picture costs its own pgf time;
  externalised, it costs a whole LaTeX run. Measured both ends: 24 simple
  pictures go 4.61s → 3.74s per pass but cost 88s once, breaking even after
  about **101 passes** (do not do this); 6 dense pgfplots axes go 10.12s → 3.84s
  and cost 21s once, breaking even after **3**. Reach for it when the pictures
  are expensive, not when there are many.

  Deliberately opt-in, for three reasons. It needs `-shell-escape`, which lets a
  document run arbitrary commands — the builder grants that flag only to a
  document that loads this package, never by default. The first build is always
  slower. And it is disabled unconditionally under `\TeXLibAccessibleMode`: an
  externalised picture is an `\includegraphics` with no alternative text, which
  turns tagged content into an untagged image — not a trade to make with a
  conformance deadline attached.

### Changed

- **A build that would change nothing does not run.** Pressing Ctrl+B after
  changing nothing — to bring the PDF forward, to forward-sync the viewer, out of
  habit — cost a full engine pass. The engine now runs with `-recorder`, which
  writes a `.fls` listing every file it actually read (317 unique inputs for a
  six-page Notes document, including the `.bbl` and every texlib `.sty`/`.cls`).
  That is an *observed* dependency list, better than anything a source scan could
  infer. Measured against it: **6.8 ms** for the stat fingerprint, **107 ms** to
  hash all 17.5 MB, versus **~4000 ms** for the pass being skipped.

  Two fingerprints, because one of them is wrong here. OneDrive rewrites mtimes
  when it syncs, so a teaching tree stored there produces stat mismatches on
  files whose bytes never changed. A stat mismatch therefore means "look
  properly", not "stale": the content fingerprint decides, and a byte match still
  skips the build and refreshes the stat fingerprint so the next check is fast
  again.

  Every uncertainty resolves toward building — no stamp, no `.fls`, no PDF, a PDF
  that changed underneath, a different engine/mode/prefix, or any exception at
  all. A stamp is written only after a **clean** pass, since a run that errored
  may never have reached an `\input` or an `\includegraphics` and its input list
  cannot be trusted. Only single-compile modes are eligible; the accessible pair
  and the variant fan-out always build. `TEXLIB_NO_FRESHNESS=1` disables it.

- **A build loads only the packages the document uses, and quick mode reuses a
  precompiled preamble.** Profiling a six-page Notes document found that
  typesetting is not what a build spends its time on. Class loading is ~3.5s of
  a ~4.5s pass; the document's own 25 KB of content is ~0.25s — smaller than the
  run-to-run noise. Nothing an author writes moves that, and it is paid on every
  pass. Measured marginal costs (TeX Live 2026): biblatex +1.21s, pgfplots
  +0.88s, hyperref +0.49s, tikz +0.47s, tasks +0.32s, enumitem +0.26s, caption
  +0.20s, siunitx +0.18s.

  `texlib-corepkg.sty` gains `\TeXLibDefer{<Name>}{<loader>}`, which generalises
  the `\TeXLibNoPlots` / `\TeXLibLoadPlots` pair that pgfplots already had.
  Bib, Plots, Units, Tasks, Caption and Tikz are now deferrable: define
  `\TeXLibNo<Name>` before `\documentclass` and the component never loads;
  `\TeXLibLoad<Name>` pulls it in on demand, idempotently. Defaults are
  unchanged — everything still loads, and no existing document is affected.

  Authors do not write these flags. `texlib_preamble_scan.py` reads a document
  and its whole `\input` tree and defers only what provably never appears, and
  the builder injects the result ahead of `\documentclass`. The safety rule runs
  one way: loading is correct, deferring is the optimisation, so an unresolvable
  `\input`, a macro-built path, or any unreadable file defers **nothing** — a
  partial scan is worthless, because the evidence could be in the part that was
  not read. tikz is deferrable but never auto-deferred: it pays badly on the
  boxed classes (tcolorbox pulls the pgf core in regardless) and is reached from
  library internals a source scan cannot see, notably `\encircle` in
  `texlib-itemfmt.sty` and the vendored `quiver.sty`.

  On top of that, quick mode now compiles against a `mylatexformat` image of the
  preamble (`texlib_format_cache.py`). The cache key covers the engine, the
  injected prefix, the full source tree, every texlib `.sty`/`.cls`, and the
  document's path, so a change anywhere is a different key and therefore a miss
  — there is no invalidation logic to get wrong. Any failure at all falls back
  to an ordinary build. Only quick mode uses it; a final build depends on no
  cache.

  End to end on one real document: **6.02s → 0.97s**. Splitting the causes:
  6.02s was lualatex, 4.60s is pdflatex (didactic was never a lua-only class —
  `LUALATEX_CLASSES` already said so, and a hand-written build script was
  overriding it), 3.82s with scanner-chosen deferrals, 0.97s against a cached
  format. Every example template was built both ways and compared: text
  identical, thirteen for thirteen.

  Two guards came out of the same pass. `texlib-report-card.cls` called
  `\captionsetup` unguarded, which a deferred caption would have made fatal; it
  now carries the same `\ifdefined` guard `texlib-autoexam.cls` already used for
  `\sisetup`. `TEXLIB_NO_DEFER=1` and `TEXLIB_NO_FORMAT_CACHE=1` turn each half
  off, so a confusing build can be compared against the unoptimised one without
  editing anything.

- **The variant fan-out builds in parallel, roughly halving `Ctrl+B`.** 0.8.0
  turned one compile into a fan-out — base, one compile per variant, and a
  tagged twin of each — and ran all of it in sequence. For a Notes or Problem
  Sets document that is about sixteen engine passes where there used to be two
  or three, and it is the whole of why builds got slow: measured on
  `examples/Math181-Fall2026/lecture-01-limits.tex`, a base-only build takes
  17s and the full fan-out 89s.

  Nothing about that work was ever parallel, and nothing needed to be
  sequential either. Each variant already compiles into its own output
  directory and shares no aux state with any other — that is precisely why they
  are two fixed passes rather than the convergence loop — so they are
  independent processes, and the engine is single-threaded. On the same machine
  and the same document (12 cores, six lanes): **104s serial, 55s at four jobs,
  and 44–49s at six or more** — the width is capped at the number of lanes, so
  past that the figures are the same run plus noise. All eight PDFs come out
  identical to the serial build, page for page and word for word.

  A host opts in by installing `run_parallel`; the core calls it only when it is
  there, so the LaTeXTools adapter — driven by LaTeXTools' own serial runner —
  builds exactly as before. `build_jobs` (or `TEXLIB_JOBS`) sets the width and
  defaults to one less than the CPU count; `1` restores the serial path.

  Two things stay sequential on purpose. The base compile, because it writes the
  `.buildmeta` the plan is computed from. And the base tagged twin, because its
  run 1 is the mathml-SE probe every other tagged lane needs the answer to
  before it can be given a command line.

  Lane output is buffered and replayed in planned order rather than streamed:
  several engines writing at once produces a log in which no error can be
  attributed to a document, and error classification must not depend on which
  lane happened to finish first. Cancellation now reaches every live process —
  the build registry holds a set rather than a single slot, so cancelling a
  fan-out no longer kills one engine and leaves five running.

### Fixed

- **Non-ASCII text was silently corrupted under lualatex, on the page and in the
  text layer.** `texlib-corepkg` loaded `[T1]{fontenc}` + `lmodern` for every
  engine. Under pdfTeX that is right, because inputenc translates a literal `§`
  to `\textsection` before the font ever sees it. Under LuaTeX there is no such
  layer — `\DeclareUnicodeCharacter` is not even defined — so the character was
  handed to the 8-bit font as its own codepoint. U+00A7 selected T1 slot 0xA7,
  which is `gbreve`, and the document set **ğ**. It was never a text-layer bug:
  the PDF honestly reported the letter that was typeset, and the page was
  wrong.

  Every character whose codepoint lands in the T1 upper half was affected the
  same way — `¡`→`ą`, `¿`→`£`, `£`→`č`, `«`→`ń`, `»`→`ż`, `ß`→`SS`, `ÿ`→`ß`,
  `×`→`Œ`, `÷`→`œ` — and everything above U+00FF had no slot at all and was
  dropped from the page outright: the whole of Latin Extended-A (`Ł`, `ř`, `š`,
  `ő`, …), the en and em dashes, and every curly quote. A 139-character probe
  scored 79 wrong under lualatex and 0 under pdflatex.

  This mattered most exactly where it was least visible: the accessible build
  forces lualatex for *every* class, so the PDF/UA copies — the ones that go to
  a screen reader — were the most exposed. Nothing caught it because nothing
  had ever compared a document's input characters against its output.

  Font setup is now engine-conditional. pdfTeX keeps `[T1]{fontenc}` + `lmodern`
  in exactly that order and is byte-for-byte unchanged; Unicode engines get
  Latin Modern through `fontspec`. It is the same typeface either way —
  lmodern's Type1 EC fonts under pdfTeX, the OpenType originals under fontspec —
  and `lmodern` still supplies the 8-bit math symbol fonts on both paths, so
  math is untouched. `texlib-thesis` never routed through this bundle and was
  never affected.

  Two new gates keep it fixed. `test_text_layer.py` round-trips 35 characters
  through `texlib-corepkg` and through `texlib-didactic`, under **both** engines
  — the pdfTeX half of the conditional is now covered too — and asserts the
  extracted text equals the source. `smoke_test.check_missing_glyphs` fails any
  build whose log carries a `Missing character` line, which is the cheap general
  form: a dropped glyph is an exit-0 data-loss bug, and it now turns a build
  red everywhere in the suite.

- **MathML structure elements are back for every document that can take them.**
  0.8.0 withheld `mathml-SE` from the whole library because a luamml 0.9.2
  defect aborts the run — no PDF at all — when one formula holds two or more
  `\sqrt[n]{...}`, which cost Adobe Acrobat users readable mathematics
  everywhere to protect the fourteen documents that actually trip it. The
  accessible build now asks for both MathML methods, recognises that abort in
  the log, and spends run 1 again with associated files alone; only the
  documents that trip it lose the Acrobat path, and they report why. `luamml`
  0.9.2 is still the newest release (2026-06-20), and of the 18 issues upstream
  — open and closed — none reports this error or mentions `\sqrt` at all, so the
  wait had no end in sight.

  The trigger is narrower than "nth-roots": of 26 math constructs exercised as
  sibling pairs under SE, only the three involving `\sqrt[n]` abort — two
  nth-roots in separate formulas, or in separate cells of one matrix, are fine.

  `smoke_test.py` and the gallery harness make the same fallback, so the gate
  measures the PDF a user is actually given. `examples/fixtures/MathML` is the
  document that exercises it end to end; it now passes *by falling back*, and a
  broken fallback surfaces there as a hard failure. A recovered-from abort no
  longer reports the whole build as failed: the core asks the host to roll back
  the errors from a pass it has handled (`_forget_last_pass`).

  The two thesis templates keep `mathml-AF` alone. A document that brings its
  own `\DocumentMetadata` chooses its own methods, so no retry can rescue it,
  and a thesis is where nth-roots are likeliest — the trade-off is documented
  at both declarations rather than decided for the author.

- **A second example in one directory no longer erases the first one's content assertions.** `examples/manifest.py` built its three expectation views — `expect_text`, `expect_absent`, `expect_artifact_nonempty` — keyed by `module` alone. Two entries sharing a module directory therefore did not combine; the later declaration *replaced* the earlier one. Adding a second fixture beside `examples/fixtures/Notes/theorem-numbering.tex` silently dropped its five theorem-numbering assertions and checked the newcomer's tokens against theorem-numbering's PDF instead — both documents still built, the suite still reported green, and neither was actually being asserted. It was worked around at the time by giving the new fixture its own `examples/fixtures/MathML/` directory, which sidesteps the collision without closing it.

  This is precisely the failure the manifest exists to eliminate — its own docstring says the old four-registry scheme was replaced because "adding one to the wrong subset failed silently" — reappearing one level down, inside the file meant to be the cure. The views are now keyed by `(module, template)`, and `check_content` in `smoke_test.py` looks them up per *document* rather than per module. Build-only entries are unaffected: `examples/Math181-Fall2026` still declares five documents in one module with no `expect` at all.

  Two guards keep it from returning. `_check_unique_documents` runs at manifest import and raises on two entries naming the same document, so a duplicate is a hard error in `smoke_test`, the gallery and the builder suite alike rather than a quietly reduced check. `Sublime/test_texlib_builder.py` adds five checks: a synthetic pair sharing one module, asserting all three views keep both sides (synthetic because the real corpus is now free of the collision, and a guard that only holds while the hazard is absent guards nothing); a conservation law over the real corpus — every declared assertion set survives into its view, which is the form that keeps holding as examples are added; and the duplicate-declaration error itself.

  One nearby check is genuinely dead and stays that way for now: `build_scenario` asks for the schedule grid's non-emptiness under the bare module name `Schedule`, while the manifest declares that artifact under `examples/templates/Schedule`. The lookup has matched nothing since the templates moved. It is called out in a comment at the call site rather than fixed here, because turning an inert assertion back on is a separate change with its own blast radius.


## [0.8.0] — 2026-08-31

The release that makes TeXLib usable by someone who is not its author: a build
that needs no editor, an install that needs no `TEXINPUTS`, a bundle for
Overleaf, syllabus policy language chosen by institution, the accessible thesis
class separated from the university that wrote it, and a `texlib-` prefix on
every class and package.

Every renamed class and package keeps a compatibility wrapper at its old name,
and the full smoke suite passes *through the old names* — which is what every
existing document, template and example course uses. Upgrading should be a
no-op for anything already written.

**One regression to know about before upgrading.** MathML structure elements
(`mathml-SE`) are withheld in this release, so Adobe Acrobat reads mathematics
as flattened text where it previously read real markup. Firefox and Foxit are
unaffected — they use the associated-files method, still emitted. This works
around a luamml defect that aborts the run outright on two `\sqrt[n]{...}` in a
single formula, so it is a workaround for someone else's bug rather than a
design choice, and it reverts as soon as a fixed luamml ships. See
[ACCESSIBILITY.md](ACCESSIBILITY.md).

### Added

- **Syllabus policy statements resolve by institution, and the mechanism 17 files already documented now exists.** `\policystatement{disability}` emits the standard heading and the required language under it; `\policystatements{a, b, c}` does several; `\aipolicy[limited]` picks an AI stance. Each slug resolves most-specific-first: your own `<statements-path>/<slug>.tex` beside `coursemeta.tex`, then `statements/<institution-profile>/<slug>.tex`, then the institution-neutral `statements/generic/<slug>.tex`. Both coursemeta keys are optional.

  This was not a generalization of something that worked — **none of it existed**. Seventeen statement files shipped under `Syllabi/statements/`, each carrying a comment promising an override "via the coursemeta `statements-path`". There was no such key. `\aipolicy`, named in three of those comments, was never defined. Nothing in the repository `\input` any of the files, and the shipped template asked authors to hand-write policy prose against `example.edu` placeholders instead. The content was real, correct, UNR-current, and completely unreachable.

  The neutral set covers all 17 slugs, so an adopter who sets nothing still gets a working syllabus. Where a statement genuinely needs a local office name, URL or phone number, it calls `\statementplaceholder`, which renders a red **[Fill in:]** note and logs a warning — a syllabus that quietly points students at a plausible-looking wrong office is worse than one that visibly admits the gap. A slug found nowhere gets the same treatment plus a `ClassWarning`, never a silent empty section: an empty section in a syllabus is a compliance gap wearing the costume of a formatting bug.

  Per-slug fallthrough is what makes a profile cheap: override only what your institution mandates differently and inherit the rest, so a new profile can be one file. `test_texlib_cli.py` enforces that every profile slug has a generic fallback, since a profile that shadows a slug the neutral set lacks would hand an adopter a placeholder where a real statement belongs. Resolution is by `\IfFileExists`, so it behaves identically on `TEXINPUTS` and from an installed TEXMF tree — both verified, the latter by building with `TEXINPUTS` unset.

  `pack-provisions` is now `basic-needs`: the slugs are the API, and the Wolf Pack does not travel. UNR's wording for it is unchanged, at `statements/unr/basic-needs.tex`.

- **TeXLib builds from any editor, or none: `python texlib_cli.py build file.tex`.** Everything that makes this library worth using over a bare `lualatex` — the variant fan-out, the tagged PDF/UA twins, the veraPDF conformance reports, per-version exam slicing, the biber cache, the rerun-until-settled loop, SyncTeX redirection — was reachable only through Sublime Text. A colleague on VS Code, TeXShop, Emacs or a Makefile got the `.cls` files and was left to hand-write `lualatex "\def\ShowSolutions{}\def\ShowRubric{}\input{exam}"`, and to know unprompted that the answer differs between an exam and a lecture note. The `didactic` template still opens with exactly that instruction. This is **not a second build implementation**: `TexlibBuildCore` was already written host-agnostic — it reads a small contract and yields `(argv, message)` pairs for a host to run, and it imports the standard library and nothing else — so the CLI is a third host beside the native Sublime command and the LaTeXTools adapter. The logic stays in one place, and a fix for `Ctrl+B` is a fix here. `test_texlib_cli.py` asserts the core still imports with no Sublime present, because every other test would keep passing if that stopped being true while the CLI quietly became unusable.

- **`texlib_cli.py install` puts the classes in `TEXMFHOME`, so `\documentclass{didactic}` resolves with no `TEXINPUTS` at all.** Setup previously meant editing an environment variable — and working around `kpathsea`'s inability to parse a path containing a comma, which on a UNR machine means every OneDrive path. That is a reasonable ask of the library's author and an unreasonable one of someone evaluating it. The classes go into `<TEXMFHOME>/tex/latex/texlib/` flat (basenames are unique across the tree, and kpathsea searches a TDS leaf as one namespace), followed by `mktexlsr`; `uninstall` reverses it. Both report what they would do under `-n`. The install deliberately **shadows** a checkout you build from directly, so it says so, and `doctor` flags the combination — that shadowing is exactly why the Sublime plugin dropped its own TEXMF install, and the answer for someone developing the library is still `TEXINPUTS`, not this. `test_*.lua` is excluded at any depth: the Lua tests sit beside the engines they exercise, and shipping them would put a file called `test_shuffle` into the global search namespace of every TeX installation that ran the installer.

- **`texlib_cli.py doctor` reports what a build will actually use** — engines, biber, synctex, veraPDF, pypdf, whether a TEXMF copy is shadowing a checkout, and the derived `TEXINPUTS` segment by segment. Pastes into a bug report. `modes` lists the build modes and the retired tokens they replaced. When an engine is missing, Doctor looks for it in the well-known TeX install roots before reporting it absent, and names the `bin` directory to add: *"lualatex: not on PATH"* is true and useless on a machine with a complete TeX Live in the default location, which is exactly the state every program started before the installer stays in until it restarts. Found by walking into it — the TL2025 → TL2026 upgrade left this session's inherited `PATH` pointing at a `bin` directory that no longer existed, and the first version of Doctor reported five missing tools without mentioning the TeX Live one directory over. Globbed by year and taken newest-first on both Windows and Unix, never pinned, since a hardcoded year works until the next one and then fails as a silent skip (the same shape as the veraPDF lookup bug above, and as the poppler fallback in `Sublime/_testkit.py`).

- **`Ctrl+B` now produces every variant the document actually supports, each with a tagged PDF/UA twin.** The `default` mode builds `<base>.pdf`, then one compile per planned variant, landing as `<base>_student.pdf`, `<base>_solutions.pdf`, `<base>_instructor.pdf` and their `_accessible` twins. The base keeps its plain names, so the viewer, forward sync, `preferred_pdf`, the publish step and `package_for_lms.py` are untouched. `full` is the same fan-out with the content check switched off; the new `base` mode is the old single-compile `default` for when you want one settled PDF and nothing else; `default_variants` (or `TEXLIB_VARIANTS`) pins the set, with `["base"]` restoring the previous behaviour.

- **The variant set is detected, not guessed — exactly, and from the first compile.** Each class declares what it distinguishes (`\TeXLibDeclareVariants`), and every build drops a `<base>.buildmeta` sidecar recording whether the document really contains solutions, rubrics, common-error blocks or `{partsolution}`s. Source scraping cannot answer that — problems arrive through `\loadbank`/`\getproblem`/`\importproblem` at coursemeta-relative paths — so the engine reports it instead, like the existing `.pubmeta`/`.vmap`/`.schedmeta` sidecars. It is exact from the base compile because a build that *hides* solutions still typesets them into a discarded `\vbox`: the environments run either way, so the plain build already knows everything the planner needs, and no build is ever one behind. A document with no solutions in it builds one PDF and its twin — and **says** which variants it skipped and why, because silent pruning is indistinguishable from broken pruning. Variant PDFs a build deliberately did not plan are swept, since a stale `_instructor.pdf` from before the rubrics came out of a document looks entirely current.

- **`\ifdraft` does something.** It was declared from the start and read by *nothing* — ten classes, zero branches — while the README advertised a "Draft watermark" and the palette offered a Draft build that provably changed nothing. It now draws one through the kernel's `shipout/background` hook, dependency-free (installed at `\AtBeginDocument`, guarded, so no package load is forced on `texlib-build.sty`'s very early position in the class stack). Verified by rendered pixels — 1158 → 10145 inked on a bare pset page — because `pdftotext` cannot extract 45°-rotated text and reports a perfectly drawn watermark as absent.

- **An answer key can now be laid out inside the student's answer space instead of replacing it.** New build mode `key-inline` (`\def\ShowKeyInline{}`, source-level `\keysinline`, Sublime "Answer Key (in answer space)"), raising a new `\ifsolinline`. Problems authored with per-part `{partsolution}` blocks have each solution drawn into the blank the student would have written in, so the key page is geometrically identical to the student copy — part labels land within 0.02in, measured — and reads like a filled-in paper rather than a separate document. The mark moves from the title block to the running header, where it costs no body space; leaving it in the title block was itself a full line of drift. Opt-in throughout: an ordinary `key` build is unchanged, verified by a zero-pixel diff on both the student and key halves of a real quiz.

- **An accessible build now writes the evidence that it is accessible.** Every tagged build drops `<base>_accessible-report.html` beside `<base>_accessible.pdf` — veraPDF's PDF/UA-2 conformance report, the verdict plus every ISO 32005 clause the file broke. A tagged PDF's accessibility is invisible in the render, so the only way to answer "is this actually accessible?" has been to run a validator by hand; UNR has since made an accessibility report a **filing requirement for a thesis**, which turns that into an artifact rather than a spot check. veraPDF was already being run over these exact files by `smoke_test.check_verapdf`, which parses the failed clauses into a one-line summary and **discards the report** — this keeps it. The report is written on non-conformance too (veraPDF exits 1 for a non-conforming file and 0 for a conforming one, and both are valid reports; only >1 is a tool error): a FAILED report naming its broken clauses is the one worth reading. Lean by default at ~20 KB; `accessible_report_full` adds `--success`, which evidences all ~840 passed checks against the profile's 1727 rules at ~1 MB, for when someone asks for proof rather than a verdict. Optional and never fatal, on the pdftotext/ImageMagick convention — no veraPDF, no report, build unaffected. Off via `accessible_report`.

- **veraPDF is found where it actually installs, not just on `PATH`.** Its IzPack installer does not add itself to `PATH`, and `smoke_test.py` located it with `shutil.which` alone — so a machine with a complete veraPDF sitting in `~/verapdf` reported it missing and **soft-skipped conformance validation entirely**, the same vacuous-green failure mode `accessible.yml`'s explicit guard exists to prevent, just on the local side where nothing was guarding. `find_verapdf` in `texlib_buildspec.py` now falls back to the known install roots (`~/verapdf`, `%LOCALAPPDATA%`, Program Files, and CI's `/opt/verapdf`), and both the harness and the builder resolve it through that one function — the buildspec's whole reason for existing.

- **A worklist of every US institution that could use a thesis profile, derived from IPEDS.** `thesis_institutions.py` fetches the federal institutional-characteristics survey and filters it to institutions whose highest offering is a master'''s or above: **2,135 of them, 1,283 doctorate-granting**. `next` gives the next one alphabetically with no profile, `scaffold <slug>` writes a skeleton, `list` shows coverage.

  The list is derived rather than checked in by hand because a hand-assembled list of two thousand university names is wrong on day one in ways nobody can see — a plausible name for an institution that does not exist reads exactly like a real one. (It also corrects a number I had quoted from memory: the doctorate-granting count is 1,283, not the ~430 I said, which is closer to the Carnegie R1/R2 figure. That is the argument for deriving it.) `institutions.source` records the URL, the survey year, the filter and the access date, since a CSV cannot carry a comment and an unattributed list gets assumed to be curated.

  **`scaffold` writes a skeleton, never a profile.** Every institution-specific value is a placeholder, the skeleton renders the neutral pages until someone replaces them, and it carries a provenance header — source URL, access date, who read it — to be filled in by a person who read the graduate school'''s requirements. IPEDS supplies a name and nothing else; it cannot tell you a margin. Getting one wrong does not produce a bad commit, it produces a rejected dissertation for someone who trusted the profile.

  Alphabetical order, and `next` reads its answer off the profiles directory rather than a stored cursor — nothing to lose or disagree with. An `ALIASES` map handles profiles named for what a document types (`profile=unr`, not `profile=university-of-nevada-reno`); without it the worklist reported UNR as unwritten and `next` would eventually have scaffolded a duplicate.

- **The accessible thesis class is no longer confined to one university.** `thesis.cls` split into `texlib-thesis.cls` — the institution-neutral machinery — and `Thesis/profiles/unr.tex`, which holds the three things a graduate school actually dictates: the title page, the committee-approval page, and the margin/spacing figures. `\documentclass[profile=unr]{texlib-thesis}` selects a profile; `\documentclass{texlib-thesis}` alone gets neutral defaults that still produce a conformant document, because a class that errored without a profile would be useless to exactly the person the split is for.

  The valuable half was never UNR's. The tagged-PDF stack, the trivlist-free theorem environments (amsthm builds on `\trivlist`, which tags as a list and violates PDF/UA — these are plain headed paragraphs with per-environment counters so `\cref` still names them), `\ThesisMathIntent`, the front-matter machinery and the degree/committee metadata model apply to any graduate school, and almost nobody else has them. Only two page layouts and three numbers were local, which is why the split is a profile file rather than a fork.

  A profile owns `\thesisinstitution`, `\thesistitlepage`, `\thesisapprovalpage`, and optionally `\thesissetgeometry` / `\thesissetspacing`. It is loaded last, so it can use fontspec faces, tikz and graphicx without ordering rules of its own — which is why `\termesfont` (a Times-like face for one committee page) moved out of the class and into `unr.tex` where it belongs. A missing profile warns and falls back rather than failing; `generic` is the built-in default and has no file.

  **`\documentclass{thesis}` is unchanged.** It is now a two-line wrapper over `texlib-thesis` with `profile=unr`, kept because both shipped templates, the scenario pack, the builder test and any dissertation already written against it say exactly that. Verified rather than assumed: the shipped template built pre-split and post-split renders **pixel-identical across all ten pages** (ImageMagick AE = 0). The neutral profile was checked the same way it will be used — a generic dissertation built clean and **passed veraPDF for PDF/UA-2**.

  Two things worth knowing. `\geometry`'s argument is parsed by keyval, which does not expand macros, so the parameterized margins must be `\edef`'d before they are handed over — passing the macro straight in makes keyval read the whole list as one undefined key. And `texlib-thesis` had to join `LUALATEX_CLASSES`: the wrapper is covered by `thesis` already, but a document naming the real class directly would otherwise select pdflatex and die in fontspec with an error that looks like the document's fault.

- **A failed ref regeneration can't impersonate "no rendering change" anymore.** The `update_refs` dispatch uploads its artifact on `always()` — deliberately, so a broken later phase can't withhold refs an earlier phase regenerated — but that meant a run that died *before* regenerating uploaded the plain checkout, byte-identical to a regeneration that changed nothing. (It fooled the TL2026 pin bump's first dispatch for several minutes.) The regen path now writes `tests/visual_refs/.regen-manifest` — run id, container image, ImageMagick and pdftoppm versions — and each phase appends its `…=regenerated` line only after completing, so the artifact discloses exactly what was regenerated and by what. Gitignored; documented in the refs README. Also: `TODO.md` caught up with reality (the seed-pinning half of its last open item shipped with the scenario packs; the stale `tests/scenarios/` path is fixed).

### Changed

- **`LICENSE` is now the plain MIT text, and the third-party terms moved to `THIRD-PARTY-NOTICES.md`.** GitHub reported this repository's license as **"Other"** rather than MIT, and so would any other detector: they match a license file against known texts and stop recognising it once anything is appended — here, the three-line `quiver.sty` note. That note is load-bearing (`quiver.sty` is genuinely not ours to license) and had to stay, it just could not stay *there*, because a detected OSI license is a gate some institutions' software-approval scanners will not pass without. The new file states the same exemption in more detail and adds the build-time dependencies — TeX Live, veraPDF, pypdf, poppler, ImageMagick, and the optional Sublime Text / LaTeXTools pair — none of which were written down anywhere before. Nothing about the licensing itself changed.

- **`CONTRIBUTING.md` no longer describes the repo as "a personal LaTeX teaching library plus course materials".** There are no course materials in it (367 tracked files, none of them a lecture), and "personal" reads as *don't contribute* to exactly the people the file is addressed to. It now says what a contributor needs to know first: you do not have to be at the author's institution, and you do not need Sublime Text.

- **Build modes are named for their audience, and `Ctrl+B` builds the whole set.** `key` is now `solutions` — the copy a *student* gets after the fact, answers and no grading apparatus — and what `solutions` used to mean (solutions + rubric) is now `instructor`. `key-inline` follows as `solutions-inline`. The old tokens still work and announce the rename instead of falling through to `default`, which matters more than usual here: `solutions` survived the rename with a **different meaning**, so a silent fallback would have handed an instructor copy, rubric and all, to someone who asked for a student key. The TeX-layer flags (`\ifkey`, `\ifsolutions`, `\ifrubric`, `\ShowKey`, …) are deliberately unchanged, so no course document and no class file had to move — only the mode tokens, the palette, and the docs. `\InstructorMode` rides along on the `instructor` variant, which finally gives `\ifinstructor` a meaning: it is how a class tells an instructor copy from a student key when both reveal the same answers, and it is what `didactic`/`pset` now test (before `\ifsolutions`, which both raise) to pick their badge wording.

- **Classes and packages carry a `texlib-` prefix; every old name stays as a wrapper.** `didactic`, `quiz`, `thesis`, `schedule`, `bank`, `pset`, `bingo`, `syllabus`, `autoexam` and `report-card` are names no library should own. Each collides with a file of the same name sitting next to a user's document, and CTAN will not allocate them — which made the whole set unpublishable. They are now `texlib-<name>.cls`, with `basic-utilities` → `texlib-utilities` and `course-metadata` → `texlib-coursemeta`.

  **Nothing breaks.** Each old name remains as a two-line wrapper that passes options through and loads the real class, exactly as `thesis.cls` has since the split. Verified: the full smoke suite is **18/18** through the old names, which is what every shipped template, the scenario packs and the example courses actually use. The new names were verified separately by building a lecture note, a quiz and the real syllabus template against `texlib-didactic`, `texlib-quiz` and `texlib-syllabus` with no `TEXINPUTS` and no `TEXMFHOME` — the last of those clean, no errors.

  `LUALATEX_CLASSES` now carries **both spellings** of all seven lua-only classes. Only the bare names were listed, so a document naming the real class directly would have selected pdflatex — and `bingo`/`schedule` `\directlua` at class load, so that fatals immediately with an error that reads like the document is broken.

  `quiver.sty` keeps its upstream name: renaming vendored third-party code would break its own documentation, and it is not ours to rename.

### Fixed

- **Tagged builds no longer die on two `n`-th roots in one formula, and no longer emit ~500 error lines per Notes unit.** A Math 126 unit stopped producing any accessible PDF at all, with a fatal at the section that teaches radical laws. Three separate faults, only one of them ours.

  The fatal is upstream: **luamml 0.9.2** (TeX Live 2026) keeps references to math *noad* nodes — a radical's delimiter and its degree — and writes marked-content attributes to them from the structure-element writer *after* `mlist_to_hlist` has freed them. One `\sqrt[n]{...}` survives on luck (the freed slot is still intact); two in the same formula is enough for the slot to be recycled, and LuaTeX aborts the run: `(nodes): trying to delete an attribute reference of a non attribute node`, no output PDF. It reproduces on a bare `article` with nothing but `\DocumentMetadata{tagging=on, tagging-setup={math/setup={mathml-SE}}}`, and `tlmgr` offers no newer luamml. Only the `mathml-SE` path reaches that writer, so **`ACCESSIBLE_DOCMETA` now emits `mathml-AF` alone** (both thesis templates too). That is a real downgrade — AF is the in-browser Firefox/Foxit path, SE is Acrobat's — taken because the alternative is no tagged PDF at all for 14 documents and 57 formulas in the teaching tree, where `\sqrt[n]{ab} = \sqrt[n]{a}\sqrt[n]{b}` *is* the lesson. Restoring SE when upstream lands a fix is a one-line revert.

  The other two are ours, and are the reason the log was 792 errors deep before the fatal. `basic-utilities.sty` handed the `{parts}` list enumitem's `leftmargin=*` — the derive-from-label-width sentinel, not a dimension — which the block-based lists read as one, costing three `Missing number`/`Illegal unit of measure` errors per `\begin{parts}`. `pset.cls` has guarded its own redefined `{parts}` since 2026-08-08, but the base declaration every other class inherits was never fixed, so Notes and Report Cards kept the sentinel. Separately, `ref=` is not a key `block` knows: it errors once per `\item` and discards the value — and `block` numbers those items in lowercase roman by itself, so `\ref` output is byte-identical with the key gone. Both guarded on `\TeXLibAccessibleMode` in `basic-utilities.sty`, `Notes/didactic.cls` and `Problem Sets/pset.cls`; normal builds are untouched. Unit 0 goes from *no accessible PDF and 792 errors* to a clean 38-page tagged build with zero.

  Worth knowing for the next one: the builder **copied the truncated PDFs out anyway**. All four `*_accessible.pdf` next to the source were partial files with no `%%EOF`, carrying a fresh mtime from a run that had produced nothing — a failed tagged build looked exactly like a successful one from the folder.

- **A versioned exam's variant PDFs came out as one collated blob.** `\versions{A,B}` emits every copy into a single PDF plus a `.vmap` the builder slices — but only the *base* build's map was ever read, and a variant writes its map into its own output directory. So `Ctrl+B` on a two-version exam produced `exam_A.pdf` / `exam_B.pdf` from the base and an unsliced `exam_instructor.pdf` holding both versions collated. Each variant's map is sliced now. The suffix is what keeps them apart: `solutions` keeps the historic `_solutions` (those copies *are* the answer key, and `collate_keys.py` and the SyncTeX slicer are built on that spelling) while `instructor` writes `_instructor`, so a two-version exam yields `exam_A_solutions.pdf` beside `exam_A_instructor.pdf` instead of one overwriting the other. `\InstructorMode` consequently selects `AutoExamSolMode=only` rather than `dual`: the blank student copies already exist from the base compile, and a dual instructor build would emit a second identical set straight over `exam_A.pdf`. A hand-written `\def\ShowSolutions{}` with no `\InstructorMode` still means dual, so the documented source-level workflow is unchanged.

- **A document can now pin its own variant set.** `\metasetup{build-variants = {student, instructor}}` overrides both the class's declaration and the content detection — for the worksheet whose "solutions" copy nobody wants — and `none` asks for the base PDF alone. It travels through the existing `.buildmeta` sidecar, so the planner gained no second discovery mechanism. An explicit `none` is *reported* rather than quietly producing one PDF: a pinned document and a planner that had failed would otherwise look identical.

- **Inverse search inside a part solution landed on `\end{partsolution}`, not on the answer.** `{partsolution}` harvested its SyncTeX target from the body box and stamped *that same box*, so everything assembled afterwards — the wrap vtop carrying the "Solution." header and the rubric, and `\@partsol@frame`'s parbox, its two `\smash\rlap` wrappers and the tint and accent rules — was created while TeX was reading the `\end` line, kept that line, and nested **outside** the stamped box. `{solution}` survives the same shape (its unstamped chrome is a documented cosmetic residual), but a part solution sits one level deeper, inside the exam-class `{parts}` list, and there those outer containers win the parser's smallest-then-deepest contest. Measured in both the `solutions` and `solutions-inline` layouts: right file, line 8 instead of 7. The left padding band, answered by the stamped container, was already correct — which is exactly what kept this invisible. It now harvests from the body, assembles, and stamps the finished frame (which needs its own box register, since the frame consumes the wrap). The answer's PDF bbox is byte-identical afterwards, so the inline layout's zero-pixel-diff property holds. Covered by a new `scenario_partsolution_inverse_search` in `test_synctex_integration.py`, asserted in both layouts and confirmed to fail without the fix. The environment had shipped since 0.7.1 with no call site anywhere in the repo, so nothing had ever measured it.

- **A quiz answer key titled itself "Quiz 1" with "Answer Key" on a line below.** It now reads "Quiz 1 Solutions" as a single heading, and the inline-key layout's running-header mark says "Solutions" too, so one word is used throughout.

- **`{partsolution}` was unusable inside a `parts` list.** It set its body to `\hsize\textwidth`, chosen to span the text block the way the full-bleed `{solution}` box does — but a part solution belongs to one `\ppart`, not to the problem, so the body landed back at the problem's left margin while its own "Solution." header sat at the part margin, and it overhung the right edge by 17pt. It now takes `\linewidth`, so it lines up under the part it belongs to, and it carries the same green tint and 1.5pt left accent as `{solution}` (hand-drawn for the same SyncTeX reason, not tcolorbox) instead of setting its prose in green. The environment had shipped since 0.7.1 with no call sites anywhere in the repo, which is why none of this had surfaced.

- **`\workbox` and `\stretch` were suppressed independently in solution builds, and only together are they coherent.** Both collapse to nothing under `\ifsolutions` so a key is not padded with blank space. Lifting one without the other deletes the trailing share the engine emits per problem, leaving the surviving `\stretch` calls to split the whole page — every gap comes out wider than the student copy. They are now gated on the same flag.

- **A failed ref regeneration can't impersonate "no rendering change" anymore.** The `update_refs` dispatch uploads its artifact on `always()` — deliberately, so a broken later phase can't withhold refs an earlier phase regenerated — but that meant a run that died *before* regenerating uploaded the plain checkout, byte-identical to a regeneration that changed nothing. (It fooled the TL2026 pin bump's first dispatch for several minutes.) The regen path now writes `tests/visual_refs/.regen-manifest` — run id, container image, ImageMagick and pdftoppm versions — and each phase appends its `…=regenerated` line only after completing, so the artifact discloses exactly what was regenerated and by what. Gitignored; documented in the refs README. Also: `TODO.md` caught up with reality (the seed-pinning half of its last open item shipped with the scenario packs; the stale `tests/scenarios/` path is fixed).

## [0.7.4] — 2026-08-25

The visual-parity release: the tagged (accessible) PDF is no longer the
visually poorer twin. Fallbacks the tagging toolchain has outgrown are retired
— theorem boxes, exam multicols, syllabus list spacing — the box-grid schedule
is pixel-calibrated to the tabularray calendar and repeats its header past
page 1, and an accessible-build fatal found by the measurement harness is
fixed. Conformance is untouched: veraPDF passes PDF/UA-2 on every template and
scenario, on the TL2026 container as well as locally.

### Changed

- **Accessible builds now look like the print builds.** The tagged PDF has always been the visually poorer twin — deliberate fallbacks stripped what the tagging toolchain of the time could not structure. Measured across all 33 scenario packs (same-engine pixel diff, so pdflatex→lualatex font drift is excluded), the worst classes sat at 3–12% of page pixels differing; after this change every class measures at or under ~3%, most under 0.1%, and what remains is sub-pixel glyph-edge noise rather than layout. Three fallbacks turned out to be obsolete — the current latex-lab/tagpdf stack tags what they were dodging, verified by veraPDF on every affected template and scenario: **theorem boxes are back** in tagged Notes/pset documents (amsthm + tcolorbox now tags as real `<theorem-like>` elements with a `<Caption>`/`<Lbl>` head — richer structure than the plain-paragraph fallback it replaces, not just prettier); **`{cols}` keeps its multicols** in tagged exams instead of collapsing to one column; and the **syllabus's list spacing matches print** (the block templates ignore enumitem's spacing keys but honour the classic `\@listi`/`\@listii`/`\@listiii` hooks, so the class now mirrors its `\setlist` values there under tagging — this was the "extra ~28pt around every bulleted list" that shifted everything below the course description). Each retired fallback's machinery stays in place but dormant, one line from re-enablement if a future toolchain regresses.

- **The box-grid schedule is now pixel-calibrated to the tabularray calendar — including a repeated header on continuation pages.** The five renderer dimensions (WEEK column, row pitch, header band, divider gap, cell padding) plus the above-table skip and the in-cell content inset were measured against tabularray renders on 100/600-dpi overlays and set to match; cell bodies drop their `\footnotesize` (tabularray cells never shrank). The long-standing "no day-name header after page 1" tradeoff is gone: the emitter reserves the repeated-head height at every inter-row breakpoint (the same reservation tabularray's splitter makes, so both renderers break pages on the same row), `\topskip` leaves the band's gap at each continuation page's text top, and the page style paints the band into that gap — as an artifact, which is exactly how PDF/UA wants a repeated running header marked, while the page-1 header remains real tagged content. A continuous two-page schedule (the Math 126 shape) drops from ~10% of pixels differing against the normal PDF to ~2%, page-for-page and row-for-row. Box-grid reference images regenerate.

### Fixed

- **An accessible Notes build died at `\end{document}` when a gated `{solution}` box opened mid-paragraph.** The discard branch suspended tagging and opened its throwaway `\vbox` with the surrounding paragraph still live; that paragraph then ended inside the `\tagpdfparaOff` group around the blank write-space, its auto text-unit end hook never fired, and tagpdf fataled with "The number of automatic begin (N) and end (N−1) text-unit para hooks differ" — no tagged PDF at all. The branch now issues `\par` before suspending, closing any open paragraph while its hooks are still live — the same guard `texlib-solutions.sty` has carried in front of its own discard box since 0.7.1. Found by pixel-diffing the `notes/worked-gated` scenario, whose accessible build had been failing invisibly: the accessible CI gate builds module templates and fixtures, not scenario packs.

## [0.7.3] — 2026-08-25

The v1-readiness release, cut for the installer's 1.0: CI validates on TeX
Live 2026 with every outcome-deciding tool pinned, the library carries a
version contract the installer can read, and the docs describe the repo that
actually exists.

### Added

- **The library has a version now — one version.** It never declared one: releases were tags, and the 28 `\ProvidesClass`/`\ProvidesPackage` lines each carried an independent date+version that had drifted for eighteen months (`course-metadata` at v8.2, most packages at v1.0, `autoexam` with **no version at all** under a 2025 date on a file modified this month). `texlib-manifest.json` is the new machine-readable mirror of the release tag: the version plus the core-file triple (`course-metadata.sty`, `texlib-build.sty`, `basic-utilities.sty`) that the installer and Doctor probe for — previously duplicated across two repos with nothing asserting agreement. `bump_version.py` stamps the manifest and every `\Provides` line in one command at release time (`quiver.sty`, vendored, is never touched), and its `--check` mode runs in `tests.yml` on every push: manifest version == newest released CHANGELOG heading == every `\Provides` line, and manifest core files == the plugin's probe. All 27 `\Provides` lines are normalized to `v0.7.2`.

### Changed

- **CI validates against TeX Live 2026 at last.** Issue #69 closed on 2026-08-17 with both tagpdf 1.0c incompatibilities fixed and the accessible suite green on TL2025 *and* TL2026 — but its second done-when clause, moving the container pin forward, never happened. All four workflows kept `texlive-full:20260101` (TeX Live 2025), so every accessible build merged since was being validated against last year's tagging engine, and the workflow comments still warned "do not bump" about an incompatibility that no longer exists. The pin is now `texlive-full:20260701` (TeX Live 2026) in `tests.yml`, `smoke.yml`, `visual.yml`, and `accessible.yml`; the stale warnings are rewritten; and the visual reference images are regenerated inside the new container via the `update_refs` dispatch, so refs and checks share one toolchain again.

- **An accessible build no longer stacks a second `\DocumentMetadata` on a document that declares its own.** The TeX Live 2026 kernel makes a duplicate declaration a fatal error (`Two \DocumentMetadata declarations`) where 2025 quietly ignored the second — so the thesis template, whose documented layout opens with its own declaration because the PDF/A + PDF/UA choices there are the author's to make, died on the spot in every accessible build under the new pin (the one failure in the first TL2026 CI run, 35/36). `accessible_macro_for` in `texlib_buildspec.py` now reads the document: a source carrying its own uncommented `\DocumentMetadata` receives only the `\TeXLibAccessibleMode` marker, everything else keeps the full injected prefix, and all three consumers (the Sublime builder, `smoke_test.py`, `gallery_harness.py`) go through it. Four new builder-suite checks pin the behavior, commented-out declarations included.

- **Everything that decides a gate's outcome is now version-pinned, not just the container.** The image pin never froze the tools layered on top of it: `apk add` resolves against Alpine's *live* v3.24 index (which is exactly how ImageMagick rolled to the 7.1.2.27 Beta under a pinned image on 2026-07-29 and cost the visual gate its fuzz tolerance), the veraPDF install pulled `/releases/verapdf-installer.zip` — a rolling "latest" whose upgrade would change PDF/UA conformance verdicts with no commit here — and pypdf floated on PyPI. Now: `imagemagick=7.1.2.27-r0` and `poppler-utils=25.12.0-r1` are pinned wherever they're installed (a version Alpine drops fails loudly at `apk add` instead of drifting silently); veraPDF is the versioned 1.30.2 installer, SHA-256-verified before it runs and version-asserted after it installs; and `pypdf==6.16.2` everywhere. The visual gate additionally logs `magick --version` and `pdftoppm -v` per run, the accessible.yml convention, so a disputed diff starts from a known renderer.
### Fixed

- **The docs stopped lying about the repo.** The August refactors that moved templates to `examples/templates/` and `tests/{fixtures,scenarios}` to `examples/` left every surrounding document behind, and two whole classes had never been documented at all. The README's module table, layout tree, and `\documentclass` list now include `bank` and `thesis` (the latter flagged as the prototype it declares itself to be); the command-line engine guidance now matches `LUALATEX_CLASSES` instead of telling a reader to `pdflatex` classes that fatal at `\directlua` under it (`bingo`, `schedule`); the `coursemeta.tex` auto-discovery depth reads five ancestors, which is what the `clist` in `course-metadata.sty` walks, not "one to three"; the four broken template/scenario links in `examples/README.md` and `tests/visual_refs/README.md` point at the moved files; `examples/fixtures/` and `examples/scenarios/` READMEs describe their own post-move paths and the manifest-derived `EXPECT_TEXT` mechanism; CONTRIBUTING no longer claims the visual refs are "environment-specific and not committed" (36+ are committed and CI-gated, regenerated in-container) and now lists all four workflows and the actual tag-based release flow; the autoexam deprecated aliases are documented as retained-until-migration; and PLUGIN-DESIGN's open distribution question is closed as **installer**.

- **One `texlib_pdfpost.py`, inside the plugin package.** `Sublime/texlib_pdfpost.py` and `Sublime/texlib/texlib_pdfpost.py` were byte-identical duplicates on two deploy paths — a fix applied to one silently missed the other. The root copy served the LaTeXTools-era builder shell-out and nothing has referenced it since the Phase 2 native cutover removed that usage; it is deleted, `deploy.ps1` drops it from the copy and syntax-check lists, and the CLI test exercises the plugin copy. One fewer top-level `.py` for Sublime to load out of `Packages\User`, too.

## [0.7.2] — 2026-08-25

A one-fix release: the accessible schedule no longer looks like a draft. The
box-grid renderer that every tagged schedule build rides on now reproduces the
tabularray calendar's geometry instead of approximating it.

### Fixed

- **The box-grid schedule finally looks like the schedule.** The box-grid renderer — the one every accessible schedule build is forced onto, since the tabularray calendar cannot be tagged — promised "the same visual grid" and never delivered it: rows floated apart with dead space between them, a cell whose date is `\fbox`'d (month starts) rode ~3.4pt above its neighbours, the `[c]`-centred week label sat below both, a divider stub poked above the header row, and every row overran `\textwidth` by ~20pt because the column-width formula ignored `\fboxsep`. All of it was one mistake: row components met the row `\hbox` on raw minipage baselines, and a `[t][h][*]` minipage's baseline sits at its *first line*, so any first-line difference moved the whole frame. Every component now passes through `\sched@topalign`, which re-baselines its frame to a uniform profile (height = the full frame, depth = 0) so content cannot move it; `\SchedSetCols` accounts for the `\fcolorbox` padding it had ignored; the framed-strut divider (a fat white channel — `\fboxsep` padding around a 1pt rule) is replaced by a bare `\scheddividergap` kern, so the WEEK‖days double rule is the label's right border and the first cell's left border; rows overlap their horizontal borders by `\fboxrule` (the vertical twin of the inter-cell kern, emitted on the row's own grid line so the `.schedmap` contract is untouched); and the header row gained the xltabular double-rule separator and a full-size WEEK (the label column widened 3.2em → 3.7em to fit it). Math 126's accessible schedule drops from 3 pages back to the normal build's 2 and still passes veraPDF ua-2; the five `schedule__box-grid-*.png` refs are regenerated, and every other scenario passes unchanged against its committed refs. The one remaining visible difference from the tabularray render is the documented tradeoff: a continuous grid still shows the day-name header only on its first page.

## [0.7.1] — 2026-08-24

A first-week follow-up to the pre-semester release. The published coded copy now
carries the Math & Stat Office submission name; exam dates print a weekday and a
full month; the schedule actually publishes rather than merely claiming to; an
accessible Notes build with gated solutions no longer dies at `\end{document}`;
and accessible mode is at last reachable from the build picker.

### Changed

- **The published coded copy now carries the Math & Stat Office submission name.** The department has asked since August 2025 for `MATH XXX.YYYY_<Term>_InstructorLastName`, and the reminder of 2026-08-20 restated it; the builder was emitting `Math181.1001_Fall2026.pdf`, so every submission needed a hand-rename first. `_coded_basename` now upper-cases the subject, **keeps** the single spaces the convention is written with (only runs are collapsed — they are legal in a filename everywhere TeXLib builds), and appends the instructor's last name, giving `MATH 181.1001_Fall 2026_Fox.pdf` straight out of the build. `STAT` courses and lettered numbers (`126EE`) take the same shape. Any segment whose coursemeta field is unset drops out rather than leaving a `__` gap, and `publish-name` still overrides the whole basename for a course this cannot express. The sidecar gained `instructor=` to carry the resolved field; the surname is the last token after a comma-tail and any generational/degree suffix are dropped (`Fox, Landon`, `Landon Fox, Ph.D.`, `Dr. Landon Fox` → `Fox`), with a multi-token surname left to the override rather than guessed at.

- **Exam dates read "Tuesday, December 15, 2026" — the weekday, and the month spelled out.** `final-date` is stored as `M-D` so the schedule's date math can parse it, and `\MetaHumanMonthDay` humanized it to `Dec 15, 2026` — a visibly different style from the free-form `exam<N>-date` rows sitting directly above it in the same table, which courses transcribe off the schedule as `Friday, December 4, 2026`. One table, two date formats, for a reason no reader could see. The month table now spells the names out and a weekday is prepended, so every row of `\examdatetable` and the autoexam Final-exam cover read alike whichever key fed them.

  The weekday is Zeller's congruence evaluated in expl3 — no date package and no `\directlua`, because `course-metadata.sty` is loaded by *every* class and half of them run pdflatex. January and February count as months 13 and 14 of the *previous* year; the month term and all four year terms take that shift through `\__meta_zyear:nn`. Checked against the calendar for every day from 2020 through 2035 — no mismatches.

  Only `M-D` values move. A key already written free-form (`August 12, 2026`) has no `-` to split on and is returned unchanged, which is what lets a course store either form. No reference images move: the module tier (18/18) and all 33 scenario packs (`--full`) pass unchanged against the committed refs.

### Added

- **`\examdatetable` prints the final exam's time.** When `final-time` is set it is stacked under the date in the Final Exam row (`\makecell`, so the Date column does not stretch to fit a date and a time side by side — no unit-exam row has a time to put beside it). UAM 3,517 pins the final to its Final Week grid slot, which is generally neither the course's meeting time nor anything students can infer from the meeting pattern, so a syllabus that prints only the date leaves out the half students actually ask about. `final-time` unset renders exactly as before, date alone. No reference images move: neither the Syllabi template nor any `syllabi__*` scenario calls `\examdatetable`, and module + all four scenarios pass unchanged.

- **`schedule.cls` actually opts in to the publish step.** The class never called `\TeXLibDeclarePublishable`, so `Tentative Schedule.pdf` — named in the builder, in `package_for_lms.py`'s `SHAREABLE_NAMES`, in this changelog and in `CLAUDE.md` — was never produced by any build, and the LMS bundle silently carried the syllabus alone. The publish tests did not catch it because they hand-write the `.pubmeta` sidecar. One declaration line; no builder change.

- **`\TeXLibDeclarePublishable` takes an optional coded-suffix.** The coded name is course-identified but not kind-identified, so with the schedule now publishing, both classes in a course cloned to one filename and the later build silently won — and the loser is what gets mailed to the department. `schedule.cls` declares `[Schedule]` (→ `MATH 181.1001_Fall 2026_Fox_Schedule.pdf`); the syllabus deliberately declares none, because its coded name has to match the department convention verbatim. The suffix rides on a `publish-name` override too: that key is course-wide, so without it setting the key re-collides every publishable class onto one name. Pinned by a regression test asserting the two names differ.

- **`\recitation` syllabus section shortcut.** Heads a "Recitation" block in `syllabus.cls`, alongside the eighteen shortcuts already there, and takes the same optional title override for the courses that call the meeting something else (`\recitation[Discussion Section]`, `\recitation[Lab]`). `\recitations` is a plural alias, matching `\communications`.

### Fixed

- **An accessible build of a Notes document with gated solutions died at `\end{document}`.** `\@sol@blankfill` reserves write-in space as a stack of zero-width rules with a `\par` between each — 38 of them for a 7in box — and under tagging every one enters the structure tree as an empty `<text-unit>`. The count does not come out even: a gated body containing a `{center}` leaves one text-unit *end* without a matching *begin*, and the document then fatals with *"The number of automatic begin (N) and end (N+1) text-unit para hooks differ"* — one per such solution. Math 126's Unit 1 hit it ten times, across all six sections. Suspending tagging around the discarded body, which is the obvious fix and the one `texlib-solutions.sty` already applies elsewhere, does **not** help: the leak is in the *blank* box that gets typeset, not in the body box that gets thrown away. `didactic.cls` now sets `\tagpdfparaOff` over the blank fill, scoped to a `\begingroup` so nothing after the solution is affected.

  Untagging that space is right independently of the crash — it is decorative write-in room with no content, so those empty paragraphs were noise a screen reader had to walk past. Gated on `\ifdefined\TeXLibAccessibleMode`; normal builds are untouched.

- **Accessible mode was unreachable from `Ctrl+Shift+B`, and dispatching it by hand was rejected as an unknown mode.** The build mode is declared in three independent places — `MODES` in `Sublime/texlib/texlib.py` (the quick panel), `variants[]` in `TeXLib.sublime-build` (Tools > Build With…), and `args.variant` in `Default.sublime-commands` (the command palette) — and `accessible` only ever landed in the second. So the brain implemented the paired build, `Build With…` could run it, and the picker every other mode is reached through simply did not list it. It failed closed rather than silently: `MODE_TOKENS` is derived from `MODES`, so `TexlibBuildCommand.run` rejected `{"mode": "accessible"}` with *unknown build mode* even when dispatched directly, leaving `Build With…` as the only route to a tagged PDF. `MODES` now carries it, last, since two full builds — the second under lualatex whatever the class's own engine — make it far the slowest mode.

  The palette file had drifted the other way and is re-synced in the same pass: it still offered `Solutions` and `Rubric`, but the build file renamed the first to `Solutions + Rubric` and dropped rubric-only outright, so both entries named variants that no longer existed and did nothing. It now lists `Accessible` too.

  Pinned by `Sublime/test_texlib_modes.py`, which reads all four declaration sites as data — `ast` for the two Python tables, comment-stripped JSON for the two Sublime files — rather than importing `texlib.py` behind stubs, so it checks the files as `deploy.ps1` ships them. It asserts every mode a build variant passes is one `_extract_mode` accepts, that every build variant is also in the picker (one-directional: the picker is allowed `default` and `full`, which are deliberately not variants), that every palette entry names a real variant, and that `MODE_TOKENS` is still derived from `MODES` rather than becoming a second literal to drift against.

- **Every syllabus section shortcut ran its heading straight into the body prose with no space.** `\officehours` on its own line above a paragraph typeset *"Office Hours.Walk-in office hours are listed above"*. The cause is not in `\syllabussection` — it is that each shortcut is a control word with no mandatory argument, so TeX skips the newline that follows it and no space token ever reaches the output. The braced `\syllabussection{Office Hours}` never had the fault, because its closing brace lets the newline become a space, and neither did the `[title]` override form, because `]` does the same. That asymmetry is why it survived: the shipped template uses the braced form throughout, and `examples/Math181-Fall2026/syllabus.tex` was the only document in the repo — or in any live course folder — reaching the shortcuts, so the defect sat visible in its built PDF at five separate headings.

  Fixed with a trailing `\xspace` on the minted command, not a bare `\space`, because the space must NOT appear in the several cases that already read correctly: after the `[title]` form (xparse leaves the newline after `]` in the input), before a paragraph break, before a following list, and where the source already wrote the space itself. `\xspace`'s default exception list — `\@sptoken`, `\par`, punctuation — covers all four. Verified by building each: bare-plus-prose, `[title]`-plus-prose, bare-plus-blank-line, bare-plus-`{itemize}`, same-line prose, the braced form, and the plural aliases.

  No reference images move. The Syllabi module ref is generated from the template, which uses only the braced form, and no scenario uses the shortcuts; module visual gate and all five `syllabi__*` scenarios (`--full` tier, including the multi-page `syllabi__long`) pass unchanged against the committed refs. The one affected PDF, `examples/Math181-Fall2026/syllabus.pdf`, is a build artifact and is not tracked.

## [0.7.0] — 2026-08-20

The pre-semester release: everything since v0.6.1 in one tag, so the installer
can ship it to coworkers before classes start. Headlines: inverse search on
solutions (whole-box, both MC layouts, mechanism documented in SYNCTEX.md),
TeX Live 2026 compatibility for all classes, the UNR-conformant thesis class
gated in CI, `examples/` consolidated under one manifest, 21→33 scenarios, the
class gallery, and `\printbankcatalog` filtering.

### Removed

- **The dead alias `\shufflepages`.** A pre-release sweep of the repo AND every live course folder under `Teaching\` found **zero** uses -- unlike the other deprecated aliases (`\theExamNumber`, `\examversions`, `\overview`, ...), which carry 40-80 live uses each and stay until the planned cross-course migration. An alias nobody uses is pure surface area, and the sweep is what makes this removal safe rather than hopeful. Every doc-comment that still advertised it now names `\shuffle`.

### Fixed

- **`syllabi__long` failed the `--full` scenario tier against its own committed reference.** The scenario's header states its purpose plainly: *"a content-heavy syllabus that **spills onto a second page** -- exercises the running header/footer and multi-page flow."* The committed reference was ONE page -- it contradicted the scenario's documented intent, most likely baked in during a period when spacing compression squeezed the content onto one page, and the later spacing fixes (`a0b1ecf`, `59b9f2d`) restored the intended spill. References regenerated (now two pages, so the page-2 running header is actually pixel-guarded for the first time); full tier is 33/33.


- **The discarded solution box opened mid-paragraph, and everything typeset after it became a child of the enclosing list.** This is the whole of the autoexam half of the TeX Live 2026 tagging failure (#69), and it was never really about autoexam. `{solution}`'s `\ifsolutions` branch makes `\par` its very first action; the discard branch never did. So a source writing `\begin{solution}` with no blank line before it — which the sample bank does, straight after `\end{parts}` — opened the throwaway `\vbox` while the stem's paragraph was still live, and the phantom structure nested inside the enclosing `<L>` instead of landing as a sibling. Everything after it then inherited that parent: the next `\question` tagged as `LI` inside `LI`, following stems as `P` inside `L`. Suspending tagging around the box was never sufficient on its own — the box also has to **start in vertical mode**, which the render branch got for free from its `\par`. `{partsolution}` carried the identical asymmetry (`\par\smallskip` on one side, nothing on the other) and is fixed the same way. Gated on accessible builds, so normal output is untouched.

  tagpdf 0.99w never checked those parent-child relations, so the malformed tree was invisible on TeX Live 2025; 1.0c validates them and the build dies at `\begin{document}` with *"The number of automatic begin (50) and end (44) text-unit para hooks differ"*. **The defect was always there** — only the detection is new.

  Found by bisection, not inspection, and the numbers are worth recording because six plausible explanations died on the way: each real bank problem builds clean **alone**; `quad` — the bank's only `{parts}`-plus-`{solution}` entry — corrupts only what **follows** it. `ratineq+graph` 0, `quad+ratineq` 1, `quad+graph` 6, all three 7 = 1 + 6, exactly additive with `quad` common. Ruled out along the way: `tag_suspend:n`/`tag_resume:n` being renamed (both still exist in 1.0c), `\maketitle`, multi-version emission, page breaking (a 4-page variant scores 0 while a 2-page one scores 7), the inter-problem separator (real, but 2 of 39), and autoexam's `\let`-based `{parts}` wrapper bypassing the environment hooks (no effect at all). Verified 34/34 on TeX Live 2026, where `Exams` and `examples/exam-01` previously fatalled, and 34/34 on the pinned TeX Live 2025.

- **Problem Sets builds again under TeX Live 2026: `{parts}` no longer asks for `leftmargin=*` in an accessible build.** One of the three documents behind the TL2026 tagging incompatibility (#69), and the one with a self-contained cause. `leftmargin=*` is enumitem's *compute the margin from the label width* sentinel rather than a dimension, and under tagpdf 1.0c's block-based lists the accessible branch's `\setlist[parts]` reaches a path that reads it as one — `! Missing number, treated as zero.`, with the `*` itself named as the offending token, fatal. It fires only where `{parts}` nests inside `{problem}`, which is how `pset-template` reaches it; a flat list takes the sentinel without complaint, so a standalone reproduction looks perfectly healthy and says nothing. The accessible branch now gives an explicit `2em` — what `*` resolved to for a bold "(a)" (labelwidth ≈ 1.5em + labelsep 0.5em), and the same explicit margin the accessible `{readings}` list in `texlib-callouts.sty` already carries. **The normal branch keeps `*`, so print output is unchanged**; only the tagged twin moves, and it is not page-identical to the print copy by design. Verified both ways: the document builds on TeX Live 2026 where it previously fatalled, and still passes on the pinned TeX Live 2025.

  Two plausible-sounding diagnoses were wrong, and are recorded so they are not re-run: `tag_suspend:n` / `tag_resume:n` are **both still present** in tagpdf 1.0c, so `texlib-build.sty`'s `\csname` reach does not silently degrade to `\relax`; and `leftmargin=*` is not fatal in a flat list even with the full accessible `\DocumentMetadata`.

- **Every workflow promised a pinned build environment and none had one, so the PDF/UA-2 gate was red from its first run to its last.** All four workflows pin `xu-cheng/texlive-action` by commit SHA and say so — *"a silent TeX Live bump would otherwise invalidate every ref"* — but the SHA pins the **action**, not the toolchain. `scheme: full` resolves to `ghcr.io/xu-cheng/texlive-full:latest`, so TeX Live floated underneath all four; the run log shows `INPUT_TEXLIVE_VERSION:` empty and `Downloaded newer image for …:latest`. When `:latest` rolled to TeX Live 2026 its newer tagpdf broke three accessible-mode builds — `Exams` and `examples/exam-01` fatal with *"The number of automatic begin (50) and end (44/47)"*, `Problem Sets` with *"Missing number, treated as zero"* at `\begin{parts}` — none of which reproduce on TeX Live 2025. `accessible.yml` was therefore never once green, and the `probe/accessible-on-main` run confirms the breakage already sat on `main` rather than arriving with the texinputs work. Setting `texlive_version: 2025` is **not** the fix: at this action SHA that input maps straight back to `latest`. The image itself is now pinned to `ghcr.io/xu-cheng/texlive-full:20260101` — tags are monthly snapshots, and by the action's own convention (TL *N* → `<N+1>0301`) that is the last one before the TL2026 rollover, i.e. TeX Live 2025, matching both the local toolchain and the machine the visual refs are generated on. For `visual.yml` this pins the Alpine base too, and with it the apk ImageMagick whose version decides whether a stale ref reads as a real diff or as an unreliable AE metric. The pin restores the gate; it does **not** fix the TL2026 tagging incompatibility, which is tracked separately and must be resolved before the pin moves forward.

- **The PDF/UA-2 gate reported per-module `PASS` while skipping the PDF/UA checks entirely.** `accessible.yml` installs veraPDF and then fails loudly if the CLI is missing, specifically so a broken install cannot turn the gate vacuously green — and then left the *other* soft-skip on the same path unguarded. `pypdf` was never installed, so every run logged `accessible/PDF-UA [pypdf MISSING -> those checks skipped]` and still reported each module as passing. It is now installed (Alpine's python is externally managed, hence `--break-system-packages`) and asserted importable on the same reasoning as the veraPDF guard. The gate went from `31/34` to `34/34` with the checks actually running. The workflow also now echoes the TeX Live version, whose absence is what made the first failure expensive to diagnose.

- **Installing this package on its own produced a plugin that could not build anything.** `texinputs` — the setting through which every build resolves the classes and the shared `texlib-*.sty` — shipped commented out, documented as *"leave unset to inherit the process environment"*. Sublime inherits no `TEXINPUTS`, and the classes deliberately live in the checkout rather than a TEXMF tree, so unset did not mean "fall back to something sensible", it meant **nothing resolves**: every document failed at `\documentclass` with ``File `didactic.cls' not found``. The only thing that made a machine work was the standalone **TeXLib-Installer** writing the setting for you, which is why this went unnoticed — the author's own `Packages/User` copy is labelled *"NOT shipped"*, and it was doing the load-bearing work.

  Unset now **derives** the path instead. The plugin loads from `<library>/Sublime/texlib`, so the library root is two directories up (`os.path.realpath` first, or the answer lands inside Sublime's `Packages` folder rather than the library, because the installer reaches the package through a junction). The search path becomes that root plus each immediate subdirectory that actually holds a `.cls`/`.sty`/`.lua` — explicit and non-recursive for the same reason the documented list always was: `<root>//` re-walks the whole tree on every pass and lets a stale `.aux` shadow a same-named build. It is generated, not hardcoded, so a new module directory needs no code change.

  Deliberately cautious about being wrong: the derived root is used **only** if it actually contains the core `.sty`. A package copied somewhere else resolves to something that fails that probe, and the default stays empty — preserving the old inherit-the-environment behaviour rather than aiming builds at a foreign tree. An explicit `texinputs` still wins outright, so nobody's configuration changes.

  Doctor now reports the value builds will really use — `explicit`, `derived`, or a `[FAIL]` naming the reason — because "unset" said the same thing on a machine that built fine and on one where nothing built at all, which is the one distinction that check exists to draw. The TEXMF shadow warning is likewise no longer gated on the setting being present, which had silenced it for exactly the users who never configure anything by hand.

  Covered by `Sublime/test_texlib_texinputs.py`, wired into `tests.yml`. The resolution is a real filesystem walk keyed off `__file__`, so the tests copy `texlib.py` into a real `<root>/Sublime/texlib/` on disk and import it from there; mocking `__file__` would test the mock. End-to-end, `\documentclass{didactic}` compiles from the derived value alone, and the same document with no `TEXINPUTS` still fails — so the derivation is demonstrably what makes it work.

### Changed

- **Every example lives under `examples/` and is declared once in `examples/manifest.py`.** The corpus was spread over four registries with four discovery mechanisms — `MODULES` (hand-kept), the scenario glob, `SCENARIO_AREA_MODULE`, `VISUAL_MODULES` — plus three expectation dicts keyed by module. Adding an example meant remembering which subset to touch, and touching the wrong subset **failed silently**: the example simply never ran, and a green suite reported nothing wrong. `tests/fixtures/` and `tests/scenarios/` moved to `examples/fixtures/` and `examples/scenarios/`; `tests/` now holds only `visual_refs/`, which are outputs rather than examples.

  Each manifest entry carries its path, what it is for (`smoke` / `accessible` / `visual` / `showcase`), the substrings its rendered PDF must and must not contain, and **a note saying why the example exists** — the thing a list of paths loses. `smoke_test.py` derives its registries from it, so the build logic is untouched, and the class gallery will render from the same list, which is what stops what you can browse and what CI builds from drifting apart.

  The four corpora are deliberately **not** merged into one: a good teaching example makes a poor regression fixture (too much going on to localise a failure) and a good fixture makes a terrible showcase. They are unified by declaration, not by file. Module templates stay in their module directories for the same reason — a template is the module's public surface, sits beside the class it instantiates, and is referenced by the installer and every module README — and are declared in the manifest alongside the rest.

  `test_texlib_builder.py` now asserts every declared file exists (a manifest pointing at a missing path is the silent failure again), that no randomized module is tagged `visual` (autoexam and quiz shuffle versions, so pixel-diffing them is noise), and that every scenario area maps to a module.

- **The build spec is declared once, and it had already drifted.** `LUALATEX_CLASSES`, `ACCESSIBLE_DOCMETA` and `ACCESSIBLE_MACRO` were literals in **both** `smoke_test.py` and `Sublime/texlib/texlib_build.py`, with a comment instructing the reader to keep them "in lock-step" by hand. They were not in lock-step: `bingo` was in the harness copy and missing from the builder's. A class absent from the builder's set silently gets **pdflatex**, and `bingo.cls` calls `\directlua` unguarded at class load, so it fatals immediately — the only reason nobody hit it is that `Bingo/bingo-template.tex` happens to carry a `% !TeX program = lualatex` directive, which a bingo document written from scratch would not. This is the same failure that cost a debugging session when `thesis` was missing from *both* copies and the smoke build died on `fontspec requires either XeTeX or LuaTeX`.

  They now live once in `Sublime/texlib/texlib_buildspec.py`. That location is deliberate: the plugin host cannot reach repo-root modules, so the constrained consumer keeps the file and the harness reaches down (`sys.path.insert`). Sublime does not auto-load `.py` from a package subfolder, so the module is import-only and can never become a plugin, and it lives inside the junction so it needs no `deploy.ps1` entry. `test_texlib_builder.py` now walks every `.py` in the tree and fails if any of them redefines the shared constants, so a copy cannot creep back.

- **The library's sample banks are `problem-bank.tex`; `bank.tex` stays a supported name.** `Bank/` held three files called "bank" with three unrelated roles — `bank.cls` (the preview class), `bank.tex` (a bare fragment that must **never** carry a `\documentclass`, or every `\loadbank` breaks) and `bank-template.tex` (the wrapper document). The file whose name most suggested "the bank document" was the one that breaks everything if treated as one. Worse, `bank.tex` is not just a filename but a **discovery convention**: the classes and both Python tools auto-load a sibling of that name, and `didactic.cls` already carried a comment recording that a bare `Bank/bank.tex` could match *the library's own sample* ahead of a course's real bank. Renaming the two library samples removes that shadowing at its source. **Nothing needs migrating** — every existing course folder keeps working, because all three resolvers now probe `problem-bank.tex` first and `bank.tex` second.

  The probe order is declared in three places that cannot import each other (the Sublime plugin, the CLI tooling, and a TeX-side `lfs` probe in `texlib-problembank.sty`), so `test_texlib_bank.py` now asserts all three agree — a rename that lands in one copy and misses another fails loudly instead of silently resolving the wrong file.

### Added

- **`\printbankcatalog[topic=..., section=...]` — catalog one slice of a bank.** It previously took no arguments and rendered every loaded problem, which is fine for a ten-problem sample and useless for a production bank of several hundred. The optional argument takes the same comma-separated `key=value` syntax with AND semantics that `\problem{topic=quad}` already uses, and is resolved by the *same* `parse_meta` + match loop in the engine rather than a second matcher. A filter that matches nothing says so, and says it differently from "no problems loaded" — those have completely different fixes, and reporting the first for the second sends you hunting a `\loadbank` that is working perfectly.

- **`Thesis/thesis.cls` — an accessible UNR thesis / dissertation class.** A report-based class for University of Nevada, Reno M.S. theses and Ph.D. dissertations that produces a **tagged, PDF/UA-conformant** document by default, following the Graduate School filing guidelines and building on Paul Hurtado's accessible thesis template (v0.5). It provides the UNR front matter — `\makeUNRtitlepage`, `\committeeapprovalpage` (the double blue frame + N logo + per-member signature rules), `\makecopyrightpage`, and a `frontmatterpage` environment for the abstract/acknowledgements — plus `\frontmatter`/`\mainmatter` pagination, degree/committee metadata commands (`\doctype`, `\gradprogram`, `\gradadvisor`, `\graddate`, `\committeemember`), biblatex (`\makereferences`), and accessible theorem environments that render as plain headed paragraphs (not amsthm's `\trivlist`, which tags as a list and violates PDF/UA), with correct `\cref` naming and a `\ThesisMathIntent` MathML-alt-text helper. Tagging is intrinsic: the document begins with `\DocumentMetadata{...ua-2,a-4f...}` before `\documentclass`; compile with LuaLaTeX + Biber. The example (`Thesis/thesis-template.tex`) builds with 0 errors and passes veraPDF for PDF/UA-2 and PDF/A-4f. Prototype — committee-page spacing/wording, optional `<Title>`/`<H1>` tagging, list-of-tables, and CI wiring are noted as follow-ups in `Thesis/README.md`.


  Wired into the gates rather than shipped on trust. `Thesis` is registered as a smoke module, so `smoke.yml` builds it and `accessible.yml` validates its PDF/UA-2 conformance on every PR and nightly — previously the class was in no gate at all and its conformance rested on one manual check. Registering it immediately caught two integration gaps: the class needs lualatex (it loads fontspec) but was in neither `LUALATEX_CLASSES` set, so a plain `Ctrl+B` and the smoke build both selected pdflatex and died on `fontspec requires either XeTeX or LuaTeX`. Both registries now list it. The template also emitted `mathml-SE` alone; it now emits `{mathml-AF,mathml-SE}` like the rest of the library, since SE is the Acrobat path and AF is what Firefox's viewer and Foxit read. Suite goes 34/34 to 36/36.
- **`accessible.yml` — CI now defends PDF/UA-2 conformance, which nothing did before.** All nine classes conform, and until this workflow existed that was guarded only by someone remembering to run `python smoke_test.py --accessible` locally: `tests.yml` runs the logic suites, `smoke.yml` builds documents but never in accessible mode, and `visual.yml` diffs renders. Runs on PR→main and nightly, in the same pinned TeX Live container as `visual.yml` (the tagged build is lualatex-only and depends on the tagging stack that ships with the release, so an unpinned bump could move conformance underneath us — that container only actually became pinned with the fix recorded below, and this gate was red until it did), installing veraPDF headlessly. It **fails loudly if veraPDF is missing** rather than passing: `smoke_test` soft-skips validation when the CLI is absent, so a broken install would otherwise turn the gate vacuously green — the same trap `visual.yml` guards against for ImageMagick. Scope is the nine classes; the scenario packs stay local via `a11y_gallery.py`, which is far too expensive for CI. Non-required by design, matching `visual.yml`.


- **`preferred_pdf` — choose which of a multi-copy exam's PDFs the viewer actually opens.** A `\versions{A,B,C}` exam built with solutions compiles all six copies into one PDF and is then sliced into a file per copy, but the post-build handoff had only ever named `<base>.pdf`, so every `Ctrl+B` put the combined build in front of you and the copy you were actually reading — `<base>_A_solutions.pdf`, almost always — had to be reopened by hand, every time. The new `TeXLib.sublime-settings` key names the one to open: `"solutions"` resolves to the first solutions copy the build produced (`_A_solutions`, or `_Solutions` for a `.spl` key build), `"student"` to the first student copy, a literal suffix like `"_B_solutions"` to exactly that, and `"combined"` (the default) leaves the behaviour unchanged. Nothing about what gets *built* changes — `<base>.pdf` and every slice are written exactly as before; this picks the one you land in. Resolution happens against what **this** build produced and always falls back to `<base>.pdf`, so a student-mode build, a single-version document, or a build whose slicing was skipped for want of pypdf opens the combined PDF rather than nothing: the setting is safe to leave on while you work on something that isn't an exam. `latextools_jumpto_pdf` cannot be part of this — read it and `pdffile` is *built* from `get_tex_root()` + `get_jobname()`, never taken as an argument, so no combination of args aims it at a slice and taking its branch would have pulled the combined PDF back to the front and undone the preference. Both of the things it does are done directly instead: the copy is opened by path, and the forward sync goes through the viewer *plugin* one layer underneath it (`SumatraViewer.forward_sync` takes the PDF as its first parameter and ends up running `SumatraPDF -reuse-instance -forward-search <tex> <line> <pdf>`), gated on the same LaTeXTools `forward_sync` setting `jumpto_pdf` itself reads. That is a deliberate exception to the couple-by-command-name rule, taken because the command channel provably cannot express the target; it degrades to a plain open on any failure, and it stays viewer-agnostic because `forward_sync(pdf, tex, line, col)` is the signature every viewer plugin implements. `TeXLib: View PDF` and `TeXLib: Forward Sync` aim at the same copy the last build resolved, rather than snapping back to `<base>.pdf`. Covered by twelve checks in `test_texlib_builder.py` and ten in `test_texlib_runner.py`.

- **Known, and older than this: forward *search* into a multi-version exam is unreliable — in the combined PDF as much as in a slice.** Worth recording because it looks like a cost of the above and is not. Measured with the `synctex` CLI against a `\versions{A,B}` + solutions build: a line in the document's own body resolves to **no page at all**, because `autoexam_run_versions` re-emits the body through `<base>_autoexam_body.tex` and `\input`s that, so body nodes are attributed to a scratch file the build then deletes; and a bank line resolves to exactly one page, because the per-problem SyncTeX redirect gives `bank.tex` one `Input:` tag per `\@@input` (ten of them in a two-version fixture) and a forward lookup resolves the file to a single tag. Both predate the slicing work and neither is caused or fixable by it — a slice faithfully carries whatever the parent map had, which is why forward search into `<base>_B_solutions.pdf` lands on its page 2 exactly when the combined map answers page 8. Inverse search is unaffected in both, and is what the exam workflow actually uses.

- **Sliced per-version copies get their own SyncTeX map, so inverse search works inside them.** A sliced copy is pages carved out of the combined PDF with pypdf, and a viewer looks for `<its own name>.synctex` — never the parent's — so double-clicking anywhere in `<base>_A_solutions.pdf` had always done nothing at all. That was invisible while the combined PDF was the only one anyone opened; it becomes the whole story once `preferred_pdf` can make a slice the copy you live in. `_slice_synctex_for_copies` now cuts `<base>.synctex` down to each copy's own page span, keeping the `{n … }n` sheet blocks in range and renumbering them from 1. Records inside a sheet are copied untouched — a record carries a file tag and a source *line*, never a page, so a page-slice cannot invalidate one — and every `Input:` row survives wherever it stood, including rows for dropped sheets, because they are the tag → file table the surviving records index into. The one genuinely fiddly part is the `!N` anchors: `N` is the byte distance from the previous anchor's own offset, and SyncTeX *seeks* with them, so a rewrite that copied them forward would drop a reader into the middle of a record. They are dropped on the way in and recomputed on the way out, which is also what lets the rewrite round-trip a real map byte-for-byte when nothing is excluded — asserted as a test, since it is the strongest available statement that the cut is faithful. `Count:` is left as the parent's: it sizes the parser's record table, where an over-estimate is harmless and a wrong-but-plausible value is not. `texlib_pdfpost` reports each produced file's page span (new `ranges` key) to make this possible — the page count is only known there, where pypdf has the PDF open. Best-effort throughout: a build with `-synctex=0`, or a copy whose map cannot be written, is silently back to where it was. Scenario 11 of `test_synctex_integration.py` drives the real `synctex` CLI at a needle inside `autoexam_A_solutions.pdf` and asserts it answers *identically* to the combined map for the same physical page, which an "it resolves to bank.tex" check alone would not catch an off-by-one in.

- **`exam-days` (schedule.cls) — exams that sit outside lecture.** A course whose exams are given in a recitation or lab section, not in lecture, could not be expressed: `\exam` places itself via `L_find_next_class`, which only considers days with lecture *capacity*, and a recitation column is registered at capacity 0 precisely so no topic flows onto it. `exam-days = F` makes `\exam` seek the next matching day instead (new `L_find_next_day`, which matches on weekday and skips holidays rather than consulting capacity). Topics still flow only across the lecture columns, so the reflow property survives: a cancelled lecture pushes the remaining content along and the exam moves to a later recitation day. Unset, placement is unchanged. Note that `recitation-days`/`quiz-days`/`exam-days` are class options, NOT coursemeta keys — putting one in `coursemeta.tex` makes `course-metadata.sty` auto-vivify a `\Get…` accessor that collides with the one `schedule.cls` already defines (`Command '\GetRecitationDays' already defined`). Covered by five checks in `Schedule/test_schedule_schedmeta.lua`.

- **`<base>.schedmeta` — the schedule's resolved date math, emitted as plain data.** `schedule.lua` already resolves every lecture, quiz, exam, exam-review, holiday and the final to a concrete date in order to typeset the grid; that result is now also written beside the `.schedmap` (same aux routing) as one TAB-separated `key=value` record per entry, with a small `year`/`term-start`/`term-end` header. Titles are de-LaTeXed (`\S 7.4 Sum-to-Product Formulas` → `7.4 Sum-to-Product Formulas`), so a consumer never re-parses `.tex` or re-derives term dates. Entry ids are deliberately **date-free** — a topic is keyed by a slug of its own name, an exam/quiz/review by its number — which is the property the whole thing rests on: shift the term and every id is unchanged, so a downstream tool moves an existing item instead of orphaning it and creating a duplicate. Continuation days of a multi-day topic take a `~N` suffix and carry `cont=1`. Emission happens at the end of `render_grid` rather than at directive time because weekly auto-quizzes are only materialised during the render pass. Two supporting changes: `L_holiday` and `L_finals_week` now stash the raw holiday name on the cell (the rendered layer text is LaTeX-wrapped), and the final-exam day is flagged so it emits as its own `kind=final` with its `time=` rather than disappearing into the finals-week closure that `L_finals_week` marks it as. Covered by `Schedule/test_schedule_schedmeta.lua` (22 checks, including the id-stability property under a cancelled class day).
- **A consumer for it: `TeXLib Sync`, Google Calendar events and Google Tasks from a built schedule.** Lives **outside this repo** (`Documents\Programs\TeXLib Sync`) because it needs neither the library nor the TeX toolchain — only the built sidecar and `coursemeta.tex` — and because it is deliberately **not** wired into the Sublime builder: a build fires on every save, calendar mutations must not. Noted here because the `.schedmeta` format above is its contract. It reads `<base>.schedmeta` plus `coursemeta.tex` (room, `lecture-times`) and reconciles against a Google account — per-day lecture events titled with the topic (a recurring event can't do that, and per-day events sidestep holiday exception-instances), exam/review/final events, holiday-aware office hours, and a configurable table of prep tasks anchored to exams, quizzes, reviews or the final. **Dry run is the default**; `--apply` writes, `--prune` deletes orphans, `--init` writes a starter config. Per-course settings live next to `coursemeta.tex` as `calendar-sync.toml` and the id map as `.calendar-sync-state.json` (both gitignored — the state file holds real Google event ids); credentials stay in `%APPDATA%\TeXLib` so a course folder can sit in OneDrive or be handed to a TA. Three behaviours make a mid-term reschedule come out right rather than merely run: a **completed task is frozen, never reopened** (you already emailed the TA; the exam sliding a day must not resurrect that), task due dates **roll backward off weekends and off this course's own holidays** (a lead-time reminder landing on Thanksgiving is a dead reminder, and earlier is always safe where later eats the lead), and an over-long lead **clamps to the term start** instead of materialising already-overdue. Calendar events carry their key in `extendedProperties.private` so a lost state file is recoverable by query rather than by duplication; Google Tasks has no equivalent field, so tasks tag the key in the notes body. The Google client libraries are imported lazily — a dry run needs no credentials and no dependencies. Run with no arguments it prompts for a course (remembered courses, or a native folder picker); run from inside a course folder it uses that one. Its own 46-check offline suite ships alongside it.
- **`examples/Math126-Fall2026/`** — a second end-to-end example course (MWF, Friday quizzes, three midterms) used as the working demo for the schedule → calendar path. Not registered as a smoke fixture.

- **All nine document classes now produce PDF/UA-2-conformant output (was five of nine at 0.5.0).** Notes, Problem Sets, Exams, and Schedule — the four math-heavy classes that built but did not conform — are covered by the four entries below. Verified against veraPDF 1.30.2.
- **Exams (autoexam) conforms — three accessible-only tagging fixes to the shared problem-bank/assessment/solution machinery.** The autoexam-template now passes veraPDF ua2 (0 errors, clean under `-halt-on-error`). (1) The auto "Part N" section heading was emitted *inside* the exam-class `{questions}` list, tagging as a `<Sect>` nested under the list's `<L>` (Table 5 "L-Sect"/"Sect-LI") and throwing "missing `\item`" at `\end{problems}`; `texlib-problembank.sty` now hoists it out of the list (before `\begin{questions}` and before `\section` becomes the shuffle-collector) so it tags as a top-level `<Sect>` sibling. (2) The accessible points restore left `\@placepoints` globally true, so exam.cls's leftover `\everypar` point-block group fired on the body paragraph and tagged as a `<text-unit>` nested inside the body `<text>` (Table 5 "P-P"/"P-Part"); `texlib-assessment.sty` now prints the points in a local group and forces `\@placepointsfalse` before the body. (3) Hidden solutions still typeset into a discarded `\vbox`, so tagpdf recorded their phantom math structure nested in the stem paragraph; `texlib-solutions.sty` now suspends tagging around the discarded `{solution}`/`{partsolution}` box (kernel `\tag_suspend:n`/`\tag_resume:n`). All gated on `\ifdefined\TeXLibAccessibleMode`; normal builds, `\shuffle`, per-version output, scorepage, the "X of N" footer, and the shown-solution (`\ShowKey`) key path are untouched.
- **Schedule conforms — the box-grid renderer + an explicit structure wrapper (the ninth and last class).** The default calendar is a `tabularray` `longtblr`, which cannot be tagged: it rebuilds the galley below the structure layer, producing a deeply mis-nested tree (hundreds of `P-P`/`P-Part`/`StructTreeRoot-*` violations plus the 8.2.5.2 single-`Document` failure). In accessible builds only, `schedule.cls` now (1) forces the existing box-grid renderer — the same calendar drawn from stacked `\hbox` rows of `\fcolorbox` cells (originally added for per-cell SyncTeX), which tags cleanly and eliminates every deep-nesting violation — and (2) wraps the grid in an explicit `\tagstructbegin{tag=Sect}`, since the box grid's bare `\hbox` rows don't engage LaTeX's block tagging and their cells would otherwise orphan directly under `StructTreeRoot` instead of nesting under the single `<Document>`. Passes veraPDF ua2 in both continuous-grid and month-pages modes. Normal builds keep the `tabularray` calendar unchanged. Tradeoff: the box grid repeats the day-name header per month (month-pages) but only on page 1 of a single continuous grid.
- **`{cols}` drops to a single column in accessible builds.** autoexam's two-column `{cols}` wraps content in `multicol`, which cannot be tagged (it rebuilds the galley below the structure layer). In accessible builds only, `{cols}` renders single-column — side-by-side/no-`\part` content now tags cleanly; the visual two-up layout is lost (an accessible copy already reflows vs the print copy). Normal builds keep the columns. (`{cols}` nested inside `{parts}` still hits the deferred nested-list issue.)
- **Trivlist-free theorem environments in accessible builds — the fix that made Notes and Problem Sets conform.** amsthm builds theorems on `\trivlist`, which PDF tagging tags as a list `<L>`; the body then nests as a `<P>`/`<Sect>` directly inside `<L>`, a PDF/UA structure-nesting violation (and the root of a cascading amsthm × basic-utilities × cleveref error tangle). In an accessible build, `texlib-thmenv` now declares each catalog environment as a self-contained plain `\NewDocumentEnvironment` (bold run-in head + ordinary paragraphs) instead of `\newtheorem` — no trivlist, and cleveref (which only patches amsthm's `\newtheorem`) is bypassed entirely. amsthm's plain/definition/remark fonts are reproduced, one shared master counter matches the numbering, and cross-references are wired explicitly via `\refstepcounter[<type>]{<counter>}` + `\crefname`. The normal build keeps amsthm + tcolorbox untouched. Notes went from 40 errors + 6 failed clauses to a clean PASS.
- **`a11y_gallery.py` — a normal-vs-accessible feature gallery.** Builds each scenario both ways and emits one self-contained HTML page: the two renders side by side, the accessible tag tree with its veraPDF badge, and a per-page pixel diff. The diff percentage is same-engine (a lualatex-untagged baseline vs the tagged build) so it isolates what tagging actually changes rather than pdflatex-to-lualatex font drift. Local-only, like `--visual`: needs veraPDF for badges and ImageMagick for diffs, and soft-skips both when absent.

### Changed


- **Accessible mode is now a PAIRED build: the normal PDF and the tagged one, side by side, from one invocation.** `--texlib-mode=accessible` previously compiled only the tagged copy and left `<base>.pdf` as whatever an earlier build happened to leave there — so getting both meant building twice and remembering to. It now runs the normal build first, through the ordinary `_build_once` path (full biber + cross-reference settling loop), then the tagged pass, leaving `<base>.pdf` and `<base>_accessible.pdf` together. The two halves deliberately use **different engines**: the normal half keeps the class's natural engine, so a syllabus's primary PDF is still pdflatex output and is byte-identical to a plain `Ctrl+B`, while only the tagged half is forced to lualatex (MathML tagging is a Unicode-engine feature). The old code overrode the engine for the whole mode, which — once the mode also produced the primary PDF — would have silently re-rendered every pdflatex class under lualatex. Order matters and is asserted: `_postprocess` copies the primary PDF back and only then reads the `.pubmeta` sidecar and publishes, so the normal half has to run first. The halves never share an output directory (the tagged one is redirected to `a11y/` under the aux dir), so neither can clobber the other, and `\jobname` stays the document's real base name because several TeXLib engines key off it. Pairing rather than replacing is the point: `tagging=on` costs real visual fidelity — tcolorbox theorem wraps are dropped because their inner list breaks under tagging — so the normal PDF stays the pretty one for print and lecture, and the tagged twin is the one a screen reader can navigate.

- **The tagged build emits both MathML methods (`mathml-AF,mathml-SE`), not just structure elements.** PDF readers split on which method they understand, and the split falls across how a student actually opens the file: AF (associated files) is what Firefox's built-in viewer and Foxit read — the in-browser path from an LMS link — while SE (structure elements) is what Adobe Acrobat reads. Emitting SE alone left every reader on the other side of that split hearing "x 2 plus y 2" instead of "x squared plus y squared". `pdfstandard=a-4f` was already set, and its "f" (files) is precisely the conformance level that permits the AF attachments, so the capability was being paid for and not used. Set in both `Sublime/texlib/texlib_build.py` and `smoke_test.py`, which must stay in lock-step. Deliberately **not** set: `\tagpdfsetup{math/alt/use}`. It raises the score an Ally/UDOIT-style checker reports, but it does so by replacing the MathML with flat alt text that hides the real markup from screen readers — a better number for worse accessibility.

- **An accessible build publishes its TAGGED half to the shareable LMS names.** The publish step's copies (`<course>.<section>_<term>.pdf` and the generic `Syllabus.pdf` / `Tentative Schedule.pdf`) are precisely the files that go up to WebCampus, where an untagged PDF is exactly what the LMS accessibility checker flags — and until now the LMS bundle carried the untagged build no matter how much tagging work had been done. `_publish_source_pdf` picks the tagged file when one exists, gated on *this* build having produced it, so a stale `<base>_accessible.pdf` from an earlier run can never be published behind a normal build's back. The cost is nil for the only two publishable classes: syllabus and schedule box no theorems, so the tcolorbox fallback that makes the tagged variant plainer elsewhere never fires for them. `package_for_lms.py` needs no change — it bundles the generic names, whose content is now the tagged PDF.

- **The grading rubric moved out from over the solution and under it, beside the common errors.** `\rubric` items were `\llap`'d onto the "Solution." header line with natural height and depth, so `\par` charged that line for the whole overlay box — a four-criterion rubric shoved the solution four lines down the page whether or not its first line came anywhere near the overlay. (The old comment called this an accepted trade-off; it is not, once a rubric routinely runs four items.) `{commonerrors}` had the opposite problem: it typeset itself inline at whatever point in the source the author wrote it, so it landed mid-solution as readily as after it. Both now render in a footer beneath the worked solution and inside the same green box — common errors left, rubric right, widths split 60/40 off the solution `\vbox`'s own `\hsize` — laid out by `\@emit@sol@footer` at `\end{solution}`, when every `\rubric` call and the `{commonerrors}` body are known. Nothing pushes the solution anywhere any more. The two panels are styled as a matched pair (same `\fboxsep`, tint depth, `\small\sffamily`, bold coloured heading; teal for what the work earns, red for what it loses), and `\@rubricline` gained `\hangindent` so a wrapped criterion keeps its continuation under the description instead of running back to the label column — the hanging shape `{commonerrors}` already had. A lone panel keeps to its own side rather than stretching. `{partsolution}` emits its rubric beneath its prose for the same reason.

- **Common-error items are labelled with the deduction they cost, in place of a bullet.** `\item[4]` prints `[-4 pts]` in the label column, where the rubric beside it prints what the step earns — so the two panels read as one ledger rather than as a list of criteria next to a list of prose. The magnitude is what the author writes and the minus is supplied by the label, so the panels can never disagree about the sign; `\item[0]` prints a muted `[0 pts]` for a wasted-effort note that carries no penalty. A bare `\item` still renders the old square bullet, so documents predating the labels are unaffected — LaTeX routes both `\item` and `\item[x]` through `\makelabel`, so the fallback is detected by giving the list a `\relax` default label and comparing against it. A non-integer optional argument is not supported: the label column is for a number of points, and prose belongs in the item body.

- **`{commonerrors}` captures its body instead of typesetting it.** Now a `\NewEnviron`, so the body is stashed and rendered by the solution footer rather than at the point of use — which is what lets its width be chosen against the rubric beside it, and what makes placement independent of where in the source the block sits. Nothing is typeset at all when `\ifrubric` is false, where the old version still set the body into a discarded `\vbox` (and so could choke on fragile content it was never going to show). Outside a `{solution}` it renders where it stands, in the same panel style. Verbatim content remains unsupported, as before.

- **Multiple choice no longer carries a grading rubric.** A rubric apportions partial credit, and a multiple-choice item is all-or-nothing — there is nothing to apportion, so `\rubric` overlays and `{commonerrors}` blocks were printing against items where they could never be applied. `{mcproblems}` now sets `\rubricfalse` for its whole section (`texlib-problembank.sty`); the flag is local to the environment group, so a `{problems}` section elsewhere in the same document still renders its rubrics normally. Emission happens in `\@texlib@psection@end`, which runs inside that group, so the whole section is covered. Bank sources keep their MC `{commonerrors}` blocks — they are useful distractor notes while writing an item, they cost nothing in any build, and deleting one line restores printing. `test_mode_effects.py` gains an assertion, run for every mode of both exam and quiz classes, that the MC rubric needle never appears while the FR one still does.

- **`\ShowRubric` implies `\ShowSolutions`; the rubric-only build mode is retired.** A rubric annotates a worked solution, so a rubric-without-solutions build renders point apportionments and common-error notes floating against blank answer space — of no use to anyone. Worse, `\ShowRubric` alone previously rendered *nothing at all* on exams and quizzes (`\ifsolutions` gates the solution box the rubric overlay lives in), so the mode silently produced a plain student copy. `texlib-build.sty` now raises `\solutionstrue` with `\rubrictrue`, and `autoexam.cls` gives `\ShowRubric` the same `dual` copy mode as `\ShowSolutions` — without which the rubric would land in the copy the builder then slices as the *student* PDF. Sublime's `solutions` mode injects both macros and is captioned "Solutions + Rubric"; the `rubric` mode is gone from `TeXLib.sublime-build`, the native command palette, and `MODE_MACROS`. `key` deliberately does **not** gain the rubric: an answer key is student-facing, and point deductions are grading-internal. The `ShowRubric` row of `test_mode_effects.py` flips from "renders nothing" to "renders solutions + rubric".

### Fixed

- **The new PDF/UA-2 gate was red on a fixture from the moment it existed, over a code path no shipped class takes.** `tests/fixtures/Metadata` was the tree's only `--accessible` failure — clause 8.11.1, no `dc:title` — so `accessible.yml` above would have reported a "regression" on its first run and every run after, which is exactly how a non-required check gets trained into background noise. It was never a regression: the fixture is a bare `\documentclass{article}` loading `course-metadata` and nothing else, and the package sets the PDF title through `\hypersetup` behind an `\ifdefined` guard, so with no hyperref no title was ever set. That guard was written for **schedule.cls**, the one class that did not load hyperref — and schedule.cls has since gained it (`hidelinks`) precisely to close this clause. All nine classes now reach hyperref (syllabus/schedule/bingo directly, the rest through `texlib-corepkg`), so the guard is dead for every shipped class and the fixture was the only document still taking that path. It now loads hyperref itself, **after** `course-metadata` deliberately: that is the ordering the `\AtBeginDocument` deferral exists to survive, so the fixture now covers the deferral as well as the title. And because the title composes through `\GetCourse`, the accessible build's title check doubles as a metadata-level assertion that the fixture's own `\SetCourseTitle` round-tripped — the `\texlib@doctitle`/`\TeXLibDeclareDocTitle` hook had no direct test before this, only class smoke builds that soft-skip whenever veraPDF is absent. The `KNOWN GAP` paragraph in `course-metadata.sty`, which still described Schedule as shipping untitled, is corrected to match.

- **Hidden worked content no longer leaves phantom structure in the tagged PDF.** Gating a solution or a worked lead-in off does not stop it being typeset: the classes capture the body into a throwaway `\vbox` and drop the box. No glyphs ship — but tagpdf still walks the material, and when the box opens while a paragraph is live the phantom nests *inside* it, giving `Table 5 P-Part` + `P-P` violations for content that never reaches the page. `\texlib@acc@tagsuspend`/`\texlib@acc@tagresume` moved from `texlib-solutions.sty` to `texlib-build.sty` — `didactic.cls` needs them and does not load that package, and `texlib-build` is the one build-mode package every class shares — and they now guard three sites: the `{solution}`/`{partsolution}` envs, didactic's `\pf`/`\solution` lead-ins, and its boxed `{solution}`. This was the last thing keeping `didactic-template` from conforming, so all nine classes now pass veraPDF ua2. The fault only appears MID-PARAGRAPH: with a blank line before the environment the phantom lands as a harmless sibling and the document conforms even with the bug present, which is why the new `tests/scenarios/notes/worked-gated` fixture deliberately opens one with the paragraph still live — it fails without the fix and passes with it.

- **`cleveref` made the accessible build of Notes and Problem Sets fatal, and it was never the tcolorbox everyone suspected.** Both classes loaded `cleveref`, which patches amsthm's `\@begintheorem`; under `\DocumentMetadata{tagging=on}` that patch leaves a block-level list open when the new tagged block implementation typesets a theorem head, so the *first* definition-style or remark-style environment died with "! LaTeX Error: Something's wrong--perhaps a missing \item." and the run ended "no output PDF file produced". tagpdf names the underlying structure fault one line earlier — "Parent-Child 'pdf2:L' --> 'pdf2:Sect' ... is not allowed" — a list parenting a section. plain-style theorems happen to survive it, which is why the failure looked selective and pointed at the theorem taxonomy rather than at a cross-reference package: `\begin{theorem}` built fine while `\begin{definition}`, `\begin{remark}`, `\begin{example}` and `\begin{note}` all died. Bisected to cleveref by elimination — bare `article`+`amsthm` with `\theoremstyle{definition}` tags cleanly, `texlib-theorems`+`texlib-thmenv` alone tag cleanly, `nameref` alone tags cleanly, and adding `cleveref` (with or without its options) reproduces it every time. New `texlib-crossref.sty` routes `\cref` by build: cleveref exactly as before in a normal build (same `[capitalise,nameinlink]`, unchanged output), and zref-clever — cleveref's maintained, tagging-aware successor — plus a `\cref`/`\Cref`/`\cpageref`/`\labelcref` shim in an accessible build. Two traps in that swap: zref-clever accepts **no load-time options at all** (it hard-errors and points you at `\zcsetup`), and it spells the capitalisation key `cap`, not `capitalize`. `\crefname`/`\Crefname` cannot be honoured faithfully — zref-clever supplies its own type names through a different interface — so they warn once rather than stopping the build. Notes now builds a tagged PDF (it still fails two PDF/UA-2 clauses); Problem Sets is now **fully PDF/UA-2 conformant**.

- **Inline `\begin{enumerate}[...]` keys are fatal under tagging, which is what killed the Problem Sets `{parts}` list.** `pset.cls` built `parts` as `\begin{enumerate}[label=..., leftmargin=*, topsep=2pt, parsep=2pt]`, and the new `block` implementation takes over the optional argument and rejects enumitem's keys outright: "! Package block Error: Some keys specified on the enumerate environment are unknown." The message invites a hunt for the one bad key and there isn't one — it fires on *any* key, a lone `parsep=2pt` included. Preamble `\setlist` declarations are still honoured, so the accessible branch declares the same keys with `\setlist[parts]` and rebinds `\part` through `\AtBeginEnvironment`; the normal branch is left exactly as it was, so normal output is unchanged. The two differ slightly in `labelsep`/`itemsep`, which the `\newlist` `parts` carries from `basic-utilities` and the inline form took from `enumerate`'s defaults. The same fault hit `{readings}` in `texlib-callouts.sty`, which opened `\begin{itemize}[leftmargin=2em, ...]` — so **every lecture containing a Readings block produced no accessible PDF at all**, and the cause was library code rather than anything in the document. That one is routed through a `\newlist`-declared `texlibreadings` list in the accessible branch, same shape as `parts`. A sweep of the tree found no other live inline-key list: those two were the only ones in any `.sty`/`.cls`. Note that `Notes/README.md` still advertises `\begin{enumerate}[(a)]` to users, which is fine in a normal build and fatal in a tagged one.

- **`.schedmeta` now survives a Sublime build instead of being stranded in `%TEMP%`.** The sidecar is written through the same aux routing as every other artifact, so with `-output-directory` active — which the Sublime builder *always* passes — it landed in `%TEMP%\texlib-aux\<hash>` and never came back. `_copy_back_from_aux` moved only `<base>*.pdf`, `*.synctex.gz` and `*.spl`, so after `Ctrl+B` the standalone sync program either reported "no .schedmeta — build the schedule first" for a schedule it had just watched build, or silently read a leftover from an older bare-CLI run and reconciled a calendar against a grid that no longer existed. `<base>*.schedmeta` joins the copy-back patterns: its consumer lives outside the build, so like the PDF it belongs beside the source. (`.schedmap` deliberately stays put — its consumer *is* the builder, which probes both directories itself.) Covered by four new checks in `Sublime/test_texlib_builder.py`. Only bare CLI builds with no `-output-directory` were unaffected, which is why the feature looked correct when it was developed.

- **A build that finishes after you switch tabs now opens the PDF it actually built.** The Sublime plugin's post-build handoff named no target: LaTeXTools' `jumpto_pdf` resolves its PDF from `window.active_view()` at the moment it is called, and the native build is asynchronous — so moving to another `.tex` tab while a build ran sent SumatraPDF that tab's PDF instead of the one just produced (and if the tab you moved to wasn't a `.tex` file at all, `jumpto_pdf` returned early and no PDF opened, silently). The document being built is now captured when the build *starts* and carried to the handoff: the plugin still delegates to `jumpto_pdf` while the active view resolves to that same root — including an `\input` child, where a forward sync from the cursor is meaningful — and otherwise opens the built PDF by explicit path through `latextools_view_pdf`'s `file` argument, with no forward sync (the cursor that would drive one is in a different document by then). That second path also runs LaTeXTools' delayed-`bring_to_front` focus hack itself, honoring `keep_focus` / `disable_focus_hack` / `<platform>.keep_focus_delay`, because `view_pdf` hardcodes `keep_focus=False` and Sumatra pops to the front regardless — so both paths leave focus where your settings say. Covered by `test_texlib_runner.py` (now also wired into CI). The same drift exists upstream in LaTeXTools' own `make_pdf.py`, so the legacy *Build With: TeXLib* builder path is unaffected by this fix.

- **Rebuilding the accessibility gallery no longer opens a console window for every tool it runs.** The Sublime launcher ran `a11y_gallery.py` under `pythonw.exe`, and a GUI-subsystem process owns no console — so each of the dozens of console tools the generator spawns (lualatex, veraPDF, pdftoppm, magick, several concurrently) had to allocate its *own* console, each one a visible window. `CREATE_NO_WINDOW` on the parent could not help: there was no console to suppress. The launcher now uses console `python` with that flag, which yields a single *invisible* console the whole descendant tree inherits. Fixing it at the launcher leaves `a11y_gallery.py` and `smoke_test.py` free of Windows GUI concerns, so both stay clean for CLI and CI use; command-line runs inherit the real console and are unchanged.

- **The build-failure panel's "full build log — double-click to open" link now opens the log.** The link was assembled from the tex root's basename *with* its extension, so it named `doc.tex.log` in the aux directory; the engine's jobname is the extension-stripped base name (`TexlibBuild.base_name`), so the file sitting there is `doc.log` and double-clicking the link did nothing. The runner now derives that name inside `_aux_log_path` from the tex root alone rather than taking it from the caller — the display basename the status bar and report header want is not the one the filesystem wants, and passing the former in is what went wrong. The regression test reads the target directory and jobname back off a real recorded engine invocation instead of a hand-written path, so the link stays tied to whatever the engine is actually told to write.

## [0.5.0] — 2026-07-30

### Added

- **Multiple-choice problems may have more than one correct option.** `\cchoice` is now repeatable — mark every right answer (equivalent antiderivative forms, "select all that apply") and the key reports them in presented order as `Answer: B, D`. All correct options are always-present, so `\shuffle`'s subset selection can never drop one and strand the key. A single `\cchoice` still renders the bare letter, so existing keys are byte-identical; the old "only the first counts as correct" warning is gone.
- **`\cchoiceif{lua-expr}` — correctness that follows the random draw.** An option marked this way is correct only when the expression holds at typeset time, so `\setrng{a}{-6}{6}` can decide whether "increasing" or "decreasing" is the answer for this version. Conditions are evaluated in the same sandbox as `\calcvar` (the `math` library plus every stored var). The condition is a *braced* argument, not bracketed, so it can't be confused with option text opening on an interval. Because the conditions read variables the **stem** sets, a `\cchoiceif` problem defers its whole MC tail to a follow-up `\pbank@lua` call (the deferral `pbank_stage_solution` already uses) — otherwise the tail would be generated before TeX had executed the stem, and read the previous problem's draw. Only `\cchoiceif` problems take that path, so every existing exam keeps its byte-identical option order.
- **`\ifvar{lua-expr}{then}{else}` — branch prose on the current draw.** The prose analogue of `\cchoiceif`, usable anywhere in a stem, a part, or a `{solution}`; both branches are `\long`. A condition that fails to compile warns and takes the `else` branch rather than aborting the build.

- **Accessible (tagged PDF/UA) build mode — a screen-reader-friendly `<base>_accessible.pdf` produced alongside the normal PDF.** A new build mode (`--texlib-mode=accessible`, Sublime "Accessible" variant) compiles a second, tagged copy of any document without touching the primary one. Tagging can only be switched on by `\DocumentMetadata{tagging=on, …}` issued *before* `\documentclass`, so it cannot be a class option — the builder injects it on the command line ahead of `\input{<doc>}` (the same prefix trick used for `\def\ShowKey{}`) and forces lualatex (MathML math tagging is a Unicode-engine feature). Config mirrors UNR's Hurtado v0.5 thesis template: tag structure + MathML math (`mathml-SE`) + tagged table headers, `pdfstandard={ua-2,a-4f}` (PDF/UA-2 for accessibility, PDF/A-4f for archival). The tagged build writes into an `a11y/` aux subdirectory under the document's **real** jobname (several TeXLib engines key off `\jobname` — autoexam reads its body from `<jobname>.tex`) and is copied out as `<base>_accessible.pdf`. `texlib-build.sty` exposes `\ifTeXLibAccessible` (from the compile-time `\TeXLibAccessibleMode`) so classes/packages adapt. **Verified against veraPDF 1.30.2: Syllabi, Quizzes, Report Cards, Bank, and Bingo produce fully PDF/UA-2-conformant output.** The math-heavy classes (Notes, Problem Sets, Exams, Schedule) build but do not yet fully conform — documented per-class.
- **`smoke_test.py --accessible` — dependency-free PDF/UA structural checks plus optional veraPDF rule-level validation.** Builds each target's tagged variant and validates it. `check_pdfua_structure` (pypdf, always available) asserts the PDF/UA markers — `/MarkInfo /Marked`, `/StructTreeRoot`, `/Lang`, `ViewerPreferences/DisplayDocTitle`, a title (XMP `dc:title` or DocInfo `/Title`), and XMP `pdfuaid:part` — catching the "builds fine but isn't really tagged" regression a build-only run misses (verified to fail every marker on an untagged PDF). `check_verapdf` (soft-skips when veraPDF is absent, like pdftotext/ImageMagick) runs full ua2 conformance and, on failure, parses veraPDF's XML report to name the failed ISO clauses (e.g. `8.11.1`) rather than a bare "non-compliant".
- **`\TeXLibMathIntent{intent}{math}` (texlib-mathutils) — MathML alt-text for ambiguous notation.** Attaches a MathML `intent` so a screen reader reads a symbol as given during an accessible build; a no-op otherwise. Single math node only (luamml drops the intent on multi-node/delimited expressions), so it suits scripted operators and single symbols — e.g. `\newcommand{\sininv}{\TeXLibMathIntent{inverse-sine}{\sin^{-1}}}` reads "inverse sine" instead of "sine to the negative one power".
- **`\gradebound{<lower>}{<upper>}` (syllabus) — aligns the grade-range column on the `x`.** A plain centred cell centres each range as a whole string, so "90 ≤ x" and "80 ≤ x < 90" put their x's in different places. `\gradebound` pads each side to a fixed width and anchors the x on a common axis (`A & \gradebound{90 \leq}{}`, `B & \gradebound{80 \leq}{< 90}`). Syllabus templates updated to the new syntax. (Known cosmetic limitation: an empty *lower* bound — the open-ended F row — sits 1.8pt off.)

### Changed

- **The Sublime plugin now *detects* how many engine passes a document needs instead of reading it off the log.** After each pass the build core fingerprints the cross-pass state in the aux dir — `.aux` (minus biblatex's own `\abx@aux@read@bbl*` rerun bookkeeping, which is not document state and flips once even in a document with no bibliography), `.toc`/`.lof`/`.lot`/`.lol`, `.out`, `.bbl`, index/glossary and beamer artifacts — and compares it with the state that pass started from. The engine re-runs while that keeps changing or the log asks, and the fingerprint outranks the log in both directions. **More complete:** `autoexam.cls` defines `\@testdef` as a no-op to silence the multi-version label oscillation, so an exam whose `page X of Y` footer (`\pageref{@lastqpage@<ver>}`) moved to another page emits no warning at all — the changed `.aux` is the only evidence there is, and a silent-log state change now earns a settling pass. **More honest:** when a pass consumed and produced byte-identical state, the next pass gets identical input and produces identical output, so a log line still asking for one is vetoed (this is what drops the post-biber rerun on a `.bib`-edit rebuild from 4 commands to 3). Non-convergence is bounded three ways rather than silently truncating: a state cycle (A→B→A) stops at the repeat with a message, a silent log buys at most `STATE_ONLY_RERUNS` passes (a bank document with no `\setexamseed` draws fresh values every pass, so once a draw moves a page break its `.aux` never repeats), and hitting the `MAX_RERUNS` ceiling — raised 3 → 5 now that the loop ends on evidence rather than on a count — is reported. Measured against one document per class (the `Math181-Fall2026` example course plus the `schedule`, `report-card`, `bingo`, `pset` and `bank` templates), eight of the nine take exactly the passes they did before — 2 cold, 1 warm. The ninth, `report-card`, goes from 1 cold pass to 2: on a cold aux dir the baseline is the *absence* of state, so pass 1 writing any `.aux` counts as a change, and report-card's `.aux` happens to be a fixed point from pass 1. That cost is deliberate — it is the same cold transition that fixes the exam footer, where nothing asks for the pass: `autoexam` guards `\pageref{@lastqpage@<ver>}` with `\@ifundefined` and falls back to `\numpages`, so pass 1 reports no undefined reference and the gutted `\@testdef` reports no changed label on pass 2. It is one pass per document per aux-dir lifetime; warm builds are untouched. Opt out with `"detect_reruns_by_state": false` (or `TEXLIB_STATE_RERUN=0`).
- **The autoexam cover carries the term + section; the running header carries the part.** `\GetTermSection` moves off the right header slot and onto the title block (under the course line, emitted only when non-empty). The right header instead shows the current problem-section — "Part I — Multiple Choice", "Part II — Free Response" — *in addition to* the shared core's in-body `\section*` heading, which is unchanged, so a reader who opens to any page still knows which part they are in. The label is carried as a page **mark** and read back via `\rightmark`, not as a global macro: `\problems@begin@hook` skips its `\clearpage` after an `{mcproblems}`, so two parts can share a page, and `\rightmark` (`\firstmark`) heads that page by the part it *opens* in. `\blankpage` moves "Scratch Work" from the center header to the right for the same reason. Only `autoexam.cls` overrides `\texlib@partheading` (adding the mark to the stock heading); quiz is untouched. Affects `tests/visual_refs/exam__standard-*.png` — regenerate with `smoke_test.py --visual --update-refs`.
- **The answer-key multiple-choice answer line now sits exactly where the blank copy's does.** The key used to print its letter at the foot of the narrow solution column, stranding it mid-problem while the page's leftover height pooled as dead space under the last problem — so a key page and its blank counterpart no longer lined up. The letter now goes full width, flush right, at the foot of the problem's slot just above the separator rule, floated there by a new `\@mc@keyanswergap` mirroring `\@mc@answergap`, and boxed to the width of the student's answer rule so `Answer:` lands at the same x in both builds (measured identical; problem baselines track within a few points). Two traps made this less obvious than it looks. `texlib-solutions.sty` collapses `\stretch` itself to `0pt` under `\ifsolutions` (so a bank problem's bare `\vspace{\stretch{n}}` can't shove the solution to the page bottom), which silently voids any `\stretch`-based gap in exactly the build it is meant for — hence `\vfill`, the same glue order reached without the neutered macro. And glue emitted as a problem's *last* item is the end of the vertical list when the next `\question` runs `\addvspace`, whose `\removelastskip` drops it (an infinite skip compares as its `0pt` natural size, so it always loses) — hence emitting the answer line after the gap, which protects it. The boxed letter is flush left inside its frame rather than centred, so `pdftotext` still extracts `Answer: X` as one line for the tooling that scrapes it. Set `\@mc@keyanswergap` to `\relax` for the old packed behaviour. Free-response keys are unchanged.
- **Solutions and answer-key covers drop the name rule and the postscript.** Both address the student sitting the exam, so every copy that shows answers (`\ShowKey`, `\ShowSolutions`, `\keys`, `\justsolutions` — the gate is `\ifsolutions`) omits `Name: ______` and `\GetExamPostscript`. Student copies are unchanged.

- **`{challenge}` now hides its worked response outside a solutions build.** A challenge is posed to be attempted, so everything after a `\solution` / `\answer` / `\ans` / `\pf` inside one is suppressed unless `\ifsolutions` is set (`\ShowSolutions`, `\ShowKey`, source `\solutions`, …); the challenge *statement* always renders. All four lead-ins are gated, not just `\solution` — the others give the result away just as completely. `example` / `exercise` / `question` are untouched and stay always-visible, where the worked answer is the exposition. Opt out with `\TeXLibShowChallengeSolutions` in the preamble (`\TeXLibHideChallengeSolutions` restores the default). Implementation note: a lead-in is an inline marker, not a group, so hiding has to swallow the rest of the environment — it is collected into a discarded `\vbox` (the trick `texlib-solutions.sty` already uses for a suppressed `{solution}` box) that `\texlib@worked@end` closes. Inherited caveat: discarded material is still typeset into the dead box, so counters stepped inside it advance and `\label`s fire — keep numbered constructs out of a challenge's response. `didactic` already gated `challenge` (and `exercise`) through its own hooks, which are registered later and therefore win, so `\TeXLibShowChallengeSolutions` would have silently done nothing there; `didactic.cls` now points that name at both flags, so the one public knob behaves identically in every class — verified by building `didactic` and `pset` in default, solutions, and opted-out configurations.


- **Every class now sets a PDF document title.** Classes render their title visually from course metadata but never set `\title`, so hyperref's `pdfusetitle` had nothing to use and the PDF shipped untitled — a blank viewer/browser tab in normal builds, and a hard PDF/UA failure (clause 8.11.1) in accessible ones. `course-metadata.sty` gains `\TeXLibDeclareDocTitle`, fed to `\hypersetup{pdftitle}` at `\AtBeginDocument`, defaulting to "<course> <term>"; each class declares its own noun (Syllabus, Tentative Schedule, Lecture Notes, Problem Set, Report Cards, Bingo, Exam, Quiz, Problem Bank). `bingo.cls` and `schedule.cls` — the only two classes not loading hyperref — now load `hyperref[hidelinks]` so the title reaches them (this alone takes Bingo to full PDF/UA-2 conformance).
- **The Problem-Set `{hint}` environment is now a `\hint` command. (Breaking.)** `\hint` is a run-in "Hint." lead-in matching how `\solution`/`\answer` are used inside problem environments — you write the hint as following prose instead of wrapping it in `\begin{hint}…\end{hint}` — and it sheds a tcolorbox (which breaks under PDF tagging). **`\begin{hint}…\end{hint}` no longer exists**; convert call sites to `\hint …`. The two in-repo uses (pset template, Math181 lecture) were converted.


### Fixed

- **`\\` inside a `\directlua` chunk silently gutted several classes under PDF tagging.** `\directlua` *expands* its argument, and three Lua chunks embedded a `"(.*[/\\])"` directory pattern whose `\\` is a TeX control sequence that merely stringifies into two backslashes in a normal build. The tagging code redefines `\\`, so under `\DocumentMetadata` it expanded to garbage (`invalid escape sequence`), the chunk died at load, and every engine global went nil — leaving the accessible schedule empty, the exam truncated, the quiz's second problem mis-rendered, and Report Cards/Bank failing to build. Fixed in `schedule.cls`, `report-card.cls`, and `texlib-problembank.sty` by building the separator Lua-side via `string.char(92)`, which no TeX macro can touch. (Normal builds were unaffected; the same pattern inside real `.lua` files is fine — those are never TeX-expanded.)
- **Accessible exams and quizzes lost their subproblem point values.** exam.cls delivers "(N points)" via `\everypar`, which PDF tagging takes over — so under `\DocumentMetadata` the points vanished silently from a graded copy handed to a student. In an accessible build they are now re-emitted inline (hooking `\@readpoints`, the one path exam.cls takes for a points-bearing item), with the singular "point" for N=1; normal builds are untouched.
- **Accessible exam instruction bullets were centred instead of left-aligned.** The cover renders the instructions box inside a `center` environment; under tagging that becomes a centred structure block whose alignment leaks into the bullet list. No TeX-level reset overrode it — a `flushleft` environment does. Fixed in `texlib-instructions.sty` (accessible builds only; normal builds keep their justified layout).

- **The visual gate no longer turns an ImageMagick defect into a phantom layout regression.** Alpine began shipping **ImageMagick 7.1.2-27 (Beta)** mid-week, which is why the *same* `main` commit went green on 2026-07-28 and red on 07-29 with nothing committed in between. Two independent faults stacked. (1) `_compare_pages` read the `-metric AE` count with an integer-only pattern (`1234`, optionally `1234 (0.00188)`); the Beta emits scientific notation, that pattern rejected it, and because `compare` also exits non-zero whenever the images differ *at all*, the "no metric line" fallback returned a fabricated `10**9` — which reads exactly like a page-dimension mismatch and sends you hunting the wrong thing. The parser now accepts the integer, real and scientific spellings, and a genuinely unreadable result raises `CompareFailed` so the tool reports itself in its own words. (2) The Beta's AE value is itself wrong: for a pair that 7.1.1 measures at 30 differing pixels it reports `1.59597e+06 (1.59597e+06)` — a count larger than the 935 000-pixel page, with a "normalized" figure identical to the raw one. Since AE counts differing pixels it cannot exceed the page's pixel count, so a figure that does is now reported as an unreliable metric rather than as drift. Byte-identical pages still compare as `0` and pass, so the gate keeps working; what it loses on this build is the 0.2 % fuzz tolerance, which makes references effectively exact-match until the Beta is superseded. Consider pinning `imagemagick` in `.github/workflows/visual.yml` if Alpine stays on a Beta. The `quiz__solutions` reference — a genuine 30 px drift, well under budget, but no longer forgiven by the broken metric — is regenerated here.

## [0.4.0] — 2026-07-13

### Changed

- **The native Sublime plugin gains a live status bar, editor delegations, domain depth, and a Doctor — and no longer installs classes into TEXMF (it *uninstalls* a shadowing copy instead).** Builds show a status-bar spinner + current step (parallel-safe across concurrent document builds), report success-with-warnings, and color the panel theme-agnostically (`region.redish`/`region.yellowish`). New commands: Word Count / Table of Contents / Jump-to-`\ref` (delegated to LaTeXTools), Edit Settings, Insert Problem by Topic, Bank Report, Bank Preview (via `bank.cls`), Show Resolved Metadata, Toggle Build on Save, and **`TeXLib: Doctor`** (checks the toolchain, `texinputs`, coursemeta resolution, and whether a `TEXMFHOME` copy shadows your checkout). Coursemeta keys complete inside `\metasetup{ }`. The former "Install Classes to TEXMF" is replaced by **Uninstall Classes from TEXMF**: the plugin's builds already resolve the classes from your checkout via `texinputs`, so a `TEXMFHOME` copy only *shadows* it (kpathsea/LUAINPUTS can find the stale copy first); the command removes it, and a one-time build-time warning nudges you when a shadow is present. System-wide install stays the standalone TeXLib-Installer's job; the plugin's own distribution channel is decided as a Package Control custom repository (`messages.json` scaffolded).
- **The boxed-theorem taxonomy is unified behind one call + short aliases.** `\TeXLibAllTheorems[options]` declares the whole catalog (the full list now lives once in `texlib-thmenv.sty`), and every environment gains a short alias (`\thm \cor \lem \conj \prop \proc \rmk \rcl \nte`, alongside the existing `\defn \conv …`). `didactic` and `pset` call `\TeXLibAllTheorems` (pset gains `exercise`/`question` + the aliases; didactic gains `note`).
- **The solution box's appearance is sourced from one place.** `texlib-corepkg.sty` now defines `\texlibsoltint` / `\texlibsolrulecolor` / `\texlibsolblankrulecolor` / `\texlibsolheader`, referenced by both the exam/quiz shared box (`texlib-solutions.sty`) and pset's own box, so the solution look retunes once. The two keep different box *mechanisms* on purpose — `\colorbox`/`\box` for working SyncTeX reverse search vs pset's tcolorbox for the `\StudentMode` watermarked blank-answer box.
- **`Sublime/texlib_builder.py` is now a thin LaTeXTools adapter over the plugin's shared build core (1690 → 113 lines).** The build logic that used to live in the LaTeXTools builder was extracted into the host-agnostic `TexlibBuildCore` (`Sublime/texlib/texlib_build.py`), which both the native plugin (`TexlibBuild`, supplying the host contract via a constructor) and the LaTeXTools builder (`TexlibBuilder(TexlibBuildCore, PdfBuilder)` — core first in the bases so `commands()`/`_*` resolve to it, `PdfBuilder` supplying `__init__` and the host attributes: `display` / `tex_root` / `engine` / `options` / `out` / `aux_directory`) now share. One source of build behavior, nothing to drift. `Ctrl+B` runs the native path; `Tools → Build With → TeXLib` still runs the adapter. The console-flash `Popen` monkeypatch stays in the adapter (LaTeXTools spawns those build processes; the native runner owns its own `Popen` and sets `CREATE_NO_WINDOW` directly).
- **`\ShowKey` / source `\keys` now builds the exam answer key.** Previously `\ifkey` was never consulted in `autoexam.cls`, so `\def\ShowKey{}` was a silent no-op and the key had to be requested via `\ShowSolutions`. `autoexam.cls` now maps `\ifkey` to the instructor-only build (`AutoExamSolMode=only`) and forces `\ifsolutions`, so `\ifkey` implies `\ifsolutions` — an exam's answer key IS its instructor copy, and `\ShowKey`/source `\keys` request it directly. `test_mode_effects.py`'s ShowKey row pins this (asserts `\ShowKey` reveals identically to `\ShowSolutions` for a no-`\versions` fixture).
- **The autoexam/quiz question shuffle is now a typeset-time list permutation, not a source-text rewrite.** `\shuffle` used to run a pre-pass that re-read the document off disk, regex-parsed the `\begin{problems}` blocks with a hand-rolled partial-TeX tokenizer, Fisher-Yates-permuted the string fragments, and wrote a per-version temp `.tex` to `\input`. `{problems}`/`{mcproblems}` now put `\problem` into *collect* mode — each item records its args instead of typesetting, `\newpage` marks a page boundary, `\section` marks a hard shuffle boundary, `\extracredit` defers to the end — and `\end` emits the section permuted per version through the existing `pbank_problem_item` path (`pbank_emit_section` in `problem_engine.lua` + a new pure `problem_shuffle.lua`, unit-tested under `texlua` via `test_shuffle.lua`). The authoring syntax is unchanged and existing exams need no edits; a non-shuffled exam is byte-identical to before. Because draws now happen at emit time, a `\shuffle` exam's per-version orderings differ from the old scheme — a one-time reshuffle (deterministic and reproducible as before). This deletes ~170 lines of fragile string-parsing (`shuffle_problems_body` et al.), collapses the per-version body temps to one, and removes the whole class of `\newpage`-as-delimiter and misparse fragilities. The RNG is a per-version-seeded MINSTD stream with high-bit extraction + a SplitMix32 avalanche, so even small exams give every version a distinct, uniform order. Known gap: the `.sco`/`\scorepage` instructor grid still reflects authored order (only wrong under `\shuffle` + `\scorepage` + per-problem-varying points at once; uniform-point sections are correct). Also: `problem_engine.lua`/`texlib_synctex.lua` scratch now routes to a hashed system-temp subdir when neither `TEXLIB_AUX_DIR` nor `-output-directory` is set, so even a bare `lualatex doc.tex` leaves zero engine scratch (body/`.sco`/`.srcmap`/synctex) beside the source.
- **Weekly quiz-day auto-quizzes are suppressed on exam days.** When a `quiz-days` weekday lands on the same day as an `\exam` (common on a compressed summer calendar, where an exam placed on a Thursday collides with a Thursday quiz day), the schedule engine no longer stacks an automatic "Quiz N" on top of the exam — an exam and a quiz on the same day is virtually never intended. `render_grid`'s auto-quiz pass in `schedule.lua` now also skips a cell flagged as an exam day. The two explicit opt-outs are unchanged and still available for other cases: `\noquiz{<date>}` (suppress one day) and the `\exam[noquiz]` option (suppress the whole exam week). The suppression applies **only** to the automatically-generated quizzes — an explicit `\quiz[date=<exam day>]` still renders on the exam day (it is appended directly, independent of the auto pass), so a deliberately co-scheduled quiz is preserved. Existing schedules that relied on a stray exam-day auto-quiz will lose it and renumber; courses that worked around this with a hand-placed `\noquiz{<exam date>}` can drop it (still harmless if kept). Covered by `Schedule/test_schedule_quiz_exam.lua`.
- **Exam and quiz instructions are auto-wrapped in the titled "Instructions:" box — including instructions *files*.** Previously only inline/default instructions were boxed; a user-set `exam-instructions-file`/`quiz-instructions-file` rendered *unboxed* ("controls its own layout"), which forced every course instructions file to hand-roll the `\fbox{\fbox{\parbox{\dimexpr\linewidth-4\fboxsep-4\fboxrule\relax}{\large\bf Instructions:}…}}}` boilerplate itself. `autoexam.cls` and `quiz.cls` now render all three paths (file/inline/default) through a single shared `\TeXLibInstructionsTitled{<prefix>}` renderer in `texlib-instructions.sty`, so instructions files can be just their content. Quizzes gain the bold "Instructions:" header and full-width box they lacked (they previously used the centered, `\footnotesize`, fixed-6.25in `\TeXLibInstructionsBox`, which is unchanged and still used by `bingo`). A document that genuinely needs full layout control over its own instructions file can opt out with `\TeXLibInstructionsUnboxed` in its preamble (bare, no box). Exam-cover output for existing inline/default exams is byte-identical; **file-based** exam/quiz instructions now pick up the box, so any course file that hand-rolled the box must drop it to avoid a double box (Math 182's `exam-instructions.tex`, `exam-instructions-series.tex`, and `quiz-instructions.tex` were updated accordingly).

### Added

- **`bank.cls` — a first-class problem-bank catalog/preview class.** A thin `\documentclass{bank}` wrapper `\loadbank`s a bare-fragment bank and `\printbankcatalog`s it — every problem with its id, `[attrs]`, stem, and (always-shown) solution, in a clean catalog page style — using the same problem/solution stack the assessment classes use. It replaces the Sublime builder's synthesized-quiz preview harness and backs `TeXLib: Bank Preview`. (`Bank/bank.cls`, `Bank/bank-template.tex`.)
- **`<jobname>.metadump` sidecar + `TeXLib: Show Resolved Metadata`.** `course-metadata.sty` dumps every resolved field at `\AtEndDocument` (coursemeta defaults + class-option overrides + derived fields like `Term`); the plugin reads it to show the fully-resolved metadata for a document. Written every build, routed to the aux dir like `.pubmeta`, gitignored.
- **`bank_report.py` + `collate_keys.py` — standalone bank/exam tooling.** `bank_report.py` prints a bank coverage dashboard (topic × difficulty matrix, duplicate/unused/dangling ids, and an exam-length estimate). `collate_keys.py` merges per-version `<base>_<V>_solutions.pdf` slices into one bookmarked `<base>_AllKeys.pdf` (pypdf).
- **Render-correctness test suites for the visual output** — real builds that assert *rendering*, not just content presence: `test_bank_catalog.py` (catalog part labels render `(a)/(b)`, solutions shown), `test_class_render.py` (theorem labels + short aliases resolve + the section-based shared counter numbers `1.1…1.5`; the C2 solution header), and `test_mc_schedule_render.py` (the MC key marks the *correct* choice — `Answer: C` for a `\cchoice` in slot 3, not `A`; the schedule grid renders headers / holiday / `No Class` / Quiz / Exam). Wired into the `tests.yml` real-toolchain job.
- **CI: an advisory `chktex` lint job on every branch, and a `workflow_dispatch` module-subset input for the (main-only) smoke build.**
- **Native Sublime Text plugin (`Sublime/texlib/`) — TeXLib owns the build; LaTeXTools becomes a companion it *calls*.** A self-contained Sublime package that is the primary build path (`Ctrl+B`) without depending on LaTeXTools' internals. The build logic is a host-agnostic core (`TexlibBuildCore` in `texlib_build.py`) driven by a native async runner (`texlib.py`: `Popen`-per-engine-pass, streamed output panel, cancel/kill, the cross-reference rerun loop, biber change-detection cache, aux-directory routing, autoexam per-version PDF slicing, and the publish step) — everything the LaTeXTools builder did, through the plugin's own process management instead of `PdfBuilder`. Editor smarts it deliberately does *not* rebuild are delegated to LaTeXTools by stable `run_command` name (post-build PDF open + forward-sync via `latextools_jumpto_pdf`; `View PDF` / `Forward Sync` commands), never by importing its internals — coupling is a documented command name, not a fragile base class. It adds TeXLib-domain commands LaTeXTools has no concept of: bank navigation (go-to / insert `\getproblem{id}`, plus problem-**id** completions inside `\getproblem{…}`), new-document scaffolding from `<class>-template.tex`, `Open coursemeta.tex` / `Reveal` + `Clean Aux Directory` locators, `Package for LMS`, and `Install Classes to TEXMF` (copies the `.cls/.sty/.lua` payload into `TEXMFHOME/tex/latex/texlib/` so *every* TeX tool — CLI, other editors, CI — resolves the classes, i.e. the installer's job done for one machine, without editor-capturing the classes). Plus macro/environment completions and snippets, a `Tools → TeXLib` menu, and machine-local `TeXLib.sublime-settings` (`texinputs`, `open_pdf_on_build`, publish toggles, `class_source`). Each domain command is its own top-level file so it hot-reloads independently on save; every piece has a headless test suite (`Sublime/test_texlib_*.py`, no TeX toolchain needed). Design rationale + phase history in `Sublime/PLUGIN-DESIGN.md`.
- **Publish step: syllabus / schedule builds emit shareable copies + a desktop shortcut.** A class now opts in with `\TeXLibDeclarePublishable{<kind>}{<generic>}{<noun>}` (only `syllabus` and `schedule` do); `course-metadata.sty` then drops a `<base>.pubmeta` sidecar at `\AtEndDocument` recording the *resolved* course / section / term (coursemeta defaults + class-option overrides + the derived `\GetTerm`, none of which a build tool can reconstruct by scraping `coursemeta.tex`). On a normal Sublime build the builder's `_postprocess` reads it and, next to the source, clones the PDF to `<course>.<section>_<term>.pdf` (e.g. `Math181.1001_Fall2026.pdf`, section segment dropped when unset) and the generic `<generic>.pdf` (`Syllabus.pdf` / `Tentative Schedule.pdf`), drops a `"<course> <term> <noun>"` shortcut in the desktop's `Course Materials` folder (`WScript.Shell`, `GetFolderPath('Desktop')` so the OneDrive-redirected desktop resolves), and copies the shareable path to the clipboard for pasting into the LMS. An optional `publish-name` coursemeta key overrides the coded basename. The mechanism is metadata-driven — any future class opts in with the one declaration line, no builder change. Enabled by default; toggle via `builder_settings` `publish_shareable_copies` / `copy_published_path_to_clipboard` (or env `TEXLIB_PUBLISH` / `TEXLIB_PUBLISH_CLIPBOARD`). **Sublime-only** — deliberately NOT mirrored into the installer's `texlib-build.ps1` (coworkers don't want auto desktop shortcuts). The same-file copy guard is case-insensitive (`normcase` + `samefile`): a source literally named `syllabus.tex` and the generic `Syllabus.pdf` are one file on a case-insensitive volume, so the generic copy is skipped (the source already is it) rather than deleting the just-built PDF — the coded copy + shortcut are still made. A CLI build only *writes* the sidecar (no builder = no copies); it's gitignored.
- **`package_for_lms.py` — bundle a course's shareable PDFs for LMS upload.** A self-contained standalone script: walks up from a dir/file to the course root (the folder with `coursemeta.tex`), collects the published `Syllabus.pdf` + `Tentative Schedule.pdf`, and zips them into `<Course>_<Term>_LMS.zip` (name read from `coursemeta.tex`). `--list` previews, `-o` overrides the output path.
- **Build-summary line.** Every build now ends with a one-liner: elapsed time, engine passes, biber runs, and the output PDF's size (`_count_passes` tallies the stream; `_display_build_summary` reports it).
- **`Sublime/test_synctex_integration.py` — real end-to-end inverse-search test.** Drives the actual Sublime builder against a real `lualatex` build, then uses TeX Live's own `synctex edit -o page:x:y:pdf` CLI to simulate a SumatraPDF double-click and check where it actually lands. The existing SyncTeX tests (`Schedule/test_schedule_synctex.lua`, `test_texlib_builder.py`'s schedmap-rewrite cases) both fabricate their input data by hand and can't catch a real engine/table-package interaction — which is exactly what this found (see Fixed, below). Wired into CI (`tests.yml`, `biber-integration` job; needs poppler's `pdftotext` for `-bbox`, added via `apk add poppler-utils`).
- **`test_engine_correctness.py` + `test_exam_seed.lua` — rendered coverage for the problem engine's "wrong number / wrong answer key" silent-failure class.** `tests/fixtures/Exams/fix-test.tex` only proves the `\problem{id}[a=1,...]` override *syntax* parses, and `\calcvar` had no buildable fixture at all — so a regression that substituted the wrong value or keyed the wrong multiple-choice letter would have shipped silently. `test_engine_correctness.py` drives a real `lualatex` build of committed bank fixtures and reads the PDF back with poppler's `pdftotext`, asserting the *exact* rendered values: fixed-variable overrides actually beat the bank's own `\setvar`/`\setrng` (`fixed[]` guards), `\calcvar` integer and sqrt-style results, the MC answer letter matches whatever slot the `\cchoice` option rendered in (deterministic and under `\shuffle`), `[fixed]` order preservation, `\fchoice[i]` slot pinning, `[choose=m]` selection, student/key option-order parity, `\ppart` part atomicity/sub-numbering, `\importproblem` (standalone-file render + override lock + `push_scope`/`pop_scope` isolation), and the engine's `.vmap` version-marker emission. `test_exam_seed.lua` is a pure-`texlua` unit test of `set_exam_seed`'s per-version decorrelation (distinct seeds *and* distinct problem-order permutations for small item counts — the historically collapse-prone path). Both are wired into CI (`tests.yml`, `biber-integration` job); the Python suite soft-skips cleanly without `lualatex`/poppler, matching the sibling integration tests.
- **`test_mode_effects.py` — assessment build-flag leakage guard, wired into every-push CI.** The shuffle permutation core (`test_shuffle.lua`) was invoked by no workflow — `smoke.yml`/`visual.yml` are main-only, so on a feature branch the headline permutation core was ungated. It now runs (`texlua test_shuffle.lua`) in `tests.yml`'s `biber-integration` job on every push, so a broken permutation fails CI immediately. Alongside it, the new `test_mode_effects.py` closes a second hole: `smoke_test.py` builds each module under every mode but checks `EXPECT_TEXT` by module only, so `Exams --default` and `Exams --solutions` were asserted against the *identical* token list and nothing verified the six `texlib-build.sty` flags actually gate content — a flag silently becoming a no-op, or a solution/answer/rubric leaking into a student copy (a FERPA-adjacent failure), passed CI. `test_mode_effects.py` builds one self-contained `autoexam` fixture (one free-response `{solution}`, one multiple-choice problem with `\rubric`) once per compile-time flag (`\def\ShowSolutions{}`/`\def\ShowRubric{}`/…, the builder's own injection path) and asserts a differential, mode-keyed map: the solution token, the multiple-choice answer-letter badge, and the `\rubric` overlay are ABSENT from every student build and PRESENT only under the flag that reveals them. It soft-skips (like the biber/synctex tests) when `lualatex` or a poppler `pdftotext` is missing. Its ShowKey row asserts `\ShowKey` and `\ShowSolutions` reveal identically for `autoexam` (see the `\ShowKey` wiring under Changed) — if `\ShowKey` ever regresses to a no-op the row fails.
- **Per-version/solutions PDF slicing from one combined autoexam build.** A normal build of an autoexam `\versions{A,B,C,...}` document (or a `\solutions` dual/only build) now slices `<base>_A.pdf`, `<base>_B.pdf`, `<base>_A_solutions.pdf`, … out of the single combined `<base>.pdf` automatically, instead of needing a separate mode or a separate recompile per version. `autoexam.cls` tracks an absolute, never-reset page counter via `\AtBeginShipout` and writes a `<base>.vmap` sidecar (`\AutoExamVmapOpen`/`Record`/`Close`); `autoexam_run_versions` (`problem_engine.lua`) records one line per copy; the Sublime builder's `_slice_versions_from_vmap` reads the sidecar and uses `pypdf` to slice after the engine finishes.
- **Box-grid schedule renderer (`box-grid = true`): real per-cell SyncTeX inverse search for the calendar.** The `schedule` class can now draw the calendar as stacked box rows (`\schedcell`/`\schedlabel`/`\scheddivider`, driven by a new `box_grid` branch in `render_grid`) instead of an `xltabular`. It looks the same, but each cell ships during ordinary box construction, so SyncTeX records every cell against its *own* grid-file line and the existing `.schedmap` → `.synctex.gz` rewrite finally takes effect: double-clicking a calendar cell in the PDF opens the source `.tex` at the directive that produced that cell. Verified end-to-end (real `lualatex` build + `synctex edit`) in `Sublime/test_synctex_integration.py` scenarios 9–10 (distinct cells → distinct source lines) and a new `schedule__box-grid` visual scenario. Opt-in; the default renderer is unchanged. Known gap: the box grid repeats the day-name header only per page-*group*, so pair it with `month-pages = true` (header per month) for a multi-page schedule.
- **Semantic tests for four behaviors previously only substring- or pixel-checked** (a real regression could pass green before). (A) `test_metadata_resolution.py` builds a document two directories below its `coursemeta.tex` and asserts the directory walk (`course-metadata.sty:232`) finds it, `\GetCourseMetaDir` returns the `../../` prefix, and a coursemeta-relative `preamble-file` resolves from that depth; plus that a class option overrides a `coursemeta.tex` value (both a predefined and an auto-vivified key) — the precedence only asserted in comments until now. Real `pdflatex` + `pdftotext`; soft-skips without them. (B) `Bingo/test_bingo.lua` pins `bingo.lua`'s card generator: a 25-cell grid, the free space present (centred on a hand-authored card), and — for a randomized deal — 24 *distinct* non-free cells, plus determinism and the "needs ≥25 entries" guard. (C) `tests/fixtures/Notes/theorem-numbering.tex` (+ `EXPECT_TEXT`) asserts didactic's shared-counter, section-based theorem numbering renders `Theorem 1.1 … Lemma 1.3 … Theorem 2.1`, catching a per-family/flat/no-reset counter regression the pixel refs miss. (D) `Report Cards/test_report_card.lua` pins `report_card_engine.lua`'s gradebook-CSV → `\rcRenderStudent` contract: numeric current-total extraction, per-category Weight/Score/Points column mapping, blank → em dash, the `---` midrule, and the scenario cutoff cells (the weighted arithmetic itself lives upstream in the spreadsheet, so this is the engine's whole computable surface). The pure-Lua tests run in a new fast `lua-unit` job in `tests.yml` (stock `lua5.3`, no TeX toolchain — this also wires in the previously-unrun `test_shuffle.lua`); the metadata build test runs in the existing full-TeX-Live container job.

### Fixed

- **Free-response `{solution}` SyncTeX inverse search now resolves.** The solution box's green fill was a `\colorbox`, whose `\hbox` wrapper orphans the inner content nodes for SyncTeX reverse search — so double-clicking a solution in the PDF resolved to nothing, even though the solution's redirect staged the source file correctly (the stem always resolved). The fill is now a `\smash\rlap`'d `\rule` drawn *inside* the content parbox (the technique the left accent already used), so the content stays in the vertical list and reachable; clicking a free-response solution now lands on its bank/source line. The green box is visually unchanged (multi-line bodies covered). Isolated by ablation. The multiple-choice case is fixed via an opt-in: the side-by-side MC answer key sets the `{solution}` in a minipage whose box orphans it the same way, so **`\TeXLibMCKeyStacked`** renders the MC solution *stacked* (full-width below the choices, in the vertical list) where it inverse-searches to the bank. The compact side-by-side layout ("four keys per page" packing) stays the default — you opt into key searchability at the cost of packing.
- **`quiz.cls`: `\ShowKey` / source `\keys` now builds the answer key.** Like the parallel `autoexam` fix, quiz raised the "Answer Key" cover label but never set `\ifsolutions`, so a compile-time key build hid the solutions + multiple-choice key (a silent no-op key). A quiz is a single copy, so `\ifkey` now simply implies `\ifsolutions`. Surfaced by the now-parametrized `test_mode_effects.py` (exam/quiz/pset in one differential file).
- **`bank.cls` catalog: multi-part problems no longer render "0a. 0b." part labels.** A catalog has no active `\question`, so the shared `\partlabel` (`\thequestion\thepartno.`) leaked `\thequestion = 0`; parts now render self-containedly as `(a) (b)`. Guarded by `test_bank_catalog.py`.
- **`Sublime/test_synctex_integration.py`: pinned `LUAINPUTS` so the test uses the checkout's engine, not a `TEXMFHOME` shadow.** It pinned `TEXINPUTS` but not `LUAINPUTS`, so LuaTeX loaded the bank engine from a stale install; the mismatch made the autoexam multi-version emit render no problem content, which *falsely* failed the stem / multi-version / document-body inverse-search scenarios. With the shadow gone those pass; the free-response and multiple-choice *solution* inverse-search remain a tracked known issue — the pre-collected solution box's rendered position doesn't map back to its (correct) SyncTeX record.
- **Extra-credit problems in a shuffled `{problems}` section now get the same per-problem chrome as graded problems — a full-width separator rule above and reserved answer space below.** Inside `{problems}`/`{mcproblems}`, `\extracredit` is collected and replayed *after* the permuted problems (`\pbank@xc@deferred` in `texlib-problembank.sty`), which sidesteps the engine's per-`\problem` emit loop — so a bonus floated with no divider from the last graded problem (unlike every other problem) and, in student builds, no `\workbox` answer space to write a solution in. `\extracredit` now takes an optional stretch (`\extracredit[pts][stretch]{…}`, default 1, mirroring `\problem[pts][stretch]{…}`) and emits its own trailing `\workbox{stretch}`; the deferred replay is wrapped so each bonus is preceded by the inter-problem separator rule (`\autoexam@problem@sep`), honoring the first-on-page rule through a shared `pbank_emit_sep` factored out of `pbank_problem_item` (`problem_engine.lua`). `\workbox` is `\ifsolutions`-suppressed, so an answer key stays compact but still gets its separator. Because `\extracredit` now reserves its own space, the redundant manual `\vspace{\stretch{1}}` after it in `Quizzes/quiz-template.tex` and `examples/Math181-Fall2026/quiz-01.tex` is dropped. Any existing exam that uses `\extracredit` re-paginates — the bonus now reserves answer space — intended.
- **The green `{solution}` box no longer overhangs the right text margin.** The box is sized to the full `\textwidth`, but it renders inside the exam-class `{questions}` list body whose left indent (`\@totalleftmargin` ≈ 19.5 pt) `\noindent` does not remove — so the full-width box was shifted right, insetting its left edge and overhanging the right margin by that indent. `texlib-solutions.sty` now full-bleeds it to the true margins with `\hspace*{-\@totalleftmargin}` (exactly like the inter-problem separator rule it sits beside), so both edges land on the text block. In the side-by-side multiple-choice key the box lives in a `minipage`, which zeroes `\@totalleftmargin`, so the shift is a no-op there and the narrow-column key is unchanged. (`{partsolution}` was checked for the same pattern: its prose already lands at the text margin and spans the block without a right overhang, so it is left as-is.)
- **The schedule calendar grid no longer makes LuaLaTeX log "Non-PDF special ignored!" — it is rebuilt on `tabularray`.** The grid was an `xltabular` (i.e. `longtable`) whose day cells were shaded with `colortbl`'s `\cellcolor`. Under LuaLaTeX that pairing emits one inert *empty* `\special{}` per page during `longtable`'s trial/measuring pass; the PDF backend can't emit a non-`pdf:` special and logs "Non-PDF special ignored!" on every shipout. The cell color itself is drawn through the color stack, not that special, so the warning was cosmetic — but it fired on every schedule build. `schedule.cls` now builds the grid on `tabularray`'s `longtblr`: native `\SetCell{bg=...}` shading (no `colortbl`, so no stray special), `rowhead=1` for the header that repeats atop each page (replacing `\endhead`), `hlines` plus a trailing `\hline` after the header row for its two-line separator (the vertical rules break across the gap, matching the old `\hline\noalign{\vskip2pt}\hline`), and `rowsep=0pt` so row heights — and therefore page breaks — match the old grid. `longtblr`'s cross-page "(Continued)" head/foot are suppressed so a multi-page schedule paginates as tightly as before: `contfoot`'s `empty` template drops the foot, but `conthead`'s `empty` template is a no-op in this `tabularray` release, so its text macro `\tblrcontheadname` is blanked at `\AtBeginDocument` instead. (`rowhead` also needs `[entry=none, label=none]` on the environment, or it throws a `Missing number`/`Illegal unit` dim-eval error while building its repeating-head box.) Output is visually faithful to the `xltabular` grid — header double rule, quiz/exam/holiday cell colors, month-start date boxes, per-day layout — and all seven schedule visual scenarios keep their page counts. `xltabular`, `colortbl`, and the (unused) `multirow`/`booktabs` are dropped from `schedule.cls`; the schedule visual references were regenerated.
- **Bank/autoexam engine scratch no longer litters the source folder on aux-routed command-line builds.** `problem_engine.lua` / `texlib_synctex.lua` write their build-time scratch (per-version body files, `.sco`, `.srcmap`, the SyncTeX-redirect temp) via raw Lua `io.open`, which ignores `-output-directory`. The Sublime builder papered over this by exporting `TEXLIB_AUX_DIR` so `texlib_scratch_path` could mirror the routing — but any *other* build that routed aux via `-output-directory` alone (a plain command-line verification build, another process compiling the doc to check its own work) still dropped this scratch next to the `.tex`, on OneDrive-synced course folders no less. `texlib_scratch_path` now also honors `TEXMF_OUTPUT_DIRECTORY` (which TeX Live sets itself whenever `-output-directory` is used) as a fallback after `TEXLIB_AUX_DIR`, so those builds keep the source folder clean too. Only a build with no aux routing at all (both unset) still writes beside the source — the documented, unavoidable fallback (there is nowhere else to put it). The schedule class's own `*_schedule_grid.tex` uses a separate engine and is not covered.
- **Multi-copy / `.spl` PDF post-processing now works under Sublime, not just the CLI.** The per-version `.vmap` slicing and the `.spl` exam/solutions split are pypdf operations that ran in the builder's Python process — which under a real Ctrl+B build is Sublime's *embedded* Python (3.8, empty site-packages), where `import pypdf` fails. The steps silently no-op'd (an info line, hidden by `show_panel_on_build: errors`), so a multi-version exam produced only the combined PDF; it worked from the command-line test harness only because that runs under the system Python. The pypdf logic is now factored into `Sublime/texlib_pdfpost.py` and run in-process when pypdf is importable, else via a discovered external Python that has it (`_run_pdfpost` / `_external_python`, honoring `$TEXLIB_PYTHON`). `deploy.ps1` deploys and syntax-checks the new module.
- **`\begin{solution}` content now has working inverse search in Solutions-mode builds.** The originally-suspected root cause (`tcolorbox` defers shipout for internal measurement, like `xltabular` above) was wrong — disproved by ablation, stripping `tcolorbox` out of `{solution}` entirely still failed identically. Two separate bugs were actually stacked: (1) `problem_engine.lua` never staged a SyncTeX redirect for the solution region at all — `p.solution` was `tex.print`'d as a raw string with no file backing, so it silently inherited whatever `(file, line)` the stem's own redirect last left active; fixed with a new `pbank_stage_solution`/`emit_solution_block` pair that stages and `\@@input`s the solution's own bank-file lines, deferred through a follow-up `\directlua` token (`texlib_synctex.lua` allows only one pending redirect at a time — same pattern as `pbank_print_catalog`'s existing per-id deferred calls). (2) Separately, `tcolorbox`'s `enhanced` mode (needed for the old left-accent border) does its own internal box handling that defeats `synctex edit`'s reverse search even for correctly-tagged content, confirmed generic (not specific to solution content) and traced to `\unvbox` splicing nodes with no box-open record of its own — fixed by dropping `tcolorbox` from `{solution}` entirely in favor of plain `\colorbox`/`\parbox`, `\box` (not `\unvbox`) to insert the pre-collected content as a real nested box node, and a hand-drawn `\vrule` for the left accent. Trade-off: the box can no longer break across a page boundary the way the old `breakable` `tcolorbox` could; accepted after surveying every shipped solution (none exceed ~7 lines, none use diagrams/tables, no historical need for one). `Sublime/test_synctex_integration.py`'s Scenario 2 now passes outright — no more known-failure carve-out.
- **Schedule SyncTeX inverse search now actually works (was silently broken under `xltabular`).** The v0.2.0 claim that "clicking a calendar cell opens `template.tex` at the directive's line" held only against a hand-fabricated `.synctex.gz`, never a real build: `xltabular` (via `longtable`) defers box shipout to its output routine, by which point every cell's raw SyncTeX line has collapsed to the grid file's last line, so the `.schedmap` rewrite found nothing to remap. Two-part resolution: (1) `_rewrite_synctex_for_schedmap` now only repoints the grid-file `Input` record at the real source when at least one cell record was actually remapped — otherwise it honestly leaves clicks landing in the auto-generated grid scratch file instead of confidently pointing at a wrong source line; (2) the new opt-in `box-grid` renderer (above) makes per-cell attribution genuinely correct. Under the default `xltabular` renderer, inverse search remains the honest grid-file fallback.

### Removed

- **The "All Versions" / "All Versions (Solutions)" Sublime build modes, and the standalone `build_versions.py` parallel multi-version builder.** Both are superseded by the automatic per-version/solutions PDF slicing above — a normal default build now does what these did, faster (one compile instead of one recompile per version, even parallelized across cores) and without extra clicks. Removed `Sublime/texlib_builder.py`'s `MODE_ALLVERSIONS`/`MODE_ALLVERSIONS_SOLUTIONS` dispatch and the now-dead `_build_version`/`_make_version_source_copy`/`_cleanup_version_scratch`/`_parse_versions` helpers, the matching `TeXLib.sublime-build` variants, `build_versions.py`, and `test_build_versions.py`. The `\def\Version{...}` forced-single-version compile (`autoexam_run_versions` in `problem_engine.lua`) is unrelated and unaffected — it's still how a hand-driven command-line build can force just one version/copy.

## [0.3.0] — 2026-06-26

Syllabus section shortcuts, a metadata robustness fix, and two breaking removals.

### Added

- **Syllabus section shortcuts.** One-word commands for common syllabus headings in `syllabus.cls`: `\coursedescription`, `\prerequisites`, `\requiredmaterials`, `\learningoutcomes`, `\grading`, `\courseschedule`, `\examschedule`, `\officehours`, `\communication` (+ `\communications`), `\attendancepolicy`, `\latework`, `\academicintegrity`, `\accommodations`, `\academicsupport`, `\wellness`, `\inclusivity`, `\technology`, `\titleix`. Each emits `\syllabussection{<title>}` (bold run-in heading, body prose follows) and takes an optional `[title]` override, e.g. `\academicintegrity[Academic Honesty]`.

### Changed

- **`\MetaHumanMonthDay` is robust to non-`M-D` values.** It now passes a value through unchanged when it contains no `-` (already human-readable, e.g. "August 12, 2026") instead of the `M-D` splitter running away on it. Made non-expandable (the `\tl_if_in` guard is); both call sites (`\examdatetable`, the `autoexam` Final cover) only typeset the result.

### Removed

- **Backward-compat command-style metadata shims in `syllabus.cls`.** `\coursetitle`, `\courseshort`, `\coursesection`, `\semester`, `\instructor`, `\email`, `\office`, `\officehours`, `\classroom`, `\organizer`, and `\classtime` are gone — set syllabus metadata via class options / `coursemeta.tex` / `\metasetup` instead (dropping the shims also freed `\officehours` for the section shortcut). **Breaking** for syllabi that used the command-style setters; migrate to `\documentclass[...]` options.
- **`\dd`, `\deriv`, `\inte` removed from `texlib-mathutils.sty`.** These differential-calculus macros are now defined per-course where needed (Math 181 in its `coursemeta.tex`; Math 182 repurposes `\dd`). **Breaking** for any document that used the library versions without defining its own.

## [0.2.0] — 2026-06-26

The first feature release since v0.1.1 — a large batch spanning two development passes (PRs #1–#21). Highlights: new shared `.sty` packages that retire duplicated machinery across the classes (`texlib-corepkg`, `texlib-problembank`, `texlib-itemfmt`, `texlib-pagestyle`, `texlib-thmenv`, `texlib-solutions`, `texlib-callouts`); the region-delimited bank format with a multiple-choice redesign and repeatable `{problems}`/`{mcproblems}` sections; a layered metadata engine with coursemeta-driven exam dates and course-wide instructor-contact fields; SyncTeX inverse search for the problem bank and the `schedule` class; friendly "requires LuaLaTeX" guards; inline `\solution`/`\answer`/`\pf` lead-ins and shared `{hint}`/`{readings}` callouts; an end-to-end example course; and a content-aware, parallelized smoke harness with a pinned visual-regression gate. The sections below group the work by development pass.

### Added (this pass)

- **Course-wide instructor-contact & scheduling defaults (`course-metadata.sty` v8.2).** The syllabus's instructor-contact and scheduling fields — `email`/`instructor-email`, `office`, `office-hours`, `organizer`, `class-time`/`class-time-alt`, `short-title`/`syllabus-title` — are promoted from per-document `syllabus` class options to shared `course-metadata.sty` keys, so a course can set them once in `coursemeta.tex` as defaults (a document's class options still override). The `syllabus` class now reads the shared `\GetEmail`/`\GetOffice`/… getters, and `\GetClassTimeFull` falls back to `lecture-days`+`lecture-times` when `class-time` is unset. `autoexam`'s `\GetExamDate` gains a parallel rule: `exam-number = Final` inherits coursemeta's `final-date` (as numbered exams inherit `exam<N>-date`).
- **Shared `{hint}` / `{readings}` callouts; wider `pset` theorem taxonomy.** `{hint}` (a yellow left-rule box) and `{readings}` (a bold "Readings." header + en-dash list) move out of `pset.cls` into a new shared `texlib-callouts.sty`, so `didactic` and `pset` share one implementation and **`didactic` gains both** (it previously had neither). `pset` also opts into the `conjecture`, `convention`, `procedure`, `challenge`, and `notation` theorem environments (already in the shared `texlib-thmenv` catalog), bringing its taxonomy in line with `didactic`.
- **Example course exercises the coursemeta-driven features.** `examples/Math181-Fall2026` now demonstrates, end to end, several features that previously shipped with no worked example: per-exam dates set once in `coursemeta.tex` feeding both the exam cover (matched by `exam-number`) and the syllabus `\examdatetable`; the instructor-contact fields set course-wide (v8.2), with `class-time` left unset so the title block derives it from `lecture-days`+`lecture-times`; and a shared `course-preamble.tex` auto-loaded for every document via the `preamble-file` key.
- **Inline worked-solution lead-ins on the problem-shaped environments.** The boxed `example`/`exercise`/`question`/`challenge` envs (and their unnumbered `*` twins) and the exam-class `exam*`/`ex*`/`ques*`/`prob*` statements now bind a small always-visible inline trio — `\solution`, `\answer` (alias `\ans`), and `\pf` — for writing a worked solution/answer/proof in line with the statement (italic label + `\bigskip`, matching didactic's `\answer`). Defined once in `texlib-thmenv.sty` and bound per-environment via `\AtBeginEnvironment` (scoped to the env's group, reverts at `\end`), so every class that declares these envs gets them automatically. The lead-ins are exposition — no build-flag guard — and the gated answer key stays the separate `{solution}`/`{partsolution}` box, which is untouched (verified hidden in default, shown in key/solutions). The originally-requested `\soln` and `\proof` spellings are intentionally **omitted** because they would shadow didactic's `{soln}` solution-box alias and `amsthm`'s `{proof}` environment respectively; both stay fully usable (including a `{proof}` environment nested *inside* a worked env), and `\pf` covers the proof lead-in.
- **Exam/quiz visual coverage + faster, fully-pinned CI.** Seed-pinned `exam`/`quiz` visual scenario packs (`tests/scenarios/exam`, `tests/scenarios/quiz`) bring the randomized assessment classes into the `visual.yml` regression gate — a fixed `\setexamseed` + single version makes them deterministic. `smoke_test.py` now builds modules and scenarios **in parallel** (each in its own temp dir), cutting a full local smoke from ~75s to ~15s. `tests.yml`'s real-toolchain job moves onto the **same pinned TeX Live container** as smoke/visual, so all CI shares one stable toolchain.
- **Visual-regression CI gate (`visual.yml`).** A non-required job diffs freshly rendered pages against `tests/visual_refs/` inside a pinned TeX Live container (`xu-cheng/texlive-action@f886de8`, the commit `v2` resolved to — `smoke.yml` is pinned to the same), running `--visual` + `--scenarios` on PRs and nightly. References are regenerated in that container via the workflow's `update_refs` dispatch (uploaded as an artifact to commit), so the environment-specific images stay valid; layout regressions now surface in CI instead of only in a local `--visual` run.
- **Coursemeta-driven exam dates.** New `exam1-date`..`exam5-date` keys in `course-metadata.sty`. `autoexam` uses `exam<N>-date` when its `exam-number` matches `N` (an explicit local `exam-date` class option still wins; with neither set the date shows the `\todo` placeholder). The new `syllabus` command `\examdatetable` renders a two-column `Exam | Date` table of whichever exam dates (plus `final-date`) are set, so a reschedule is a one-line edit shared by both classes. The M-D `final-date` (kept numeric for the schedule's date math) is rendered human-readable via `\MetaHumanMonthDay` in the table and on a Final exam's cover, matching the free-form `exam<N>-date` keys.
- **Exam point-total sanity check.** At `\begin{document}` `autoexam` sums the explicitly-annotated `\problem[pts]` points and emits a `\PackageWarning` when they don't match the declared total (`\meta{points=…}`, default 100; extra credit excluded). Bank problems whose points resolve at typeset time (no `[pts]` in the source) aren't summed, so an exam with no annotated points is skipped silently.
- **Region-delimited bank format + multiple-choice redesign.** Bank problems are now `\begin{problem}{id} <stem> [\begin{choices}…\end{choices}] [\begin{solution}…\end{solution}] \end{problem}` — the engine isolates the three regions instead of splitting on a bare `\solution` marker (the old marker is no longer supported). A `\begin{choices}` block makes the problem multiple choice: `\cchoice` flags the correct option (the instructor key auto-fills "Answer: X" from its post-shuffle position); `\fchoice[i]` forces an always-present option into slot `i` (negative = from the end, e.g. `\fchoice[-1]` for "None of the above"); and `\begin{choices}[choose=m]` presents a random `m` of the options per version. Per-version option selection/ordering now happens in the engine at typeset time (the old body-text choices shuffle was a no-op for bank-backed problems). All bank/template/example sources in the repo were migrated.
- **Repeatable, auto-numbered `{problems}` / new `{mcproblems}` sections.** Both are "Part N — Label" sections (label by type, overridable via the optional argument; the starred form `\begin{problems}*` suppresses the heading for docs with their own `\section*`s, e.g. review sheets) usable in any order/count in the body; question numbers and page numbers thread continuously across them (`texlibpartno` + `@texlib@qcarry`). The old single-use restriction is gone. `{mcproblems}` selects the multiple-choice layout: choices shifted left, a right-aligned "Answer:" line, and — in solution builds — the worked solution typeset **beside** the options (stem full width, choices left, solution right) to mimic student scratch work. `{problems}` keeps the free-response layout.
- **Uniform keys across `autoexam` and `quiz` (`texlib-solutions.sty`).** The green `{solution}`/`{partsolution}` box, the grading-rubric overlay (`\rubric`, `{commonerrors}`), the `\workbox` solution-suppress override, and the side-by-side multiple-choice key frame were extracted from `autoexam.cls` into a shared package loaded by both classes, so quizzes render multiple-choice keys identically to exams (no code duplication / drift).
- **`\shuffle` (renames `\shufflepages`).** `\shufflepages` is now a deprecated alias of `\shuffle`. With `\shuffle`, each version shuffles the problem order within every section **and** each multiple-choice problem's options (and applies `\begin{choices}[choose=m]` selection). WITHOUT `\shuffle` the output is deterministic — authored problem and choice order — so multiple-choice options no longer reorder by default; `\begin{choices}[fixed]` keeps a block in authored order even under `\shuffle`.
- **Section-aware page shuffle for multi-version exams (`\shufflepages`).** The autoexam version loop now reorders questions *within each `\section`/`\section*`* instead of Fisher-Yates over every top-level `\newpage` group. Multiple-Choice / Free-Response sections keep their order with headers fixed; questions permute only within their own section; per-page question counts are preserved and `\extracredit` is pinned last. This lets one source replace hand-maintained per-version files (`exam1vA/B/C.tex` → `exam1.tex` + `\versions{A,B,C}` + `\shufflepages`). `set_exam_seed` was hardened too (djb2 hash + Knuth multiplicative mix + seed-dependent RNG warm-up) so adjacent version letters A/B/C no longer yield correlated or identical shuffles.
- **`texlib_synctex.lua` — generic SyncTeX source-file redirect.** Extracted from the bank-specific path in `problem_engine.lua`. API: `texlib_synctex_setup()` / `texlib_synctex_stage{target_file, lines, id}` / `texlib_synctex_is_active()`. Stages a pending redirect; the registered `open_read_file` callback intercepts the next matching `\@@input`, writes a temp file padded to align source lines, and serves it through a real `io.open` handle (required for LuaTeX to emit the SyncTeX `{N`/`}N` file-tracking records). Both bank- and schedule-flavoured consumers now share this helper.
- **Per-directive source-line tagging in `schedule.lua`.** Each `L_*` directive (`L_topic`, `L_holiday`, `L_quiz`, `L_exam`, `L_finals_week`, `L_meta`, `L_skip_quiz`, …) records `tex.inputlineno` on the cells it touches via a new `tag_cell_source` helper. `render_grid` reads the per-cell tags to determine each row's "primary directive" line.
- **`<jobname>_schedule_grid.tex` + `<jobname>.schedmap` — schedule inverse-search infrastructure.** `render_grid` writes each calendar row into the grid file in week order (one line per week), and emits a sidecar `.schedmap` recording each `grid_line → user_source_line` mapping (the first contributing directive's line in `template.tex`).
- **Sublime builder rewrites `.synctex.gz` for the schedule class.** New `_rewrite_synctex_for_schedmap` step in `texlib_builder.py` reads the `.schedmap`, finds the grid-file `Input` records in the SyncTeX stream, repoints them to the user's source file, and remaps every typeset record's line component from `grid_line` to the source line. **Clicking a calendar cell in the PDF now opens `template.tex` at the line of the directive that produced that cell.** Inverse search works end-to-end in Sublime; command-line builds still produce a viable (if less polished) fallback where clicks land in the grid file at the corresponding line.

- **Per-document metadata as class options.** Every document class now accepts its metadata directly in the class option list — e.g. `\documentclass[exam-number=5, exam-date={May 2, 2026}]{autoexam}` — as an alternative to `\meta`/`\metasetup`. Values are read brace-aware from `\@raw@classoptionslist` (spaces and commas in values survive) and applied after `coursemeta.tex` loads, so document options override course defaults; non-metadata options still forward to the base class. Documents may keep using `\meta`/`\metasetup` for long or markup-bearing values.
- **Symmetric metadata setters; `\meta` is now a true alias.** Consolidation of `course-metadata.sty`'s setter API around the single canonical `\metasetup` key-value entry point. The getter auto-generator now mints a matching command-setter for every field, so each `\Get<Field>` has a symmetric `\Set<Field>{value}` (e.g. `\SetInstructor`, `\SetTerm`, `\SetCourseTitle`, `\SetBankPath`, … and every auto-vivified custom key) that routes through `\metasetup{<key>={value}}`; both halves are guarded so hand-rolled accessors like `\GetTerm` are never clobbered (the derived `\GetCourse`/`\GetTerm` get no setter). `\meta` was a parallel copy of `\metasetup`'s body; it is now an unconditional `\NewCommandCopy\meta\metasetup` placed after `\metasetup`, so the two can never drift (note: `doc`/`ltxdoc` define their own `\meta` — if either is loaded afterward, use `\metasetup`). New long-value content-setters let documents keep prose out of raw `\metasetup`: `\overview{…}` (didactic → `unit-overview`) and `\disclaimer{…}` (report-card → `rc-disclaimer`). The per-module templates and `examples/` documents use class options for scalars and these content-setters for prose; no document body calls raw `\meta`/`\metasetup` anymore (`coursemeta.tex` files still do, as intended).
- **Unified document-instructions mechanism (`texlib-instructions.sty`).** The four divergent instructions implementations across `quiz`, `autoexam`, `bingo`, and `pset` are now one shared package. A single `\TeXLibDeclareInstructions[<default-file>]{<prefix>}` call mints, per class, the inline `<prefix>-instructions` key, the expandable `\Get<Prefix>Instructions` getter, the `\If<Prefix>InstructionsFile`/`\If<Prefix>InstructionsInline` conditionals, and the coursemeta-relative file loader; `\TeXLibInstructions` / `\TeXLibInstructionsBox` / `\TeXLibInstructionsInlineOrDefault` render them with the shared **file > inline > default** policy (a user-set file controls its own layout; inline text and the default are boxed). The `<prefix>-instructions-file` keys live in `course-metadata.sty` so any class's instructions file can be set course-wide in `coursemeta.tex`. Public names (`\GetQuizInstructions`, `\IfQuizInstructionsFile`, …) are unchanged. **`autoexam` gains inline `exam-instructions` text and the If-conditionals; `pset` gains file support** (its default wording moved into `Problem Sets/pset-instructions.tex`, a real SyncTeX inverse-search target). Each class keeps its existing default file (`quiz-instructions.tex`, `autoexam-instructions.tex`, `bingo-instructions.tex`).
- **Cover page on the autoexam template.** `autoexam-template.tex` now calls `\maketitle`, emitting the standard exam cover (title, course, date, version circle, boxed instructions, name line) before the problem section.
- **Customizable syllabus title info-table (`\setsyllabusinfo`).** The contact-info table under the syllabus title is now fully author-controlled: `\setsyllabusinfo[columns=N]{ \syllabusentry{Label}{Value} … }` sets the rows, labels, and column count. The class ships the historical six entries as the default, so omitting `\setsyllabusinfo` reproduces today's 3×2 grid byte-for-byte (including the `mailto:` email link and the organizer/alt-class-time fallbacks). An entry whose value expands to empty is dropped and the rest reflow to fill the grid (no blank cells); if every value is empty the entire block — tabular, minipage, and both rules — is suppressed. Emptiness is tested with a `\protected@edef` expansion so the expandable `\Get…` accessors collapse to blank when unset while robust markup like `\href` is left intact rather than executed mid-test. The info-table row spacing keeps the original `\arraystretch` of 1.0.
- **Unified course-name format: "Math 181 Calculus I" (no colon), everywhere.** `\GetCourse` now composes `<Subject> <Number> <Title>` with plain spaces instead of the old `<Subject> <Number>: <Title>` colon form. This is the canonical convention — a **bare** `course-title` (`Calculus I`) with `course-subject`/`course-number` separate — so the one string serves cover titles, running headers, and the left footer uniformly. The shared `texlib-footer.sty` (`didactic`, `pset`, `report-card`, `bingo`, `syllabus`) and the exam-style footers of `autoexam`/`quiz` all use `\GetCourse`; the `syllabus` cover title switched from `\GetCourseTitle` to `\GetCourse` so it still reads the full name under the bare convention. The syllabi scenarios, the syllabus README tutorial, and the syllabus template were normalized to bare `course-title`.

### Limitations (schedule SyncTeX)

- **Multi-week clustering under one source line.** Weeks without an explicit directive inherit the most recent directive's line via fallback propagation, so several consecutive weeks may share one attribution (e.g. all weeks between two `\holiday` calls map to the earlier one). Acceptable trade-off; finer per-cell attribution can come later.
- **Single-file assumption.** If the schedule body is `\input`-ed from a separate file rather than written inline in the main `.tex`, the source-line recording still works but the schedmap maps to lines in the main job file, not the included one. Multi-file support is a follow-up.

### Fixed (this pass)

- **`\scorepage` now finds bracketless `\problem{…}` calls.** `prescan_problems` matched only the two-optional-arg spelling `\problem[pts][stretch]{…}`, so the score-summary page came up empty for the documented, common usage. Replaced the regex with a forward scanner that tolerates 0/1/2 optional args plus a trailing `[fix]` (unit-tested over every spelling).
- **Biber-skip cache no longer re-runs needlessly.** `texlib_builder.py` records the biber-inputs fingerprint in `_postprocess` (after the final engine pass settles the `.bcf`) instead of mid-build right after biber — recording early captured a `.bcf` the post-biber pass then rewrote, forcing a spurious biber run next build. Verified by the real-toolchain integration test (3-pass build → cache hit on rebuild). The fingerprint also now folds in the biber binary version.
- **`build_versions.py` scratch cleanup** is delimiter-anchored (`<job>.` / `<job>_`) so version A never sweeps version AB's files (or a real `exam_Answers.pdf`); `merge_pdfs` releases reader handles (no Windows sharing-violation on the post-merge delete); a missing engine reports a clear PATH message.
- **`build_versions.py` now resolves the shared root `.sty`/`.lua` files itself**, so it builds real autoexam documents standalone instead of failing with `File 'texlib-assessment.sty' not found` unless the caller's shell already exported a suitable `TEXINPUTS`. It sets `TEXINPUTS` per build to a **relative** path up from the document to the repo root — relative so it stays comma-free even when the repo lives under a comma path (e.g. a OneDrive `…University of Nevada, Reno…` folder), which `kpathsea` silently refuses to search — with the absolute root and the default texmf trees appended. The in-document `\versions{...}` loop was a red herring: `autoexam_run_versions()` already honours `\def\Version{X}` and emits a single version per build. A gated real-toolchain test (`test_build_versions.py::real_build_check`, lualatex-guarded, run in CI's integration job) now builds a genuine 2-version autoexam and asserts two distinct single-version PDFs — coverage the fake-engine suite could not provide.
- **Builder hygiene:** `SetFileAttributesW` replaces `os.system('attrib +h')` (no shell-quoting hazard / console flash); explicit aux directories are created; a `.spl` split signal stranded in the aux dir now warns instead of silently skipping the split. `build_versions.py` and the Sublime builder share one engine-command assembly so they can't drift.
- **`smoke_test.py`:** robust ImageMagick metric parsing, `errors="replace"` consistency, and the cwd-copy block deduped onto `_copy_shared_into`.
- **`\extracredit` now labels "Problem N." consistently.** It reuses `\questionlabel` instead of emitting a bare "N.", so extra-credit questions match the others (fixes both `autoexam` and `quiz`, which share `texlib-itemfmt.sty`).
- **Module templates renamed to unique jobnames** (`autoexam-template.tex`, `schedule-template.tex`, …). Every module previously shared the jobname `template`, so under a recursive `TEXINPUTS` a build could resolve `template.tex` to a *different* module's file (e.g. an exam build pulling in the schedule template, erroring on `lecture-days`). Unique names eliminate the collision for every build method; `smoke_test.py` and the builders adapt automatically (the jobname derives from the filename).
- **Class-option values with commas no longer emit a spurious "unused global option" warning.** The kernel's option parser splits a braced value like `{May 2, 2026}` at its inner comma into a stray fragment; each class now discards those leftovers (the real value is read brace-aware from `\@raw@classoptionslist`).

### Tooling

- **`build_versions.py` is documented in the top-level README** (it previously appeared only in `Sublime/README.md`).

### Added

- **Visual scenario packs (`smoke_test.py --scenarios`).** A tiered visual-test
  layer on top of the per-module suite: each scenario under
  `tests/scenarios/<area>/<name>/` is a self-contained template (metadata inline
  via `\metasetup`) exercising one configuration, built and pixel-diffed against
  `tests/visual_refs/<area>__<name>-*.png`. Tiers via an optional `tags` file
  (`core` runs by default, `full` only with `--full`); `--scenarios [AREA...]`
  filters by area, `--update-refs` regenerates. Ships packs for **Schedule**
  (`landscape-mwf`, `portrait`, `month-pages`, `summer-intensive`,
  `mid-week-start`, `recitations`, `no-quiz`), **Report Cards** (`standard`,
  `multi-student`), and **Syllabi** (`standard`, `long`) — covering orientation,
  month-pages, a 5-day intensive, partial weeks, recitation columns, a quiz-free
  grid, multi-student report cards, and multi-page syllabi. Local-only, like all
  visual checks (references are environment-specific).
- **`smoke_test.py` now verifies rendered content, not just build success.**
  After each successful build it (1) extracts the PDF text with `pdftotext` and
  asserts per-module expected substrings are present (`EXPECT_TEXT`), and (2)
  checks that key generated artifacts are non-empty (`EXPECT_ARTIFACT_NONEMPTY`
  — e.g. the schedule's `*_schedule_grid.tex`). This catches the "compiles green
  but renders blank/garbled" class a build-only check misses — the empty
  schedule grid is now a hard failure. Opt-in `--visual` pixel-diffs each page
  of the deterministic modules (`VISUAL_MODULES`: Schedule, Report Cards,
  Syllabi, Notes) against committed references in `tests/visual_refs/`
  (`--update-refs` to regenerate), catching layout regressions like the
  row-stub that text checks can't see. New flags: `--no-content`, `--visual`,
  `--update-refs`, `--dump-text`. Every external-tool check (poppler /
  ImageMagick) soft-skips when its tool is absent, so a bare TeX install still
  runs build-only. CI (`smoke.yml`) installs `poppler-utils` so content checks
  run on every push; visual regression stays a local aid (its references are
  rendering-environment-specific). Builds now run multiple passes — re-running
  while the `.log` requests it (latexmk-style) — so `\pageref{LastPage}` and
  other cross-references resolve in the rendered output ("1 of 2" rather than
  the one-shot "1 of ??").
- **`recitation-days` meta key on the `schedule` class.** Now registered in the
  `meta` family (mirroring `quiz-days`: a `\clist_gset` store + an expandable
  `\GetRecitationDays`), so `\meta{recitation-days = R}` adds a capacity-0
  recitation column. Previously `\GetRecitationDays` was an empty
  `\providecommand` with no key to set it, despite the README documenting one —
  `\meta{recitation-days=...}` errored with "unknown key".
- **`month-pages` meta key on the `schedule` class.** `\meta{month-pages = true}` typesets each calendar month as its own table on its own page (`\newpage` between months) instead of one continuous term-long table. A week straddling a month boundary is repeated — at the foot of the earlier month and the head of the next — so every month shows complete weeks, wall-calendar style; week numbers stay continuous across the term. Default (`false`/omitted) is unchanged. Implemented as a page-group partition in `render_grid` (one group = whole term by default, one group per month when enabled), with the table header/lastfoot boilerplate re-emitted per group.
- **Per-call variable overrides on `\problem`.** Inside `\begin{problems}…\end{problems}`, `\problem{id}` accepts a trailing optional argument that pins random variables to specific values for that one instance: `\problem{quadratic}[a=1, b=2, c=3]` solves `x²+2x+3` instead of a freshly-sampled quadratic. Partial fixes work too — `\problem{quadratic}[a=1]` leaves `b` and `c` random. The engine adds a `fixed[]` table that `set_var`/`set_rng`/`calc_var`/`pick_*` consult before writing, so a bank entry's own randomisation calls become no-ops on locked names. `push_scope`/`pop_scope` save and restore the table around each problem, so the override is local. `\importproblem` was upgraded to use the same lock semantics.
- **`texlib-problembank.sty`** — single source of truth for the shared problem-bank LaTeX glue: engine loader, `\setvar`/`\setrng`/`\calcvar`/`\get`, the four `\pick*` commands, `\getlist`/`\geti`/`\foreachpick`, the `\begin{problem}` environment, `\getproblem` (+ `\useproblem`/`\reqproblem`), `\ppart`, `\@problem@item`, `\loadbank`, `\importproblem`, and `\providecommand` defaults for `\workbox`/`\autoexam@problem@sep`. Required by `autoexam.cls` and `quiz.cls`; collapses ~120 lines of duplicated code per class to a single `\RequirePackage`.
- **`texlib-corepkg.sty`** — universal package bundle: fontenc/lmodern/geometry, expl3/xparse/ifthen/etoolbox, xcolor, the amsmath family, `texlib-mathutils`, graphicx, tikz/pgfplots + standard libraries, and hyperref with the canonical `\hypersetup` used across every TeXLib class. `basic-utilities.sty` now `\RequirePackage`s this and adds its own extras (siunitx, caption, tasks). `autoexam.cls`/`quiz.cls` load it directly; `didactic.cls`/`pset.cls`/`report-card.cls` inherit it transitively via basic-utilities. Each of the heavier classes shrank by 8–11 lines.
- **`texlib-itemfmt.sty`** — `\encircle` (the circled-token decoration) and `\extracredit` (extra-credit `\question` variant), previously duplicated across `autoexam.cls` and `quiz.cls`. `\extracredit` is now available to autoexam too.
- **`texlib-pagestyle.sty`** — `\SetTeXLibExamRules` bundles `\pagestyle{headandfoot}` + `\firstpagefootrule` + `\runningheadrule` + `\runningfootrule`. Sibling to `texlib-footer.sty` (which serves the fancyhdr-based classes the same way).
- **`texlib-thmenv.sty`** — the union of `\newtheorem*` declarations from `autoexam.cls` (3) and `quiz.cls` (14): `thm*`, `defn*`, `cor*`, `prop*`, `lem*`, `conj*`, `ques*`, `prob*`, `exam*`, `ex*` (legacy short alias), `notn*`, plus the remark-style `rmk*`/`recall*`/`case*`/`desiderata*`. Both classes inherit the full set.
- **Shared `\the*` aliases in `course-metadata.sty`.** `\theCourseSubject`, `\theCourseNumber`, `\theCourseTitle`, `\theCourseSection`, `\theCourseRoom`, `\theCourse`, `\theInstructor`, `\theInstitution`, `\theSchool`, `\theSeason`, `\theYear`, `\theTerm` are all `\providecommand`s here now, so no class needs to declare them and there's no risk of a `\newcommand` clash if a future metadata key reuses one of those names. Class-specific aliases (`\theExamNumber`, `\theQuizNumber`, …) stay in their respective classes.
- **`tests/fixtures/Exams/fix-test.tex` + `fix-bank.tex`** — exercises the new `\problem[fix]` syntax. Registered as a smoke-test entry so the feature is covered on every CI run.
- **`smoke_test.py` now collects `.cls` files from module subdirectories** when assembling each build's temp dir, so test entries under `tests/fixtures/<Module>/` can use a sibling module's class.

### Changed

- **Test assets consolidated under `tests/`.** The top-level `Test/` directory is gone — its feature fixtures moved to `tests/fixtures/Exams/` and `tests/fixtures/Metadata/` (joining `tests/scenarios/` and `tests/visual_refs/`), removing the confusing `Test/` vs `tests/` case clash and the empty per-module scaffolding dirs. `MODULES`/`EXPECT_TEXT` in `smoke_test.py` were repointed accordingly; the fixtures still build on every push.
- **`examples/Math181-Fall2026` expanded into a full course folder and wired into CI.** Added `syllabus.tex`, `schedule.tex`, and a multi-version `exam-01.tex` + `bank.tex` (`\versions{A,B,C}` + `\shufflepages`) alongside the existing lecture and quiz — all five documents share one `coursemeta.tex` and are now registered as build-only smoke fixtures, so the documented end-to-end workflow can no longer silently rot when a class changes. `smoke_test.py` gained a `CLASS_HOME_MODULE` map (+ `detect_class`): a build whose source lives outside its document class's home module (e.g. an `examples/` `{quiz}`/`{schedule}` doc) now gets that module's default includes (`quiz-instructions.tex`, the schedule `.lua` helpers) copied into the build dir — the comma-path-safe way, since the recursive `TEXINPUTS` fallback can't reach them under a comma-bearing root.
- **The `schedule` environment no longer emits the title banner itself.** `\maketitle`/`\scheduletitle` must now be called explicitly in the document body (canonically right after `\begin{document}`, before `\begin{schedule}`), matching every other TeXLib class. This lets a schedule run title-less (e.g. when the banner lives elsewhere) by simply omitting the call. Existing schedule documents need one added `\maketitle` line; the canonical `Schedule/template.tex` and the README tutorial were updated accordingly.
- **`autoexam_engine.lua` → `problem_engine.lua`.** The file is shared between `autoexam` and `quiz`; the old name implied otherwise.
- **Lua engine function names: the shared ones gained a `pbank_*` prefix.** `pbank_problem_item`, `pbank_apply_fix`, `pbank_set_bankfile`, `pbank_inject_part`, `pbank_first_on_page`, `pbank_part_*`, `pbank_stretch_list`, `pbank_pending_*`, and the new `pbank_suppress_redirect` flag. Autoexam-specific functions kept their `autoexam_*` prefix (`autoexam_run_versions`, `autoexam_versions`, `autoexam_shuffle_pages`, `autoexam_write_srcmap`, `autoexam_read_body`, `autoexam_scorepage`, `autoexam_gradingrow`) — they would only ever be called by autoexam.cls.
- **`\loadbank` is now defined once in `texlib-problembank.sty`.** It activates the SyncTeX bank-file redirect via `pbank_set_bankfile()` so inverse search from the PDF lands in the bank source file (previously: only quizzes called this; autoexam ran with the redirect dormant to avoid a multi-version input-stack overflow).
- **The bank SyncTeX redirect now writes ONE reused scratch file per job** (`<jobname>_synctex.tex`) instead of one `<jobname>_synctex_<id>.tex` per problem. SyncTeX records the bank path, never the scratch file, and redirects are served strictly sequentially (each `\@@input` read to EOF and closed before the next is staged), so a single overwritten file is safe and course folders no longer accumulate one orphan `.tex` per problem.
- **Inline-defined problems now get inverse search into the document.** A `\begin{problem}{id}...\end{problem}` written directly in an exam/quiz with no `\loadbank` is attributed (via `status.filename`) to the file it lives in, so double-clicking it in the PDF jumps to its `\begin{problem}` block in that source — line-accurate, through the same single reused scratch file, no per-problem `_prob_` temp. Works in single- and multi-version builds for problems defined in the preamble or (single-version) body; problems in a multi-version body-replay file still use the per-problem fallback. `\loadbank` now restores the previous bank context after `\input` (stack-based, nesting-safe) so a `\begin{problem}` placed *after* a `\loadbank` is attributed to the document, not the stale bank file.
- **Quiz default instructions now support SyncTeX inverse search.** The boxed default wording moved out of `quiz.cls` into a real `Quizzes/quiz-instructions.tex` that the class `\input`s (boxed) when a quiz sets neither `quiz-instructions-file` nor an inline `quiz-instructions` — so double-clicking the instructions in the PDF jumps to that source, mirroring autoexam's `autoexam-instructions.tex`. Edit `quiz-instructions.tex` to change the default for every quiz. (Per-quiz overrides are unchanged: `quiz-instructions-file=` is unboxed/full-control; `quiz-instructions={…}` is inline.)
- **`quiz-instructions-file` can now be set course-wide in `coursemeta.tex`.** It's now a course-metadata key (defined in `course-metadata.sty` alongside `bank-path`), so `\metasetup{ quiz-instructions-file = my-quiz-instructions }` in `coursemeta.tex` points every quiz in the course at one local instructions file — resolved relative to the coursemeta directory (`\GetCourseMetaDir`), so it's found from any quiz folder regardless of depth. Resolution mirrors `bank-path`: tried as-is first (per-quiz, document-relative), then coursemeta-relative. Still overridable per quiz via `\meta{ quiz-instructions-file = … }`, and unset → the shared default `quiz-instructions.tex`. Defining the key in `course-metadata.sty` rather than `quiz.cls` is deliberate: `coursemeta.tex` is read before the class body, so a quiz-only key would be missed (and would clash with the metadata engine's unknown-key handler). Exams and other classes that load `coursemeta.tex` simply ignore the key. Covered by a new smoke-test scenario (`tests/scenarios/quiz/coursemeta-instructions/`).
- **Smoke-test scenarios can now make text assertions (`expect-text`).** A scenario that ships an `expect-text` file (PDF substrings, one per line) asserts rendered content directly and — when it carries no reference PNGs — skips the pixel diff, so a feature about *which text renders* (not layout) needs no committed image ref. Scenarios may also ship their own `coursemeta.tex` to exercise course-metadata keys. First user: the `quiz/coursemeta-instructions` pack.
- **Builds now leave a single inverse-search file: `<base>.synctex`.** The Sublime builder's post-process (`_finalize_synctex`) decompresses lualatex's `<base>.synctex.gz` to a plain `<base>.synctex` and deletes the `.gz`; because a viewer reads an uncompressed `.synctex` directly, SumatraPDF no longer spawns its `<base>.synctex.gz.sum.synctex` decompression cache. The build-time SyncTeX scratch `<base>_synctex.tex` (and any legacy per-problem `<base>_synctex_<id>.tex`) is removed too. Net: one hidden `.synctex` per document instead of up to three files. The schedule `.schedmap` → SyncTeX rewrite is unaffected — it runs on the `.gz` before decompression. (Raw command-line builds outside the Sublime builder still produce the `.gz` + scratch; only the builder finalizes.)
- **Multi-version exams now use the bank redirect too.** `autoexam_run_versions` no longer sets `pbank_suppress_redirect=true`. The flag existed to dodge a LuaTeX input-stack overflow when the version loop re-inputs every problem, but the `texlib_synctex.lua` helper closes each `\@@input` at EOF so the inputs pop and stack depth never accumulates (verified: a 3-version exam — 36 bank inputs — builds cleanly even with `max_in_open` forced to 20). Result: multi-version inverse search lands in the bank (not per-problem `_prob_` temp files), and these builds also produce just the single reused scratch file. The flag is retained as an explicit per-call override.

### Removed

- **`\newproblem` and `\dupproblem` are gone — define problems with the `\begin{problem}` environment.** The environment does everything the commands did (define in a bank file, the preamble, or the body) plus supports SyncTeX inverse search, so there's now one canonical way to author a problem. No live document used the commands. Migration is mechanical: `\newproblem{id}{meta}{body}[ans]` → `\begin{problem}{id}[meta]` *body* `\solution` *ans* `\end{problem}`. The dead `define_problem()` Lua backend was removed too (`define_problem_from_env()` remains).

### Fixed

- **`texlib-problembank` no longer forces every loading document onto LuaLaTeX.**
  Its load-time engine loader ran `\directlua` unconditionally, so any
  non-LuaTeX (pdflatex) class that `\RequirePackage`s it — e.g. `didactic`,
  which auto-loads it so lecture notes can optionally `\getproblem` — died at
  load with "Undefined control sequence `\directlua`". The loader is now guarded
  by `\ifdefined\directlua`: under LuaLaTeX it loads as before; under any other
  engine the load is skipped and the bank macros route through an internal
  `\pbank@lua` bridge that raises a clear "Problem-bank features require
  LuaLaTeX" error — but only if a bank command is actually used, so notes/handout
  documents that merely load the package still compile under pdflatex. The
  `\directlua` primitive itself is left untouched (not shadowed), so other
  packages' `\ifdefined\directlua` engine probes still work.
- **Schedule grid no longer leaves a vertical-rule stub below the last row.** The table's bottom edge used to show a short fragment of the `WEEK`/day column rules hanging beneath the final week — longtable was synthesising a phantom trailing row from the non-empty `\endlastfoot` (`\noalign{\vskip -12pt}\hline`). `render_grid` now ends every row, including the last, with `\tabularnewline \hline` and uses an empty `\endlastfoot`, so the last row's own rule is the clean bottom edge. (The same fix applies to each month's table in `month-pages` mode.)
- **SyncTeX bank-file redirect no longer fires "missing \item" errors for problems past line ~1000.** The redirect path pads its temp file with blank lines so the served content lines up with the bank's true source lines (for accurate inverse-search attribution). Each blank line was tokenising — under the default `\endlinechar=13` — to a `\par` token; exam.cls's `\trivlist` starts complaining once roughly 1000 `\par`s have stacked inside a `\question` item, breaking single-version exams and quizzes whenever a problem lived past line ~1000 of the bank. `typeset_problem` now brackets the padding region with `\endlinechar=-1\relax` on line 1 and `\endlinechar=13\relax` on `sm.line-1`, so the blank lines emit zero tokens (no `\par`) and only one harmless `\par` fires right before the real content begins. SyncTeX line attribution is preserved — clicks still land on the correct bank line.
- **`\importproblem` overrides are now actually locked.** Previously its overrides were set via direct `set_var` calls, which the imported file's own `\setrng` could clobber. It now routes through `pbank_apply_fix` and gets the same `fixed[]`-table semantics as `\problem[a=1,b=2]`.

### Cleanup

- Stripped duplicate `\RequirePackage` lines (`fontenc`, `lmodern`, `geometry`, `xparse`, `expl3`, `etoolbox`, the amsmath family, `graphicx`, `tikz`/`pgfplots`, `hyperref` + `\hypersetup`) from `didactic.cls`, `pset.cls`, and `report-card.cls` — all now come through `basic-utilities` → `texlib-corepkg`.
- Removed stray build artifacts (`Notes/template.aux`/`.log`/`.out`/`.toc`, `Problem Sets/template.pdf`/`.synctex.gz`) that had escaped `.gitignore`.

## [0.1.1] — 2026-05-23

Patch release: aux-directory routing for the Sublime builder + theorem-environment polish across the document classes.

### Added

- **Starred (unnumbered) theorem environments in `didactic` and `pset`.** Every theorem-family environment gets a `*` twin (`theorem*`, `lemma*`, `definition*`, `proposition*`, `corollary*`, etc.) plus, in didactic, the short-alias starred forms (`defn*`, `conv*`, `ques*`, `exer*`, `exam*`, `notn*`, `chal*`). Same tcolorbox styling as the numbered versions; consume no counter. Use for one-off results you don't want to clutter the numbering with.
- **Context-sensitive top-level `enumerate` labels in `didactic`.** Inside bold-titled theorem/definition environments, top-level enumerate items render as bold roman (`i.`, `ii.`, `iii.`); everywhere else (body text, remark/question/recall boxes), they render as italic roman. Implemented via `\AtBeginEnvironment` raising a boolean that's read at label-typesetting time, so a bare `\begin{enumerate}` adapts to its surroundings with no per-list configuration.
- **Bold roman top-level `enumerate` labels in `pset` and `autoexam`.** Matches didactic's bold-roman-in-theorem-environment look, applied unconditionally since neither class has a mixed-context need. `\ref` to enumerate items prints `i`, `ii`, ... consistent with the visible label.
- **`didactic` auto-sets the section counter to `\GetUnitNumber` in `\maketitle`.** Subsections now render as `N.1`, `N.2`, ...  and section-numbered theorems pick up the unit prefix without the per-file `\setcounter{section}{...}` boilerplate. Guarded against documents that omit the unit-number metadata key.

### Fixed

- **`Sublime/texlib_builder.py` now honors the LaTeXTools `aux_directory` setting** (the template ships with `"<<temp>>"`, which was previously ignored). The builder routes the engine via `-output-directory` to a stable per-document temp dir under `%TEMP%\texlib-aux\<hash>\`, then copies the PDF, `.synctex.gz`, and any `.spl` signal back next to the source. Net effect: `.aux/.log/.out/.toc/.bcf/.bbl/.fls/.fdb_latexmk` stop accumulating in source directories and OneDrive doesn't see them as changes on every Ctrl+B. biber invocations now use `--input-directory` / `--output-directory` so biblatex cross-references still resolve when aux routing is active. Set `aux_directory` to `""` or `"<<root>>"` in `LaTeXTools.sublime-settings` to opt out and restore the old in-source behavior.

## [0.1.0] — 2026-05-22

Initial public-on-GitHub release. Snapshot of TeXLib after the documentation pass and CI wiring.

### Added

- **Core packages.** `basic-utilities.sty`, `course-metadata.sty` (v8.1 layered metadata engine), `texlib-build.sty` (unified build flags), `texlib-footer.sty`, `texlib-mathutils.sty`, `texlib-theorems.sty`. `quiver.sty` vendored from https://q.uiver.app.
- **Document-class modules.** `bingo`, `autoexam` and `quiz` (which share `problem_engine.lua` for problem-bank randomisation), `didactic` (lecture notes), `pset` (problem sets), `report-card`, `schedule` (with `date.lua` / `calendar.lua` / `schedule.lua`), `syllabus`. Each module ships with a `.cls`, a `template.tex`, and a `README.md`.
- **Smoke-test harness.** [`smoke_test.py`](smoke_test.py) builds every module's `template.tex` and reports pass/fail. Supports `--modes all` to also build with `\StudentMode`, `\ShowKey`, `\ShowSolutions`.
- **Sublime Text integration.** Custom builder `texlib_builder.py` plus build system, command-palette entries, and LaTeXTools settings. See [`Sublime/README.md`](Sublime/README.md).
- **GitHub Actions CI.** `.github/workflows/smoke.yml` runs `smoke_test.py` on every push and PR inside a TeX Live full container; uploads `.log` files as artifacts on failure.
- **Quickstart documentation.** New per-machine and per-course setup walkthroughs in the README, plus [`coursemeta.example.tex`](coursemeta.example.tex) as a copy-paste starting point.
- **MIT license** (with a carve-out noting `quiver.sty` is third-party).

### Notes

- `course-metadata_old.sty` (v7) was archived on the `archive/old-metadata` branch before deletion. Recoverable from there if ever needed.
- A handful of pre-class-consolidation prototypes (`Bingo/bingo.tex`, `Bingo/bingo_og.tex`, `Bingo/Math 181 Su25 *.tex`) and dev-test files (`Notes/test_aliases.*`, `Notes/test_conv_fix.*`, `Notes/test_labeledsection.*`) were deleted from disk before the first commit, so they have no history in this repo.

[Unreleased]: https://github.com/landonfox00/TeXLib/compare/v0.9.0...HEAD
[0.9.0]: https://github.com/landonfox00/TeXLib/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/landonfox00/TeXLib/compare/v0.7.4...v0.8.0
[0.7.4]: https://github.com/landonfox00/TeXLib/compare/v0.7.3...v0.7.4
[0.7.3]: https://github.com/landonfox00/TeXLib/compare/v0.7.2...v0.7.3
[0.7.2]: https://github.com/landonfox00/TeXLib/compare/v0.7.1...v0.7.2
[0.7.1]: https://github.com/landonfox00/TeXLib/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/landonfox00/TeXLib/compare/v0.5.0...v0.7.0
[0.5.0]: https://github.com/landonfox00/TeXLib/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/landonfox00/TeXLib/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/landonfox00/TeXLib/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/landonfox00/TeXLib/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/landonfox00/TeXLib/releases/tag/v0.1.1
[0.1.0]: https://github.com/landonfox00/TeXLib/releases/tag/v0.1.0
