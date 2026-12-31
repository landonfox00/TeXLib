# `autoexam` — UNR free-response exams

The largest TeXLib class. Builds randomized, multi-version exams from a problem bank, with synchronized answer keys, optional rubrics, and per-problem inline-Lua randomization. Handles single-version edits (typeset only version A, via `\def\Version{A}`) and full multi-version builds (A, B, C, …) collated into one PDF — which the Sublime builder then automatically slices into one PDF per version (and per solutions-state).

## What it gives you

- A `\versions{A, B, C}` declaration (or `\examversions{...}`) that
	drives everything else.
- A problem-bank workflow: `\loadbank{...}`, the `problem` environment
	(`\begin{problem}{id} ... \end{problem}`) for defining problems, and
	`\getproblem{key=val}` / `\problem{id}` for retrieving them.
- Per-version randomization built on a Lua engine: `\setrng`,
	`\calcvar`, `\picklist`, `\pickrange`, `\foreachpick`, with
	`\get`/`\geti`/`\getlist` for retrieval.
- A `solution`/`partsolution` environment pair that renders only when
	building the key — it gates on `\ifsolutions`, which `\ifkey`
	(`\ShowKey`/`\keys`) now implies for this class.
- Smart-columns environment (`problems`) that groups problems into
	TWO-column or FULL-width layouts based on per-problem hints.
- Grading rubrics and common-errors lists, printed with the solutions
	they annotate, and a scorepage option for the final.
- A printable title page assembled from `coursemeta.tex` plus a
	`\examsetup{number=…, date=…, ps=…}` preamble call.

This README is a quick orientation; the class is heavily commented
inline (1,089 lines) and that commentary is the authoritative reference
for edge cases.

---

## Tutorial: a five-minute exam

Using a bank file `bank.tex` and a `coursemeta.tex` one level up:

```latex
\documentclass{autoexam}

\examversions{A, B, C}

\examsetup{
	number = 5,
	date   = May 2, 2026,
	ps     = {Good luck!},
}

\loadbank{problem-bank.tex}

\begin{document}

\begin{problems}
	\problem{topic=quad, diff=easy}
	\problem{topic=ratineq}
	\problem{topic=graph}
\end{problems}

\end{document}
```

Then build:

```sh
# Single-version edit pass
lualatex \def\Version{A}\input{exam5.tex}

# Full multi-version build (the Sublime builder also slices exam5_A.pdf,
# exam5_B.pdf, ... out of the combined PDF automatically)
lualatex exam5.tex
```

For the answer key, redefine `\ShowKey` (or call `\keys` in source)
and recompile. This builds the instructor **key copies only** (no blank
student copy) — each problem interleaved with its solution, and one key
per version in a multi-version exam. Add `\def\ShowRubric{}` to print
each solution's grading rubric under its answer; that build also emits
the blank student copies. To build the blank student copies **and**
the keys together (the fuller production build the Sublime builder then
slices apart), use `\def\ShowSolutions{}` instead.

---

## Reference (high-level)

Refer to the inline comments in `autoexam.cls` for argument-level
details; the class has well-documented comments and is the source of
truth for behavior.

### Document class

`\documentclass[options]{autoexam}`
Options pass through to `exam.cls`. Default base size is 11pt.

### Versions

`\examversions{A, B, C, ...}` (or short alias `\versions{...}`)
Declare the versions. In standalone mode (no `\Version` defined), the
class loops over all versions in one compilation. In builder mode
(`\def\Version{A}` passed externally), only the named version is built.

`\theExamVersion`
The version label of the copy being typeset. A document that declares no
versions gets `A`, the label that seeds the engine and the one `\byversion`
and `\vercase` select. `quiz.cls` does not define the macro.

`\IfExamVersioned{versioned}{unversioned}`
Takes the first branch in a document that calls `\versions` and the second in
one that does not. Expandable. `quiz`, `didactic` and `bank` define it as well
and always take the second branch, so a problem in a shared bank can call it
whichever class draws it.

A macro that selects content by version label has to ask before it compares.
`\theExamVersion` alone is wrong in two places. An exam with no `\versions` (a
final, a review sheet) reports `A`; when the bank's labels are anything else
(section numbers, say) a selector comparing against it prints nothing, with
exit code 0 and no warning. A quiz raises `Undefined control sequence`. Name
the branch a document with no versions prints:

