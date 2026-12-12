"""texlib_buildspec.py — the build facts shared by the Sublime builder and the
test harness, declared once.

WHY THIS FILE EXISTS

Three constants have to be identical in two programs that cannot import each
other's natural home:

  * `Sublime/texlib/texlib_build.py` runs inside Sublime's plugin host, which
    has no route to repo-root modules (and importing a test harness into the
    editor would be wrong even if it did).
  * `smoke_test.py` lives at the repo root and drives real builds in CI.

They were duplicated, and they had already drifted: `LUALATEX_CLASSES` listed
`bingo` in the harness and not in the builder. That divergence was survivable
only because `Bingo/bingo-template.tex` happens to carry a `% !TeX program =
lualatex` directive — a bingo document written without one selected pdflatex,
and `bingo.cls` calls `\\directlua` unguarded at class load, so it fatals
immediately. A silent wrong-engine selection is exactly the failure that cost a
debugging session when `thesis` was missing from both copies.

This module is the single source. It sits inside the plugin package rather than
at the repo root because that is the consumer with the hard constraint: the
plugin cannot reach up, but the harness can reach down (`smoke_test.py` adds
this directory to `sys.path`). Sublime does not auto-load `.py` from a package
subfolder, so adding a module here is import-only and cannot become a plugin.
"""

import glob
import os
import re
import shutil
import subprocess

# Document classes that MUST be compiled with lualatex.
#
# The mechanism is class-name selection, which works regardless of whether a
# document carries a `% !TeX program` magic comment — the comment is a fallback
# for editors, not the authority.
#
#   autoexam, quiz  — \directlua in the version loop / problem engine
#   schedule, bingo — \directlua unguarded at class load; fatal under pdflatex
#   report-card     — \directlua for the gradebook engine (guarded, but lua)
#   bank            — loads texlib-problembank -> problem_engine.lua
#   thesis          — loads fontspec; pdflatex dies with "requires XeTeX or LuaTeX"
LUALATEX_CLASSES = {
    "autoexam",
    "quiz",
    "schedule",
    "bingo",
    "report-card",
    "bank",
    "thesis",
    # Both spellings of every lua-only class. The texlib-* name is the real
    # class since the CTAN rename; the bare name is its compatibility wrapper,
    # and a document may say either. Selecting pdflatex for one of these is not
    # a soft failure -- bingo and schedule \directlua at class load and fatal
    # immediately, and the error reads like the document is broken.
    "texlib-thesis",
    "texlib-quiz",
    "texlib-autoexam",
    "texlib-schedule",
    "texlib-bingo",
    "texlib-report-card",
    "texlib-bank",
}

# The accessible (tagged PDF/UA-2 + PDF/A-4f) build prefix, injected ahead of
# \documentclass because \DocumentMetadata can only switch tagging on there.
#
# Readers split on which MathML method they understand. AF (associated files)
# is what Firefox's viewer and Foxit read — the in-browser path from an LMS
# link — and SE (structure elements) is what Adobe Acrobat reads, so emitting
# both is what covers a class. We ask for both, and fall back to AF alone on
# the documents that trip a luamml bug, rather than withholding SE from every
# document because some of them trip it:
#
#   luamml 0.9.2 (TeX Live 2026, 2026-06-20 — still the newest release as of
#   2026-09-01; of the 18 issues upstream, open and closed, none reports this
#   error or mentions \sqrt at all) keeps references to math *noad*
#   nodes — a radical's delimiter and degree — and writes marked-content
#   attributes to them from the structure-element writer (the node.set_attribute
#   loop at the end of write_elem, luamml-structelemwriter.lua) after
#   mlist_to_hlist has freed them. Two \sqrt[n]{...} in one math list is enough
#   for a freed slot to be recycled, and LuaTeX aborts the run outright:
#   "(nodes): trying to delete an attribute reference of a non attribute node",
#   no PDF. It reproduces on a bare article + \DocumentMetadata, so it is not
#   ours, and only the SE path reaches the writer — AF alone is unaffected.
#
# The trigger is narrow. Of 26 math constructs exercised as sibling pairs under
# SE, only the three involving \sqrt[n] abort; two nth-roots in separate
# formulas, or in separate cells of one matrix, are fine. So the 14 documents in
# the teaching tree that carry such formulas (57 of them, most in the Notes
# section that teaches radical laws, where \sqrt[n]{ab} = \sqrt[n]{a}\sqrt[n]{b}
# IS the content) fall back to AF, and every other document gets the Acrobat
# path now instead of waiting on upstream. A builder runs the SE prefix first,
# tests its log with luamml_se_aborted(), and re-runs with the AF-only prefix
# when that fires. Drop the fallback once a fixed luamml ships.
#
# viewer/pane/mathml=false (latex-lab-math) keeps the MathML files out of the
# Catalog's EmbeddedFiles name tree, which is the list a viewer shows as the
# document's attachments. Each file stays in the /AF of its Formula structure
# element, and that is where Firefox and Foxit read it. At the default the tree
# lists one mathml-N.xml per distinct formula -- 4,035 of them in a 241-page
# document built with the thesis class -- and SumatraPDF appends every entry to
# its bookmarks pane, after the outline. A document with no attachment of its
# own then carries LaTeX's PDF/A-4f placeholder, pdf-A4f.txt, as the tree's one
# entry, as a document without mathematics already did.
ACCESSIBLE_DOCMETA = (
    r"\DocumentMetadata{lang=en,tagging=on,"
    r"tagging-setup={math/setup={mathml-AF,mathml-SE},table/header-rows=1,"
    r"viewer/pane/mathml=false},"
    r"pdfstandard={ua-2,a-4f}}"
)

