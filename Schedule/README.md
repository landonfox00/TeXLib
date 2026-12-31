# `schedule` — UNR course schedule

Generates a one-page (or landscape multi-row) tentative-schedule grid
for a course. The grid is computed at compile time from your start/end
dates, lecture days, recitation/quiz days, and a sequence of section
declarations — no manual day-by-day data entry.

## What it gives you

- A `schedule` environment that does the date arithmetic and renders
	the calendar grid.
- High-level directives: `\section`, `\topic`, `\holiday`, `\quiz`,
	`\quizcanceled`, `\noquiz`, `\examreview`, `\exam`, `\finalreview`, `\finalsweek`,
	`\winterbreak`, `\note`, `\syllabus`, `\debugdate`.
- Auto-fed by `coursemeta.tex`: start/end dates, final dates,
	lecture-days, year are all metadata.

---

## Tutorial: a five-minute schedule

Given a `coursemeta.tex` already at your course root with start/end
dates and lecture-days, drop this into the schedule file:

```latex
% Math 126EE/Spring 26/Schedule/Schedule.tex
\documentclass{schedule}

\meta{
	landscape    = true,
	lecture-caps = {1.0, 1.0},
	quiz-days    = T,
}

\begin{document}
\maketitle
\begin{schedule}
	% Holidays / blackouts
	\holiday{1-19}{MLK Jr. Day}
	\holiday{2-16}{President's Day}
	\holiday{3-23}[3-27]{Spring Break}

	\noquiz{1-20}
	\quiz[date=1-21]

	% Body — sections in order.
	\syllabus
	\section{R.1}
	\section{R.2}
	\section[2]{R.4}      % weight 2 (≈ 2 lecture days)
	\examreview
	\exam[noquiz]

	\section[1.5]{3.3}
	\section{3.4}
	\finalreview
	\finalsweek[5-7][5]   % finals start 5/7, run 5 days
	\winterbreak
\end{schedule}
\end{document}
```

The class consumes the metadata (start-date, end-date, final-date,
final-time, lecture-days, year) plus the sequence of directives, and
lays out the term week-by-week.

---

## Reference

### Document class

`\documentclass[options]{schedule}`
Loads `article` as the base class. Most users pair it with
`landscape = true` (set via `\meta`).

### Metadata keys (set via `\meta{...}`)

Class-local keys (in addition to all standard `course-metadata` keys):

| Key             | Meaning                                                 |
|-----------------|---------------------------------------------------------|
| `landscape`     | `true`/`false`. Switches geometry to landscape, 0.5in margins |
| `portrait`      | `true` to force portrait                                |
| `lecture-caps`  | Per-day weight caps, comma list matching `lecture-days` |
| `quiz-days`     | Days of the week for quizzes (for example, `T`, `Th`)   |
| `recitation-days` | Days of the week for recitations (for example, `R`); adds a capacity-0 column. Default: none. |
| `month-pages`   | `true` to put each calendar month on its own page (see below). Default `false`: one continuous table. |
| `box-grid`      | `true` to render the calendar as stacked box rows instead of an `xltabular`, enabling per-cell SyncTeX inverse search (see below). Default `false`. |

#### `box-grid` (SyncTeX inverse search)

By default the calendar is an `xltabular`. It looks right, but SyncTeX
**inverse search does not work per-cell** under it: `xltabular` (via
`longtable`) defers box shipout to its output routine, so every cell's
recorded source line collapses to one — double-clicking a cell in the
PDF cannot jump to the directive that produced it. Under the default
renderer, clicks land in the auto-generated grid scratch file instead
(an honest fallback, not a wrong source line).

Set `box-grid = true` to draw the **same grid** out of stacked box rows
(`\schedcell` framed boxes in one `\hbox` per week) that ship eagerly, so
SyncTeX records each cell against its own line and clicking a cell opens
your source `.tex` at the `\section` / `\holiday` / `\exam` / … directive
that produced it. Verified end-to-end against a real build with the
`synctex` CLI.

Limitation: the box grid repeats the day-name header only per page-*group*,
not per physical page, so a single continuous grid that overflows onto a
second page has no header on the continuation. For a multi-page schedule,
combine it with `month-pages = true` — each month is its own group with its
own header, so every page gets one:

```latex
\meta{ landscape = true, box-grid = true, month-pages = true }
```

#### `month-pages`

By default the whole term is a single table that breaks across pages
wherever it runs out of room. Set `month-pages = true` to instead
typeset **each calendar month as its own table on its own page**, with a
`\newpage` between months. A week that straddles a month boundary (its
active days fall in two months) is **repeated** — it appears at the foot
of the earlier month's page and again at the head of the next month's —
so every month shows complete weeks, wall-calendar style. Week numbers
are continuous across the term, so a repeated boundary week carries the
same number on both pages.

Required `course-metadata` keys: `course-subject`, `course-number`,
`course-title`, `course-section`, `season`, `year`, `start-date`,
`end-date`, `final-date`, `final-time`, `lecture-days`.

### Build flags (TeXLib unified CLI)