```latex
\ExplSyntaxOn
\NewDocumentCommand{\onver}{ m m }{
	\IfExamVersioned
		{ \str_if_eq:eeT { #1 } { \theExamVersion } { #2 } }
		{ \str_if_eq:nnT { #1 } { 1301 } { #2 } }
}
\ExplSyntaxOff
```

Under `\versions{1301, 1302}`, `\onver{1302}{...}` prints on version 1302
only. A document with no versions prints the `1301` branch.

### Per-exam metadata via `\meta`

Use `\meta{exam-number=…, exam-date=…, exam-postscript=…}` in the
preamble. The legacy `\examsetup{...}` command still works as a
backward-compat alias (it forwards to `\meta` internally).

| Canonical key            | Legacy bare key       | Effect                                       |
|--------------------------|-----------------------|----------------------------------------------|
| `exam-number`            | `number`              | Stored as `\theExamNumber`                   |
| `exam-title`             | `title`               | The title on the cover, in the running header and on the overview handout, as `\GetExamTitle`. Default "Exam <number>", or "Final Exam" when `exam-number` is `final` in any case |
| `exam-date`              | `date`                | Stored as `\theExamDate`                     |
| `exam-postscript`        | `ps`                  | Postscript shown on the title page           |
| `points`                 | —                     | Declared point total (default 100); the point-total check warns on mismatch |
| `exam-instructions`      | —                     | Inline instructions text (boxed); overrides the default file |
| `exam-instructions-file` | `instructions-file`   | Filename (no `.tex`) for instructions, `\input` unboxed and overriding inline; default file `autoexam-instructions`. Settable course-wide in `coursemeta.tex`. |

**Exam date from coursemeta.** If `exam-date` is not set on the document, `autoexam` falls back to the coursemeta `exam<N>-date` key whose number matches `exam-number` (for example, `exam-number=3` → `exam3-date`), and a final (`exam-number=Final`, any case) falls back to `final-date`. An explicit local `exam-date` always wins; with neither, the date shows the `\todo` placeholder. Set `exam1-date`..`exam5-date` (and `final-date`) once in `coursemeta.tex` to share them with the syllabus `\examdatetable` — a reschedule is then one edit.

**Point-total check.** At `\begin{document}`, `autoexam` sums the
explicitly-annotated `\problem[pts]` points and warns if they don't match
`points` (default `100`; set `\meta{points=…}` to change). Extra credit
(`\extracredit`) is excluded. Bank problems whose points resolve from the bank
at typeset time (no `[pts]` in the source) can't be seen by the source scan, so
an all-bank exam (source sum 0) is skipped — annotate `\problem[pts]{…}` to
bring a problem into the tally.

Plus all `course-metadata` keys (`course-title`, `course-section`,
`institution`, `term`, …) — set them in `coursemeta.tex` once and
never again.

`show-section = false` keeps a set `course-section` off the cover. Give it as
a class option for one exam (a common final written for every section) or in
`coursemeta.tex` for a whole course. Quizzes and the other classes that print
the section honour it too.

### Build flags (TeXLib unified CLI)

`\ifsolutions`, `\ifkey`, `\if@autoexam@rubric`, `\if@autoexam@versioned`.

Compile-time toggles: `\ShowSolutions`, `\ShowKey`, `\ShowRubric`,
`\Version{A}`. Source toggles: `\solutions`, `\keys`, `\rubrics`.

Two answer-revealing builds, distinguished by *which* copies they emit:

- `\ShowKey` / `\keys` (build mode `solutions`) → **key copies only**
	(`AutoExamSolMode=only`): the answer-bearing copy of each version, with
	`\ifsolutions` on. An exam's answer key IS its worked copy, so `\ifkey`
	implies `\ifsolutions`. The cover reads "Solutions".
- `\ShowSolutions` / `\solutions` (build mode `instructor`, which also defines
	`\InstructorMode` and `\ShowRubric`) → **dual** (`AutoExamSolMode=dual`):
	the blank student copies *and* the answer copies, collated for the builder
	to slice. The cover reads "Instructor Version".