# The fallback prefix, identical but for dropping mathml-SE.
ACCESSIBLE_DOCMETA_AF_ONLY = ACCESSIBLE_DOCMETA.replace(
    "{mathml-AF,mathml-SE}", "{mathml-AF}"
)

# LuaTeX's own wording for the abort above. Matched against a failed accessible
# run's log to decide whether the AF-only retry is worth spending a pass on; any
# other failure is the document's own and must surface as itself.
LUAMML_SE_ABORT = "trying to delete an attribute reference of a non attribute node"


def luamml_se_aborted(log_text):
    """True when a failed accessible run died of the luamml mathml-SE bug.

    Matched with the whitespace removed from BOTH sides, because the engine
    hard-wraps this message at 79 columns and the wrap lands mid-word wherever
    the line's "<file>:<line>: " prefix happens to put it -- so the break moves
    with the length of the document's filename. A plain substring test on the
    raw text therefore passes for a short filename and silently fails for a
    longer one, which is exactly the sort of near-miss that would leave the
    fallback dead for the documents it exists to rescue.
    """
    return (_FLATTEN(LUAMML_SE_ABORT) in _FLATTEN(log_text or ""))


def _FLATTEN(s):
    return re.sub(r"\s+", "", s)


# What the LaTeX kernel prints when a pass ends with its last-page guess wrong.
#
# A pass takes the page count from the \@abspage@last its predecessor wrote to
# the .aux and runs the shipout/lastpage hook on that page. tagpdf reads the
# same count at \begin{document}, from its own @tag@LastPage record, and numbers
# the parent tree from it: pages hold the keys below the count, annotations the
# keys from the count up. A pass that ships a different number of pages goes
# wrong in one of two ways.
#
#   * More pages than recorded. A surplus page and an annotation share a
#     parent-tree key, and veraPDF fails that page's content under ISO
#     14289-2:2024 clause 8.2.2. Measured on a 6-page document built from a
#     5-page record: /Nums held key 5 twice (page 6's marked content and the
#     first link), 54 failed checks, all on page 6. The kernel reports "Hook
#     'shipout/lastpage' executed on wrong page (5 not 6)".
#   * Fewer pages than recorded. The hook's page is never shipped, so the
#     kernel appends a page that reads "Temporary page!" to carry the hook's
#     material and reports "Temporary extra page added at the end". Measured on
#     the same document from a 9-page record: 7 pages.
#
# The .aux such a pass leaves holds the right count, so one more pass corrects
# either. A pass that outgrows its record prints stale numbers as well: the
# 6-page PDF above had "6 of 5" in its last footer and every contents entry one
# page low.
LASTPAGE_WRONG_PAGE = "Hook 'shipout/lastpage' executed on wrong page"
LASTPAGE_EXTRA_PAGE = "Temporary extra page added at the end"


