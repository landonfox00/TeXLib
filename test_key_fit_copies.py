#!/usr/bin/env python3
r"""
An exam's copies -- student, `solutions` key, instructor -- keep one layout
wherever they can, and where the instructor's copy cannot, it degrades alone.

Found fitting Math 182's exam keys to their student copies (2026-12-11). Real
builds, read back as word positions from poppler's `pdftotext -bbox`:

  * RESERVE -- a page with room for a problem's worked answer but not for the
               answer and its grading notes. The room the student copy keeps
               used to be all or nothing: the notes did not fit, so nothing was
               kept, and the `solutions` key, which draws no notes, ran over
               the next problem too. The student copy now keeps the answer's
               room, the key matches it, and the instructor's copy alone goes
               on to an added page.
  * LAST    -- a problem answered after its last part, with nothing after it
               and two \stretch blanks below it. The instructor's copy makes
               the room out of the blanks above. It used to count the second
               blank at its full size and then shrink it, so the notes ran
               past the bottom margin, through the footer and off the paper.
  * EDGE    -- LAST, made 9pt too long for its page. What is over is the 12pt
               of padding and clearance under the last line, so the solution
               stays on its page.
  * SPILL   -- LAST, longer than its page can be made to hold. It goes on to an
               added page, with every line printed once and above the footer.
  * HEADING -- a \newpage written straight before a \section* inside
               {problems}. The heading starts the page; the break used to be
               dropped. Without the \newpage the heading stays on the page.
  * MC      -- the multiple-choice key's two columns are shares of the line
               they are set on. They were computed once, at load time, from the
               class's default 360pt. A document that sets either width itself
               keeps its own.
  * PAGES   -- a multiple-choice key whose choices wrap in their narrower
               column, so that a problem moves to the next page. No solution is
               too tall, and nothing used to say so. The build now counts each
               copy's pages and names the keys with another count than the
               student copy's. Built through texlib_cli, with a
               \scorepage* that belongs to the instructor's copy alone.

Soft-skips (exit 0) without lualatex or a poppler pdftotext.

Run:  python test_key_fit_copies.py   (exit 0 ok/skipped, 1 on a failure)
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile

import test_solution_inline_fit as fit

KEY = r"\def\ShowKey{}"
INSTRUCTOR = r"\def\ShowSolutions{}\def\ShowRubric{}\def\InstructorMode{}"

WORK = 12           # lines of RESERVE's worked answer
NOTES = 34          # its common errors: with the answer, more than a page
LAST_WORK = 12
LAST_NOTES = 8
# Runs a line of work past the column where the notes would sit beside it, so
# that they go under it.
WIDE = " and it runs on across the page as far as this"


def _lines(tag: str, count: int, tail: str = "") -> str:
    return "\n".join(rf"		Line {n} of the answer. {tag}{n}{tail}\par"
                     for n in range(1, count + 1))


def _notes(tag: str, count: int) -> str:
    items = "\n".join(rf"			\item[1] {tag}{n} a slip" for n in range(1, count + 1))
    return ("		\\begin{commonerrors}\n" + items + "\n		\\end{commonerrors}")


def _last(name: str, pad: str) -> str:
    """Three parts with blanks of their own, then one {solution} for them all."""
    return (rf"""\begin{{problem}}{{{name}}}[topic={name}]
	LASTSTEM Find each.
	\begin{{parts}}
		\part[1] LASTA one \vspace{{\stretch{{1}}}}
		\part[1] LASTB two \vspace{{\stretch{{2}}}}
		\part[1] LASTC three \vspace{{\stretch{{2}}}}
	\end{{parts}}
	\begin{{solution}}
		\rule{{0pt}}{{{pad}}}Start of the answer. LWSTART\par
""" + _lines("LW", LAST_WORK, WIDE) + "\n" + _notes("LN", LAST_NOTES) + r"""
	\end{solution}
\end{problem}
""")


BANK_TEX = r"""\begin{problem}{reserve}[topic=reserve]
	RESERVESTEM Explain at length.
	\begin{solution}
""" + _lines("RW", WORK) + "\n" + _notes("RN", NOTES) + r"""
	\end{solution}
\end{problem}

\begin{problem}{after}[topic=after]
	AFTERSTEM Evaluate $5 + 5$.
	\begin{solution}
		$10$.
	\end{solution}
\end{problem}

\begin{problem}{plain}[topic=plain]
	PLAINSTEM Evaluate $1 + 1$.
	\begin{solution}
		$2$.
	\end{solution}
\end{problem}