The standard flags (`\ifsolutions`, `\ifkey`, `\ifdraft`, `\ifstudent`,
`\ifinstructor`) are defined and respond to the standard
`\ShowSolutions` / `\ShowKey` / `\ShowDraft` / `\StudentMode` /
`\InstructorMode` compile-time defines. The schedule class doesn't
itself branch on most of these; they are present so a schedule file
behaves identically to other TeXLib documents in your build pipeline.

### Title block

`\maketitle` (or `\scheduletitle`) emits the standard banner ("Math 126EE Precalculus I Tentative Schedule — Spring 2026 / Section 1008"). Call it explicitly in the document body (the canonical place is right after `\begin{document}`, before `\begin{schedule}`); the `schedule` environment does **not** emit the banner itself, so a document can run the grid title-less by omitting the call.

### `schedule` environment

`\begin{schedule} ... directives ... \end{schedule}`

Initializes the scheduler, draws the title bar, and renders the grid
on `\end{schedule}`. Directives inside the environment add events to
the grid in declaration order; the date cursor is advanced
automatically.

### Directives

| Directive                          | Effect                                           |
|------------------------------------|--------------------------------------------------|
| `\section[w]{label}`               | Adds a course section taking `w` lecture days (default 1.0). |
| `\topic[w]{label}`                 | Free-form topic block, same weighting.           |
| `\holiday{date}{label}`            | Single-day holiday (date is `M-D`).              |
| `\holiday{start}[end]{label}`      | Multi-day holiday range.                         |
| `\noquiz{date}`                    | Suppress the auto-quiz on `date`.                |
| `\quiz[opts]`                      | Force a quiz; opts can be `date=…`.              |
| `\quizcanceled[opts]`              | A quiz that was called off: its title stays, struck through, with no quiz color. Same opts as `\quiz`: `date=…`, `id=…`. |
| `\note[date]{text}`                | Annotate a specific date.                        |
| `\syllabus`                        | Alias for `\topic{Syllabus}` (weight 1.0).       |
| `\examreview[w]`                   | Add an exam-review block.                        |
| `\exam[opts]`                      | Add an exam block. Opts: `noquiz`, `length=…`.   |
| `\finalreview[w]`                  | Add a final-review topic.                        |
| `\finalsweek[start][duration]`     | Insert finals week at `start` for `duration` days. |
| `\winterbreak[label]`              | Auto-rendered winter break (default label `Winter Break`). |
| `\debugdate`                       | Dump the cursor's current date (debugging aid).  |

### Lua bridge

The class loads `date.lua`, `calendar.lua`, and `schedule.lua` from the
class file's directory. These do all the date math. They are part of
the package and must accompany `schedule.cls`.

---

## Tips

- **Section weight:** `\section[2]{R.4}` consumes two lecture days.
	Use this when a topic spans multiple meetings.
- **Quiz handling:** `quiz-days` declares the day of week quizzes
	fall on; the scheduler auto-emits one each week. Use `\noquiz{date}`
	to suppress, or `\quiz[date=…]` to override the day.
- **A canceled quiz:** use `\noquiz{date}` for a week that never had a
	quiz, and `\quizcanceled[date=…]` for a quiz that was announced and then
	called off, so that students still see "Quiz 2" on its day, crossed out.
	If you place quizzes by hand, change that day's `\quiz` to
	`\quizcanceled`. On a `quiz-days` day it takes the place of the automatic
	quiz. It keeps its number either way: the next quiz is Quiz 3, with no
	`id=3`. The PDF's text says "Quiz 2 (canceled)", which is what a screen
	reader reads and what a search or a copy finds, and the `.schedmeta` file
	lists it as `kind=canceled-quiz`, so a calendar made from it has no quiz
	that day.
- **Spring break / multi-day holidays:** `\holiday{3-23}[3-27]` covers
	the inclusive date range.
- **Exam after a unit:** the typical pattern is
	`\section{...} \section{...} \examreview \exam[noquiz]`.

## Inverse search

Inverse search (double-clicking a cell in the PDF to jump to the
matching directive in your `.tex`) is **mostly working** when builds go
through the TeXLib Sublime builder:

- Clicking on a topic / holiday / quiz / exam cell lands on the line of
	the directive that produced it.
- Clicking on the table's bottom rule, the page footer, or other
	auto-generated boilerplate redirects to the last `\topic`/`\section`
	in the schedule body rather than `\end{document}`.
- Edge cases: clicking the header row or the title banner still lands
	on `\begin{schedule}`; clicks on the week-number column inherit the
	source line of the first directive in that week.

This requires the canonical `texlib_builder.py` deployed to `Packages/User/` (see `Sublime/README.md`). Command-line builds skip the SyncTeX rewrite step, in which case inverse search falls back to landing in the generated `<base>_schedule_grid.tex` file at the corresponding cell line.

## Related

- `course-metadata.md` — for the start-date/end-date/final-date/
	lecture-days conventions.
- The Lua engine itself lives in `schedule.lua`; date arithmetic in
	`date.lua` and weekly-grid layout in `calendar.lua`.