def lastpage_unsettled(log_text):
    """True when a pass ended with the kernel's last-page guess wrong.

    The PDF that pass wrote is then wrong in one of the two ways described at
    LASTPAGE_WRONG_PAGE, and the pass has to be run again.

    Compared with the whitespace removed from both sides, as luamml_se_aborted
    does. Neither message is long enough for the engine to wrap it at 79
    columns today, and the comparison does not depend on that staying true.
    """
    flat = _FLATTEN(log_text or "")
    return (_FLATTEN(LASTPAGE_WRONG_PAGE) in flat
            or _FLATTEN(LASTPAGE_EXTRA_PAGE) in flat)


# luaotfload's verdict when it cannot claim a cache directory. See
# luaotfload_cache_aborted below for why a parallel build provokes it.
LUAOTFLOAD_CACHE_ABORT = "no writeable cache path, quiting"


def luaotfload_cache_aborted(log_text):
    """True when a run died before LaTeX started because luaotfload could not
    claim a cache path -- a startup race between concurrent engines, not a
    property of the document.

    luaotfload decides whether a $TEXMFCACHE entry is usable by writing a probe
    file into it, closing it and deleting it (fontloader-l-file.lua's
    file.is_writable; LuaTeX's lfs has no iswritablefile, so the probe is the
    implementation). The probe's name is a CONSTANT -- m_t_x_t_e_s_t.tmp -- so
    every concurrent engine writes and deletes the same path in the same
    directory. On Windows a delete leaves the name briefly unopenable, so a
    second process's io.open returns nil, luaotfload reads that as "not
    writable", runs off the end of the cache list and calls os.exit: no PDF, and
    a traceback instead of a LaTeX error. Measured at ~11% of probes under
    eight-way contention on one directory.

    Nothing document-side can prevent it and the paths cannot be separated (an
    engine pointed at a private $TEXMFCACHE fails this same check outright), so
    the answer is to notice it and spend the pass again. It is a startup
    failure, so the retry is cheap: nothing had been typeset yet.
    """
    return LUAOTFLOAD_CACHE_ABORT in (log_text or "")

# The marker the classes gate their accessible branches on (\ifdefined
# \TeXLibAccessibleMode). Defined on the command line, never in the source.
ACCESSIBLE_MACRO = ACCESSIBLE_DOCMETA + r"\def\TeXLibAccessibleMode{}"
ACCESSIBLE_MACRO_AF_ONLY = (
    ACCESSIBLE_DOCMETA_AF_ONLY + r"\def\TeXLibAccessibleMode{}"
)

# The marker alone, for documents that carry their own \DocumentMetadata.
ACCESSIBLE_MARKER_ONLY = r"\def\TeXLibAccessibleMode{}"


def accessible_macro_for(tex_path, se=True):
    """The accessible-build prefix appropriate for one document.

    The TeX Live 2026 kernel makes a second \\DocumentMetadata declaration a
    fatal error ("Two \\DocumentMetadata declarations"), where 2025 quietly
    tolerated the duplicate. A document that opens with its OWN declaration --
    the thesis template's documented layout, since the PDF/A + PDF/UA choices
    there are the author's to make -- keeps it, and receives only the
    \\TeXLibAccessibleMode marker. Everything else gets the full injected
    metadata as before. An unreadable file gets the full prefix: the build
    itself will fail loudly on the missing file either way.

    se=False asks for the AF-only fallback prefix, for the retry a caller makes
    after luamml_se_aborted() fires. A document carrying its own
    \\DocumentMetadata chooses its own MathML methods, so the retry cannot help
    it and se is moot there.
    """
    full = ACCESSIBLE_MACRO if se else ACCESSIBLE_MACRO_AF_ONLY
    try:
        with open(tex_path, "r", encoding="utf-8", errors="ignore") as f:
            source = f.read()
    except OSError:
        return full
    for line in source.splitlines():
        head = line.split("%", 1)[0]
        if "\\DocumentMetadata" in head:
            return ACCESSIBLE_MARKER_ONLY
    return full


# --- veraPDF conformance reporting ------------------------------------------
#
# The accessible build's conformance is checked by veraPDF, and BOTH consumers
# need to find the same binary: `smoke_test.py` validates with it, and the
# builder writes the human-readable report beside `<base>_accessible.pdf`.
# Declared here for the same reason as everything above -- the harness and the
# plugin cannot import each other.

# PDF/UA-2. The accessible build declares `pdfstandard={ua-2,a-4f}`, so ua2 is
# the flavour that actually matches what was asked for; veraPDF's `0`
# (autodetect) would silently fall back to a weaker profile on a file whose XMP
# claim is missing -- which is the very defect the check exists to catch.
VERAPDF_FLAVOUR = "ua2"

