"""examples/manifest.py — every TeXLib example, declared exactly once.

WHY THIS FILE EXISTS

The example corpus was spread over four registries with four different
discovery mechanisms: `MODULES` (a hand-kept list), the scenario glob,
`SCENARIO_AREA_MODULE`, and `VISUAL_MODULES` — plus three separate expectation
dicts keyed by module. Adding an example meant remembering which subset of those
to touch, and adding one to the wrong subset failed silently: the example simply
never ran, and a green suite said nothing was wrong.

Everything is declared here now, once, tagged by what it is FOR. `smoke_test.py`
derives its structures from this list; the gallery reads the same list, so what
you can browse and what CI actually builds cannot drift apart.

The declaration is per DOCUMENT, and so are the derived expectation views: a
module directory may hold any number of examples, and each keeps its own
assertions. Keying those views by module alone reintroduced the very failure
above in a subtler form -- a second example in a directory silently replaced the
first one's assertions and had its own tokens checked against the first one's
PDF. `_check_unique_documents` guards what is left of that hazard.

WHAT LIVES WHERE

    examples/templates/<Module>/    the canonical document a user copies to
                                    start work, plus the data that document
                                    needs (its bank, gradebook, coursemeta,
                                    .bib). The class, its engine .lua and the
                                    library defaults it resolves by name (the
                                    *-instructions.tex files, Syllabi's policy
                                    statements) stay in <Module>/ — those are
                                    library assets, not example data.
    examples/fixtures/<Module>/     regression traps for one specific bug.
                                    Deliberately weird; a bad showcase.
    examples/scenarios/<area>/      one-configuration-each feature matrix.
                                    Deliberately minimal.
    examples/<Course>/              end-to-end course folders sharing one
                                    coursemeta.tex. Realistic, multi-document.

A template builds from outside its module directory the same way a course
folder does: smoke_test's CLASS_HOME_MODULE stages the class's library assets
into the build cwd. That mechanism already existed for examples/<Course>/, which
is why the move needed no new machinery.

Those four are not merged into one corpus on purpose: a good teaching example is
a poor regression fixture (too much going on to localise a failure), and a good
fixture is a terrible showcase. They are unified by DECLARATION, not by file.

TAGS

    smoke       build it in the module suite (smoke.yml, and locally)
    accessible  also build the tagged PDF/UA variant (accessible.yml)
    visual      pixel-diff it against tests/visual_refs/ (visual.yml)
    showcase    render it into the browsable class gallery

`smoke` implies `accessible`: the accessible gate runs the same corpus in a
second mode. `visual` is restricted to DETERMINISTIC output — autoexam and quiz
shuffle versions and pull random bank problems, so pixel-diffing them is noise.
"""


class Example:
    """One example document.

    module    registry key AND the directory the build stages from
    template  filename within that directory
    kind      "template" | "fixture" | "course"
    tags      see the module docstring
    expect    substrings that must appear in the rendered PDF text
    absent    substrings that must NOT appear (the negative mirror of expect)
    artifact  glob patterns for sidecars that must exist and be non-empty
    tagged    {standard structure type: count} the ACCESSIBLE build's structure
              tree must carry exactly, e.g. {"L": 11, "LI": 27}
    note      why this example exists at all -- the thing a list of paths loses
    """

    __slots__ = ("module", "template", "kind", "tags", "expect", "absent",
                 "artifact", "tagged", "note")

    def __init__(self, module, template, kind, tags,
                 expect=(), absent=(), artifact=(), tagged=None, note=""):
        self.module = module
        self.template = template
        self.kind = kind
        self.tags = frozenset(tags)
        self.expect = tuple(expect)
        self.absent = tuple(absent)
        self.artifact = tuple(artifact)
        self.tagged = dict(tagged or {})
        self.note = note


# Built by CI and shown in the class gallery.
_SMOKE = ("smoke", "accessible", "showcase")
_SMOKE_VISUAL = _SMOKE + ("visual",)