The cover word is keyed on `\ifinstructor`, not `\ifkey`: after the 0.8.0
rename the student-facing key is the `solutions` build, so labelling it
"Answer Key" while the instructor copy said "Solutions" had the two backwards.

`\ShowRubric` / `\rubrics` prints the grading rubrics and common-error lists
with the solutions they annotate, so they show only in a copy that shows
solutions. `\ShowRubric` raises `\ifsolutions` itself; `\rubrics` in the source
raises `\ifrubric` alone and needs `\solutions` or `\keys` beside it.

### Problem bank workflow

`\loadbank{bank.tex}`
Load a problem bank from a file. Equivalent to `\input{bank.tex}` but
tracks load order for diagnostics.

`\begin{problem}{id}[key=val,...] ... \end{problem}`
Define a problem. The body is region-delimited: an optional
`\begin{choices}...\end{choices}` (its presence marks the problem multiple
choice) and an optional `\begin{solution}...\end{solution}`; everything else is
the stem. In a choices block, `\cchoice` marks a correct option, `\fchoice[i]`
forces an always-present option into slot `i` (negative = from the end), and
`[choose=m]` presents only `m` of the options (per version). May sit in the bank
file, the preamble, or the body. Inverse search (double-click in the PDF) jumps
back to the `\begin{problem}` block in its source file.

`\cchoice` is repeatable — mark every option that is right (equivalent forms,
"select all that apply") and the key reports them together as `Answer: B, D`.
`\cchoiceif{lua-expr}` makes an option correct only when the expression holds at
typeset time, so the answer can follow the problem's own random draw:

```latex
\begin{problem}{slope-sign}
    \setrng{a}{-6}{6}
    Let $f(x) = \get{a}x + 1$. On $(-\infty,\infty)$, $f$ is:
    \begin{choices}
        \cchoiceif{a > 0} increasing
        \cchoiceif{a < 0} decreasing
        \cchoiceif{a == 0} constant
    \end{choices}
\end{problem}
```

Conditional options are always presented, so `\shuffle` can never drop the live
answer. The expression sees the same sandbox as `\calcvar` (the `math` library
plus every stored variable); note Lua truthiness, where `0` is true, so compare
explicitly. `\ifvar{lua-expr}{then}{else}` branches ordinary prose on the same
values and works anywhere in a stem, a part, or a `{solution}`.

`\getproblem{query}` (aliases: `\useproblem`, `\reqproblem`)
Retrieve a problem. `query` is either an id (`linear_eq`) or a
`key=val, key=val` list (`topic=algebra, diff=hard`); the latter
randomly picks one matching problem (per version, deterministically).

`\importproblem{file}{id}` — load a single problem from a file.