# Written beside each tagged PDF (<base>_accessible.pdf, and
# <base>_<variant>_accessible.pdf for a variant's twin), matching its
# `_accessible` stem so the pair sorts together in a file listing.
VERAPDF_REPORT_SUFFIX = "_accessible-report.html"

# The failed-check total as veraPDF's HTML report states it, in the table under
# "Validation information":  <td><b>Failed Checks:</b></td> <td>17</td>.
# The builder runs veraPDF once per tagged PDF, for that HTML, and the total is
# read from the same output: the XML report carries it as an attribute, and
# costs a second JVM launch per file. The markup is veraPDF's own stylesheet
# (1.30.2 here and in accessible.yml). A release that words the row differently
# makes verapdf_failed_checks return None, and a build then reports a failing
# file without a count. PASSED or FAILED is veraPDF's exit status alone.
_VERAPDF_FAILED_CHECKS_RE = re.compile(
    rb"Failed Checks:\s*</b>\s*</td>\s*<td[^>]*>\s*(\d+)\s*</td>")


def verapdf_failed_checks(report):
    """The failed-check total one veraPDF HTML report states, or None when the
    report has no such row. Takes the report as bytes or str."""
    if isinstance(report, str):
        report = report.encode("utf-8", "replace")
    match = _VERAPDF_FAILED_CHECKS_RE.search(report or b"")
    return int(match.group(1)) if match else None


def _verapdf_candidates():
    """Well-known install locations, in the order they should win.

    veraPDF ships as an IzPack installer that does NOT put itself on PATH, so
    `shutil.which` alone reports "not installed" on a machine where it plainly
    is -- the local smoke runs were soft-skipping conformance for exactly this
    reason while a full veraPDF sat in the user's home directory. `/opt/verapdf`
    is the conventional Linux root. CI's image installs it at
    `/opt/verapdf-<version>` instead, outside these roots, so that only
    `accessible.yml`, which puts it on PATH, runs it (`.github/ci-image/`).
    """
    home = os.path.expanduser("~")
    roots = [os.path.join(home, "verapdf")]
    if os.name == "nt":
        for env in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
            base = os.environ.get(env)
            if base:
                roots.append(os.path.join(base, "verapdf"))
        names = ("verapdf.bat", "verapdf")
    else:
        roots.append("/opt/verapdf")
        names = ("verapdf",)
    for root in roots:
        for name in names:
            yield os.path.join(root, name)


def find_verapdf():
    """Absolute path to the veraPDF CLI, or None. PATH wins over the guesses."""
    for name in ("verapdf", "verapdf.bat"):
        found = shutil.which(name)
        if found:
            return found
    for path in _verapdf_candidates():
        if os.path.isfile(path):
            return path
    return None


def verapdf_report_cmd(exe, pdf_path, fmt="html", itemize=False):
    """argv for one veraPDF run over `pdf_path`.

    `itemize` adds --success, which logs every PASSED check rather than only
    the failures. That is the difference between a 20 KB verdict and a ~1 MB
    document evidencing all 841 checks a conforming file satisfies -- the
    latter is what a reviewer asking for proof of conformance wants, and the
    former is what you want on every build. The file argument goes last.
    """
    cmd = [exe, "--flavour", VERAPDF_FLAVOUR, "--format", fmt]
    if itemize:
        cmd.append("--success")
    cmd.append(pdf_path)
    return cmd


# --- Inline-key fit -----------------------------------------------------------
# texlib_keyfit.lua warns when a solution in an inline key is taller than the
# answer space it is drawn into: either the page made room, and the key no
# longer matches the student copy, or the page could not, and the key has a page
# more. The instructor's copy has a third case: its answers fit, and the grading
# notes under them do not. In each the warning is one of many in a long log, and
# its detail is on the continuation lines, which a host's warning list does not
# keep. So the build reads the warnings back out of each lane's final log and
# gives them a block of their own in the summary. The patterns are the Lua's
# wording.

KEYFIT_HEAD_RE = re.compile(
    r"^Package texlib-solutions Warning: Page (\d+)(?: \(version (.+?)\))?"
    r"(?:: (?:a solution is|\d+ solutions are) too tall\.|"
    r": (room for grading notes)\.|"
    r" (cannot hold its solutions):)$")