# Built by CI but NOT shown in the gallery. Fixtures are regression traps
# written to be deliberately weird -- a bare \documentclass{article} probing
# a metadata catch-all, a bank whose header wraps lines. They make excellent
# tests and terrible showcases, and putting them in the gallery would file
# them under class headings ("Metadata") that are not classes at all.
_FIXTURE = ("smoke", "accessible")

# Benchmark-only. `bench' is carried by NOTHING else -- not smoke, not
# accessible, not visual, not showcase -- so a document tagged with it alone is
# invisible to every CI gate and to the gallery, and is seen only by
# benchmark.py. That is the point: the picture-density fixture exists to give
# the benchmark a workload examples/ otherwise lacks (one tikzpicture in the
# whole corpus, against a thousand in a real teaching tree), and paying for it on
# every smoke build would be a poor trade for a document that showcases nothing.
_BENCH = ("bench",)


EXAMPLES = [
    # -- Module templates: the canonical copy-me documents --------------------
    Example("examples/templates/Bingo", "bingo-template.tex", "template", _SMOKE,
            expect=["Bingo", "Mark the free space"],
            note="The cells render math symbols, not text labels, so the "
                 "assertions key on the banner and how-to-play boilerplate "
                 "rather than grid coordinates."),
    Example("examples/templates/Exams", "autoexam-template.tex", "template", _SMOKE,
            expect=["Problem 1", "Problem 2"],
            note="Multi-version randomized exam; output is NOT deterministic, "
                 "so it is deliberately not tagged visual."),
    Example("examples/templates/Notes", "didactic-template.tex", "template", _SMOKE_VISUAL,
            expect=["Introduction", "Theorem"]),
    Example("examples/templates/Quizzes", "quiz-template.tex", "template", _SMOKE,
            expect=["Quiz"]),
    Example("examples/templates/Report Cards", "report-card-template.tex", "template", _SMOKE_VISUAL,
            expect=["Report Card"]),
    Example("examples/templates/Schedule", "schedule-template.tex", "template", _SMOKE_VISUAL,
            expect=["MONDAY", "WEEK", "Quiz 1", "Finals Week"],
            artifact=["*_schedule_grid.tex"],
            note="The grid artifact is a dependency-free content signal: it is "
                 "0 bytes exactly when render_grid produced no rows, which is "
                 "the empty-grid bug pdftotext alone would not catch."),
    Example("examples/templates/Syllabi", "syllabus-template.tex", "template", _SMOKE_VISUAL,
            expect=["Course Description", "Office Hours"],
            note="Carries its own metadata rather than the stub, so the "
                 "assertions key on stable section headings."),
    Example("examples/templates/Problem Sets", "pset-template.tex", "template", _SMOKE,
            expect=["Problem 1"]),
    Example("examples/templates/Bank", "bank-template.tex", "template", _SMOKE,
            expect=["Bank coverage", "Solution"],
            note="'Bank coverage' proves the summary rendered; 'Solution' "
                 "proves a cataloged solution rendered (the catalog always "
                 "shows solutions -- it is an instructor tool)."),
    Example("examples/templates/Thesis", "thesis-template.tex", "template", _SMOKE,
            expect=["Abstract", "Introduction", "Theorem 1.1",
                    "List of Tables", "Rudin"],
            note="Front matter in UNR's required order (Abstract i, then "
                 "Contents, List of Tables, List of Figures), a body chapter, "
                 "and a theorem head. 'Rudin' asserts the BIBLIOGRAPHY "
                 "rendered: smoke now runs biber between passes, and without "
                 "it \\printbibliography emits an empty list while the build "
                 "still reports success -- exactly the silent failure this "
                 "corpus exists to catch."),

    # -- Fixtures: regression traps, one bug each ------------------------------
    Example("examples/fixtures/Exams", "fix-test.tex", "fixture", _FIXTURE,
            expect=["Problem 1", "MULTILINEHEADEROK"],
            absent=["MLHEADERLEAK"],
            note="Exercises \\problem{id}[a=1,b=2] fix-overrides. The two "
                 "tokens are a pair: MULTILINEHEADEROK proves the wrapped "
                 "\\begin{problem}[meta] header rendered its stem, MLHEADERLEAK "
                 "proves the header continuation lines were skipped rather "
                 "than leaked into it."),
    Example("examples/fixtures/Exams", "cols-test.tex", "fixture", _FIXTURE,
            expect=["COLSSTEMMARK", "COLSPARTAMARK", "COLSPARTBMARK",
                    "COLSPARTCMARK", "COLSPARTDMARK"],
            note="{cols} around {parts}. No other document in the smoke corpus "
                 "uses the environment, so this is the tagged {cols} the "
                 "accessible gate builds and veraPDF validates. The four part "
                 "tokens prove the parts rendered: {cols} with bare \\ppart "
                 "and no inner {parts} drops every item and still builds "
                 "clean. veraPDF does not read layout, and a tagged copy set "
                 "in one column passes it; test_cols_tagged_layout.py builds "
                 "this document again and asserts the two columns."),
    Example("examples/fixtures/Perf", "picture-density.tex", "fixture", _BENCH,
            note="Benchmark workload, not a test: twelve ordinary lecture-notes "
                 "tikzpictures, so benchmark.py can measure per-picture cost. "
                 "Tagged `bench' alone, so no CI gate builds it. Changing the "
                 "picture count invalidates the committed per-picture baseline."),
    Example("examples/fixtures/Metadata", "metadata-test.tex", "fixture", _FIXTURE,
            expect=["CMOFFICEHOURSMARK", "CMLECTHALLMARK", "CMTANAMEMARK",
                    "SETCMDMARK", "METAALIASMARK"],
            note="course-metadata.sty's catch-all: one marker per auto-vivified "
                 "getter (coursemeta key, inline-loud, inline-quiet), plus "
                 "\\SetCourseTitle round-tripping and the \\meta->\\metasetup "
                 "alias still minting a key."),
    Example("examples/fixtures/Notes", "theorem-numbering.tex", "fixture", _FIXTURE,
            expect=["Theorem 1.1", "Definition 1.2", "Lemma 1.3",
                    "Theorem 2.1", "Definition 2.2"],
            note="Shared master counter, section-based, resetting per "
                 "\\section. All five must appear IN THIS FORM: per-family "
                 "counters would renumber Definition to 1.1, a flat scheme "
                 "would drop the '.1', and a missing reset would make the "
                 "section-2 boxes 1.4/1.5."),
    Example("examples/fixtures/Notes", "solution-numbering.tex", "fixture", _FIXTURE,
            expect=["Solution. LONESOLMARK",
                    "Solution 1. TWOSOLAMARK", "Solution 2. TWOSOLBMARK",
                    "Solution. MIXSOLMARK", "Answer 1. MIXANSAMARK",
                    "Answer 2. MIXANSBMARK", "Proof. MIXPFMARK"],
            absent=["Solution 3."],
            note="Labels number themselves within a problem. A lone lead-in "
                 "or box keeps 'Solution.'; two of one kind read 'Solution 1.' "
                 "and 'Solution 2.'. \\answer and \\ans share a count, "
                 "{answer} boxes count apart from {solution} boxes, and the "
                 "next worked environment restarts the box count. The totals "
                 "come from the .aux, so these hold after the second pass. "
                 "Only the inline lead-ins are asserted here: pdftotext sets a "
                 "box's header on a line of its own, so a substring cannot "
                 "tie it to its box. test_solution_numbering.py collapses the "
                 "whitespace and checks the boxes, the first pass and the "
                 "other classes."),
    Example("examples/fixtures/Notes", "tasks-tagging.tex", "fixture", _FIXTURE,
            expect=["GRIDMARK", "DISPLAYMARK", "COLUMNMARK", "RUNINMARK",
                    "PARTSMARK", "RICHMARK", "LABELMARK", "GATEDMARK"],
            tagged={"L": 11, "LI": 27, "LBody": 27},
            note="Nine {tasks} grids. The tasks package is not tagging-aware: "
                 "a tagged row was paragraphs nested in a paragraph, and the "
                 "accessible build failed ISO 32005 Table 5 (P-P and P-Part), "
                 "50 checks on this document. "
                 "texlib-tasks.sty retags a grid as a list. veraPDF asserts "
                 "the nesting; tagged= asserts that each of the 23 tasks is a "
                 "list item, which a legal tree of loose paragraphs would not "
                 "be. The other two lists and four items are the fixture's "
                 "own {parts} and {itemize}."),
    Example("examples/fixtures/Notes", "challenge-solution-display.tex", "fixture", _FIXTURE,
            expect=["ALIGNSTEMMARK", "BRACKETSTEMMARK", "INLINESTEMMARK",
                    "AFTERSTARMARK", "ANSWERSTEMMARK", "PROOFSTEMMARK",
                    "LISTAFTERMARK", "EXAMPLESTEMMARK", "EXAMPLESHOWNMARK",
                    "BOXSTEMMARK", "CLOSINGMARK"],
            absent=["ALIGNHIDDENMARK", "BRACKETHIDDENMARK", "INLINEHIDDENMARK",
                    "PROOFHIDDENMARK", "BOXHIDDENMARK"],
            note="A gated \\solution, \\answer or \\pf in {challenge}, "
                 "{challenge*} or {exercise} whose body ends on align* or "
                 "\\[...\\]. The display set the kernel's global @endpe flag "
                 "inside the discarded box, and in the tagged build "
                 "\\end{challenge} then closed a <text> that was never opened: "
                 "two tagpdf errors at \\end{document} (para hook counts "
                 "differ, no open structure), a PDF that still passed "
                 "veraPDF. The accessible gate builds with -halt-on-error, so "
                 "the errors fail it. absent= checks that the student copy "
                 "still drops every gated body; the {example} and the "
                 "{solution} box are controls that never failed."),
    Example("examples/fixtures/Notes", "teaching-aids.tex", "fixture", _FIXTURE,
            expect=["WHYCAREMARK", "GLANCEMARK", "RUSHMARK", "SLOGANINMARK",
                    "SLOGANAFTERMARK", "(why?)", "CHECKMARK", "RECALLMARK",
                    "ESSAYMARK", "WHYENTRYMARK", "Exercise 5.4.6",
                    "SKIPMARK", "Slogan 5.4.3"],
            absent=["UNUSEDWHYMARK"],
            note="Every aid of texlib-pedagogy.sty and texlib-examaids.sty "
                 "switched on. UNUSEDWHYMARK is an appendix entry no \\why "
                 "asks for, which must not print. 'Exercise 5.4.6' is a "
                 "\\cref to an exercise: cleveref had no name for one and "
                 "printed '??'. 'Slogan 5.4.3' is a numbered {slogan} on the "
                 "shared counter; the {slogan*} after it is unnumbered."),
    Example("examples/fixtures/Notes", "teaching-aids-off.tex", "fixture", _FIXTURE,
            expect=["RECALLMARK", "ESSAYMARK"],
            absent=["WHYCAREMARK", "GLANCEMARK", "RUSHMARK", "SLOGANINMARK",
                    "SLOGANAFTERMARK", "(why?)", "CHECKMARK", "WHYENTRYMARK",
                    "SKIPMARK", "Slogan"],
            note="The same body with every aid switched off by class option: "
                 "the boxes, slogans, links, appendix and check prompts go, "
                 "the blanks and lines stay."),
    Example("examples/fixtures/Exams", "exam-overview.tex", "fixture", _FIXTURE,
            expect=["Exam 1: What to Expect", "OVTOPICMARK", "Formula recall",
                    "OVSUMMARYMARK", "OVBANK", "5.4.6",
                    "OVSTUDYMARK", "5.4", "R.1", "R.7", "ii.",
                    "Each version of the exam has these pages",
                    "Answers will not propagate"],
            absent=["EXCHECKMARK", "EXRECALLMARK", "EXESSAYMARK",
                    "Solve each equation"],
            note="The exam overview handout (\\ShowOverview): descriptions "
                 "from a bank summary, a \\problemoverview note and a topic "
                 "fallback; a braced comma in a bank key; page labels under "
                 "\\shuffle[pages]; and no problem statement on the page."),
    Example("examples/fixtures/Exams", "exam-aids-review.tex", "fixture", _FIXTURE,
            expect=["EXCHECKMARK", "Check your answer", "EXRECALLMARK",
                    "EXESSAYMARK"],
            note="texlib-examaids.sty from a bank, in autoexam: \\checkanswer, "
                 "\\recallblank and \\essaylines."),
    Example("examples/fixtures/Exams", "exam-aids-exam.tex", "fixture", _FIXTURE,
            expect=["EXRECALLMARK", "EXESSAYMARK"],
            absent=["EXCHECKMARK", "Check your answer"],
            note="The review's bank with check-answers = false as a class "
                 "option: the prompts the bank carries are not printed."),
    Example("examples/fixtures/Schedule", "quiz-canceled.tex", "fixture", _FIXTURE,
            expect=["Quiz 3 (canceled)", "Quiz 5 (canceled)"],
            absent=["Quiz 2 (canceled)", "Quiz 4 (canceled)"],
            note="\\quizcanceled draws a line through the title, which a "
                 "screen reader does not announce, so the class adds the word "
                 "as text that is not painted. The tagged build runs the "
                 "box-grid renderer, the plain one tabularray; both must have "
                 "the word, on the canceled quizzes only."),
    Example("examples/fixtures/MathML", "nth-root-mathml.tex", "fixture", _FIXTURE,
            expect=["RADPRODUCTMARK", "RADQUOTIENTMARK", "RADCANCELMARK",
                    "RADEXPONENTMARK"],
            note="Two or more \\sqrt[n]{...} in ONE formula: the shape that "
                 "aborts a tagged build under mathml-SE, via a luamml 0.9.2 "
                 "use-after-free on the radical's delimiter and degree noads. "
                 "Two roots in SEPARATE formulas are fine, so nothing else in "
                 "the corpus trips it -- the suite ran 36/36 green while the "
                 "bug was live. Tagged accessible, so it is the one document "
                 "in the corpus that exercises the AF-only fallback end to "
                 "end: it passes by falling back, and a broken fallback shows "
                 "up here as a hard failure rather than as quieter math."),
    Example("examples/fixtures/MathML", "nth-root-toc.tex", "fixture", _FIXTURE,
            expect=["Contents", "TOPICMARK1:", "TOPICMARK48:", "RADTOCMARK"],
            note="The nth-root abort in a document whose table of contents "
                 "adds a page: 5 pages on a pass that starts with no .toc, 6 "
                 "after. The aborted pass leaves the .toc empty, and the pass "
                 "that gains the page writes a PDF whose last page fails "
                 "clause 8.2.2 (54 checks) until one more pass runs. It passes "
                 "here because this harness retries in an empty directory and "
                 "reruns while the log asks. The builder core is held to the "
                 "same shape, across two builds, by "
                 "Sublime/test_accessible_settle_integration.py."),

    # -- Course folders: end-to-end realism ------------------------------------
    # Build-only (no expect): they share one coursemeta.tex across several
    # documents, so there is no single per-module text token to assert.
    Example("examples/Math181-Fall2026", "lecture-01-limits.tex", "course", _SMOKE),
    Example("examples/Math181-Fall2026", "quiz-01.tex", "course", _SMOKE),
    Example("examples/Math181-Fall2026", "exam-01.tex", "course", _SMOKE),
    Example("examples/Math181-Fall2026", "syllabus.tex", "course", _SMOKE),
    Example("examples/Math181-Fall2026", "schedule.tex", "course", _SMOKE),
]