`\shuffle` / `\byversion{A}{B}{C}` — control
per-version shuffling (problem order + each MC problem's options) and
version-specific content. `\shuffle[pages]` moves whole pages instead of single
problems, and `\shuffle[choices]` keeps every problem in its authored place and
shuffles only the MC options. Without `\shuffle`, problems and options keep
their authored order.

### Lua engine: randomization & math

| Command                                  | Purpose                                       |
|------------------------------------------|-----------------------------------------------|
| `\setvar{name}{value}`                   | Store a named value                           |
| `\setrng{name}{min}{max}`                | Random integer in [min, max]                  |
| `\calcvar{name}{lua-expr}`               | Compute from stored vars                      |
| `\get{name}`                             | Typeset a stored value                        |
| `\ifvar{lua-expr}{then}{else}`           | Branch on the current draw                    |
| `\picklist{name}{n}{a, b, c, ...}`       | Pick `n` items without replacement            |
| `\picklistr{name}{n}{a, b, c, ...}`      | Pick `n` items with replacement               |
| `\pickrange{name}{n}{min}{max}`          | Pick `n` distinct integers from [min, max]    |
| `\pickranger{name}{n}{min}{max}`         | Pick `n` integers from [min, max] (replace)   |
| `\getlist{name}`                         | Typeset all picked values, comma-separated   |
| `\geti{name}{i}`                         | Typeset the i-th picked value                 |
| `\foreachpick[sep]{name}{code}`          | Iterate over picked values (sets `\currentpick`) |

### Solutions, parts, rubrics

`\begin{solution} ... \end{solution}`
Solution body. Visible only in key/solutions builds. Two or more in one
`\question` are headed "Solution 1.", "Solution 2.", and so on, counted again in
each copy; a lone one stays "Solution.". A bank problem carries one solution,
so this comes up in hand-written `\question`s. The totals are read from the
previous pass's `.aux`, so the numbers appear on the second pass. The number
reaches the header through `\texlibsolnumber`, empty or " 2"; a document that
redefines `\texlibsolheader` keeps the numbering only by including it.
`{partsolution}` is never numbered.

`\begin{partsolution} ... \end{partsolution}`
Per-part solution paired with `\part`.

`\texlibpartsolheader`
The header a `{partsolution}` prints, `\texlibsolheader` ("Solution.") by
default. `\renewcommand{\texlibpartsolheader}{}` in the preamble removes it from
part solutions and leaves `{solution}`'s in place; use it when a page of short
part answers runs a key onto an extra page.

`\keylayout{inline}` (preamble)
Lay this document's keys out on the student copy's page. The answer space
stays and each solution is drawn into it, so a key page is the student page
with the answers showing: same pagination, every problem where the student
copy prints it. It applies to every answer-bearing copy the builder makes
(`<base>_solutions.pdf`, the per-version `_solutions` slices, `_instructor`).
The plain build is still the student copy.

The tagged twin of a key (`<base>_solutions_accessible.pdf`) keeps the compact
layout. It is read through its structure, where position on the page carries
nothing, and the inline layout costs it conformance: a key of whole-problem
solutions passes PDF/UA-2 compact and fails four Table 5 rules inline.

The student copy reserves the room each answer needs. A hidden solution is
measured as the inline key will draw it, and its blank (the `\workbox` after
it, or the `\problem` stretch after a whole-problem solution) is at least that
tall. Where the stretch already gives every blank enough, the page is the one
it always was; where it does not, the short blanks get their answer's height
and the others share what is left in proportion to their stretch. A blank set
before its solution (`\workbox{2}` and then `{solution}`, the order a problem
whose body ends in a blank reaches the key) counts as that solution's blank,
and the key draws the answer into it. So stretch weights need no tuning
against the key: the key is the student page with the answers showing.

A part answer of one line goes on its header's line ("**Solution.** x = 3"),
in an inline key and in the room its student copy keeps for it. A longer one
keeps the header on a line of its own.

Where a page has room for its answers but not for the grading footers as well,
it reserves the answers alone. The student copy and the `solutions` key still
match, and the instructor's copy makes room for its notes by itself.

The room is the student copy's only where the keys are inline (`\keylayout`
below) and the copy is not tagged. A multiple-choice key, which sets its
answer beside the choices, takes none. The room includes the grading
footer, the rubric and common errors an instructor's copy draws under the
answer, in every copy of the document: the student copy and a `solutions` key
keep the space blank, so the instructor's copy is the student page with ink
added, cover included (its label is written on the name line). A key drawn
inline (the `solutions-inline` build mode) from a document whose keys are
`compact` makes its own room, since its student copy made none. The page height
does not change. Where room was made, the key page no longer matches the student
page, and the build warns, naming each solution by the label the student copy
prints:

```
Package texlib-solutions Warning: Page 2 (version B): a solution is too tall.
(texlib-solutions)                15b: 23pt too tall; what follows moved 23pt
(texlib-solutions)                The key no longer matches the student copy.
(texlib-solutions)                Fix: more stretch (\problem[pts][stretch]),
(texlib-solutions)                a bigger \workbox, or a shorter solution.
```

The version appears only in a document of several. An instructor's copy whose
answers fit and whose grading notes do not gets a notice of its own:

```
Package texlib-solutions Warning: Page 4 (version A): room for grading notes.
(texlib-solutions)                9: 192pt over; nothing follows it
(texlib-solutions)                Only the instructor's copy is affected.
```

The build summary repeats every such page, from every key the build wrote, in a
block of its own. It also counts each copy's pages, and names a key whose count
is not the student copy's:

```
TeXLib: inline keys that do not match the student copy:
    exam_solutions.pdf  version B, page 2: problem 15b is 23pt too tall (what follows moved 23pt)
    exam_instructor.pdf  version A, page 4: room made for the grading notes of problem 9, 192pt more than its blank (nothing follows it)
    exam_solutions.pdf, exam_instructor.pdf  version B has 13 pages; the student copy has 12
```