\begin{problem}{second}[topic=second]
	SECONDSTEM Evaluate $2 + 1$.
	\begin{solution}
		$3$.
	\end{solution}
\end{problem}

\begin{problem}{mcwide}[topic=mcwide]
	MCSTEM Which one?
	\begin{choices}
		\choice CHOICEA
		\cchoice CHOICEB
		\choice CHOICEC
	\end{choices}
	\begin{solution}
		""" + " ".join(f"MCW{n} words that fill the line" for n in range(1, 13)) + r"""
	\end{solution}
\end{problem}
"""

HEAD = r"""\documentclass[exam-number=1, points=20]{autoexam}
%s\loadbank{bank.tex}
\begin{document}
\maketitle
"""

RESERVE_TEX = HEAD % "" + r"""\begin{problems}
	\problem[10][0.05]{topic=reserve}
	\problem[10][4]{topic=after}
\end{problems}
\end{document}
"""

LAST_TEX = HEAD % "" + r"""\begin{problems}
	\problem[3][3]{topic=last}
\end{problems}
\end{document}
"""

HEADING_TEX = HEAD % "" + r"""\begin{problems}
	\problem[10]{topic=plain}
	%s
	\section*{NEWHEADING}
	\problem[10]{topic=second}
\end{problems}
\end{document}
"""

MC_TEX = HEAD + r"""\begin{mcproblems}
	\problem[10]{topic=mcwide}
\end{mcproblems}
\end{document}
"""

PAGES_TEX = (HEAD % "").replace(r"\begin{document}", "\\versions{A,B}\n"
                                r"\begin{document}") + r"""\begin{mcproblems}
""" + "\t\\problem[2]{topic=mcrow}\n" * 4 + r"""\end{mcproblems}
\scorepage*
\end{document}
"""
PAGES_BANK = r"""\begin{problem}{mcrow}[topic=mcrow]
	\rule{0pt}{%dpt}ROWSTEM Which one?
	\begin{choices}
		\choice A sentence that needs a second line in the key
		\cchoice Another one that needs a second line in the key
		\choice And a third that needs a second line in the key
	\end{choices}
	\begin{solution}
		Short.
	\end{solution}