KEYFIT_CONT = "(texlib-solutions)"
KEYFIT_SOLUTION_RE = re.compile(
    r"^(.+?): (\d+)pt (?:too tall|over)(?:; (.+))?$")
KEYFIT_NEED_RE = re.compile(r"^they need ([\d.]+)pt more room")
# The engine's max_print_line is 79: a longer line goes on in the next one. The
# lines the Lua writes have come out at 80 as well (Math 182's Exam 3).
LOG_WIDTHS = (79, 80)


def _unwrapped_log_lines(log_text):
    lines = (log_text or "").splitlines()
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        while (len(lines[i]) in LOG_WIDTHS and i + 1 < len(lines)
               and lines[i + 1]
               and not lines[i + 1].startswith((KEYFIT_CONT, "Package "))):
            i += 1
            line += lines[i]
        out.append(line)
        i += 1
    return out


def keyfit_notices(log_text):
    """One dict per key page whose solutions did not all fit, in log order.

    Keys: `page` (as the footer prints it), `version` (None in a document of
    one), `added` (True when the page could not hold its solutions and the key
    continues on an added page), `notes` (True when the answers fit and an
    instructor's copy made room for the grading notes under them), `short`
    (how many points a page with `added` lacked,
    as the log prints it, else None) and `solutions`: one (label, over,
    effect) per solution that ran over, with the label the student copy
    prints ("15b", or "a solution"), whole points, and what that did to the
    items after it ("what follows moved 12pt"; empty on an added page).
    """
    notices = []
    lines = _unwrapped_log_lines(log_text)
    i = 0
    while i < len(lines):
        head = KEYFIT_HEAD_RE.match(lines[i])
        i += 1
        if not head:
            continue
        notice = {"page": int(head.group(1)), "version": head.group(2),
                  "notes": bool(head.group(3)),
                  "added": bool(head.group(4)), "short": None,
                  "solutions": []}
        while i < len(lines) and lines[i].startswith(KEYFIT_CONT):
            body = lines[i][len(KEYFIT_CONT):].strip()
            i += 1
            m = KEYFIT_NEED_RE.match(body)
            if m:
                notice["short"] = m.group(1)
                continue
            m = KEYFIT_SOLUTION_RE.match(body)
            if m:
                notice["solutions"].append(
                    (m.group(1), int(m.group(2)), m.group(3) or ""))
        notices.append(notice)
    return notices


def keyfit_notice_text(notice):
    """A notice as one line of the build summary, without the PDF's name."""
    where = f"page {notice['page']}"
    if notice["version"]:
        where = f"version {notice['version']}, {where}"
    if notice["added"]:
        short = f" ({notice['short']}pt short)" if notice["short"] else ""
        tall = ", ".join(f"{label} ({over}pt)"
                         for label, over, _e in notice["solutions"])
        return (f"{where} cannot hold its solutions{short}; the key continues"
                f" on an added page. Too tall: {tall}")
    if notice["notes"]:
        made = "; ".join(
            (f"problem {label}" if label[:1].isdigit() else label)
            + f", {over}pt more than its blank"
            + (f" ({effect})" if effect else "")
            for label, over, effect in notice["solutions"])
        return f"{where}: room made for the grading notes of {made}"
    parts = []
    for label, over, effect in notice["solutions"]:
        name = f"problem {label}" if label[:1].isdigit() else label
        parts.append(f"{name} is {over}pt too tall"
                     + (f" ({effect})" if effect else ""))
    return f"{where}: " + "; ".join(parts)


# The notices above are about solutions drawn into a blank. Something else can
# push a problem onto the next page: a row of a multiple-choice key is the
# taller of the question and its solution, and a page of taller rows holds
# fewer of them. No solution is too tall for its blank then, and nothing was
# said: Math 182's Exam 1, version B, had a key of 13 pages for a paper of 12.
# So the build also counts each copy's pages. The count comes from the log and
# the .vmap, not from the PDF, which takes pypdf to read.

LOG_PAGES_RE = re.compile(r"\((\d+) pages?, *\d+ bytes\)")
LOG_OWN_PAGE_RE = re.compile(
    r"^TeXLib: instructor-only page(?: \(version (.+?)\))?$")