# Scenario <area> -> the module whose .cls/.lua it builds on. Scenarios are
# discovered by glob (examples/scenarios/<area>/<name>/template.tex) rather than
# listed here: they are numerous, uniform, and adding one should not need a
# registry edit. This mapping is the one thing the glob cannot infer.
SCENARIO_AREA_MODULE = {
    "schedule": "Schedule",
    "report-cards": "Report Cards",
    "syllabi": "Syllabi",
    "notes": "Notes",
    "quiz": "Quizzes",
    "exam": "Exams",
    "pset": "Problem Sets",
    "bingo": "Bingo",
    "bank": "Bank",
    "thesis": "Thesis",
}


# ---------------------------------------------------------------------------
# Declaration self-check
# ---------------------------------------------------------------------------

def _check_unique_documents(examples):
    """Reject two entries declaring the same (module, template).

    The expectation views below are keyed by that pair, so a duplicate would
    silently overwrite the first entry's assertions with the second's -- the
    same class of failure this file exists to eliminate, one level down.
    Raising at import means a bad declaration is a hard error in smoke_test,
    the gallery and the builder suite alike, rather than a green run that
    checked less than it claimed to.
    """
    seen = set()
    dupes = []
    for e in examples:
        key = (e.module, e.template)
        if key in seen:
            dupes.append("/".join(key))
        seen.add(key)
    if dupes:
        raise ValueError(
            "examples/manifest.py: duplicate example declaration(s): "
            + ", ".join(sorted(set(dupes)))
            + ". Each document is declared exactly once; merge the entries.")