\end{problem}
"""
PAGES_HEADER = "inline keys that do not match the student copy"


def log(msg: str) -> None:
    print(msg, flush=True)


def write(tmp: str, name: str, content: str) -> None:
    with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
        fh.write(content)


def build(tmp: str, doc: str, job: str, macro: str = "") -> tuple[list, str]:
    """-> (pages of token positions, the final pass's log)."""
    pages = fit.words(fit.build(tmp, job, macro, doc=doc))
    with open(os.path.join(tmp, f"{job}.log"), encoding="utf-8",
              errors="replace") as fh:
        return pages, fh.read()


def below_footer(page: dict, tokens: list[str]) -> list[str]:
    """Which of `tokens` this page prints at or past its footer line."""
    footer = page.get("University")
    if footer is None:
        return ["(no footer on the page)"]
    return [t for t in tokens if t in page and page[t][1] > footer[0]]


def column(pdf: str, tag: str) -> tuple[float, float]:
    """The left and right edge of the lines holding the words of one column,
    in points: the solution's, from the words that start with `tag`."""
    xml = subprocess.run([fit.PDFTOTEXT, "-bbox", pdf, "-"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace",
                         timeout=120).stdout
    got = [(float(x0), float(y0), float(x1), text) for x0, y0, x1, _y1, text
           in fit.WORD_RE.findall(xml)]
    tops = {round(y0) for _x0, y0, _x1, text in got if text.startswith(tag)}
    left = min(x0 for x0, _y, _x1, text in got
               if text.startswith(tag) or text == "Solution.")
    right = max(x1 for x0, y0, x1, _t in got if round(y0) in tops and x0 >= left - 1)
    return left, right


def main() -> int:
    if fit.LUALATEX is None:
        log("SKIP: lualatex not found")
        return 0
    if fit.PDFTOTEXT is None:
        log("SKIP: no poppler-flavored pdftotext")
        return 0

    tmp = tempfile.mkdtemp(prefix="texlib_keycopies_")
    failures: list[str] = []

    def check(label: str, cond: bool, detail: object = "") -> None:
        log(f"  {'PASS' if cond else 'FAIL'}  {label}")
        if not cond:
            failures.append(f"{label}{f': {detail}' if detail else ''}")

    def warned(text: str) -> list[str]:
        return re.findall(r"^Package texlib-solutions Warning: .*$", text, re.M)

    def same_places(a: dict, b: dict, tokens: list[str]) -> list[str]:
        return [t for t in tokens if t not in a or t not in b
                or abs(a[t][0] - b[t][0]) > 0.05]

    try:
        write(tmp, "coursemeta.tex", fit.COURSEMETA_TEX)
        write(tmp, "bank.tex", BANK_TEX)
        write(tmp, "reserve.tex", RESERVE_TEX)
        fit._copy_build_inputs(tmp)
        write(tmp, "bank.tex", BANK_TEX)

        # --- RESERVE ------------------------------------------------------
        stu, _ = build(tmp, "reserve.tex", "rs")
        key, keylog = build(tmp, "reserve.tex", "rk", KEY)
        ins, inslog = build(tmp, "reserve.tex", "ri", INSTRUCTOR)
        check("RESERVE: the key has the student copy's pages",
              len(stu) == 2 and len(key) == 2, f"{len(stu)}, {len(key)}")
        check("RESERVE: the key keeps the student copy's places",
              not same_places(stu[1], key[1], ["RESERVESTEM", "AFTERSTEM"]),
              f"AFTERSTEM at {stu[1].get('AFTERSTEM')} in the student copy, "
              f"{key[1].get('AFTERSTEM')} in the key")
        check("RESERVE: the key's answer ends above the next problem",
              f"RW{WORK}" in key[1]
              and key[1][f"RW{WORK}"][1] < key[1]["AFTERSTEM"][0])
        check("RESERVE: the key has nothing to warn about", not warned(keylog),
              warned(keylog))
        work = [f"RW{n}" for n in range(1, WORK + 1)]
        notes = [f"RN{n}" for n in range(1, NOTES + 1)]
        check("RESERVE: the instructor's copy alone goes on to an added page",
              len(ins) == 3 and "cannot hold its solutions" in inslog,
              f"{len(ins)} page(s), {warned(inslog)}")
        check("RESERVE: every line of the instructor's copy is printed once",
              all(sum(t in pg for pg in ins) == 1 for t in work + notes))
        check("RESERVE: none of it is below the footer",
              not any(below_footer(pg, work + notes) for pg in ins[1:]),
              [below_footer(pg, work + notes) for pg in ins[1:]])

        # --- LAST, EDGE, SPILL --------------------------------------------
        tokens = (["LWSTART"] + [f"LW{n}" for n in range(1, LAST_WORK + 1)]
                  + [f"LN{n}" for n in range(1, LAST_NOTES + 1)])

        def last(job: str, pad: str, macro: str) -> tuple[list, str]:
            write(tmp, f"{job}bank.tex", _last("last", pad))
            write(tmp, f"{job}.tex", LAST_TEX.replace("{bank.tex}",
                                                      f"{{{job}bank.tex}}"))
            return build(tmp, f"{job}.tex", job, macro)

        stu, _ = last("lasts", "10pt", "")
        key, keylog = last("lastk", "10pt", KEY)
        check("LAST: the key is the student copy's page",
              len(stu) == len(key) == 2 and not warned(keylog)
              and not same_places(stu[1], key[1], ["LASTA", "LASTB", "LASTC"]),
              warned(keylog))

        # SPILL first: its warning says how far over the page is, and EDGE is
        # the same page with all but 9pt of that taken out of the answer.
        pad = 230.0
        ins, inslog = last("spill", f"{pad}pt", INSTRUCTOR)
        short = re.search(r"they need ([\d.]+)pt more room", inslog)
        check("SPILL: the log says the page cannot hold its solution",
              short is not None, warned(inslog))
        check("SPILL: the solution goes on to one added page", len(ins) == 3,
              f"{len(ins)} page(s)")
        check("SPILL: every line is printed once, above the footer",
              all(sum(t in pg for pg in ins) == 1 for t in tokens)
              and not any(below_footer(pg, tokens) for pg in ins[1:]),
              [below_footer(pg, tokens) for pg in ins[1:]])
        if short:
            over = float(short.group(1))
            ins, inslog = last("edge", f"{pad - over + 9:.1f}pt", INSTRUCTOR)
            check("EDGE: a solution over by its own padding stays on the page",
                  len(ins) == 2 and "cannot hold" not in inslog,
                  f"{len(ins)} page(s), {warned(inslog)}")
            check("EDGE: its last line is above the footer",
                  all(t in ins[1] for t in tokens)
                  and not below_footer(ins[1], tokens),
                  below_footer(ins[1], tokens))

            check("EDGE: the log says the room was made for the grading notes",
                  re.search(r"Warning: Page \d+: room for grading notes\.\n"
                            r"\(texlib-solutions\) +1: \d+pt over; nothing follows",
                            inslog) is not None
                  and "too tall" not in inslog, warned(inslog))

            ins, inslog = last("lasti", f"{pad - over - 30:.1f}pt", INSTRUCTOR)
            check("LAST: the instructor's copy stays on the page",
                  len(ins) == 2, f"{len(ins)} page(s)")
            check("LAST: its grading notes end above the footer",
                  all(t in ins[1] for t in tokens)
                  and not below_footer(ins[1], tokens),
                  below_footer(ins[1], tokens))
            stu, _ = last("laststu", f"{pad - over - 30:.1f}pt", "")
            check("LAST: the student copy made that room, so they match",
                  not warned(inslog) and not same_places(
                      stu[1], ins[1], ["LASTA", "LASTB", "LASTC"]),
                  warned(inslog))

        # --- HEADING ------------------------------------------------------
        write(tmp, "brk.tex", HEADING_TEX % r"\newpage")
        write(tmp, "nobrk.tex", HEADING_TEX % "")
        brk, _ = build(tmp, "brk.tex", "brk")
        check(r"HEADING: a \newpage before a \section* starts a page",
              len(brk) == 3 and "PLAINSTEM" in brk[1]
              and "NEWHEADING" not in brk[1] and "NEWHEADING" in brk[2]
              and "SECONDSTEM" in brk[2],
              f"{len(brk)} page(s); heading on "
              f"{[i for i, pg in enumerate(brk) if 'NEWHEADING' in pg]}")
        nobrk, _ = build(tmp, "nobrk.tex", "nobrk")
        check("HEADING: without one the heading stays on the page",
              len(nobrk) == 2 and "NEWHEADING" in nobrk[1])

        # --- MC -----------------------------------------------------------
        write(tmp, "mc.tex", MC_TEX % "")
        write(tmp, "mcset.tex", MC_TEX % (
            "\\makeatletter\\setlength{\\@mc@choicew}{0.30\\textwidth}"
            "\\setlength{\\@mc@solw}{0.40\\textwidth}\\makeatother\n"))
        # 468pt of text less the question's indent is a line of about 449pt,
        # and the solution's share of that is 242pt, 12pt of it the frame's.
        left, right = column(fit.build(tmp, "mc", KEY, doc="mc.tex"), "MCW")
        check("MC: the solution column is its share of the line",
              215 < right - left < 245, f"{right - left:.1f}pt wide")
        left, right = column(fit.build(tmp, "mcset", KEY, doc="mcset.tex"), "MCW")
        check("MC: a document that sets the width keeps its own",
              165 < right - left < 190, f"{right - left:.1f}pt wide")

        # --- PAGES --------------------------------------------------------
        def summary(name: str, height: int) -> list[str]:
            """The rows of the key block a default build of the exam prints."""
            own = os.path.join(tmp, name)
            os.mkdir(own)
            write(own, "coursemeta.tex", fit.COURSEMETA_TEX)
            write(own, "bank.tex", PAGES_BANK % height)
            write(own, f"{name}.tex", PAGES_TEX)
            out = subprocess.run(
                [sys.executable, os.path.join(fit.TEXLIB_ROOT, "texlib_cli.py"),
                 "build", f"{name}.tex"], cwd=own, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=900,
                env=dict(os.environ, PYTHONIOENCODING="utf-8",
                         TEXLIB_VARIANTS="solutions,instructor",
                         TEXLIB_A11Y_REPORT="0"))
            check(f"PAGES: {name}.tex builds", out.returncode == 0,
                  (out.stdout + out.stderr)[-1500:])
            at = out.stderr.find(PAGES_HEADER)
            return ([] if at < 0 else
                    [ln.strip() for ln in out.stderr[at:].splitlines()[1:-1]])

        rows = summary("longer", 44)
        check("PAGES: each version of each key with a page more is named",
              len(rows) == 4 and all(re.match(
                  r"longer_solutions\.pdf  version [AB] has 3 pages; the "
                  r"student copy has 2$"
                  r"|longer_instructor\.pdf  version [AB] has 4 pages \(1 of "
                  r"them a score page\); the student copy has 2$", r)
                  for r in rows), rows)
        rows = summary("equal", 8)
        check(r"PAGES: keys of the same length, with a \scorepage*, are not",
              rows == [], rows)
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        log(f"FAIL: build environment failed -- {type(exc).__name__}: {exc}")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        log("")
        for f in failures:
            log(f"FAIL: {f}")
        return 1
    log("OK: the copies keep one layout, and only the instructor's degrades")
    return 0


if __name__ == "__main__":
    sys.exit(main())
