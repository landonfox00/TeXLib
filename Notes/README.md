# `didactic` — UNR lecture notes

A LaTeX class for math lecture notes. Builds either an instructor copy
(solutions visible) or a student copy (solutions blanked out, replaced
with watermarked space) from the same source file.

## What it gives you

- A consistent header/footer driven by your `coursemeta.tex`.
- Boxed theorem, definition, example, and other environments via tcolorbox.
- A `solution` environment that adapts to student vs. instructor mode.
- The unified TeXLib build-flag CLI (`\ifsolutions`, `\ifstudent`,
	`\ShowSolutions`, …).

---

## Tutorial: a five-minute lecture note

Make a coursemeta file once at your course root (you only do this once
per course):

```latex
% Math 126EE/Spring 26/coursemeta.tex
\metasetup{
	institution    = {University of Nevada, Reno},
	instructor     = Landon Fox,
	season         = Spring, year = 2026,
	course-subject = Math, course-number = 126EE,
	course-title   = Precalculus I,
	course-section = 1008,
}
```

Now write a lecture in any descendant directory:

```latex
% Math 126EE/Spring 26/Lecture Notes/Unit 1/lecture01.tex
\documentclass{didactic}

\meta{
	unit     = Lecture,
	number   = 1,
	title    = Real Numbers and Order of Operations,
	overview = {We classify the number sets and review order of operations.},
}

\begin{document}
\maketitle

\begin{definition}[Rational number]
	A real number that can be written as $p/q$ for integers $p, q$ with $q \neq 0$.
\end{definition}

\begin{example}
	Express $0.\overline{3}$ as a fraction.
\end{example}

\begin{solution}[2in]
	$0.\overline{3} = 1/3$.
\end{solution}

\end{document}
```

Compile twice to render two versions:

```sh
lualatex --jobname=lecture01_Instructor lecture01.tex
lualatex --jobname=lecture01_Student    lecture01.tex
```

The `solution` environment automatically blanks out for the Student
version (using the watermark "Space for Notes") and renders the
solution body for the Instructor version. The class detects the variant
from the jobname.

---

## Reference

### Document class

`\documentclass[options]{didactic}`
Options are passed through to `article`.

### Metadata keys (set via `\meta{...}`)

| Key             | Effect                                           |
|-----------------|--------------------------------------------------|
| `unit`          | Type label, for example "Lecture", "Unit", "Section" |
| `unit-number`   | Unit/lecture number                              |
| `unit-title`    | Title of this document                           |
| `unit-overview` | Optional abstract; rendered after `\maketitle`   |
| `header-depth`  | How deep the top-right header follows the outline: `section`, `subsection`, or `subsubsection` (the default). Set it in `coursemeta.tex` to apply it to a whole course. |

The bare aliases `number`, `title`, `overview` continue to work for
backward compatibility — they point at the same storage as the
namespaced names above.

| Key (legacy)    | Effect                                           |
|-----------------|--------------------------------------------------|
| `solutions`= true | force solutions visible (same as `\solutions`) |
| `student` = true  | force student mode                       |
| `instructor` = true | force instructor mode                  |
| `draft`   = true  | enable draft markup                      |

All `course-metadata` keys (institution, term, course-*, lecture-*) are
also accepted but are usually set in `coursemeta.tex`.

### Build flags (TeXLib unified CLI)

Compile-time:

```sh
lualatex \def\ShowSolutions{}\input{file.tex}
lualatex \def\ShowDraft{}\input{file.tex}
lualatex \def\StudentMode{}\input{file.tex}
lualatex \def\InstructorMode{}\input{file.tex}
```

The class additionally inspects `\jobname`: a jobname containing
"Student" sets `\studenttrue`; one containing "Instructor" sets
`\instructortrue`. When neither student nor instructor mode is set,
**instructor** is the default (so `solution` bodies are visible).

Source-level toggles (place in preamble): `\solutions`, `\drafts`,
`\studentmode`, `\instructormode`.

### Commands

`\maketitle` — typesets the title block (unit title + course + term).
If `overview` is set, an abstract follows.

`\GetUnitTitle` — expands to "Lecture 1: Real Numbers" or only the title if `number` is empty.

`\GetUnitType` / `\GetUnitNumber` / `\GetOverview` — direct getters.

`\term{word}` — marks the word a definition defines, in bold. Restyle every
term at once with `\renewcommand{\texlibtermstyle}[1]{...}`. Also in `pset`
and `report-card`, which load the same utilities.