A count that differs with no solution named is usually a multiple-choice page:
the key sets the choices in a narrower column, a choice that wraps makes its
problem taller, and the last problem on the page moves to the next. Put a
`\newpage` before the problem that should start the next page, so every copy
breaks there. The page `\scorepage*` adds is not counted against the key.

The CLI prints the block again at the end of its output, under `--quiet` too,
and Sublime shows it in the build panel and the status bar. A build whose keys
all match their student copies prints nothing extra.

The multiple-choice key sets the choices in 42% of the problem's line and the
solution in 54%. To change the shares, set the two lengths in the preamble,
between `\makeatletter` and `\makeatother`:
`\setlength{\@mc@choicew}{...}` and `\setlength{\@mc@solw}{...}`.

A page whose answers cannot fit at all, however the space is shared, keeps the
student copy's own layout, and its key is split:
what fits stays, the rest continues on one added page, and the pages after it
keep their contents. A part is never separated from its own answer, and a page
of several problems is cut between two of them when each side fits a page, so
that no problem is divided. The key is then a page longer than the student
copy, and the build says so:

```
Package texlib-solutions Warning: Page 3 cannot hold its solutions:
(texlib-solutions)                they need 41.5pt more room than it has;
(texlib-solutions)                the key continues on an added page.
(texlib-solutions)                5a: 30pt too tall
```

It has a line in the summary block above as well.

To get that key back onto the student copy's pages, give the page the room it is
short of: a larger stretch on the `\problem` line, a smaller figure, or one
problem fewer on that page. `TEXLIB_KEYFIT_TRACE=1` in the environment writes
the page as the fit read it to the log, one line per item, in points.

In autoexam and quiz, `inline` is the default, so a key always keeps its student
copy's page unless a page cannot hold its answers. `\keylayout{compact}` in the preamble
asks for the other layout: the answer space closes and the solutions flow, which
suits a sheet with no work space.

