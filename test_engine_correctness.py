#!/usr/bin/env python3
"""End-to-end correctness tests for TeXLib's problem-bank ENGINE.

This targets the "renders the wrong number / wrong answer key" class of silent
failure -- a substituted variable value, a \\calcvar result, or a multiple-choice
answer letter coming out WRONG -- which had essentially no rendered coverage.
examples/fixtures/Exams/fix-test.tex proves the \\problem{id}[a=1,...] override
SYNTAX parses, but never that the substituted VALUES reach the page, and
\\calcvar had no buildable fixture at all.

Unlike test_shuffle.lua / test_exam_seed.lua (pure-Lua unit tests of the seeding
and permutation math) this drives a REAL lualatex build of the committed
fixtures and reads the produced PDF back with poppler's pdftotext, so a
regression anywhere along the engine -> LaTeX -> PDF path is caught:

  * Part 1 (subst-test): every variable is FIXED via the override and authored
    with a differing bank-side value, so a rendered value can only be right if
    the fixed[] guards in set_var/set_rng/calc_var actually blocked the bank's
    own randomisation.  Asserts the exact substituted expression and the exact
    \\calcvar constants.
  * Part 2 (mckey-*): the \\cchoice-marked option carries a distinctive needle;
    the test finds the slot it rendered in and asserts the key's "Answer: X"
    letter equals that slot -- i.e. the KEY is actually CORRECT, not just
    present (emit_mc_tail's letter computation).  Also checks [fixed] order
    preservation, \\fchoice[i] slot pinning, and [choose=m] selection.
  * Stretch (ppart-test): a shuffled exam of multi-part problems, checking each
    problem's \\ppart parts stay contiguous, correctly sub-lettered, and never
    leak to a neighbour (pbank_inject_part atomicity under \\shuffle).
  * Stretch (import-test): \\importproblem renders a standalone file inline with
    its overrides locking the file's own \\setvar/\\setrng, and push_scope/
    pop_scope keeps the import's variables from leaking out.
  * Stretch (commented-begin-test): comments name \\begin{document} and
    \\end{document} before and after the real markers.  The version loop reads
    its body out of the source (autoexam_read_body), and a mention taken for a
    marker puts the preamble into every copy, cuts the body short or ends the
    document after one copy, so the test counts the pages and reads each copy
    back.
  * Stretch (vmap-test): parses the engine-emitted .vmap version markers and
    pdftotext-slices each copy's page range (the marker EMISSION in
    autoexam_run_versions was never exercised -- only the builder's slicer was).
  * Stretch (nocover-test): a two-version exam with keys and NO cover page,
    sliced per copy through the .vmap.  Every copy must number its problems
    from 1, its Parts from I and its problem pages from "1 of N", and must
    start its first section on a fresh page.  Nothing but the version loop
    restarts those in a document with no \\maketitle.  The page of text before
    the first section must read on every copy as it does on the first: no
    header, numbered 1.
  * Stretch (nocover-front-test): two versions with no cover page, two pages
    of text before an unheaded section, a header set in the preamble and a
    trailing \\blankpage.  Every page of a copy must read as it does on the
    first copy.  The second page of text reads what the first does not: the
    running header, the running footer and the marks.
  * Stretch (twocover-test): a document with no \\versions and two cover pages.
    The version loop does not typeset it, so the second \\maketitle has to
    restart the same state.
  * Stretch (versions-none-*): a bank problem that reports its version, drawn
    by an exam with no \\versions and by a quiz.  \\IfExamVersioned must take
    its unversioned branch there, and a selector keyed to version labels must
    print its fallback.
  * Stretch (versions-test): the same problem, and one with parts, in a
    six-version exam with student and key copies, sliced per copy through the
    engine-emitted .vmap.  The parts must be lettered 1a..1d on EVERY copy (the
    first {parts} restarting at a, the {cols} list after it continuing at c),
    and each copy must report its own version label.
  * Stretch (question-lists-test): two exam.cls {questions} lists in one
    unversioned copy.  Each list restarts at Problem 1 and each Problem 1 has
    parts.  The second list's first {parts} must restart at 1a, and the {cols}
    list after it in the same question must continue at 1c.
  * Page points (pagepoints-test): a shuffled two-version exam with keys.  Each
    key page's center header must read the points of the items found on that
    page ("1 point" in the singular, nothing for none), and a student copy, the
    cover and a scratch leaf must carry no total.

Soft-skips (exit 0) if lualatex or a poppler-flavored pdftotext (-bbox / real
poppler banner, NOT Git-for-Windows' bundled xpdf build) is missing -- matching
test_synctex_integration.py's degrade-don't-fail convention.

Run:  python test_engine_correctness.py    (exit 0 ok/skipped, 1 fail)
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

TEXLIB_ROOT = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(TEXLIB_ROOT, "examples", "fixtures", "Exams")


# --- Toolchain routing / detection (mirrors test_synctex_integration.py) ------
def _build_root():
    r"""The checkout whose shared TeXLib files (.cls/.sty/.lua) the builds resolve
    against.  Defaults to this repo; TEXLIB_TEST_ROOT overrides it to a SPECIFIC
    checkout/worktree.  Windows kpathsea cannot search an absolute TEXINPUTS entry
    containing a comma (the OneDrive checkout's path has one), so ONLY a comma path
    is rerouted through the comma-free C:\_texlibjunc junction; a comma-free
    worktree (or CI on Linux) is used directly, so the test builds against THIS
    checkout.  Matches test_synctex_integration / test_shuffle_integration."""
    root = os.environ.get("TEXLIB_TEST_ROOT") or TEXLIB_ROOT
    if os.name == "nt" and "," in root and os.path.isdir(r"C:\_texlibjunc"):
        root = r"C:\_texlibjunc"
    return root


def _texinputs_env(tex_dir):
    """Env for the engine, TEXINPUTS extended so the TeXLib-root shared files
    (classes, .sty, the Lua engine) resolve even though tex_dir is a scratch dir
    OUTSIDE the repo.  On this machine kpathsea cannot search an absolute
    TEXINPUTS entry containing a comma (the real OneDrive path has one), so route
    through the C:\\_texlibjunc junction when present -- harmless no-op on any host
    without it (e.g. CI on Linux, where there is no comma and the repo root is
    used directly).  Same helper as Sublime/test_synctex_integration.py."""
    env = os.environ.copy()
    sep = ";" if os.name == "nt" else ":"
    root = _build_root().replace(os.sep, "/")
    env["TEXINPUTS"] = sep.join([".", root + "//", env.get("TEXINPUTS", "")])
    return env


# The poppler lookup is declared once, in Sublime/texlib/texlib_buildspec.py.
sys.path.insert(0, os.path.join(TEXLIB_ROOT, "Sublime", "texlib"))
from texlib_buildspec import find_poppler  # noqa: E402

LUALATEX = shutil.which("lualatex")
PDFTOTEXT = find_poppler()

_PASS = 0
_FAIL = 0


def check(label, cond, detail=""):
    global _PASS, _FAIL
    if cond:
        _PASS += 1
        print(f"  PASS  {label}")
    else:
        _FAIL += 1
        print(f"  FAIL  {label}")
        if detail:
            print(f"        {detail}")


# --- Real-build driver: copy the committed fixture(s) into a scratch dir, route
# ALL build output (aux, .pdf, .vmap, .sco, engine scratch) to a temp aux subdir,
# and build twice (settles "page X of Y" / point totals).  Returns (pdf, aux). --
def build(tmp, tex_name, *bank_names):
    for name in (tex_name,) + bank_names:
        shutil.copy(os.path.join(FIXTURES, name), os.path.join(tmp, name))
    aux = os.path.join(tmp, "aux")
    os.makedirs(aux, exist_ok=True)
    env = _texinputs_env(tmp)
    cmd = [LUALATEX, "-interaction=nonstopmode",
           "-output-directory=" + aux, "-shell-escape", tex_name]
    out = ""
    for _ in range(2):
        proc = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=env, timeout=180)
        out = (proc.stdout or "") + (proc.stderr or "")
    base = os.path.splitext(tex_name)[0]
    return os.path.join(aux, base + ".pdf"), aux, out


def pdftext(pdf, first=None, last=None, layout=False):
    cmd = [PDFTOTEXT]
    if layout:
        cmd.append("-layout")
    if first is not None:
        cmd += ["-f", str(first)]
    if last is not None:
        cmd += ["-l", str(last)]
    cmd += [pdf, "-"]
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def flat(s):
    """Collapse every whitespace run to a single space -- robust substring search
    that is immune to pdftotext line-wrapping / column layout."""
    return re.sub(r"\s+", " ", s).strip()


# =============================================================================
# Part 1: fixed-variable substitution + \calcvar values
# =============================================================================
def scenario_fixed_substitution():
    print("\n=== Part 1: fixed-variable substitution + \\calcvar (subst-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_subst_")
    try:
        pdf, _aux, log = build(tmp, "subst-test.tex", "subst-bank.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        if not os.path.exists(pdf):
            return
        text = flat(pdftext(pdf))

        # The math stem with a=1,b=2,c=3 substituted (pdftotext flattens the ^2
        # superscript to a bare 2).  Proves \get prints the fixed values in order.
        check("fixed a,b,c render into the math stem as '1x2 + 2x + 3'",
              "1x2 + 2x + 3" in text, text[:200])
        # Unambiguous plain readout: only a=1,b=2,c=3 EXACTLY can produce this, so
        # it simultaneously proves the fixed override beat \setvar{a}{7} and both
        # out-of-range \setrng calls (b in [20,29], c in [30,39]).
        check("plain readout is exactly 'A1B2C3D' (fixed beats \\setvar and \\setrng)",
              "A1B2C3D" in text, text[:200])
        check("no leaked \\setvar value (a stayed 1, never 7 -> 'A7B' absent)",
              "A7B" not in text)

        # \calcvar over the fixed inputs: integer a*b+c = 17 (a=3 beat \setvar{a}{99})
        # and the sqrt-style float (a^2+b^2)^0.5 = 5.0.
        check("\\calcvar integer path renders 'CALCINT 17 ENDPROD'",
              "CALCINT 17 ENDPROD" in text, text[:300])
        check("\\calcvar float path renders 'CALCFLOAT 5.0 ENDHYP'",
              "CALCFLOAT 5.0 ENDHYP" in text, text[:300])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Part 2: multiple-choice answer-key correctness + option pinning
# =============================================================================
# Parse pdftotext output into per-problem blocks: the exam class renders each MC
# option as "X. <needle>" on its own line and the key as an "Answer: X" line
# (blank on student copies).  A block's answer is None for a student copy.
_PROBLEM_RE = re.compile(r"^\s*Problem\s+\d+\.\s*(.*)$")
_CHOICE_RE = re.compile(r"^\s*([A-Z])\.\s+(\S.*)$")
_ANSWER_RE = re.compile(r"^\s*Answer:\s*([A-Z])\b")


def parse_blocks(text):
    blocks, cur = [], None
    for line in text.splitlines():
        m = _PROBLEM_RE.match(line)
        if m:
            cur = {"stem": m.group(1), "choices": [], "answer": None}
            blocks.append(cur)
            continue
        if cur is None:
            continue
        mc = _CHOICE_RE.match(line)
        if mc:
            cur["choices"].append((mc.group(1), mc.group(2).strip()))
            continue
        ma = _ANSWER_RE.match(line)
        if ma:
            cur["answer"] = ma.group(1)
    return blocks


def slot_of(block, needle):
    """The choice letter whose text contains `needle`, or None."""
    for letter, txt in block["choices"]:
        if needle in txt:
            return letter
    return None


def key_block(blocks, stem_needle):
    """The KEY copy (answer letter present) of the problem whose stem matches."""
    for b in blocks:
        if stem_needle in b["stem"] and b["answer"] is not None:
            return b
    return None


def student_block(blocks, stem_needle):
    for b in blocks:
        if stem_needle in b["stem"] and b["answer"] is None:
            return b
    return None


def scenario_mc_answer_key_basic():
    print("\n=== Part 2a: MC answer key, deterministic authored order (mckey-basic) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_mcbasic_")
    try:
        pdf, _aux, log = build(tmp, "mckey-basic.tex", "mckey-bank.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        if not os.path.exists(pdf):
            return
        blocks = parse_blocks(pdftext(pdf))
        kb = key_block(blocks, "BASICSTEM")
        check("found the key copy of the basic MC problem", kb is not None)
        if not kb:
            return
        # No \shuffle -> authored order preserved; the \cchoice authored 2nd lands
        # at B and the key must read exactly B.
        check("correct option BCORRECT rendered at slot B (authored 2nd)",
              slot_of(kb, "BCORRECT") == "B",
              f"choices={kb['choices']}")
        check("answer key letter is 'B'", kb["answer"] == "B",
              f"answer={kb['answer']!r}")
        check("the key letter matches the \\cchoice option's slot",
              kb["answer"] == slot_of(kb, "BCORRECT"),
              f"answer={kb['answer']!r} correct-slot={slot_of(kb, 'BCORRECT')!r}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def scenario_mc_answer_key_shuffle():
    print("\n=== Part 2b: MC key + option pinning under \\shuffle (mckey-shuffle) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_mcshuf_")
    try:
        pdf, _aux, log = build(tmp, "mckey-shuffle.tex", "mckey-bank.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        if not os.path.exists(pdf):
            return
        blocks = parse_blocks(pdftext(pdf))

        # (1) Shuffled: the key must name whatever slot the shuffle put the
        # correct option in.  Assertion is seed-invariant -- reads the rendered
        # slot rather than hard-coding it.
        b = key_block(blocks, "SHUFSTEM")
        check("found the shuffled MC key copy", b is not None)
        if b:
            cs = slot_of(b, "SCORRECT")
            check("correct option SCORRECT is present in the shuffled choices",
                  cs is not None, f"choices={b['choices']}")
            check("key letter matches the correct option's shuffled slot",
                  b["answer"] is not None and b["answer"] == cs,
                  f"answer={b['answer']!r} correct-slot={cs!r}")

        # (2) [fixed]: authored order survives \shuffle.
        b = key_block(blocks, "FIXEDSTEM")
        check("found the [fixed] MC key copy", b is not None)
        if b:
            order = [needle for _l, needle in
                     [(l, t.split()[0] if t.split() else "") for l, t in b["choices"]]]
            check("[fixed] block keeps authored order FX1,FCORRECT,FX3,FX4 under \\shuffle",
                  order[:4] == ["FX1", "FCORRECT", "FX3", "FX4"],
                  f"order={order}")
            check("[fixed] correct option still keyed correctly (slot B)",
                  b["answer"] == "B" and slot_of(b, "FCORRECT") == "B",
                  f"answer={b['answer']!r} choices={b['choices']}")

        # (3) \fchoice[3] pins its option to slot 3 (C), regardless of the shuffle.
        b = key_block(blocks, "FORCESTEM")
        check("found the \\fchoice MC key copy", b is not None)
        if b:
            check("\\fchoice[3] lands GFORCED in slot 3 (C)",
                  slot_of(b, "GFORCED") == "C", f"choices={b['choices']}")
            check("key letter matches the correct option's slot (GCORRECT)",
                  b["answer"] is not None and b["answer"] == slot_of(b, "GCORRECT"),
                  f"answer={b['answer']!r} correct-slot={slot_of(b, 'GCORRECT')!r}")

        # (4) [choose=3] presents exactly 3 options and always includes the correct.
        b = key_block(blocks, "CHOOSESTEM")
        check("found the [choose=3] MC key copy", b is not None)
        if b:
            check("[choose=3] presents exactly 3 options",
                  len(b["choices"]) == 3, f"choices={b['choices']}")
            check("[choose=3] always includes the correct option HCORRECT",
                  slot_of(b, "HCORRECT") is not None, f"choices={b['choices']}")
            check("key letter matches the correct option's slot",
                  b["answer"] is not None and b["answer"] == slot_of(b, "HCORRECT"),
                  f"answer={b['answer']!r} correct-slot={slot_of(b, 'HCORRECT')!r}")

        # (5) Student and key copies of a version share ONE shuffled order (the
        # per-version-seed fix: the answer key must match the student's options).
        for stem in ("SHUFSTEM", "FORCESTEM", "CHOOSESTEM"):
            sb, kb = student_block(blocks, stem), key_block(blocks, stem)
            if sb and kb:
                check(f"{stem}: student and key copies share the same option order",
                      sb["choices"] == kb["choices"],
                      f"student={sb['choices']} key={kb['choices']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: \ppart atomicity + sub-numbering under \shuffle
# =============================================================================
# A part line renders as "<qno><letter>. <needle>" (e.g. "2a. PONEPARTA ...").
_PART_RE = re.compile(r"^\s*(\d+)([a-z])\.\s+(\S+)")


def parse_fr_blocks(text):
    """Per-problem blocks capturing free-response \\ppart lines as (qno, letter,
    needle) in rendered order."""
    blocks, cur = [], None
    for line in text.splitlines():
        m = _PROBLEM_RE.match(line)
        if m:
            cur = {"stem": m.group(1), "parts": []}
            blocks.append(cur)
            continue
        if cur is None:
            continue
        mp = _PART_RE.match(line)
        if mp:
            cur["parts"].append((mp.group(1), mp.group(2), mp.group(3)))
    return blocks


def scenario_ppart_atomicity():
    print("\n=== Stretch: \\ppart atomicity + sub-numbering under \\shuffle (ppart-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_ppart_")
    try:
        pdf, _aux, log = build(tmp, "ppart-test.tex", "ppart-bank.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        if not os.path.exists(pdf):
            return
        blocks = parse_fr_blocks(pdftext(pdf))

        # Each problem's parts must render contiguously beneath its OWN stem, in
        # authored order, correctly sub-lettered a/b/c... -- regardless of which
        # order the shuffle emitted the two problems in.
        expected = {
            "PONESTEM": (["a", "b", "c"], ["PONEPARTA", "PONEPARTB", "PONEPARTC"]),
            "PTWOSTEM": (["a", "b"], ["PTWOPARTA", "PTWOPARTB"]),
        }
        for stem, (want_letters, want_needles) in expected.items():
            b = next((x for x in blocks if stem in x["stem"]), None)
            check(f"found the {stem} problem block", b is not None)
            if not b:
                continue
            letters = [p[1] for p in b["parts"]]
            needles = [p[2] for p in b["parts"]]
            qnos = {p[0] for p in b["parts"]}
            check(f"{stem}: its parts stay contiguous, in authored order",
                  needles == want_needles, f"got {needles}")
            check(f"{stem}: parts are sub-lettered {want_letters}",
                  letters == want_letters, f"got {letters}")
            check(f"{stem}: all parts share one question number (atomic block)",
                  len(qnos) == 1, f"qnos={qnos}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: \importproblem -- standalone file render + override lock + isolation
# =============================================================================
def scenario_importproblem():
    print("\n=== Stretch: \\importproblem render + override lock + scope isolation (import-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_import_")
    try:
        pdf, _aux, log = build(tmp, "import-test.tex", "import-problem.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        if not os.path.exists(pdf):
            return
        text = flat(pdftext(pdf))

        # The standalone file renders inline, and the {a=3,b=4,c=5} overrides lock
        # its own \setvar{a}{77} / out-of-range \setrng{b} (c comes straight from
        # the override) -- same fixed[] semantics as \problem{id}[a=1,...].
        check("\\importproblem renders the file with overrides locked "
              "('IMPSTART 3 and 4 and 5 IMPEND')",
              "IMPSTART 3 and 4 and 5 IMPEND" in text, text[:200])
        # push_scope/pop_scope isolation: a variable the imported file set
        # internally (leak=42, not overridden) must not survive the import, so the
        # following \get{leak} reads undefined and prints "??".
        check("a variable set inside the import does not leak past pop_scope "
              "('AFTERIMP ?? ENDAFTER')",
              "AFTERIMP ?? ENDAFTER" in text, text[:200])
        check("...and the leaked value 42 specifically does not escape",
              "AFTERIMP 42" not in text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: comments that name \begin{document} and \end{document}
# =============================================================================
def scenario_commented_markers():
    print("\n=== Stretch: comments naming \\begin{document} and \\end{document} "
          "(commented-begin-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_cbegin_")
    try:
        pdf, aux, log = build(tmp, "commented-begin-test.tex", "vmap-bank.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        vmap = os.path.join(aux, "commented-begin-test.vmap")
        check(".vmap file was emitted by the engine", os.path.exists(vmap))
        if not (os.path.exists(pdf) and os.path.exists(vmap)):
            return

        # With the header's \begin{document} taken for the marker, the body is
        # the rest of the file: \documentclass and the real \begin{document}
        # then run inside every copy, and each is an error there.
        errors = [ln for ln in log.splitlines() if ln.startswith("! ")]
        check("the build raises no TeX error", not errors, "; ".join(errors[:4]))

        entries = []
        with open(vmap, encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split("|")
                if len(parts) == 3:
                    entries.append((parts[0], parts[1], int(parts[2])))
        # \versions{A,B} and one problem: a copy is one page.  A copy that
        # inputs the preamble opens with a page holding the class name, which
        # \documentclass leaves behind when it errors, so B starts on page 3.
        check("copy A starts on page 1 and copy B on page 2",
              entries == [("A", "stu", 1), ("B", "stu", 2)], f"entries={entries}")
        text = pdftext(pdf)
        pages = text.count("\f")    # pdftotext ends every page with a form feed
        check("the PDF has two pages, one per copy", pages == 2, f"pages={pages}")
        for ver, _copy, start in entries:
            first = flat(pdftext(pdf, first=start, last=start))
            check(f"copy {ver} opens on its problem page",
                  "VSTEM" in first, first[:160])
        check("the class name is not typeset ('autoexam' absent from the text)",
              "autoexam" not in text, flat(text)[:160])
        # The two comments that name \end{document} are caught here.  Taken for
        # the marker, the one in the body ends the body before \begin{problems}
        # (no copy carries the problem), and the one on the last line pulls the
        # real \end{document} into the body (the document ends after copy A).
        stems = text.count("VSTEM")
        check("the problem is set once in each copy", stems == 2, f"stems={stems}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: engine-emitted .vmap version markers
# =============================================================================
# The number in a "Problem <n>." heading, wherever it falls on the line.
_PROBNO_RE = re.compile(r"Problem\s+(\d+)\.")


def scenario_vmap_emission():
    print("\n=== Stretch: .vmap version-marker emission (vmap-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_vmap_")
    try:
        pdf, aux, log = build(tmp, "vmap-test.tex", "vmap-bank.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        vmap = os.path.join(aux, "vmap-test.vmap")
        check(".vmap file was emitted by the engine", os.path.exists(vmap))
        if not (os.path.exists(pdf) and os.path.exists(vmap)):
            return

        entries = []
        with open(vmap, encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split("|")
                if len(parts) == 3:
                    entries.append((parts[0], parts[1], int(parts[2])))

        # \versions{A,B} x \solutions (dual) => student copies first, then key
        # copies: A|stu, B|stu, A|sol, B|sol.
        labels = [(v, c) for (v, c, _p) in entries]
        check("markers are A|stu, B|stu, A|sol, B|sol in order",
              labels == [("A", "stu"), ("B", "stu"), ("A", "sol"), ("B", "sol")],
              f"labels={labels}")
        pages = [p for (_v, _c, p) in entries]
        check("marker start pages are strictly increasing, first page = 1",
              len(pages) >= 1 and pages[0] == 1 and
              all(pages[i] < pages[i + 1] for i in range(len(pages) - 1)),
              f"pages={pages}")

        # Each marker must point at a page slice whose content matches its copy
        # type: VSTEM everywhere, VSOLUTION only in the sol (key) slices.
        for i, (ver, copy, start) in enumerate(entries):
            end = entries[i + 1][2] - 1 if i + 1 < len(entries) else None
            sliced = flat(pdftext(pdf, first=start, last=end))
            check(f"{ver}|{copy} slice (page {start}) contains the problem stem",
                  "VSTEM" in sliced, sliced[:160])
            # The fixture has no cover page.  Its copies read Problem 1 to
            # Problem 4 while only \maketitle restarted the question number.
            check(f"{ver}|{copy} slice numbers its one problem 1",
                  _PROBNO_RE.findall(sliced) == ["1"],
                  f"problem numbers={_PROBNO_RE.findall(sliced)}")
            # Every copy opens on its section, so the section's mark is the
            # first mark on the copy's first page and the right header reads
            # it: the label prints twice, in the header and as the heading.  A
            # reset that SETS an empty mark when a copy starts (\markboth{}{},
            # as \maketitle does) puts it on this page ahead of the section's,
            # and the header of every copy loses the label.
            check(f"{ver}|{copy} slice is headed by its section label",
                  sliced.count("Free Response") == 2,
                  f"'Free Response' x{sliced.count('Free Response')}: {sliced[:160]}")
            if copy == "sol":
                check(f"{ver}|{copy} slice shows the solution needle",
                      "VSOLUTION" in sliced, sliced[:160])
            else:
                check(f"{ver}|{copy} student slice hides the solution needle",
                      "VSOLUTION" not in sliced, sliced[:160])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: what a copy numbers -- with no cover page, and with two
# =============================================================================
# A "Part <roman>" section heading (set in the body and repeated in the running
# header), and the "<page> of <count>" centre footer of a problem page.
_PARTNO_RE = re.compile(r"Part\s+([IVXLC]+)\b")
_FOOTER_RE = re.compile(r"\b(\d+)\s+of\s+(\d+)\b")


def page_texts(pdf):
    """Each page's text, flattened, in page order.  pdftotext ends every page
    with a form feed, so the split leaves one empty entry after the last."""
    pages = pdftext(pdf).split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return [flat(p) for p in pages]


def scenario_nocover_copies():
    print("\n=== Stretch: every copy of a versioned exam with no cover page (nocover-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_nocover_")
    try:
        pdf, aux, log = build(tmp, "nocover-test.tex", "coursemeta.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        vmap = os.path.join(aux, "nocover-test.vmap")
        check(".vmap file was emitted by the engine", os.path.exists(vmap))
        if not (os.path.exists(pdf) and os.path.exists(vmap)):
            return

        entries = read_vmap(vmap)
        check("four copies: the two student copies, then the two keys",
              [(v, c) for (v, c, _p) in entries]
              == [("A", "stu"), ("B", "stu"), ("A", "sol"), ("B", "sol")],
              f"copies={[(v, c) for (v, c, _p) in entries]}")
        pages = page_texts(pdf)
        first_front = None

        for i, (ver, copy, start) in enumerate(entries):
            end = entries[i + 1][2] - 1 if i + 1 < len(entries) else len(pages)
            own = pages[start - 1:end]
            tag = f"{ver}|{copy}"

            # The question number carried from section to section restarts with
            # the copy.  Without that the second copy reads Problem 4 to 6.
            nums = _PROBNO_RE.findall(" ".join(own))
            check(f"{tag}: the problems are numbered 1, 2, 3",
                  nums == ["1", "2", "3"], f"got {nums}")

            # The copy before this one ended in {mcproblems}, and a section after
            # an {mcproblems} skips its \clearpage.  Unless that flag restarts
            # too, the first section is set on the page that carries the text.
            front = next((p for p in own if "NCFRONT" in p), "")
            check(f"{tag}: the first section starts on a fresh page",
                  bool(front) and not _PROBNO_RE.search(front), front[:200])

            # The text is page 1 of its copy: the first-page header, which is
            # empty, and the class's own footer.  That footer counts with
            # exam.cls's \numpages, the page number the last copy ends on, 2
            # here.  While \maketitle alone put the page number and the header
            # and footer back, every copy after the first set this page under
            # the previous copy's running header and numbered on from its last
            # page: "Exam 1" and "Part II" above the text, "3 of 2" below it.
            if first_front is None:
                first_front = front
            check(f"{tag}: the page of text has no header and is numbered 1 of 2",
                  bool(front) and "Exam 1" not in front
                  and not _PARTNO_RE.search(front)
                  and _FOOTER_RE.findall(front) == [("1", "2")], front[:200])
            check(f"{tag}: the page of text reads as it does on the first copy",
                  bool(front) and front == first_front,
                  f"got {front[:200]!r}, first copy {first_front[:200]!r}")

            # The Part counter restarts with the copy, and a copy's first
            # section is what restarts the page number and takes the copy's own
            # "X of N" count.  Each section is read on the page its stem is on.
            for stem, kind, part, foot in (
                    ("NCSTEMONE", "free-response", "I", ("1", "2")),
                    ("NCSTEMMC", "multiple-choice", "II", ("2", "2"))):
                page = next((p for p in own if stem in p), "")
                got = sorted(set(_PARTNO_RE.findall(page)))
                check(f"{tag}: the {kind} section is headed Part {part}",
                      got == [part], f"got Part {got}")
                feet = _FOOTER_RE.findall(page)
                check(f"{tag}: the {kind} page is numbered {foot[0]} of {foot[1]}",
                      feet == [foot], f"got {feet}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def scenario_nocover_front_pages():
    print("\n=== Stretch: two pages of text before the first section, no cover page "
          "(nocover-front-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_ncfront_")
    try:
        pdf, aux, log = build(tmp, "nocover-front-test.tex", "coursemeta.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        vmap = os.path.join(aux, "nocover-front-test.vmap")
        check(".vmap file was emitted by the engine", os.path.exists(vmap))
        if not (os.path.exists(pdf) and os.path.exists(vmap)):
            return

        entries = read_vmap(vmap)
        check("two copies, one per version",
              [(v, c) for (v, c, _p) in entries] == [("A", "stu"), ("B", "stu")],
              f"copies={[(v, c) for (v, c, _p) in entries]}")
        pages = page_texts(pdf)
        first_own = None

        for i, (ver, copy, start) in enumerate(entries):
            end = entries[i + 1][2] - 1 if i + 1 < len(entries) else len(pages)
            own = pages[start - 1:end]
            tag = f"{ver}|{copy}"
            check(f"{tag}: four pages: two of text, the problem, a scratch leaf",
                  len(own) == 4, f"{len(own)} page(s)")
            if len(own) != 4:
                continue
            one, two, prob, leaf = own
            if first_own is None:
                first_own = own

            # Page 1 of the copy reads the first-page slots.  The preamble set
            # the centre one, and the first section of every copy empties it:
            # only a copy that starts from what the document had when
            # \begin{document} ended prints it again.
            check(f"{tag}: the first page of text is headed by the preamble's "
                  "first-page header alone",
                  "NFPAGEONE" in one and "NFHEADFIRST" in one
                  and "NFHEADRUN" not in one and "Exam 1" not in one
                  and "Scratch Work" not in one, one[:200])
            # Page 2 reads the running slots and \rightmark.  The copy before
            # this one ended on a \blankpage, which empties the running centre
            # footer and marks its leaf "Scratch Work"; its first section had
            # already emptied the running centre header.
            check(f"{tag}: the second is headed by the exam title and the "
                  "preamble's running header, with no part label",
                  "NFPAGETWO" in two and "Exam 1" in two and "NFHEADRUN" in two
                  and "NFHEADFIRST" not in two and "Scratch Work" not in two,
                  two[:200])
            # The count is exam.cls's \numpages, the page number the last copy
            # ends on: 2, its scratch leaf.
            feet = [_FOOTER_RE.findall(p) for p in (one, two)]
            check(f"{tag}: the two pages of text are numbered 1 of 2 and 2 of 2",
                  feet == [[("1", "2")], [("2", "2")]], f"got {feet}")

            # The section is unheaded and sets no mark, so its page is headed
            # by the mark in force: none on the first copy, and the previous
            # copy's "Scratch Work" on a later one unless the marks are cleared.
            check(f"{tag}: the problem page is not headed by the previous "
                  "copy's mark",
                  "NFSTEM" in prob and "Scratch Work" not in prob, prob[:200])
            check(f"{tag}: the problem page is numbered 1 of 1",
                  _FOOTER_RE.findall(prob) == [("1", "1")],
                  f"got {_FOOTER_RE.findall(prob)}")

            # \blankpage reads the running slots it sets and its own mark.  The
            # leaf ships before the next copy's state is restored.
            check(f"{tag}: the scratch leaf is labelled and carries no page number",
                  "Scratch Work" in leaf and not _FOOTER_RE.search(leaf),
                  leaf[:200])

            check(f"{tag}: every page reads as it does on the first copy",
                  own == first_own,
                  f"got {[p[:80] for p in own]}, "
                  f"first copy {[p[:80] for p in first_own]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def scenario_two_covers():
    print("\n=== Stretch: a second cover page restarts the numbering (twocover-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_twocover_")
    try:
        pdf, _aux, log = build(tmp, "twocover-test.tex", "coursemeta.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        if not os.path.exists(pdf):
            return
        pages = page_texts(pdf)

        # First exam: cover, Part I, Part II (multiple choice).  Second exam:
        # cover, one section.  The version loop never runs here, so each row
        # below is \maketitle's doing: it passes with the resets shared between
        # \maketitle and \AutoExamBeginCopy and fails with them moved out of
        # \maketitle.
        check("five pages: a cover and two sections, then a cover and one section",
              len(pages) == 5, f"{len(pages)} page(s)")
        if len(pages) != 5:
            return
        # An empty list is a cover page.  The fourth is the one at risk: the
        # section before it was an {mcproblems}, so the section after it skips
        # its \clearpage, and starts on the cover, unless the cover resets that.
        nums = [_PROBNO_RE.findall(p) for p in pages]
        check("problems read 1, 2 in the first exam and 1 in the second, "
              "none on a cover",
              nums == [[], ["1"], ["2"], [], ["1"]], f"got {nums}")
        parts = [sorted(set(_PARTNO_RE.findall(p))) for p in pages]
        check("sections read Part I, Part II and then Part I again",
              parts == [[], ["I"], ["II"], [], ["I"]], f"got {parts}")
        feet = [_FOOTER_RE.findall(p) for p in pages]
        check("section pages read 1 of 2, 2 of 2 and then 1 of 1",
              feet == [[], [("1", "2")], [("2", "2")], [], [("1", "1")]],
              f"got {feet}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: \IfExamVersioned in documents that declare no versions
# =============================================================================
# The selector branches the bank problem printed, as version labels.
_VQSEL_RE = re.compile(r"VQSEL(\d+)")


def scenario_unversioned_query():
    print("\n=== Stretch: \\IfExamVersioned with no \\versions (versions-none-*) ===")
    # (document, what \theExamVersion reads there).  autoexam defines it as A
    # when no \versions is declared; quiz does not define it at all.  Neither is
    # one of the bank's labels, so only the query can route the selector to its
    # fallback -- comparing against \theExamVersion printed nothing in the exam.
    for tex_name, label in (("versions-none-test.tex", "A"),
                            ("versions-none-quiz.tex", "none")):
        tmp = tempfile.mkdtemp(prefix="texlib_engine_noversions_")
        try:
            pdf, _aux, log = build(tmp, tex_name, "versions-bank.tex",
                                   "coursemeta.tex")
            check(f"{tex_name}: PDF was produced", os.path.exists(pdf), log[-600:])
            if not os.path.exists(pdf):
                continue
            text = flat(pdftext(pdf))
            check(f"{tex_name}: the problem stem rendered", "VQSTEM" in text,
                  text[:240])
            check(f"{tex_name}: \\IfExamVersioned takes the unversioned branch",
                  "VQUNVERSIONED" in text and "VQVERSIONED" not in text,
                  text[:240])
            check(f"{tex_name}: the selector prints its fallback branch, alone",
                  _VQSEL_RE.findall(text) == ["1301"],
                  f"got {_VQSEL_RE.findall(text)}")
            check(f"{tex_name}: the query is expandable (\\setvar read it as 0)",
                  "VQFLAG0" in text, text[:240])
            check(f"{tex_name}: \\theExamVersion is left as it was ({label})",
                  f"VQLABEL[{label}]" in text, text[:240])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: per-copy state of a versioned exam -- part labels + the version label
# =============================================================================
_VERSIONS = ["1301", "1302", "1303", "1304", "1305", "1306"]
# A part label followed by one of the fixture's needles.  Not anchored to a line
# start: {cols} sets two parts side by side, and pdftotext may give them a line.
_VPART_RE = re.compile(r"(\d+)([a-z])\.\s+(VPART[A-D])")


def read_vmap(path):
    """The engine's .vmap as [(version, 'stu'|'sol', first page)], in file order."""
    entries = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.strip().split("|")
            if len(parts) == 3:
                entries.append((parts[0], parts[1], int(parts[2])))
    return entries


def scenario_versioned_copies():
    print("\n=== Stretch: every copy of a versioned exam (versions-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_versions_")
    try:
        pdf, aux, log = build(tmp, "versions-test.tex", "versions-bank.tex",
                              "coursemeta.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        vmap = os.path.join(aux, "versions-test.vmap")
        check(".vmap file was emitted by the engine", os.path.exists(vmap))
        if not (os.path.exists(pdf) and os.path.exists(vmap)):
            return

        entries = read_vmap(vmap)
        want = ([(v, "stu") for v in _VERSIONS] + [(v, "sol") for v in _VERSIONS])
        check("twelve copies: the six student copies, then the six keys",
              [(v, c) for (v, c, _p) in entries] == want,
              f"copies={[(v, c) for (v, c, _p) in entries]}")

        for i, (ver, copy, start) in enumerate(entries):
            end = entries[i + 1][2] - 1 if i + 1 < len(entries) else None
            text = flat(pdftext(pdf, first=start, last=end))
            tag = f"{ver}|{copy}"

            # The one problem with parts is Problem 1 on every copy.  Its first
            # {parts} has to restart at a, and the {cols} list after it has to
            # carry on at c.  With neither the per-copy reset nor the reset on
            # the question step, the second copy reads 1e..1h, and the seventh
            # runs \alph past z and stops lettering.
            parts = _VPART_RE.findall(text)
            check(f"{tag}: the parts are lettered 1a, 1b, 1c, 1d in authored order",
                  parts == [("1", "a", "VPARTA"), ("1", "b", "VPARTB"),
                            ("1", "c", "VPARTC"), ("1", "d", "VPARTD")],
                  f"got {[q + l + '. ' + n for (q, l, n) in parts]}")

            # The copy knows it is versioned and which version it is.
            check(f"{tag}: \\IfExamVersioned takes the versioned branch",
                  "VQVERSIONED" in text and "VQUNVERSIONED" not in text,
                  text[:240])
            check(f"{tag}: \\theExamVersion is this copy's label",
                  f"VQLABEL[{ver}]" in text, text[:240])
            check(f"{tag}: the selector prints this version's branch and no other",
                  _VQSEL_RE.findall(text) == [ver],
                  f"got {_VQSEL_RE.findall(text)}")
            check(f"{tag}: the query is expandable (\\setvar read it as 1)",
                  "VQFLAG1" in text, text[:240])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Stretch: two {questions} lists in one copy -- part labels belong to a question
# =============================================================================
# A question label, or a part label, followed by one of the fixture's needles.
# The part pattern is unanchored for the same reason as _VPART_RE: {cols}.
_QLSTEM_RE = re.compile(r"Problem\s+(\d+)\.\s+(QLSTEM[A-Z]+)")
_QLPART_RE = re.compile(r"(\d+)([a-z])\.\s+(QLPART[A-F])")


def scenario_restarted_question_lists():
    print("\n=== Stretch: two {questions} lists in one copy (question-lists-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_qlists_")
    try:
        pdf, _aux, log = build(tmp, "question-lists-test.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        if not os.path.exists(pdf):
            return
        text = flat(pdftext(pdf))

        # What the fixture depends on: each list numbers from 1, so the copy has
        # two Problem 1s.  Lists that numbered continuously would never reach
        # the case below, and this check fails first.
        stems = _QLSTEM_RE.findall(text)
        check("each list numbers from 1: two questions are labelled Problem 1",
              stems == [("1", "QLSTEMONE"), ("1", "QLSTEMTWO")],
              f"got {stems}")

        # {parts} keys its resume on the question NUMBER, and both questions are
        # number 1.  Unless the stored count is cleared when the question counter
        # steps, the second list reads 1c, 1d and its {cols} list 1e, 1f.
        parts = _QLPART_RE.findall(text)
        got = [q + l + ". " + n for (q, l, n) in parts]
        check("the first list's parts are lettered 1a, 1b",
              parts[:2] == [("1", "a", "QLPARTA"), ("1", "b", "QLPARTB")],
              f"got {got}")
        check("the second list's first {parts} restarts at 1a, 1b",
              parts[2:4] == [("1", "a", "QLPARTC"), ("1", "b", "QLPARTD")],
              f"got {got}")
        check("the {cols} list in the same question continues at 1c, 1d",
              parts[4:] == [("1", "c", "QLPARTE"), ("1", "d", "QLPARTF")],
              f"got {got}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# Points on each page, in the center header of a solutions copy
# =============================================================================
# What each needle in pagepoints-bank.tex is worth in pagepoints-test.tex.
PAGEPOINTS = {"PPEIGHT": 8, "PPPARTA": 4, "PPPARTB": 2, "PPONE": 1,
              "PPTHREE": 3, "PPNONE": 0}
# A running header as pdftotext -layout prints it: the title, the center slot,
# then the part label or "Scratch Work".
PAGEPOINTS_HEADER = re.compile(r"Exam 1\s+(.*?)\s*(Free Response|Scratch Work)")


def scenario_page_points():
    print("\n=== Points on each page in a key's header (pagepoints-test) ===")
    tmp = tempfile.mkdtemp(prefix="texlib_engine_pagepoints_")
    try:
        pdf, aux, log = build(tmp, "pagepoints-test.tex", "pagepoints-bank.tex")
        check("PDF was produced", os.path.exists(pdf), log[-600:])
        vmap = os.path.join(aux, "pagepoints-test.vmap")
        if not (os.path.exists(pdf) and os.path.exists(vmap)):
            check(".vmap file was emitted by the engine", False)
            return
        entries = []
        with open(vmap, encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split("|")
                if len(parts) == 3:
                    entries.append((parts[0], parts[1], int(parts[2])))
        npages = pdftext(pdf).count("\f")

        totals = {}          # (version, copy) -> the totals of its problem pages
        for i, (ver, copy, start) in enumerate(entries):
            end = entries[i + 1][2] - 1 if i + 1 < len(entries) else npages
            seen = []
            for page in range(start, end + 1):
                text = pdftext(pdf, first=page, last=page, layout=True)
                head = PAGEPOINTS_HEADER.search(text)
                center = head.group(1).strip() if head else ""
                where = f"{ver}|{copy} page {page - start + 1}"
                if head is None or head.group(2) == "Scratch Work":
                    check(f"{where} (cover or scratch leaf) has no total",
                          "point" not in center, f"header center: {center!r}")
                    continue
                total = sum(pts for needle, pts in PAGEPOINTS.items()
                            if needle in text)
                seen.append(total)
                if copy != "sol":
                    check(f"{where} (student copy) has no total", center == "",
                          f"header center: {center!r}")
                elif total == 0:
                    check(f"{where} has no pointed item and no total",
                          center == "", f"header center: {center!r}")
                else:
                    want = f"{total} point" + ("" if total == 1 else "s")
                    check(f"{where} is headed {want!r}", center == want,
                          f"header center: {center!r}")
            totals[(ver, copy)] = seen

        # The fixture must keep exercising what the checks above are for.
        a, b = totals.get(("A", "sol"), []), totals.get(("B", "sol"), [])
        check("each key has four problem pages totalling 18 points",
              len(a) == len(b) == 4 and sum(a) == sum(b) == 18, f"A={a} B={b}")
        check("the shuffle puts different totals on the same page number",
              a != b, f"A={a} B={b}")
        check("the keys include a one-point page and a page with no points",
              1 in a + b and 0 in a + b, f"A={a} B={b}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# \byversion picks its argument and leaves nothing behind it
# =============================================================================
# It used to typeset the chosen argument INSIDE its \ifcsname, with \else...\fi
# still to come, so whatever read the next token got \else: a \foreach took it
# as its loop body, and an & in an align* row ended the cell inside the
# conditional ("Incomplete \ifcsname"). Each copy is built on its own, with the
# version letter set the way a per-version exam file sets it.
BYVERSION_DOC = r"""\documentclass{autoexam}
\renewcommand{\theExamVersion}{%s}
\begin{document}
\begin{questions}
\question Word \byversion{WORDA}{WORDB}{WORDC}.
\begin{align*}
	\byversion{y &= 1 \\ z &= 11}{y &= 2 \\ z &= 22}{y &= 3 \\ z &= 33}
\end{align*}
\begin{tikzpicture}
	\byversion{\foreach \n in {1,2}}{\foreach \n in {1}}{\foreach \n in {1,2,3}}
		\node at (\n,0) {DOT\n};
\end{tikzpicture}
\end{questions}
\end{document}
"""


def scenario_byversion_expands():
    print("\n=== \\byversion leaves nothing behind its argument ===")
    want = {"A": ("WORDA", 1, 11, 2), "B": ("WORDB", 2, 22, 1),
            "C": ("WORDC", 3, 33, 3), "D": ("WORDA", 1, 11, 2)}
    for v, (word, y, z, dots) in want.items():
        tmp = tempfile.mkdtemp(prefix="texlib_byversion_")
        try:
            with open(os.path.join(tmp, "byv.tex"), "w", encoding="utf-8") as f:
                f.write(BYVERSION_DOC % v)
            aux = os.path.join(tmp, "aux")
            os.makedirs(aux)
            proc = subprocess.run([LUALATEX, "-interaction=nonstopmode", "-output-directory=" + aux, "byv.tex"],
                                  cwd=tmp, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", env=_texinputs_env(tmp), timeout=180)
            log = (proc.stdout or "") + (proc.stderr or "")
            errs = [l for l in log.splitlines() if l.startswith("!") or re.search(r"\.tex:\d+:", l)]
            check(f"version {v}: no TeX error", not errs, "; ".join(errs[:3]))
            pdf = os.path.join(aux, "byv.pdf")
            text = flat(pdftext(pdf)) if os.path.exists(pdf) else ""
            check(f"version {v}: the text argument is {word}", word in text, text[:200])
            tight = text.replace(" ", "")
            check(f"version {v}: the align* rows are y = {y}, z = {z}",
                  f"y={y}z={z}" in tight, text[:300])
            got = len(re.findall(r"DOT\d", text))
            check(f"version {v}: the \\foreach ran its body {dots} time(s)", got == dots, text[:300])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# A student copy of a dual build says nothing about rubrics
# =============================================================================
# \solutions in the source makes one build typeset a blank copy and a key of
# every version. With \rubrics too, every blank copy's cover printed a red
# "Rubrics" under the date, on the paper handed to students, and a bare
# {commonerrors} block printed in them too: both read \ifrubric alone.
DUAL_RUBRIC_DOC = r"""\documentclass{autoexam}
\versions{A, B}
\solutions
\rubrics
\begin{document}
\maketitle
\begin{questions}
\question[2] Say yes.
\begin{solution}Yes.\rubric{1}{says it}\end{solution}
\begin{commonerrors}\item CERRNEEDLE\end{commonerrors}
\end{questions}
\end{document}
"""


def scenario_dual_rubric_cover():
    print("\n=== a dual build's student copies carry no rubric label ===")
    tmp = tempfile.mkdtemp(prefix="texlib_dualrubric_")
    try:
        with open(os.path.join(tmp, "dual.tex"), "w", encoding="utf-8") as f:
            f.write(DUAL_RUBRIC_DOC)
        aux = os.path.join(tmp, "aux")
        os.makedirs(aux)
        for _ in range(2):
            subprocess.run([LUALATEX, "-interaction=nonstopmode", "-output-directory=" + aux,
                            "-shell-escape", "dual.tex"],
                           cwd=tmp, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=_texinputs_env(tmp), timeout=180)
        pdf = os.path.join(aux, "dual.pdf")
        check("the dual build wrote a PDF", os.path.exists(pdf))
        if not os.path.exists(pdf):
            return
        text = flat(pdftext(pdf))
        keys = len(re.findall(r"Solutions and Rubrics", text))
        bare = len(re.findall(r"\bRubrics\b", text)) - keys
        check("both keys say 'Solutions and Rubrics'", keys == 2, text[:400])
        check("no blank copy says 'Rubrics'", bare == 0, f"{bare} bare label(s)")
        cerr = text.count("CERRNEEDLE")
        check("a bare {commonerrors} block prints in the two keys only", cerr == 2, f"{cerr} time(s)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# =============================================================================
# The exam's title: "Final Exam" for a final, exam-title over everything
# =============================================================================
# The title was "Exam <number>" for every exam, so exam-number = Final printed
# "Exam Final" on the cover and in the header of every page.
EXAM_TITLE_DOC = r"""\documentclass[%s]{autoexam}
\begin{document}
\maketitle
\clearpage
\begin{questions}
\question[2] TITLESTEM
\end{questions}
\end{document}
"""


def scenario_exam_title():
    print("\n=== the exam's title on the cover and in the header ===")
    # (class options, the title expected, a title that must not appear)
    cases = (
        ("exam-number=Final", "Final Exam", "Exam Final"),
        ("exam-number=final", "Final Exam", "Exam final"),
        ("exam-number=3", "Exam 3", "Final Exam"),
        ("exam-number=Final, exam-title={Cumulative Final}", "Cumulative Final", "Final Exam"),
    )
    for opts, want, never in cases:
        tmp = tempfile.mkdtemp(prefix="texlib_examtitle_")
        try:
            with open(os.path.join(tmp, "title.tex"), "w", encoding="utf-8") as f:
                f.write(EXAM_TITLE_DOC % opts)
            aux = os.path.join(tmp, "aux")
            os.makedirs(aux)
            for _ in range(2):
                subprocess.run([LUALATEX, "-interaction=nonstopmode", "-output-directory=" + aux,
                                "title.tex"],
                               cwd=tmp, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", env=_texinputs_env(tmp), timeout=180)
            pdf = os.path.join(aux, "title.pdf")
            check(f"[{opts}] the build wrote a PDF", os.path.exists(pdf))
            if not os.path.exists(pdf):
                continue
            pages = page_texts(pdf)
            check(f"[{opts}] a cover and one page of questions", len(pages) == 2,
                  f"{len(pages)} page(s)")
            if len(pages) != 2:
                continue
            check(f"[{opts}] the cover reads {want!r}", want in pages[0], pages[0][:200])
            check(f"[{opts}] the header reads {want!r}", want in pages[1], pages[1][:200])
            check(f"[{opts}] no page reads {never!r}",
                  all(never not in p for p in pages), " | ".join(p[:120] for p in pages))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    print("TeXLib problem-bank engine correctness tests\n")
    print(f"  build root: {_build_root()}  (override with TEXLIB_TEST_ROOT)")
    print()
    if not LUALATEX:
        print("  SKIP  lualatex not found.")
        return 0
    if not PDFTOTEXT:
        print("  SKIP  no poppler-flavored pdftotext found.")
        return 0

    scenario_fixed_substitution()
    scenario_mc_answer_key_basic()
    scenario_mc_answer_key_shuffle()
    scenario_ppart_atomicity()
    scenario_importproblem()
    scenario_commented_markers()
    scenario_vmap_emission()
    scenario_nocover_copies()
    scenario_nocover_front_pages()
    scenario_two_covers()
    scenario_unversioned_query()
    scenario_versioned_copies()
    scenario_restarted_question_lists()
    scenario_page_points()
    scenario_byversion_expands()
    scenario_dual_rubric_cover()
    scenario_exam_title()

    print(f"\n{_PASS} passed, {_FAIL} failed")
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