### Reading aids (`texlib-pedagogy.sty`)

Each aid has an on/off key. Set it to `false` as a class option to turn the aid
off in one set of notes, or in `coursemeta.tex` to turn it off for a course. An
aid that is off prints nothing and leaves no space. A full sample is
`examples/fixtures/Notes/teaching-aids.tex`; `teaching-aids-off.tex` is the
same body with every aid off.

| Aid | Key |
|-----|-----|
| `{slogan}` | `slogans` |
| `{ataglance}` | `at-a-glance` |
| `{whycare}` | `why-care` |
| `{inarush}`, `\skipto` | `in-a-rush` |
| `\why` | `why-links` |
| `\checkanswer` | `check-answers` |

`\begin{slogan}[title] ... \end{slogan}` — a result in words, in its own box
(olive), numbered with the theorems like a proposition: "Slogan 5.4.3".
`{slogan*}` is unnumbered, `\slog` is the alias, and
`\texlibtheoremsetup{slogan-color=...}` recolors it. Off, a slogan prints
nothing and does not take a number.

`\begin{ataglance}[title] ... \end{ataglance}` — the section's results, listed
where it starts (gray box, "At a glance"). `\begin{whycare}[title]` — what the
section is for (orange box, "Why care?"). `\begin{inarush}[title]` — what a
reader with no time cannot skip (teal box, "In a rush?"). The optional argument
replaces the title. A box's body is read whole before it is set, so verbatim
does not work inside one.

`\keyitem{label}{text}` — a list item that names a labelled result, links to
it and gives its page: "**Theorem 5.4.3** – text ... p. 2". For the lists in
the boxes above.

`\skipto[lead]{label}` — one line, set to the right: "In a rush? Skip to
Theorem 5.4.3 (p. 2)." The optional lead replaces "In a rush? Skip to".

`\why{key}` — a small "(why?)" link to the appendix entry for `key`. The entries:

```latex
\begin{whyappendix}[Why?]
    \begin{whyentry}{common-denominator}{Why do fractions need a common denominator?}
        ...
    \end{whyentry}
\end{whyappendix}
```

Keep a course's entries in one file and `\input` it at the end of every unit.
Only the entries the unit asks for are printed, each ending with links back to
the pages that asked ("Back to pages 2, 3."), and a unit that asks for none
prints no appendix. `\whyshowall` before the appendix prints every entry, for a
handout of them all. The back links settle on the second pass, like any
`\pageref`.

`\checkanswer`, `\recallblank` and `\essaylines` are the exam aids; see
`Exams/README.md`. The notes have them too, so an exercise can use one.

### Environments

#### Theorem-style (boxed)

`theorem`, `definition`, `corollary`, `proposition`, `slogan`, `lemma`,
`conjecture`, `procedure`, `challenge` — all share a numbering
counter, all rendered with sharp-corner tcolorbox frames.

#### Remark-style

`example` (left rule only, lighter visual), `remark`, `note`, `question`,
`recall` — share the theorem counter, less visually heavy.

#### `solution`

`\begin{solution}[<height>] ... \end{solution}` (optional argument is
target height for blank student boxes, default 3cm).

Behavior:

| Mode                        | Rendering                                  |
|-----------------------------|--------------------------------------------|
| `\ifsolutions` (forced on)  | Body visible, blue tint                    |
| Instructor (default)        | Body visible, blue tint                    |
| Student                     | Blank box of `<height>`, "Space for Notes" |

#### Inline lead-ins `\solution` / `\answer` / `\ans` / `\pf`

Inside any worked-shaped environment — `example`, `question`, `exercise`,
`challenge` (and their `*` twins / aliases) — you can mark a worked solution,
answer, or proof inline with a one-word lead-in:

```latex
\begin{example}
	Evaluate $\lim_{x \to 3}(2x + 1)$.
	\solution Direct substitution gives $7$.
\end{example}

\begin{challenge}
	Show $\sqrt{2}$ is irrational.
	\solution Suppose $\sqrt{2} = p/q$ in lowest terms; then …
\end{challenge}
```

Each renders an italic **"Solution."** / **"Answer."** / **"Proof."** lead-in,
then the text continues inline. **Visibility depends on the environment:**

| Environment            | Inline lead-in visibility                              |
|------------------------|--------------------------------------------------------|
| `example`, `question`  | **Always visible** — it is exposition / a shown prompt |
| `challenge`, `exercise`| **Gated** — shown in the instructor build, discarded from the student handout (no solution ships) |