`\award{points}`
The points a line of the worked answer earns. Write it at the end of that line
(in a display, it is the equation's tag); an instructor's copy prints "+2" in
the right margin beside the line, the way a grader marks a paper, and every
other copy prints nothing. The mark has no width, so it moves nothing. The
awards in one solution must add up to the points of what it answers, a
`{partsolution}` to its part's and a `{solution}` to the problem's; a build
that shows rubrics stops with an error naming the problem or part when they do
not. A solution with no `\award` is not checked.

```latex
\begin{solution}
	$(x - 1)^{2}(x + 3) = 0 \implies x = -3, \ x = 1$ \award{2}

	$\boxed{(-\infty, -3] \cup \{1\}}$ \award{2}
	\begin{commonerrors}
		\item[2] leaves out the isolated solution $x = 1$
	\end{commonerrors}
\end{solution}
```

`\rubric{points}{description}`
Add a rubric line to the solution it is written in, for credit that belongs to
no single line of the answer. It prints in a build that shows rubrics (see
[Build flags](#build-flags-texlib-unified-cli)), in the grading footer. The
footer goes beside the worked answer, its panels stacked at the right of the
solution's box, when every line of the answer ends left of them; otherwise it
goes under the answer, `{commonerrors}` on the left and the rubric on the
right. A `{partsolution}` has a footer of its own, the
same two panels at the part's width. A problem in `{mcproblems}` prints no
rubric. The layout is `\@emit@sol@footer` in `texlib-solutions.sty`.

`\begin{commonerrors} ... \end{commonerrors}`
List common student errors, each with the points it costs: `\item[2]` prints
"[−2 pts]". It prints only in a build that shows rubrics: an instructor copy
has it and a `solutions` key does not. Inside a `{solution}` or a
`{partsolution}` it is the left panel of that solution's grading footer,
wherever in the solution it is written. A problem in `{mcproblems}` prints
none.

`\def\TeXLibGhostInk{}` (command line)
A check, not a copy to hand out. Defined ahead of an instructor or key build,
it typesets every inline answer, footer, `\award` and `{sketchaxes}` answer as
that copy does and draws none of them, nor the header's points or the cover's
label. The result must match the student copy pixel for pixel; a page that
differs is a page the answers moved. `test_rubric_inline_parity.py` builds one.

`\ppart`
Insert a part marker compatible with the autoexam shuffler.

`\TeXLibMCKeyStacked` (preamble)
Make multiple-choice answer keys **inverse-searchable**. By default a shown MC
`{solution}` sits in a compact minipage *beside* the choices ("four keys per
page" packing), but that side-by-side box hides the solution from SyncTeX
reverse search — double-clicking it in the PDF won't jump to the bank source.
Put `\TeXLibMCKeyStacked` in the preamble to render the MC solution *stacked*
beneath the choices instead; it stays reachable, so inverse search lands on the
`\begin{solution}` in the bank. The trade-off is vertical space (fewer keys per
page). Affects only shown MC solutions (`\ifsolutions`); the free-response
solution box is inverse-searchable in both layouts.

### Checks, recall blanks, written answers (`texlib-examaids.sty`)

Loaded by `autoexam`, `quiz`, `bank` and `didactic`, so a bank problem that uses
one works in each. A sample is `examples/fixtures/Exams/exam-aids-review.tex`.

`\checkanswer[prompt]`
A line after a part: "☐ **Check your answer.** prompt". Without a prompt it
says "Substitute your answer back into the original problem." It carries no
points and prints in every copy. `check-answers = false` turns every prompt
off: give it as a class option to an exam built from the same bank as its
review (`exam-aids-exam.tex`), or in `coursemeta.tex` for a course.

`\recallblank[width]{answer}`
A blank to fill from memory, such as a formula. The student copy has the rule;
a key has the answer on it. The blank is the same size in every copy (1.5 times
the answer plus 1em, at least 2cm, unless `[width]` is given), so a key keeps
the student copy's lines. `\texlibrecallcolor` colors the answer.

`\essaylines[spacing]{n}`
`n` ruled lines across the text, for an answer in sentences ("explain FOIL to a
child"). The model answer and its `\rubric` lines go in the problem's
`{solution}` as usual. A compact key (`\keylayout{compact}`) drops the lines; an
inline key keeps them and sets the answer after them. The spacing defaults to
`\texlibessayspacing` (0.33in).

### The exam overview: what to expect

`exam-overview = true` (a class option, `\meta` or `coursemeta.tex`) makes a
default build also write `<base>_overview.pdf`, a one-page handout for students
before the exam. It gives the exam's title, course, term and date; how many
problems on how many pages; the sections covered; one row per problem with its
section, what it asks, its points and where to study; and the exam's own
instructions under "On the day". No problem statement is on it. A problem's
`section` may name a range, `section = 2.1--2.2`, or a list in braces,
`section = {R.12, 5.6}`: its row prints it as written, and "Sections covered"
counts each section it names once (a range in one chapter names every section
in it). That line joins consecutive sections of a chapter with a dash: 2.1,
2.2, 2.3 and 2.5 print as "2.1--2.3, 2.5". A sample is
`examples/fixtures/Exams/exam-overview.tex`.

The handout is read from the exam's body, so it matches the exam. The rows
follow the shuffle: under `\shuffle[pages]` they are grouped by page (i., ii.,
...) and numbered within a page, under `\shuffle` they carry no number, and an
unshuffled exam gives each problem's number and page. A second version adds a
line saying the order changes between versions.

A row's description is, first found:

1. `\problemoverview{<id>}{summary = ...}` in the exam's preamble;
2. the bank problem's `summary` key;
3. its `topic` key, as words (`quadratic-models` reads "Quadratic models"), or
   as `\overviewtopic{<topic>}{<words>}` names it. Put those in a course's
   `preamble.tex` once: `\overviewtopic{ibp}{Integration by parts}`.

`study` (the last column) and `section` come from `\problemoverview`, then the
bank. Brace a value that holds a comma:

```latex
\problemoverview{u3_projectile_model}{study = {Similar to Quiz 3}}
\problemoverview{u3_power_transform_pair}{
	summary = {Graph two transformations of $y = x^3$, $x^4$ or $x^5$}}
```

A `\problem` written as a filter (`\problem{section=3.4, topic=...}`) draws a
different problem on each version, so its row uses the filter's own keys. The
Points column is left out when no problem gives its points in the source, and
the Where-to-study column when no problem has a `study`. The off value is the
default, so a review or a coworker's exam gets no extra PDF; build mode
`overview` (Ctrl+Shift+B) writes the handout alone, whatever the key says.

### Smart columns

`\begin{problems} ... \end{problems}`
Group problems with smart two-column / full-width layout based on
per-problem `width=` metadata.

`\splitpage{left content}{right content}`
Two-column layout for a single page. Part lettering continues across the
split — the left column is (a), (b) and the right carries on as (c), (d).
Question-level: do not nest it inside an existing `{parts}`.

`\begin{cols}[n] ... \end{cols}`
Set a problem's parts in `n` columns (default 2), inside a problem body.
**`{cols}` goes on the OUTSIDE and `{parts}` inside it:**

```latex
\begin{cols}
    \begin{parts}
        \part[2] ...
        \part[2] ...
    \end{parts}
\end{cols}
```

The nesting order matters and the failures are quiet. Inverted — `{parts}`
outside, `{cols}` in — the build dies with "missing `\item`". Used with bare
`\ppart` and no inner `{parts}` at all, every item is silently dropped and
the PDF still builds clean.

An accessible build keeps the columns. In the tagged PDF's structure tree the
parts are one list in label order, so the reading order runs down the first
column and then the next.

> **Never use `{cols}` in a problem that lives in a shared bank.** `cols` is
> defined by `autoexam.cls` **only** — `quiz.cls` does not have it. A bank
> fragment is loaded by both classes, so a problem using `{cols}` works in an
> exam and explodes the moment a quiz draws it. Use plain `{parts}` in bank
> problems; every bank problem has to work from both classes. `{cols}` is for
> problems written directly in an exam document.

`\qsep`
Insert a problem separator between problems (auto-emitted; rarely
called directly).

### Page layout & title page

`\maketitle` (overridden by the class)
Renders the standardized title page: course/term/instructor block,
exam title (`\GetExamTitle`) and date, version letter (if versioned), the instructions
(file > inline > the default `autoexam-instructions.tex`, via
`texlib-instructions`), and the postscript (if set).

`\blankpage`
Force a blank page between sections.

Running header
Left: the exam title. Right: the current part, or "Scratch Work" on a
`\blankpage` leaf. Center: empty on a student copy. On a copy that shows
solutions (the `solutions` and `instructor` builds), the center of each numbered
exam page reads the points on that page, "14 points" or "1 point".

| Page | Center header on a solutions copy |
|---|---|
| A numbered exam page | The total of the questions and parts that begin on it |
| A numbered exam page where no pointed item begins | Empty |
| The cover, a `\blankpage` leaf, a `\scorepage` | Empty |

A point value counts on the page where its own question or part begins. When a
problem's points are given by part (`\problem[4,2]{id}`, or `\part[n]` in the
bank), each part counts on its own page. Under `\keylayout{inline}` a key has
the student copy's pages, so the totals are those of the paper the students
sat. A compact key reflows: a problem that breaks across two pages splits its
part points between them, and a page that holds only the end of a solution has
no total. Extra credit is not counted, as in the `points` check. Each version
has its own totals, so a `\shuffle`d page carries its total to wherever it
lands. The totals come from the `.aux` file and appear on the second pass, like
the "k of n" footer.

`\scorepage[questions]`
Add a final scoring page (defaults to 20 questions).

`\scorepage*[questions]`
The same page in the instructor's copy only: a blank grading table, one row per
question, for tallying a paper's score. Put it after `\end{problems}`. The
student copy and the `solutions` key leave it out, so they have one page fewer
than the instructor's copy. A document with `\scorepage*` gets an instructor
variant on a default build even when it has no `\rubric`.

### Tools / inline figures

`\graph[opts]{x-min}{x-max}{y-min}{y-max}{tikz body}`
Inline coordinate plane with axes and a tikz body.

`\begin{sketchaxes}[scale]{x-min}{x-max}{y-min}{y-max} ... \end{sketchaxes}`
The grid a graphing problem is answered on. The body is TikZ, in grid units,
that draws the answer:

```latex
\ppart Graph $f$.
    \begin{sketchaxes}[0.62]{-5}{5}{-5}{5}
        \begin{scope}
            \clip \sketchwindow;
            \draw[blue, very thick, domain=-5:5] plot (\x, {(\x)^2 - 2});
        \end{scope}
        \fill[blue] (0,-2) circle (2.6pt);
    \end{sketchaxes}
    \begin{partsolution}
        Vertex $(0, -2)$, opening upward.
    \end{partsolution}
```

A student copy prints the blank grid. A copy that shows solutions prints the same
grid with the body drawn on it, so the key keeps the student copy's pagination.
`\sketchwindow` is the grid's rectangle. The optional argument is the TikZ scale
(default `0.7`); the starred form drops the y tick labels; an empty body is a
grid that prints blank in every copy. Defined in `texlib-problembank.sty`, so it
works from a quiz and from lecture notes as well.

The grid lines are drawn in `\sketchgridcolor` (default `black!40`) at width
`\sketchgridwidth` (default `0.3pt`). To change them for a course, redefine
either in the preamble; inside a group the change holds for that group's grids.

```latex
\renewcommand{\sketchgridcolor}{black!55}   % any xcolor expression
\renewcommand{\sketchgridwidth}{0.4pt}      % does not scale with [scale]
```

The axes and tick marks are 0.4pt black, so a grid darker than about `black!60`
is hard to tell from them.

Do not also draw the answer's grid inside `{partsolution}`: the key then prints
two grids, and the second is what pushes the problem onto another page.

`\workbox{height}`
Reserved blank space for student work.

`\encircle{x}` — circle around a single token (multiple-choice helper).

### Backward-compat aliases

`\theExamNumber`, `\theExamDate`, `\thePS`, `\theCourseNumber`,
`\theCourseTitle`, `\theCourseSection`, `\theSeason`, `\theYear`,
`\theSchool` — all aliased to the modern metadata getters.

---

## Notes & gotchas

- **`enumitem` is intentionally not loaded** — it patches `\list` and
	conflicts with `exam.cls`'s `questions`/`parts` environments.
- **AUX label warnings:** the class redefines `\@newl@bel` and
	`\@testdef` to suppress "multiply defined label" and
	"labels may have changed" oscillations that arise from each version
	rewriting the same `question@N` / `part@N@M` labels.
- **Problem engine:** `problem_engine.lua` lives at the TeXLib root
	(shared with `quiz.cls`). The class locates it via a small kpse +
	relative-path search inside its `\directlua{dofile(...)}` loader, so
	the file can also sit next to the class or alongside the .tex being
	built.
- **Normal build vs. forced single version:** a normal compile (no
	`\Version` defined) loops over every declared version in one compile,
	producing a combined PDF that the Sublime builder then slices into
	`<jobname>_A.pdf`, `<jobname>_B.pdf`, ... afterward. Passing
	`\def\Version{X}` externally (or on a raw command line) forces only
	that one version to build.
- **Exams with no cover page:** every copy of a versioned exam numbers its
	Parts from I, its problems from 1 and its problem pages from "1 of N",
	with or without `\maketitle`. Every copy also starts with the page number,
	header, footer and marks the document had when `\begin{document}` ended,
	so a page set before the first `{problems}` / `{mcproblems}` reads the
	same on every copy. `\maketitle` empties the header and footer for its
	cover and for the pages before the first section, so front matter after a
	cover carries no page number. With no cover, three things to know about
	those pages:
	- They are numbered apart from the problem pages. The first is page 1, and
	  so is the first problem page.
	- Their "of N" is `exam.cls`'s `\numpages`, the page number the last copy
	  ends on. It is not the copy's own count.
	- A `\blankpage` that opens a copy is page 1 of it and reads the first-page
	  header and footer: no "Scratch Work" label, and a page number.
- **Filenames the builder produces:** `<jobname>_A.sco`, `<jobname>_autoexam_body_A.tex`, `<jobname>.srcmap`, `<jobname>.vmap`, and similar — these are intermediate artifacts you can ignore between rebuilds.

## Related

- `course-metadata.md` — the metadata layer.
- The Lua engine: `problem_engine.lua` (heavily commented in-source).
- The `exam.cls` documentation (CTAN) for the `questions`/`parts`/
	`points` machinery the class builds on.