_check_unique_documents(EXAMPLES)


# ---------------------------------------------------------------------------
# Derived views. smoke_test.py consumes these so its build logic is untouched.
#
# The expectation views are keyed by (module, template) -- the DOCUMENT -- not
# by module alone. A module directory holds however many documents it holds:
# examples/Math181-Fall2026 has five, and a fixture directory grows a second
# fixture the moment a second bug needs trapping. Under a module-only key the
# later entry REPLACED the earlier one, so the first document's assertions
# vanished and the survivor's tokens were asserted against the wrong PDF -- a
# green suite checking something nobody wrote. This bit for real on 2026-08-31,
# when a second fixture beside examples/fixtures/Notes/theorem-numbering.tex
# silently disabled its five numbering assertions.
# ---------------------------------------------------------------------------

def modules(tag="smoke"):
    """[(module, template)] for every example carrying `tag`, in declaration order."""
    return [(e.module, e.template) for e in EXAMPLES if tag in e.tags]


def expect_text():
    """{(module, template): [substring]} -- documents with no assertions omitted."""
    return {(e.module, e.template): list(e.expect) for e in EXAMPLES if e.expect}


def expect_absent():
    """{(module, template): [substring]} -- the negative mirror of expect_text."""
    return {(e.module, e.template): list(e.absent) for e in EXAMPLES if e.absent}


def expect_artifact_nonempty():
    """{(module, template): [glob]} -- sidecars that must exist and be non-empty."""
    return {(e.module, e.template): list(e.artifact) for e in EXAMPLES if e.artifact}


def expect_tagged():
    """{(module, template): {structure type: count}} for the accessible build."""
    return {(e.module, e.template): dict(e.tagged) for e in EXAMPLES if e.tagged}


def visual_modules():
    """Modules whose output is deterministic enough to pixel-diff."""
    return {e.module for e in EXAMPLES if "visual" in e.tags}


def showcase():
    """Examples the class gallery renders, in declaration order."""
    return [e for e in EXAMPLES if "showcase" in e.tags]