So a worked `example` reads the same for everyone, while a `challenge`
statement stays a bare prompt for students but carries its worked solution in
your instructor build. Turn the gating off globally with `\gateworkedfalse`
(then all four envs are always-visible).

A lone lead-in keeps its plain label. Two or more of one kind in one
environment are numbered in order: "Solution 1.", "Solution 2.", and so on.
The kinds are counted apart, and `\answer` and `\ans` count together, so a
`\solution` beside two `\answer`s reads "Solution.", "Answer 1.", "Answer 2.".
The totals are read from the previous pass's `.aux`, so the numbers appear on
the second pass, like a cross-reference; a one-pass build shows every label
unnumbered.

The always-visible half of the hook is shared (it lives in `texlib-thmenv.sty`, so every class with these environments gets it); `didactic.cls` adds the challenge/exercise gating. Each lead-in is scoped to its environment, so the standalone `\begin{solution}` box keeps `\solution` everywhere else — don't nest a `\begin{solution}` box *inside* one of these environments.

#### `{answer}` — the solution box, relabelled

`\begin{answer}` is the same gated box as `\begin{solution}` with an "Answer."
header and a shorter default height — use it for a short-answer key that still
wants student write-space. `{ans}` and `{soln}` are aliases. All accept the
force-show star (`\begin{answer}*`) and obey `\gatesolutionfalse` (make every
box always-visible).

Two or more `{solution}` boxes after one worked environment (`example`,
`exercise`, `question`, `challenge`) are headed "Solution 1.", "Solution 2.",
and so on, and the next worked environment starts the count again. `{answer}`
boxes are counted apart from `{solution}` boxes. The numbers appear on the
second pass, as the lead-ins' do.

The same lead-ins (`\solution`, `\answer`, `\ans`, `\pf`) work in `exercise`,
`question`, and `challenge`.

#### `challenge` hides its worked response by default

`challenge` is the one exception to "always visible": a challenge is posed to be
attempted, so **everything after a `\solution` / `\answer` / `\ans` / `\pf` is
hidden unless the build shows solutions** (`\ShowSolutions`, `\ShowKey`,
`\solutions`, …). The challenge *statement* always renders; only the worked
response is gated.

```latex
\begin{challenge}
	Prove that $\sum 1/n$ diverges without the integral test.
	\solution Group the terms in blocks of length $2^k$ …   % student build: hidden
\end{challenge}
```

To opt out and have challenges behave like the other worked environments, put
`\TeXLibShowChallengeSolutions` in the preamble (`\TeXLibHideChallengeSolutions`
restores the default).

One caveat: hiding works by collecting the response into a discarded box, so it
is still *typeset* into that dead box. Counters stepped inside it still advance
and `\label`s still fire — keep numbered equations and nested numbered
environments out of a challenge's response, or the student build's numbering
will skip.

### Math utilities

The class predefines: `\mbb`, `\mrm`, `\mcal`, `\msf`, `\mf`, `\mscr`,
`\dd`, `\abs`, `\lrp`, `\lrb`, `\lrcb`, `\deriv[<n>]{<f>}{<x>}`,
`\inte[<lo>][<hi>]{<integrand>}{<x>}`, `\todo`. They are all
`\providecommand`-defined, so your own preamble can override them.

---

## Tips

- **Where to put `\maketitle`:** right after `\begin{document}`. Headers
	rely on `\GetUnitTitle` so the title block must run before any
	`\thispagestyle{fancy}` page breaks.
- **Section TOC width:** the class sets `\cftsecnumwidth=3em` to keep
	long section labels (like "R.10") from colliding with their titles in
	the auto-generated TOC.
- **Loading enumitem:** the class loads `enumitem` with `[shortlabels]` so you can write `\begin{enumerate}[(a)]` without extra setup — but **not in a document you intend to build accessible.** Under `\DocumentMetadata{tagging=on}` the kernel's `block` code takes over the optional argument and rejects enumitem's keys outright ("Some keys specified on the enumerate environment are unknown"), fatally, and on *any* key rather than some particular one. Declare the list in the preamble instead — `\setlist[enumerate]{label=(\alph*)}` — which is honored in both builds.

## Related

- `course-metadata.md` — the metadata engine.
- The `solution` env relies on tcolorbox; loading additional tcolorbox
	libraries is fine, but don't redefine the `didacticstyle` style.