def log_page_count(log_text):
    """How many pages the run wrote, from its "Output written on <file> (N
    pages, M bytes)." line, or None. A long path wraps the line anywhere."""
    at = (log_text or "").rfind("\nOutput written on")
    if at < 0:
        return None
    m = LOG_PAGES_RE.search(re.sub(r"[\r\n]", "", log_text[at:]))
    return int(m.group(1)) if m else None


def log_own_pages(log_text):
    """{version: pages} of the pages only an instructor's copy has, the ones
    \\scorepage* prints. The version is "" in a document of one."""
    own = {}
    for line in (log_text or "").splitlines():
        m = LOG_OWN_PAGE_RE.match(line)
        if m:
            own[m.group(1) or ""] = own.get(m.group(1) or "", 0) + 1
    return own


def copy_page_counts(vmap_text, total, shows_key):
    """[(version, is_key, pages)] for each copy in a PDF of `total` pages.

    `vmap_text` is the build's .vmap, "version|stu-or-sol|start_page" in
    typeset order: a copy ends where the next one starts. Without one the PDF
    is a single copy, and `shows_key` says which kind.
    """
    starts = []
    for line in (vmap_text or "").splitlines():
        bits = line.strip().split("|")
        if len(bits) == 3 and bits[2].isdigit():
            starts.append((bits[0], bits[1] == "sol", int(bits[2])))
    if not starts:
        return [("", shows_key, total)]
    ends = [s[2] for s in starts[1:]] + [total + 1]
    return [(ver, is_key, end - start)
            for (ver, is_key, start), end in zip(starts, ends)]


def copy_pages_text(version, pages, student_pages, own=0):
    """One copy's page count against the student copy's, for the summary.
    `own` of its pages are score pages, which no other copy has."""
    where = f"version {version} has" if version else "has"
    score = (f" ({own} of them {'a score page' if own == 1 else 'score pages'})"
             if own else "")
    return (f"{where} {pages} page{'' if pages == 1 else 's'}{score}; the"
            f" student copy has {student_pages}")


# --- poppler lookup ---------------------------------------------------------
#
# The content suites read a built PDF back with poppler's pdftotext, and a
# suite that cannot find one soft-skips with exit 0. So when the lookup misses
# an installed poppler, the suite reports green having verified no content.
# The lookup was a private copy in five repo-root suites and version_diff.py,
# each ending in a TeX Live path pinned to 2025, and all six went blind
# together when TeX Live 2026 replaced it. Declared here, once, for every one
# of them and for Sublime/_testkit.py.

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _texlive_bin_globs():
    """Glob patterns for the bin directory of a default TeX Live install.

    The year is a wildcard. A pinned year works until the next TeX Live and
    then points at nothing.
    """
    if os.name == "nt":
        return [r"C:\texlive\*\bin\windows"]
    return []


def _poppler_candidates(tool):
    """Places a poppler `tool` may live, in the order they should win.

    PATH first. Then the directory of the TeX engine on PATH, because TeX Live
    for Windows ships poppler's tools beside lualatex and that follows the
    install wherever it is and whatever its year. Then the default TeX Live
    roots, newest year first, for a shell that has no engine on PATH either.
    """
    exe = tool + (".exe" if os.name == "nt" else "")
    found = shutil.which(tool)
    if found:
        yield found
    for engine in ("lualatex", "pdflatex"):
        beside = shutil.which(engine)
        if beside:
            yield os.path.join(os.path.dirname(beside), exe)
    for pattern in _texlive_bin_globs():
        for bindir in sorted(glob.glob(pattern), reverse=True):
            yield os.path.join(bindir, exe)


def _is_poppler(exe):
    """True when `exe -v` prints a poppler banner."""
    try:
        proc = subprocess.run([exe, "-v"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              creationflags=_NO_WINDOW, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return "poppler" in ((proc.stdout or "") + (proc.stderr or "")).lower()


def find_poppler(tool="pdftotext"):
    """Absolute path to a poppler-flavored `tool` (pdftotext/pdftoppm), or None.

    Git for Windows ships an xpdf-flavored pdftotext that shadows poppler's on
    PATH in Git Bash and silently lacks -bbox (it prints usage instead of
    erroring), so being first on PATH proves nothing. Each candidate is asked
    for its -v banner and the first one that says poppler wins.
    """
    seen = set()
    for cand in _poppler_candidates(tool):
        key = os.path.normcase(os.path.abspath(cand))
        if key in seen or not os.path.isfile(cand):
            continue
        seen.add(key)
        if _is_poppler(cand):
            return cand
    return None
