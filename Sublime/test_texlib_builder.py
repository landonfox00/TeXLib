#!/usr/bin/env python3
"""
Standalone logic test for texlib_builder.py -- no Sublime / LaTeXTools needed.

It stubs the LaTeXTools PdfBuilder base class, imports TexlibBuilder, and drives
its commands() coroutine over synthetic documents to verify the decision logic:
engine selection, --texlib-mode extraction, \\versions parsing, and the
assembled command lines.

What this CAN'T check: whether a .sublime-build variant's `options` actually
reaches self.options inside a real LaTeXTools build -- only a live Sublime build
confirms that. This harness covers the builder's "brain"; the README's manual
test steps cover the Sublime wiring.

Run:  python test_texlib_builder.py     (exit code = number of failures)
"""

import hashlib
import json
import os
import re
import shutil
import sys
import types
import tempfile

# --- 0. Refuse to run inside Sublime Text -----------------------------------
# This file is a standalone test, NOT a Sublime plugin. If Sublime auto-loads
# it from Packages/User/, the stub-install code below would overwrite the real
# LaTeXTools.PdfBuilder with a fake one, and texlib_builder.py would then
# subclass the fake -- breaking builder registration ("Cannot find builder
# texlib"). Detect that we're inside Sublime and exit cleanly.
if "sublime" in sys.modules:  # only true inside Sublime's plugin host
    print(
        "test_texlib_builder.py was loaded by Sublime, but this is a "
        "standalone test, not a plugin. Move it out of Packages/User/ "
        "(e.g. back to TeXLib/Sublime/ where it belongs)."
    )
    # Do NOT define any classes, do NOT call any setup, do NOT raise (raising
    # would clutter the console). Just stop module execution here.
    raise SystemExit  # caught silently by Sublime's plugin loader


# --- 1. Stub the LaTeXTools PdfBuilder base class ---------------------------

from _testkit import install_native_builder, without_defer  # noqa: E402
TexlibBuilder = install_native_builder()
from texlib_build import (  # noqa: E402  (native core)
    GRADEBOOK_SHEETS, MAX_RERUNS, STATE_ONLY_RERUNS, TexlibBuildCore, _surname,
)
import texlib_build as _tb  # noqa: E402  (module handle: stubbing in case (y))


# --- 2. Harness ------------------------------------------------------------

# The builder object the last harness call drove, for the few assertions that
# are about host-facing STATE rather than the command stream.
_LAST_BUILDER = [None]


def run_builder(doc_src, options=None, engine="pdflatex", aux_files=None):
    """Build a TexlibBuilder over a synthetic document; return (commands, display).

    `commands` is the list of (command_list, message) tuples the builder would
    run. We feed exit status 0 back for every command (so no rerun fires, since
    self.out is empty).

    `aux_files` (optional) maps filename -> contents to pre-create in the tex
    dir before building -- used to exercise the biber change-detection path
    (e.g. a doc.bcf / doc.bbl / doc.bcf.texlibhash trio).

    With no `options`, the mode is `base', NOT `default'. Every case that
    passes none is about the single-compile path -- engine selection, the
    biber cache, the rerun loop -- and `default' now fans out into a whole
    variant set, which would drown those assertions in unrelated commands.
    The fan-out has its own cases below (see the variant-plan section); do not
    "fix" a fan-out test by relying on this helper's default.

    The precompiled-preamble cache is switched OFF for every case here. These
    are logic tests over the command list, and texlib_format_cache.ensure()
    shells out to `pdftex -ini` to dump a real ~8 MB format -- which made the
    quick-mode case pass for the wrong reason (the cache absorbs the deferral
    flags into the image, so the argument went back to a bare filename) and put
    a multi-second engine run inside a suite that otherwise starts no engine at
    all. The cache has its own dedicated cases further down.
    """
    os.environ["TEXLIB_NO_FORMAT_CACHE"] = "1"
    tmp = tempfile.mkdtemp(prefix="texlib_bt_")
    tex_path = os.path.join(tmp, "doc.tex")
    with open(tex_path, "w", encoding="utf-8") as fh:
        fh.write(doc_src)
    for name, contents in (aux_files or {}).items():
        with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
            fh.write(contents)

    b = TexlibBuilder()
    b.tex_root = tex_path
    b.tex_name = "doc.tex"
    b.base_name = "doc"
    b.tex_dir = tmp
    b.engine = engine
    # `base', not `default': these harnesses exercise the single-compile path
    # and `default' now fans out into a variant set. See run_builder's docstring.
    b.options = list(options if options is not None
                     else ["--texlib-mode=base"])
    b.out = ""  # empty -> rerun loop never fires

    cmds = []
    gen = b.commands()
    try:
        item = next(gen)
        while True:
            cmds.append(item)
            item = gen.send(0)
    except StopIteration:
        pass
    return cmds, getattr(b, "_displayed", "")


def drive_builder(doc_src, options=None, engine="pdflatex",
                  seed_files=None, steps=None, settings=None):
    """Drive commands() with a scripted side-effect timeline -> (cmds, disp, tmp).

    run_builder feeds empty output, so the biber/rerun branches never fire. This
    harness instead simulates a real multi-pass build so those branches execute
    and the FULL command sequence can be asserted:

      seed_files : {name: contents} written to the tex dir BEFORE the build,
                   to mimic artifacts a previous build left behind
                   (e.g. a doc.bbl + doc.bcf.texlibhash that lets biber skip).
                   A name may carry directories (variants/student/doc.bbl);
                   they are created.
      settings   : builder_settings for the build, when a case needs one
                   (e.g. accessible_report off, so no veraPDF runs over a
                   fake PDF).
      steps      : list aligned to the yielded commands. steps[i] is applied
                   AFTER the i-th command is yielded and BEFORE the next send(),
                   so it models what that command "did":
                     {"out":    "<engine output the builder will inspect>",
                      "write":  {name: contents},  # aux files the pass created
                      "remove": [names]}           # aux files it deleted
                   Entries past the end of the list default to clean output
                   (out="") with no file changes.

    The builder reads biber state from the filesystem (.bcf/.bbl/.texlibhash in
    the tex dir, since no aux_directory is set) and rerun state from self.out --
    both of which this harness controls per step.
    """
    tmp = tempfile.mkdtemp(prefix="texlib_sim_")
    tex_path = os.path.join(tmp, "doc.tex")
    with open(tex_path, "w", encoding="utf-8") as fh:
        fh.write(doc_src)
    for name, contents in (seed_files or {}).items():
        os.makedirs(os.path.dirname(os.path.join(tmp, name)), exist_ok=True)
        with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
            fh.write(contents)

    b = TexlibBuilder()
    b.tex_root = tex_path
    b.tex_name = "doc.tex"
    b.base_name = "doc"
    b.tex_dir = tmp
    b.engine = engine
    # `base', not `default': these harnesses exercise the single-compile path
    # and `default' now fans out into a variant set. See run_builder's docstring.
    b.options = list(options if options is not None
                     else ["--texlib-mode=base"])
    if settings is not None:
        b.builder_settings = settings
    b.out = ""
    _LAST_BUILDER[0] = b

    steps = steps or []

    def apply(i):
        step = steps[i] if i < len(steps) else {}
        for name in step.get("remove", []):
            try:
                os.remove(os.path.join(tmp, name))
            except OSError:
                pass
        for name, contents in step.get("write", {}).items():
            # A lane's file (variants/student/doc.pdf): the lane directory
            # exists by the time its step lands, but create it regardless so a
            # mis-timed step fails an assertion rather than the harness.
            os.makedirs(os.path.dirname(os.path.join(tmp, name)), exist_ok=True)
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(contents)
        b.out = step.get("out", "")

    cmds = []
    gen = b.commands()
    try:
        item = next(gen)
        i = 0
        while True:
            cmds.append(item)
            apply(i)
            i += 1
            item = gen.send(0)
    except StopIteration:
        pass
    return cmds, getattr(b, "_displayed", ""), tmp


def heads(cmds):
    """The first token (engine name or 'biber') of each yielded command."""
    return [c[0][0] for c in cmds]


def _md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def _fp(bcf_content, datasources=None):
    """Expected biber-inputs fingerprint for a .bcf (with optional .bib
    datasources), mirroring TexlibBuilder._biber_inputs_hash -- including the
    biber-version suffix when biber is on PATH, so cache-skip tests stay valid
    on machines with or without biber installed."""
    parts = [_md5(bcf_content)]
    for name, content in (datasources or {}).items():
        parts.append(name + ":" + _md5(content))
    ver = TexlibBuilder._biber_version()
    if ver:
        parts.append("biber:" + ver)
    return "|".join(parts)


_PASS = 0
_FAIL = 0


def check(label, condition, detail=""):
    global _PASS, _FAIL
    if condition:
        _PASS += 1
        print(f"  PASS  {label}")
    else:
        _FAIL += 1
        print(f"  FAIL  {label}")
        if detail:
            print(f"        {detail}")


# --- 3. Test cases ---------------------------------------------------------

def main():
    print("TeXLib builder logic tests\n")

    # (a) plain article -> pdflatex, default mode, plain filename arg
    cmds, _ = run_builder(r"\documentclass{article}\begin{document}x\end{document}")
    check("article -> pdflatex", bool(cmds) and cmds[0][0][0] == "pdflatex", cmds)
    check("article -> plain filename arg, no mode macro",
          bool(cmds) and without_defer(cmds[0][0][-1]) == "doc.tex", cmds)
    check("article -> exactly one build", len(cmds) == 1, f"{len(cmds)} builds")

    # (b) autoexam with no magic comment -> forced lualatex + -shell-escape
    cmds, disp = run_builder(r"\documentclass{autoexam}\begin{document}x\end{document}")
    check("autoexam -> forced lualatex", bool(cmds) and cmds[0][0][0] == "lualatex", cmds)
    check("autoexam -> -shell-escape present",
          bool(cmds) and "-shell-escape" in cmds[0][0], cmds)
    check("autoexam -> 'requires lualatex' message shown",
          "requires lualatex" in disp, repr(disp))

    # (c) didactic + --texlib-mode=key -> \def\ShowKey{} injected
    cmds, _ = run_builder(r"\documentclass{didactic}\begin{document}x\end{document}",
                          options=["--texlib-mode=key"])
    arg = cmds[0][0][-1] if cmds else ""
    check("mode=key -> \\def\\ShowKey{} injected", r"\def\ShowKey{}" in arg, arg)
    check("mode=key -> \\input{doc.tex} present", r"\input{doc.tex}" in arg, arg)
    check("mode=key -> --texlib-mode token NOT passed to engine",
          not any("--texlib-mode" in str(x) for x in cmds[0][0]), cmds[0][0])

    # (d) pset + student mode
    cmds, _ = run_builder(r"\documentclass{pset}\begin{document}x\end{document}",
                          options=["--texlib-mode=student"])
    check("mode=student -> \\def\\StudentMode{}",
          r"\def\StudentMode{}" in cmds[0][0][-1], cmds)

    # (e) a real engine option survives alongside the mode token
    cmds, _ = run_builder(r"\documentclass{article}\begin{document}x\end{document}",
                          options=["--texlib-mode=draft", "-halt-on-error"])
    check("real option -halt-on-error preserved",
          "-halt-on-error" in cmds[0][0], cmds[0][0])
    check("mode=draft -> \\def\\ShowDraft{}",
          r"\def\ShowDraft{}" in cmds[0][0][-1], cmds[0][0][-1] if cmds else "")

    # (h) %!TeX program respected (LaTeXTools resolves it into self.engine)
    cmds, _ = run_builder(r"\documentclass{article}\begin{document}x\end{document}",
                          engine="lualatex")
    check("self.engine=lualatex respected",
          bool(cmds) and cmds[0][0][0] == "lualatex", cmds)

    # (i) quiz + pdflatex -> overridden to lualatex (quiz requires it)
    cmds, _ = run_builder(r"\documentclass{quiz}\begin{document}x\end{document}",
                          engine="pdflatex")
    check("quiz + pdflatex -> overridden to lualatex",
          bool(cmds) and cmds[0][0][0] == "lualatex", cmds)

    # (j) unknown mode -> falls back to default (no macro), with a warning
    cmds, disp = run_builder(r"\documentclass{article}\begin{document}x\end{document}",
                             options=["--texlib-mode=bogus"])
    check("unknown mode -> no macro injected (plain filename)",
          bool(cmds) and without_defer(cmds[0][0][-1]) == "doc.tex", cmds)
    check("unknown mode -> warning shown", "unknown build mode" in disp, repr(disp))

    # (j1b) The variant fan-out. `default' is no longer one compile: it builds
    # the base, reads the .buildmeta sidecar the base just wrote, and dispatches
    # one compile per planned variant plus a tagged twin of each. These cases
    # replace the incidental coverage the base-mode repoint above removed.
    PSET = r"\documentclass{pset}\begin{document}x\end{document}"

    def _args(cmds):
        return [c[0][-1] for c in cmds]

    # No sidecar (a class that loads no TeXLib build package, or a build that
    # died before \end{document}): plan nothing, say so, still pair the tagged
    # twin -- that pairing predates the fan-out and is what `accessible' did.
    cmds, disp = run_builder(PSET, options=["--texlib-mode=default"])
    check("fan-out/no sidecar -> base + its tagged twin only",
          len(cmds) == 3, f"{len(cmds)} builds: {_args(cmds)}")
    check("fan-out/no sidecar -> says why it planned nothing",
          "no .buildmeta sidecar" in disp, repr(disp[:300]))

    # A sidecar declaring all three, with solution content present.
    FULL_META = ("variants=student,solutions,instructor\n"
                 "has-solutions=1\nhas-rubric=1\n"
                 "has-commonerrors=0\nhas-partsolution=0\n")
    cmds, disp = run_builder(PSET, options=["--texlib-mode=default"],
                             aux_files={"doc.buildmeta": FULL_META})
    args = " ".join(_args(cmds))
    check("fan-out -> student variant compiled",
          r"\def\StudentMode{}" in args, args[:400])
    check("fan-out -> solutions variant is the STUDENT key (\\ShowKey)",
          r"\def\ShowKey{}" in args, args[:400])
    check("fan-out -> instructor variant carries rubric + \\InstructorMode",
          r"\def\ShowRubric{}" in args and r"\def\InstructorMode{}" in args,
          args[:400])
    # Count output DIRECTORIES, not commands: every variant is a fixed 2-pass
    # build, so counting commands double-counts each one.
    a11y_dirs = {c for cmd in cmds for c in cmd[0]
                 if str(c).startswith("-output-directory=")
                 and str(c).endswith("-a11y")}
    check("fan-out -> tagged twin for the base and each variant",
          len(a11y_dirs) == 4, sorted(a11y_dirs))

    # (j1c) THE BIBLIOGRAPHY IN A LANE. Every lane compiles into its own
    # directory, and that is where the engine looks for doc.bbl -- so a
    # biblatex document's variants and tagged twins had no bibliography at
    # all, and nothing said so (the tagged twin of a 247-page paper shipped
    # six pages short, with a passing PDF/UA gate). The base build's .bbl is
    # copied into every lane before its first pass; a lane that produced a
    # PDF without one -- or whose log shows it was not read, or that still
    # asks for Biber -- fails the build through build_errors.
    def _read(path):
        try:
            with open(path, encoding="utf-8") as fh:
                return fh.read()
        except OSError:
            return None

    NO_REPORT = {"accessible_report": False}   # no veraPDF over a fake PDF
    _, disp, tmp = drive_builder(
        PSET, options=["--texlib-mode=default"], settings=NO_REPORT,
        seed_files={"doc.buildmeta": FULL_META, "doc.bbl": "base-bbl",
                    # left by an earlier build; the seed must overwrite it
                    "variants/student/doc.bbl": "stale"})
    lane_dirs = sorted(os.listdir(os.path.join(tmp, "variants")))
    check("lane bbl: seven lanes -- base twin, three variants, each twice",
          len(lane_dirs) == 7, lane_dirs)
    check("lane bbl: every lane was seeded with the base .bbl before it ran",
          bool(lane_dirs) and all(
              _read(os.path.join(tmp, "variants", d, "doc.bbl")) == "base-bbl"
              for d in lane_dirs),
          [(d, _read(os.path.join(tmp, "variants", d, "doc.bbl")))
           for d in lane_dirs])
    check("lane bbl: no lane produced a PDF, so none was judged",
          _LAST_BUILDER[0].build_errors == [] and "ERROR" not in disp,
          _LAST_BUILDER[0].build_errors)

    # (j1d) THE RERUN FLAG IN A LANE. When biblatex asks for Biber it writes
    # \abx@aux@read@bblrerun and the .bbl checksum into the .aux, and it
    # re-requests on the next run unless that checksum changed. A lane never
    # runs Biber -- it is seeded with the base .bbl, regenerated byte-identical
    # -- so a flag left in a lane's .aux by one build (the first after the
    # citation set changed) re-requested on every later build, failing it
    # through _check_lane_bibliography with a complete .bbl in hand. Seeding
    # now strips the two lines and leaves everything else in the .aux alone.
    _, disp, tmp = drive_builder(
        PSET, options=["--texlib-mode=default"], settings=NO_REPORT,
        seed_files={"doc.buildmeta": FULL_META, "doc.bbl": "base-bbl",
                    "variants/student/doc.aux":
                        "\\relax\n\\abx@aux@read@bblrerun\n"
                        "\\abx@aux@read@bbl@mdfivesum{5EC996038C25}\n"
                        "\\newlabel{x}{{1}{1}}\n"})
    aux = _read(os.path.join(tmp, "variants", "student", "doc.aux")) or ""
    check("lane aux: seeding strips biblatex's rerun request, keeps the rest",
          "bblrerun" not in aux and "mdfivesum" not in aux
          and "\\newlabel{x}" in aux and "\\relax" in aux,
          aux)

    # No base .bbl (no bibliography): nothing is seeded, and a lane's leftover
    # from a build whose document still had one is removed rather than read
    # back by biblatex as current.
    _, disp, tmp = drive_builder(
        PSET, options=["--texlib-mode=default"], settings=NO_REPORT,
        seed_files={"doc.buildmeta": FULL_META,
                    "variants/base-a11y/doc.bbl": "stale"})
    check("lane bbl: no base .bbl -> no lane has one (a stale one is removed)",
          not any(os.path.exists(os.path.join(tmp, "variants", d, "doc.bbl"))
                  for d in os.listdir(os.path.join(tmp, "variants"))),
          os.listdir(os.path.join(tmp, "variants", "base-a11y")))
    check("lane bbl: no base .bbl -> no error either",
          _LAST_BUILDER[0].build_errors == [], _LAST_BUILDER[0].build_errors)

    # The check. The serial fan-out yields: base (0); base-a11y (1, 2); then
    # student (3, 4), solutions (5, 6), instructor (7, 8); then their tagged
    # twins from 9. A step lands after its command is yielded and before the
    # core resumes into _copy_back_variant, so step N stages what lane pass N
    # left on disk. Four lanes produce a PDF: three are wrong in the three
    # recognised ways, the fourth is fine.
    BIBER_ASK = ("Package biblatex Warning: Please (re)run Biber on the file:"
                 "\n(biblatex)                doc\n")
    # A lane that wrote its PDF says so last in its log; a log without the
    # line is a pass that died (see LOG_OUTPUT_WRITTEN).
    _WROTE = "Output written on doc.pdf (1 page, 1234 bytes).\n"
    steps = [{} for _ in range(15)]
    steps[4] = {"write": {"variants/student/doc.pdf": "%PDF-fake\n%%EOF\n"},
                "remove": ["variants/student/doc.bbl"]}
    steps[6] = {"write": {"variants/solutions/doc.pdf": "%PDF-fake\n%%EOF\n",
                          "variants/solutions/doc.log":
                              "(./doc.tex\nNo file doc.bbl.\n)\n" + _WROTE}}
    steps[8] = {"write": {"variants/instructor/doc.pdf": "%PDF-fake\n%%EOF\n",
                          "variants/instructor/doc.log": BIBER_ASK + _WROTE}}
    steps[10] = {"write": {"variants/student-a11y/doc.pdf": "%PDF-fake\n%%EOF\n",
                           "variants/student-a11y/doc.log":
                               "(./doc.tex\n)\n" + _WROTE}}
    cmds, disp, tmp = drive_builder(
        PSET, options=["--texlib-mode=default"], settings=NO_REPORT,
        seed_files={"doc.buildmeta": FULL_META, "doc.bbl": "base-bbl"},
        steps=steps)
    errs = _LAST_BUILDER[0].build_errors
    check("lane bbl: 15 commands as laid out above (else the steps miss)",
          len(cmds) == 15, [c[1] for c in cmds])
    check("lane bbl: a lane whose .bbl is gone fails the build",
          any("variant 'student' has no doc.bbl" in e for e in errs), errs)
    check("lane bbl: a lane whose log says `No file doc.bbl.' fails the build",
          any("variant 'solutions' did not read doc.bbl" in e for e in errs),
          errs)
    check("lane bbl: a lane still asking for Biber fails the build",
          any("variant 'instructor' still asks for Biber" in e for e in errs),
          errs)
    check("lane bbl: exactly those three -- the clean lane passes",
          len(errs) == 3 and not any("(tagged)" in e for e in errs), errs)
    check("lane bbl: each failure is displayed as a TeXLib ERROR line",
          disp.count("TeXLib: ERROR --") == 3, disp)

    # The `accessible' mode's tagged half has a directory of its own (a11y/),
    # seeded and judged the same way: normal half (0), tagged (1, 2).
    _, disp, tmp = drive_builder(
        PSET, options=["--texlib-mode=accessible"], settings=NO_REPORT,
        seed_files={"doc.bbl": "base-bbl"})
    check("lane bbl: the accessible tagged half is seeded too",
          _read(os.path.join(tmp, "a11y", "doc.bbl")) == "base-bbl",
          os.listdir(tmp))
    _, disp, tmp = drive_builder(
        PSET, options=["--texlib-mode=accessible"], settings=NO_REPORT,
        seed_files={"doc.bbl": "base-bbl"},
        steps=[{}, {}, {"write": {"a11y/doc.pdf": "%PDF-fake\n%%EOF\n"},
                        "remove": ["a11y/doc.bbl"]}])
    errs = _LAST_BUILDER[0].build_errors
    check("lane bbl: an accessible half without its .bbl fails the build",
          len(errs) == 1 and "the tagged half has no doc.bbl" in errs[0], errs)

    # (k1p) PARALLEL LANES. A host may offer run_parallel; the core then hands
    # it the independent variant compiles instead of yielding them one pass at
    # a time. The LaTeXTools adapter is driven by LaTeXTools' own serial runner
    # and never gets one, so the serial path has to stay exactly as it was --
    # which is the real risk here, and what most of these assert.
    def run_parallel_builder(doc_src, options, aux, jobs=4, out=""):
        """run_builder, but with a capturing run_parallel installed.

        `out` is fed back as the engine output after every pass, which is
        how the mathml-SE abort is simulated.
        """
        tmp = tempfile.mkdtemp(prefix="texlib_par_")
        with open(os.path.join(tmp, "doc.tex"), "w", encoding="utf-8") as fh:
            fh.write(doc_src)
        for name, contents in (aux or {}).items():
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(contents)
        b = TexlibBuilder()
        b.tex_root = os.path.join(tmp, "doc.tex")
        b.tex_name, b.base_name, b.tex_dir = "doc.tex", "doc", tmp
        b.engine, b.out = "pdflatex", out
        b.options = list(options)
        b.builder_settings = {"build_jobs": jobs}
        seen = []
        b.run_parallel = lambda lanes, n: seen.append((lanes, n))
        yielded = []
        gen = b.commands()
        try:
            item = next(gen)
            while True:
                yielded.append(item)
                item = gen.send(0)
        except StopIteration:
            pass
        return yielded, seen, getattr(b, "_displayed", "")

    serial, _ = run_builder(PSET, options=["--texlib-mode=default"],
                            aux_files={"doc.buildmeta": FULL_META})
    par, batches, pdisp = run_parallel_builder(
        PSET, ["--texlib-mode=default"], {"doc.buildmeta": FULL_META})

    check("parallel: the core handed the host exactly one batch",
          len(batches) == 1, len(batches))
    lanes, jobs = batches[0] if batches else ([], 0)
    # student/solutions/instructor, each normal and tagged.
    check("parallel: six lanes -- three variants, normal and tagged",
          len(lanes) == 6, [l[0] for l in lanes])
    check("parallel: every lane is the variant's two settle passes",
          all(len(cmds) == 2 and cmds[0] == cmds[1] for _l, cmds, _a in lanes),
          [(l, len(c)) for l, c, _a in lanes])
    check("parallel: job count is passed through from build_jobs",
          jobs == 4, jobs)

    # The base compile and the base tagged twin stay in the serial stream: the
    # twin's run 1 is the mathml-SE probe every other tagged lane depends on.
    par_args = " ".join(str(x) for c in par for x in c[0])
    check("parallel: base tagged twin still built serially (it is the probe)",
          "base-a11y" in par_args, par_args[-200:])
    check("parallel: no VARIANT compile left in the serial stream",
          not any(t in par_args for t in ("student-a11y", "solutions-a11y",
                                          "instructor-a11y")),
          par_args[-300:])

    # THE load-bearing one: a lane's command must be byte-identical to the one
    # the serial path would have run. If these drift, "it works when I build it
    # normally" becomes the hardest bug in the repo to see.
    def _outdir(cmd):
        for x in cmd:
            if str(x).startswith("-output-directory="):
                return os.path.basename(str(x))
        return ""

    # The two harness runs use different scratch directories, so compare the
    # commands with that one difference normalised away -- everything else,
    # including flags, engine and prefix, has to be identical.
    def _norm(cmd):
        return tuple(re.sub(r"texlib_(?:bt|par)_[A-Za-z0-9_]+", "<TMP>", str(x))
                     for x in cmd)

    # Each lane must also carry its OWN output directory as its aux dir. The
    # engines' Lua scratch is named from \jobname, which every lane shares, so
    # lanes pointed at one directory splice each other's served problem bodies
    # -- an error that only appears under parallelism and looks like broken
    # source. Regression: the variant fan-out silently corrupted every
    # solutions/instructor PDF while the base build stayed clean.
    def _outdir_full(cmd):
        for x in cmd:
            if str(x).startswith("-output-directory="):
                return str(x).split("=", 1)[1]
        return ""

    check("parallel: each lane's aux dir is its own output directory",
          all(lane_aux and lane_aux == _outdir_full(cmds[0])
              for _l, cmds, lane_aux in lanes),
          [(l, a, _outdir_full(c[0])) for l, c, a in lanes
           if a != _outdir_full(c[0])])
    check("parallel: no two lanes share an aux dir",
          len({a for _l, _c, a in lanes}) == len(lanes),
          sorted(a for _l, _c, a in lanes))

    lane_cmds = {_norm(cmds[0]) for _l, cmds, _a in lanes}
    # Everything the serial path builds EXCEPT the base and its tagged twin --
    # those two stay serial in both modes.
    serial_variant_cmds = {_norm(c[0]) for c in serial
                           if _outdir(c[0]) not in ("", "base-a11y")}
    check("parallel: lane commands match the serial ones exactly",
          lane_cmds == serial_variant_cmds,
          "only in lanes: %s | only in serial: %s"
          % (sorted(map(str, lane_cmds - serial_variant_cmds))[:1],
             sorted(map(str, serial_variant_cmds - lane_cmds))[:1]))

    # A parallel lane is a fixed list of commands with NO retry behind it, so
    # the mathml-SE verdict has to be settled before the lanes are planned --
    # that is why the base tagged twin runs on its own first. If a lane were
    # planned with SE on a document that aborts under it, the fan-out would
    # simply lose those PDFs, which is the regression this pins.
    _SE_ABORT = ("! error:  (nodes): trying to delete an attribute refere\n"
                 "nce of a non attribute node")
    _, ab_batches, ab_disp = run_parallel_builder(
        PSET, ["--texlib-mode=default"], {"doc.buildmeta": FULL_META},
        out=_SE_ABORT)
    ab_lanes = ab_batches[0][0] if ab_batches else []
    ab_tagged = [(l, c) for l, c, _a in ab_lanes if "-a11y" in l]
    check("parallel+SE: tagged lanes exist to check", bool(ab_tagged),
          [l for l, _c, _a in ab_lanes])
    check("parallel+SE: after the probe aborts NO lane asks for SE",
          all("mathml-SE" not in c[0][-1] for _l, c in ab_tagged),
          [c[0][-1][:60] for _l, c in ab_tagged if "mathml-SE" in c[0][-1]])
    check("parallel+SE: the lanes still ask for AF",
          all("mathml-AF" in c[0][-1] for _l, c in ab_tagged),
          [c[0][-1][:60] for _l, c in ab_tagged if "mathml-AF" not in c[0][-1]])
    check("parallel+SE: the fallback is reported once, not per lane",
          ab_disp.count("luamml mathml-SE bug") == 1,
          "%d times" % ab_disp.count("luamml mathml-SE bug"))
    # And with a clean document the lanes keep SE.
    _, ok_batches, _ = run_parallel_builder(
        PSET, ["--texlib-mode=default"], {"doc.buildmeta": FULL_META})
    ok_tagged = [(l, c) for l, c, _a in (ok_batches[0][0] if ok_batches
                                         else [])
                 if "-a11y" in l]
    check("parallel+SE: a clean document keeps SE on every tagged lane",
          bool(ok_tagged) and all("mathml-SE" in c[0][-1] for _l, c in ok_tagged),
          [c[0][-1][:60] for _l, c in ok_tagged])

    # build_jobs=1 means "do not parallelise", even with a capable host.
    _, none_batches, _ = run_parallel_builder(
        PSET, ["--texlib-mode=default"], {"doc.buildmeta": FULL_META}, jobs=1)
    check("parallel: build_jobs=1 keeps the serial path",
          none_batches == [], none_batches)

    # (k1q) EARLY PREVIEW. <base>.pdf is final once the base compile ends -- the
    # rest of the fan-out writes other files -- so the host is offered it there
    # rather than after everything. The offer must land BEFORE the lanes are
    # handed over, or it has bought nothing.
    def run_preview_builder(extra_files=None, mode="default"):
        tmp = tempfile.mkdtemp(prefix="texlib_pv_")
        with open(os.path.join(tmp, "doc.tex"), "w", encoding="utf-8") as fh:
            fh.write(PSET)
        with open(os.path.join(tmp, "doc.buildmeta"), "w", encoding="utf-8") as fh:
            fh.write(FULL_META)
        # A real PDF is what the offer is about; aux routing off so the file the
        # core looks for is the one written here.
        for name in ("doc.pdf",) + tuple(extra_files or ()):
            with open(os.path.join(tmp, name), "wb") as fh:
                fh.write(b"%PDF-1.7\n")
        b = TexlibBuilder(aux_directory="")
        b.tex_root = os.path.join(tmp, "doc.tex")
        b.tex_name, b.base_name, b.tex_dir = "doc.tex", "doc", tmp
        b.engine, b.out = "pdflatex", ""
        b.options = ["--texlib-mode=%s" % mode]
        b.builder_settings = {"build_jobs": 4}
        events = []
        b.preview_ready = lambda pdf: events.append(("preview", pdf))
        b.run_parallel = lambda lanes, n: events.append(("lanes", len(lanes)))
        gen = b.commands()
        try:
            next(gen)
            while True:
                gen.send(0)
        except StopIteration:
            pass
        return events, tmp

    ev, pv_tmp = run_preview_builder()
    kinds = [k for k, _ in ev]
    check("preview: the host is offered the base PDF",
          kinds.count("preview") == 1, kinds)
    check("preview: it is offered BEFORE the lanes are dispatched",
          "preview" in kinds and "lanes" in kinds
          and kinds.index("preview") < kinds.index("lanes"), kinds)
    check("preview: the offer is <base>.pdf beside the source",
          any(k == "preview" and p == os.path.join(pv_tmp, "doc.pdf")
              for k, p in ev),
          [p for k, p in ev if k == "preview"])

    # A .spl build replaces <base>.pdf with its two halves in _postprocess, so
    # previewing it would put up a file that is about to vanish.
    spl_ev, _ = run_preview_builder(extra_files=("doc.spl",))
    check("preview: declined for a .spl split build",
          "preview" not in [k for k, _ in spl_ev], [k for k, _ in spl_ev])

    # A single-compile mode has nothing to preview EARLY -- the build ends where
    # the offer would be made -- so it goes through the ordinary end-of-build
    # path and the hook is never called.
    base_ev, _ = run_preview_builder(mode="base")
    check("preview: a single-compile mode makes no early offer",
          "preview" not in [k for k, _ in base_ev], [k for k, _ in base_ev])

    # And a host with no run_parallel (the LaTeXTools adapter) is untouched.
    check("parallel: without a capable host every variant is still yielded",
          all(t in " ".join(_args(serial))
              for t in (r"\def\StudentMode{}", r"\def\ShowKey{}",
                        r"\def\InstructorMode{}")),
          " ".join(_args(serial))[:200])

    # Same declaration, but the document turns out to hold no solutions: the
    # answer-bearing variants would be byte-identical to the base.
    BARE_META = ("variants=student,solutions,instructor\n"
                 "has-solutions=0\nhas-rubric=0\n"
                 "has-commonerrors=0\nhas-partsolution=0\n")
    cmds, disp = run_builder(PSET, options=["--texlib-mode=default"],
                             aux_files={"doc.buildmeta": BARE_META})
    args = " ".join(_args(cmds))
    check("prune -> no solutions content means no \\ShowKey compile",
          r"\def\ShowKey{}" not in args, args[:400])
    check("prune -> student variant still built (it does not need solutions)",
          r"\def\StudentMode{}" in args, args[:400])
    check("prune -> the omission is REPORTED, not silent",
          "no solution content" in disp, repr(disp[:400]))

    # A document can pin its own set with \metasetup{build-variants=...}, which
    # texlib-build.sty writes into the sidecar's variants= line -- so the
    # planner needs no second discovery mechanism for it.
    PINNED_META = ("variants=student\nhas-solutions=1\nhas-rubric=1\n"
                   "has-commonerrors=0\nhas-partsolution=0\n")
    cmds, _ = run_builder(PSET, options=["--texlib-mode=default"],
                          aux_files={"doc.buildmeta": PINNED_META})
    args = " ".join(_args(cmds))
    check("document pin: only the pinned variant is built",
          r"\def\StudentMode{}" in args and r"\def\ShowKey{}" not in args,
          args[:400])

    # `none' is a DECISION, and must not look like a planner that gave up.
    NONE_META = ("variants=none\nhas-solutions=1\nhas-rubric=1\n"
                 "has-commonerrors=0\nhas-partsolution=0\n")
    cmds, disp = run_builder(PSET, options=["--texlib-mode=default"],
                             aux_files={"doc.buildmeta": NONE_META})
    args = " ".join(_args(cmds))
    check("document pin: none -> no variant compiles",
          r"\def\StudentMode{}" not in args and r"\def\ShowKey{}" not in args,
          args[:400])
    check("document pin: none is reported, not silent",
          "build-variants = none" in disp, repr(disp[:300]))

    # `full' is the same plan with the content gate switched off -- that is the
    # entire difference between the two modes.
    cmds, _ = run_builder(PSET, options=["--texlib-mode=full"],
                          aux_files={"doc.buildmeta": BARE_META})
    check("full -> builds answer variants even with no solutions detected",
          r"\def\ShowKey{}" in " ".join(_args(cmds)), _args(cmds))

    # A retired token must remap LOUDLY: `key' became `solutions', and
    # `solutions' still exists meaning something else, so a silent fallback
    # would hand back an instructor copy to someone who asked for a key.
    cmds, disp = run_builder(PSET, options=["--texlib-mode=key"])
    check("renamed mode: key -> solutions macro",
          bool(cmds) and r"\def\ShowKey{}" in cmds[0][0][-1], _args(cmds))
    check("renamed mode: the rename is announced",
          "renamed to 'solutions'" in disp, repr(disp[:300]))

    # (j2) quick mode -> exactly one engine pass, plain filename, no biber even
    # when a .bcf is present, no mode macro.
    cmds, disp = run_builder(
        r"\documentclass{article}\begin{document}x\end{document}",
        options=["--texlib-mode=quick"],
        aux_files={"doc.bcf": "<bcf/>"})  # would trigger biber in a normal build
    check("quick -> exactly one build", len(cmds) == 1, f"{len(cmds)} builds")
    check("quick -> plain filename arg, no mode macro",
          bool(cmds) and without_defer(cmds[0][0][-1]) == "doc.tex", cmds)
    check("quick -> no biber despite .bcf present",
          not any(c[0][0] == "biber" for c in cmds), cmds)
    check("quick -> single-pass message shown",
          bool(cmds) and "quick" in cmds[0][1], cmds[0][1] if cmds else "")

    # (j3) preview_version: compile ONE version of a \versions exam in quick
    # mode. The class reads \Version as an authoritative single-copy selection,
    # so an unknown label must never reach it -- a quick build is exactly where
    # nobody would notice being handed the wrong paper.
    VERSIONED = (r"\documentclass{autoexam}\versions{1A, 1B, 2A}"
                 r"\begin{document}x\end{document}")
    _prev = os.environ.get("TEXLIB_PREVIEW_VERSION")
    try:
        os.environ["TEXLIB_PREVIEW_VERSION"] = "1A"
        cmds, disp = run_builder(VERSIONED, options=["--texlib-mode=quick"],
                                 engine="lualatex")
        check("preview_version: a declared label is selected",
              bool(cmds) and r"\def\Version{1A}" in cmds[0][0][-1], _args(cmds))
        check("preview_version: the message names the version",
              bool(cmds) and "1A only" in cmds[0][1],
              cmds[0][1] if cmds else "")

        # Quick only: a normal build's <base>.pdf is a deliverable that the
        # slicer, sweep and publish step all read as "every version".
        cmds, _ = run_builder(VERSIONED, options=["--texlib-mode=base"],
                              engine="lualatex")
        check("preview_version: ignored outside quick mode",
              bool(cmds) and r"\def\Version" not in cmds[0][0][-1], _args(cmds))

        os.environ["TEXLIB_PREVIEW_VERSION"] = "9Z"
        cmds, disp = run_builder(VERSIONED, options=["--texlib-mode=quick"],
                                 engine="lualatex")
        check("preview_version: an undeclared label is NOT passed through",
              bool(cmds) and r"\def\Version" not in cmds[0][0][-1], _args(cmds))
        check("preview_version: an undeclared label is reported",
              "1A, 1B, 2A" in disp, repr(disp[:300]))

        UNVERSIONED = r"\documentclass{autoexam}\begin{document}x\end{document}"
        cmds, disp = run_builder(UNVERSIONED, options=["--texlib-mode=quick"],
                                 engine="lualatex")
        check("preview_version: silent on a document with no versions",
              bool(cmds) and r"\def\Version" not in cmds[0][0][-1]
              and "ignoring" not in disp, _args(cmds))
    finally:
        if _prev is None:
            os.environ.pop("TEXLIB_PREVIEW_VERSION", None)
        else:
            os.environ["TEXLIB_PREVIEW_VERSION"] = _prev

    # (k) accessible mode is a PAIRED build: the class's own engine produces the
    # normal PDF first, then lualatex re-typesets the same source with the
    # DocumentMetadata prefix into an a11y/ output dir. syllabus is a pdflatex
    # class, so this also pins that the normal half is NOT dragged onto lualatex
    # -- that would silently change the primary PDF's rendering in this mode.
    cmds, disp = run_builder(
        r"\documentclass{syllabus}\begin{document}x\end{document}",
        options=["--texlib-mode=accessible"])
    normal = [c for c in cmds if r"\DocumentMetadata" not in str(c[0][-1])]
    tagged = [c for c in cmds if r"\DocumentMetadata" in str(c[0][-1])]
    check("accessible -> produces both halves",
          bool(normal) and bool(tagged), [c[1] for c in cmds])
    check("accessible -> normal half runs FIRST (publish reads the primary PDF)",
          bool(cmds) and r"\DocumentMetadata" not in str(cmds[0][0][-1]),
          cmds[0][1] if cmds else "")
    check("accessible -> normal half keeps the class's own engine (pdflatex)",
          bool(normal) and normal[0][0][0] == "pdflatex",
          normal[0][0] if normal else "")
    check("accessible -> normal half gets a plain filename arg (untagged)",
          bool(normal) and without_defer(normal[0][0][-1]) == "doc.tex",
          normal[0][0] if normal else "")
    check("accessible -> normal half NOT written into a11y",
          bool(normal) and not any(str(c).endswith("a11y") for c in normal[0][0]),
          normal[0][0] if normal else "")
    check("accessible -> tagged half forced to lualatex",
          bool(tagged) and all(c[0][0] == "lualatex" for c in tagged), tagged)
    check("accessible -> engine-split message shown",
          "tagged PDF needs lualatex" in disp, repr(disp))
    aarg = tagged[0][0][-1] if tagged else ""
    check("accessible -> \\DocumentMetadata injected", r"\DocumentMetadata" in aarg, aarg)
    check("accessible -> tagging=on requested", "tagging=on" in aarg, aarg)
    check("accessible -> DocumentMetadata precedes \\input",
          r"\DocumentMetadata" in aarg
          and aarg.index(r"\DocumentMetadata") < aarg.index(r"\input"), aarg)
    check("accessible -> \\def\\TeXLibAccessibleMode injected",
          r"\def\TeXLibAccessibleMode{}" in aarg, aarg)
    # AF is what Firefox's viewer and Foxit read -- the in-browser path from an
    # LMS link -- and SE is Acrobat's. Run 1 asks for both; a document that
    # trips the luamml mathml-SE bug is retried with AF alone. See
    # ACCESSIBLE_DOCMETA.
    check("accessible -> MathML AF requested",
          "mathml-AF" in aarg, aarg)
    check("accessible -> MathML SE requested (Acrobat's path)",
          "mathml-SE" in aarg, aarg)
    # The jobname must stay the REAL base name: autoexam reads its document body
    # from <jobname>.tex, so a suffixed jobname truncated the tagged exam. The
    # output is separated by directory (aux/a11y) instead, and _postprocess
    # copies it out as <base>_accessible.pdf.
    check("accessible -> --jobname stays the real base name",
          bool(tagged) and "--jobname=doc" in tagged[0][0]
          and "--jobname=doc_accessible" not in tagged[0][0],
          tagged[0][0] if tagged else "")
    check("accessible -> tagged half redirected to an a11y output dir",
          bool(tagged) and any(str(c).startswith("-output-directory=")
                               and str(c).endswith("a11y") for c in tagged[0][0]),
          tagged[0][0] if tagged else "")
    check("accessible -> exactly one -output-directory (base one replaced)",
          bool(tagged) and sum(1 for c in tagged[0][0]
                               if str(c).startswith("-output-directory=")) == 1,
          tagged[0][0] if tagged else "")
    check("accessible -> two settle passes on the tagged half",
          len(tagged) == 2, f"{len(tagged)} tagged passes")
    check("accessible -> --texlib-mode token NOT passed to engine",
          not any("--texlib-mode" in str(x) for c in cmds for x in c[0]), cmds)

    # (k1) the mathml-SE fallback. luamml 0.9.2 aborts a document with two
    # \sqrt[n]{...} in one formula, and only the SE path reaches the code that
    # does it, so run 1 asks for both methods and is spent again on AF alone
    # when that abort appears. The document is never edited; the builder just
    # asks for less of the tagged output. See ACCESSIBLE_DOCMETA.
    _ACC_DOC = r"\documentclass{syllabus}\begin{document}x\end{document}"
    _ACC_OPT = ["--texlib-mode=accessible"]
    _plan, _, _ = drive_builder(_ACC_DOC, options=_ACC_OPT)
    _t1 = next((i for i, c in enumerate(_plan)
                if r"\DocumentMetadata" in str(c[0][-1])), None)
    check("accessible fallback: found the tagged run-1 slot to script",
          _t1 is not None, [c[1] for c in _plan])

    _ABORT = ("! error:  (nodes): trying to delete an attribute reference of "
              "a non attribute node")
    cmds, disp, _ = drive_builder(
        _ACC_DOC, options=_ACC_OPT,
        steps=[{} for _ in range(_t1 or 0)] + [{"out": _ABORT}])
    tagged = [c for c in cmds if r"\DocumentMetadata" in str(c[0][-1])]
    check("accessible fallback: SE abort spends one extra tagged pass",
          len(tagged) == 3, [c[1] for c in tagged])
    check("accessible fallback: run 1 asked for SE",
          bool(tagged) and "mathml-SE" in tagged[0][0][-1],
          tagged[0][0][-1] if tagged else "")
    check("accessible fallback: every pass after the abort drops SE",
          len(tagged) == 3
          and all("mathml-SE" not in c[0][-1] and "mathml-AF" in c[0][-1]
                  for c in tagged[1:]),
          [c[0][-1] for c in tagged[1:]])
    check("accessible fallback: the retry is otherwise the same command",
          len(tagged) == 3 and tagged[1][0][:-1] == tagged[0][0][:-1],
          tagged[1][0] if len(tagged) > 1 else "")
    check("accessible fallback: the reason is shown, not silently swallowed",
          "mathml-SE" in disp and "nth-root" in disp, repr(disp))

    # The abort is deliberate and recovered from, so the host must not report
    # the whole build as failed -- see TexlibBuildCore's _forget_last_pass.
    check("accessible fallback: host told to forget the aborted pass",
          getattr(_LAST_BUILDER[0], "_forget_last_pass", False) is True,
          "flag never set")

    #   a document that does NOT trip the bug keeps SE and spends no extra pass.
    cmds, disp, _ = drive_builder(_ACC_DOC, options=_ACC_OPT)
    check("accessible fallback: clean document never sets the forget flag",
          getattr(_LAST_BUILDER[0], "_forget_last_pass", False) is False)
    tagged = [c for c in cmds if r"\DocumentMetadata" in str(c[0][-1])]
    check("accessible fallback: clean document keeps SE on both passes",
          len(tagged) == 2
          and all("mathml-SE" in c[0][-1] for c in tagged),
          [c[0][-1] for c in tagged])
    check("accessible fallback: clean document says nothing about MathML",
          "mathml-SE" not in disp, repr(disp))

    #   an ordinary LaTeX error must NOT trigger the retry.
    cmds, _, _ = drive_builder(
        _ACC_DOC, options=_ACC_OPT,
        steps=[{} for _ in range(_t1 or 0)]
        + [{"out": "! Undefined control sequence.\nl.7 \\nope"}])
    tagged = [c for c in cmds if r"\DocumentMetadata" in str(c[0][-1])]
    check("accessible fallback: an ordinary error does not spend a retry",
          len(tagged) == 2
          and all("mathml-SE" in c[0][-1] for c in tagged),
          [c[0][-1] for c in tagged])

    # (k1b) the SAME fallback in the Ctrl+B fan-out, which reaches the tagged
    # twins by a different path than accessible mode. Getting this wrong is not
    # "quieter math": the fan-out has no retry of its own, so a document that
    # trips the bug would lose all four tagged PDFs outright.
    _FAN_DOC = r"\documentclass{pset}\begin{document}x\end{document}"
    _plan, _, _ = drive_builder(_FAN_DOC, options=["--texlib-mode=default"])
    _tw = [i for i, c in enumerate(_plan)
           if r"\DocumentMetadata" in str(c[0][-1])]
    check("fan-out: tagged twins exist to test", len(_tw) >= 2,
          "%d tagged passes" % len(_tw))

    cmds, disp, _ = drive_builder(
        _FAN_DOC, options=["--texlib-mode=default"],
        steps=[{} for _ in range(_tw[0])] + [{"out": _ABORT}])
    tw = [c for c in cmds if r"\DocumentMetadata" in str(c[0][-1])]
    check("fan-out: first tagged twin asks for SE",
          bool(tw) and "mathml-SE" in tw[0][0][-1],
          tw[0][0][-1][:70] if tw else "")
    check("fan-out: after the abort NO tagged pass still asks for SE",
          all("mathml-SE" not in c[0][-1] for c in tw[1:]),
          [c[0][-1][:48] for c in tw[1:] if "mathml-SE" in c[0][-1]])
    check("fan-out: every tagged twin still gets AF",
          all("mathml-AF" in c[0][-1] for c in tw[1:]),
          [c[0][-1][:48] for c in tw[1:] if "mathml-AF" not in c[0][-1]])
    # The verdict is a property of the document, so the whole fan-out pays for
    # exactly ONE aborted probe -- not one per twin.
    check("fan-out: the SE probe is spent once, not once per twin",
          sum(1 for c in tw if "mathml-SE" in c[0][-1]) == 1,
          "%d SE passes" % sum(1 for c in tw if "mathml-SE" in c[0][-1]))
    check("fan-out: the reason is reported once",
          disp.count("luamml mathml-SE bug") == 1,
          "%d times" % disp.count("luamml mathml-SE bug"))

    # (k1d) THE TAGGED LANE ACROSS THE ABORT. The aborted probe has already
    # reopened <jobname>.aux and <jobname>.toc for writing, so it leaves the
    # .aux cut short and the .toc empty. The retry used to start from that, and
    # because the verdict is not kept between builds every build aborted again:
    # a document whose table of contents adds a page never settled, however
    # often it was built. The lane's cross-pass state is now read before the
    # probe and put back after the abort.
    def drive_lanes(options, script, seed=None, meta=None, runner=None,
                    doc=_ACC_DOC):
        """Drive commands() with a callback that plays the engine.

        `script(item, out_dir)` is called for every (argv, message) once the
        builder has yielded it, with the directory that pass writes into. It
        sees the lane exactly as the pass would, may rewrite it as the pass
        would, and returns the output to feed back. `seed` maps a path under
        the tex dir to the text an earlier build left there.

        Returns (commands, display). The scratch directory is removed before
        returning, so anything a case wants from a lane it reads in `script`.
        """
        tmp = tempfile.mkdtemp(prefix="texlib_lane_")
        try:
            files = dict(seed or {})
            files["doc.tex"] = doc
            if meta:
                files["doc.buildmeta"] = meta
            for rel, text in files.items():
                path = os.path.join(tmp, *rel.split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8", newline="") as fh:
                    fh.write(text)
            b = TexlibBuilder()
            b.tex_root = os.path.join(tmp, "doc.tex")
            b.tex_name, b.base_name, b.tex_dir = "doc.tex", "doc", tmp
            b.engine, b.out = "pdflatex", ""
            b.options = list(options)
            if runner is not None:
                b.builder_settings = {"build_jobs": 4}
                b.run_parallel = runner
            cmds = []
            gen = b.commands()
            try:
                item = next(gen)
                while True:
                    cmds.append(item)
                    out_dir = next(
                        (str(x).split("=", 1)[1] for x in item[0]
                         if str(x).startswith("-output-directory=")), tmp)
                    b.out = script(item, out_dir) or ""
                    item = gen.send(0)
            except StopIteration:
                pass
            return cmds, getattr(b, "_displayed", "")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def lane_files(d):
        """{name: text} for the files in one lane directory."""
        found = {}
        for name in (sorted(os.listdir(d)) if os.path.isdir(d) else []):
            path = os.path.join(d, name)
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8", newline="") as fh:
                    found[name] = fh.read()
        return found

    def put(d, name, text):
        with open(os.path.join(d, name), "w", encoding="utf-8",
                  newline="") as fh:
            fh.write(text)

    def is_tagged(item):
        return r"\DocumentMetadata" in str(item[0][-1])

    _AUX = "\\relax \n\\newlabel{sec:a}{{1}{2}}\n\\gdef \\@abspage@last{6}\n"
    _TOC = "\\contentsline {section}{\\numberline {1}A}{2}{}%\n"
    _CUT = "\\relax \n"

    def aborting_probe(seen):
        """A script whose first tagged pass truncates its lane and aborts.

        `seen` collects the lane as each tagged pass finds it.
        """
        def script(item, out_dir):
            if not is_tagged(item):
                return ""
            seen.append(lane_files(out_dir))
            if len(seen) > 1:
                return ""
            put(out_dir, "doc.aux", _CUT)
            put(out_dir, "doc.toc", "")
            put(out_dir, "doc.lof", "")
            put(out_dir, "doc.log", "aborted")
            put(out_dir, "doc-luamml-mathml.html", "<math")
            return _ABORT
        return script

    seen = []
    # The base build's doc.bbl too: a lane's .bbl is seeded from the base one
    # before its first pass (_seed_lane_bibliography), and a lane .bbl with no
    # base .bbl beside it is removed as a leftover.
    drive_lanes(_ACC_OPT, aborting_probe(seen),
                seed={"a11y/doc.aux": _AUX, "a11y/doc.toc": _TOC,
                      "a11y/doc.bbl": "bbl", "doc.bbl": "bbl"})
    probe = seen[0] if seen else {}
    retry = seen[1] if len(seen) > 1 else {}
    check("lane state: the probe reads what the last build left",
          probe.get("doc.aux") == _AUX and probe.get("doc.toc") == _TOC,
          sorted(probe))
    check("lane state: after the abort the retry reads the settled .aux",
          retry.get("doc.aux") == _AUX, repr(retry.get("doc.aux")))
    check("lane state: and the complete .toc, not the emptied one",
          retry.get("doc.toc") == _TOC, repr(retry.get("doc.toc")))
    check("lane state: a state file the aborted pass created is removed",
          "doc.lof" not in retry, sorted(retry))
    check("lane state: a state file it left alone keeps its content",
          retry.get("doc.bbl") == "bbl", repr(retry.get("doc.bbl")))
    check("lane state: files outside the cross-pass state are not touched",
          retry.get("doc.log") == "aborted", sorted(retry))
    check("lane state: the truncated luamml sidecar is still cleared",
          "doc-luamml-mathml.html" not in retry, sorted(retry))

    #   a cold lane has nothing to put back, so the retry starts from nothing.
    #   A truncated .aux is not a state any real pass leaves behind.
    seen = []
    drive_lanes(_ACC_OPT, aborting_probe(seen))
    retry = seen[1] if len(seen) > 1 else {}
    check("lane state: on a cold lane the retry starts from nothing",
          len(seen) > 1
          and not any(name.endswith((".aux", ".toc", ".lof")) for name in retry),
          sorted(retry))

    #   without an abort, run 1's output is run 2's input and must stay.
    seen = []

    def clean_passes(item, out_dir):
        if not is_tagged(item):
            return ""
        seen.append(lane_files(out_dir))
        put(out_dir, "doc.aux", "written by pass %d" % len(seen))
        return ""

    drive_lanes(_ACC_OPT, clean_passes, seed={"a11y/doc.aux": _AUX})
    check("lane state: without an abort nothing is put back",
          len(seen) == 2 and seen[1].get("doc.aux") == "written by pass 1",
          [s.get("doc.aux") for s in seen])

    #   an ordinary error is the document's own, and is not undone.
    seen = []

    def broken_pass(item, out_dir):
        if not is_tagged(item):
            return ""
        seen.append(lane_files(out_dir))
        if len(seen) > 1:
            return ""
        put(out_dir, "doc.aux", _CUT)
        return "! Undefined control sequence.\nl.7 \\nope"

    drive_lanes(_ACC_OPT, broken_pass, seed={"a11y/doc.aux": _AUX})
    check("lane state: an ordinary error does not restore the lane",
          len(seen) == 2 and seen[1].get("doc.aux") == _CUT,
          [s.get("doc.aux") for s in seen])

    #   the fan-out's base twin is the same probe in another directory.
    seen = []
    drive_lanes(["--texlib-mode=default"], aborting_probe(seen), doc=_FAN_DOC,
                seed={"variants/base-a11y/doc.aux": _AUX,
                      "variants/base-a11y/doc.toc": _TOC})
    retry = seen[1] if len(seen) > 1 else {}
    check("lane state: the fan-out's base twin gets its state back too",
          retry.get("doc.aux") == _AUX and retry.get("doc.toc") == _TOC
          and "doc.lof" not in retry, sorted(retry))

    #   a lane that could not get a directory of its own writes into the one
    #   the normal half uses (the fallback in _accessible_out_dir). The files
    #   there are not the lane's, so none is read, rewritten or removed.
    shared = tempfile.mkdtemp(prefix="texlib_shared_")
    sb = TexlibBuilder()
    sb.tex_root = os.path.join(shared, "doc.tex")
    sb.tex_name, sb.base_name, sb.tex_dir = "doc.tex", "doc", shared
    put(shared, "doc.aux", _AUX)
    check("lane state: a directory shared with the normal half is not read",
          sb._lane_state(shared) is None, sb._lane_state(shared))
    put(shared, "doc.aux", _CUT)
    put(shared, "sibling.aux", "another document's")
    sb._restore_lane_state(shared, sb._lane_state(shared))
    check("lane state: and nothing in it is rewritten or removed",
          lane_files(shared) == {"doc.aux": _CUT,
                                 "sibling.aux": "another document's"},
          lane_files(shared))
    shutil.rmtree(shared, ignore_errors=True)

    # (k1d2) CRASH DEBRIS FROM A TAGGED PASS. A lualatex fatal leaves two
    # things behind that a folder listing cannot tell from a good build:
    #
    #   1. the partial <jobname>.pdf of the shipout it died inside: a %PDF-2.0
    #      header and no %%EOF. Copied out it lands beside the source with a
    #      fresh mtime, and a publishable class clones the TAGGED half to the
    #      shareable names, so a corrupt one is what would reach the LMS.
    #   2. a truncated luamml MathML sidecar, which then kills every LATER
    #      build at \begin{document} with a runaway-argument cascade that
    #      points nowhere near the sidecar.
    _GOOD_PDF = b"%PDF-2.0\n1 0 obj\n<<>>\nendobj\ntrailer\n%%EOF\n"
    _PART_PDF = b"%PDF-2.0\n1 0 obj\n<<>>\nendobj\n"   # header, no trailer
    _EARLIER_PDF = b"%PDF-1.5 an earlier build's\n%%EOF\n"
    _CLEAN_LOG = ("This is LuaHBTeX\n"
                  "Output written on doc.pdf (6 pages, 91234 bytes).\n")
    # Shapes taken from real tagged-lane logs. -file-line-error replaces the
    # fatal's bang with the source position, and the wrap falls mid-phrase.
    _FATAL_LOG = ("[6]\n./doc.tex:135:  ==> Fatal error occurred, no output "
                  "PDF\n file produced!\n")
    # A hard abort: the log simply stops, with no fatal line at all.
    _CUT_LOG = "WARNING: mathml missing for hash 6E155A910FCA36F8\nWARN"
    # A recoverable error in nonstopmode: the PDF is complete and this run's.
    _ERR_LOG = ("./doc.tex:22: Missing number, treated as zero.\n"
                "Output written on doc.pdf (6 pages, 91234 bytes).\n")

    def _a11y_case(pdf_bytes, log_text, earlier=None):
        """Drive _copy_back_accessible over a synthetic tagged half.

        pdf_bytes / log_text None: the half left no PDF / no log. `earlier`
        is the <base>_accessible.pdf an EARLIER build left beside the source.
        Returns (bytes now at doc_accessible.pdf or None, displayed text).
        """
        d = tempfile.mkdtemp(prefix="texlib_a11y_")
        aux = os.path.join(d, "aux")
        os.makedirs(os.path.join(aux, "a11y"))
        if pdf_bytes is not None:
            with open(os.path.join(aux, "a11y", "doc.pdf"), "wb") as fh:
                fh.write(pdf_bytes)
        if log_text is not None:
            with open(os.path.join(aux, "a11y", "doc.log"), "w",
                      encoding="utf-8") as fh:
                fh.write(log_text)
        if earlier is not None:
            with open(os.path.join(d, "doc_accessible.pdf"), "wb") as fh:
                fh.write(earlier)
        b = TexlibBuilder()
        b.base_name = "doc"
        b.tex_dir = d
        b._aux_target = aux
        b._copy_back_accessible(d)
        dest = os.path.join(d, "doc_accessible.pdf")
        landed = _read_bytes(dest) if os.path.exists(dest) else None
        shutil.rmtree(d, ignore_errors=True)
        return landed, b._displayed

    def _read_bytes(path):
        with open(path, "rb") as fh:
            return fh.read()

    _out, _disp = _a11y_case(_GOOD_PDF, _CLEAN_LOG)
    check("a11y copy-back: a finished tagged PDF is copied out",
          _out == _GOOD_PDF, repr(_out))
    check("a11y copy-back: says which file it wrote",
          "accessible copy ->" in _disp, repr(_disp))

    _out, _disp = _a11y_case(_PART_PDF, _CLEAN_LOG)
    check("a11y copy-back: a truncated PDF is NOT copied out",
          _out is None, repr(_out))
    check("a11y copy-back: names truncation as the reason",
          "truncated" in _disp, repr(_disp))

    _out, _disp = _a11y_case(_PART_PDF, _CUT_LOG, earlier=_EARLIER_PDF)
    check("a11y copy-back: an earlier build's copy is not overwritten by "
          "the debris",
          _out == _EARLIER_PDF, repr(_out))
    check("a11y copy-back: says the copy beside the source is an earlier "
          "build's",
          "is an earlier build's" in _disp, repr(_disp))

    # The log outranks the file: a pass that died before its first shipout
    # leaves the PREVIOUS pass's PDF, complete, in the lane.
    _out, _disp = _a11y_case(_GOOD_PDF, _FATAL_LOG)
    check("a11y copy-back: a line-wrapped fatal under -file-line-error is seen",
          _out is None, repr(_disp))
    check("a11y copy-back: names the log as the reason",
          "Output written on" in _disp, repr(_disp))
    _out, _ = _a11y_case(_GOOD_PDF, _CUT_LOG)
    check("a11y copy-back: a log cut off by a hard abort is seen too",
          _out is None, repr(_out))

    _out, _ = _a11y_case(_GOOD_PDF, _ERR_LOG)
    check("a11y copy-back: a recoverable error does not withhold a finished "
          "PDF",
          _out == _GOOD_PDF, repr(_out))
    _out, _ = _a11y_case(_GOOD_PDF, None)
    check("a11y copy-back: no log is no evidence; a whole PDF is copied",
          _out == _GOOD_PDF, repr(_out))
    _out, _ = _a11y_case(_GOOD_PDF, _CLEAN_LOG, earlier=_EARLIER_PDF)
    check("a11y copy-back: a good run overwrites the previous copy",
          _out == _GOOD_PDF, repr(_out))

    _pd = tempfile.mkdtemp(prefix="texlib_pdfok_")
    _whole = os.path.join(_pd, "whole.pdf")
    _cut = os.path.join(_pd, "cut.pdf")
    _notpdf = os.path.join(_pd, "notpdf.pdf")
    for _p, _bytes in ((_whole, _GOOD_PDF), (_cut, _PART_PDF),
                       (_notpdf, b"not a pdf at all\n%%EOF\n")):
        with open(_p, "wb") as fh:
            fh.write(_bytes)
    check("pdf-complete: header + %%EOF trailer -> complete",
          _tb.pdf_is_complete(_whole) is True)
    check("pdf-complete: header but no trailer -> incomplete",
          _tb.pdf_is_complete(_cut) is False)
    check("pdf-complete: trailer without a %PDF- header -> incomplete",
          _tb.pdf_is_complete(_notpdf) is False)
    check("pdf-complete: missing file -> incomplete",
          _tb.pdf_is_complete(os.path.join(_pd, "gone.pdf")) is False)
    shutil.rmtree(_pd, ignore_errors=True)

    # The fan-out reaches its twins through _copy_back_variant, and real
    # fan-out builds left truncated PDFs in base-a11y, student-a11y and
    # solutions-a11y lanes. An unfinished lane is skipped like one that
    # produced nothing: the earlier pair stays as it was.
    def _lane_case(variant, tagged, pdf_bytes, log_text):
        d = tempfile.mkdtemp(prefix="texlib_debris_")
        out = os.path.join(d, "out"); os.makedirs(out)
        with open(os.path.join(out, "doc.pdf"), "wb") as fh:
            fh.write(pdf_bytes)
        with open(os.path.join(out, "doc.log"), "w", encoding="utf-8") as fh:
            fh.write(log_text)
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = "doc"
        b._variant_pdfs = []
        pdf = b._variant_pdf_name("doc", variant, tagged)
        rep = b._variant_report_name("doc", variant)
        for name in (pdf, rep):
            with open(os.path.join(d, name), "wb") as fh:
                fh.write(_EARLIER_PDF)
        b._copy_back_variant(d, variant, tagged, out)
        kept = tuple(_read_bytes(p) if os.path.exists(p) else None
                     for p in (os.path.join(d, pdf), os.path.join(d, rep)))
        shutil.rmtree(d, ignore_errors=True)
        return kept, b._displayed, b._variant_pdfs

    _kept, _disp, _listed = _lane_case("solutions", True, _PART_PDF, _CUT_LOG)
    check("variant copy-back: a truncated tagged twin is not copied out",
          _kept == (_EARLIER_PDF, _EARLIER_PDF) and not _listed,
          (_kept, _listed))
    check("variant copy-back: says the lane did not finish and was skipped",
          "did not finish" in _disp and "skipped" in _disp, repr(_disp))
    _kept, _disp, _ = _lane_case("student", False, _PART_PDF, _CLEAN_LOG)
    check("variant copy-back: an untagged lane's truncated PDF is skipped too",
          _kept[0] == _EARLIER_PDF and "truncated" in _disp, repr(_disp))

    # The WebCampus guarantee, end to end, on both paths: an accessible build
    # whose tagged half crashed must publish the NORMAL PDF, never the tagged
    # PDF from whenever the last good build happened.
    def _crash_publish_case(fan_out):
        d = tempfile.mkdtemp(prefix="texlib_a11ypub_")
        lane = os.path.join(d, "aux", "variants" if fan_out else "",
                            "base-a11y" if fan_out else "a11y")
        os.makedirs(lane)
        with open(os.path.join(lane, "doc.pdf"), "wb") as fh:
            fh.write(_PART_PDF)
        with open(os.path.join(lane, "doc.log"), "w", encoding="utf-8") as fh:
            fh.write(_FATAL_LOG)
        with open(os.path.join(d, "doc.pdf"), "wb") as fh:
            fh.write(b"%PDF-1.5 normal\n%%EOF\n")
        with open(os.path.join(d, "doc_accessible.pdf"), "wb") as fh:
            fh.write(b"%PDF-1.5 tagged from LAST WEEK\n%%EOF\n")
        with open(os.path.join(d, "aux", "doc.pubmeta"), "w",
                  encoding="utf-8") as fh:
            fh.write("kind=syllabus\ngeneric=Syllabus\nnoun=Syllabus\n"
                     "course=Math 181\nsection=1001\nterm=Fall 2026\n"
                     "instructor=Landon Fox\npublish-name=\n")
        b = TexlibBuilder()
        b.base_name = "doc"
        b.tex_dir = d
        b._aux_target = os.path.join(d, "aux")
        b._accessible_build = True
        b._variant_pdfs = []
        b._make_desktop_shortcut = lambda label, target: False
        b._copy_to_clipboard = lambda text: None
        if fan_out:
            b._copy_back_variant(d, "base", True, lane)
        else:
            b._copy_back_accessible(d)
        b._publish_shareable_copies(d, os.path.join(d, "doc"))
        published = _read_bytes(os.path.join(d, "Syllabus.pdf"))
        shutil.rmtree(d, ignore_errors=True)
        return published

    check("a11y publish: a crashed tagged half publishes the NORMAL bytes, "
          "not last week's tagged ones",
          _crash_publish_case(False) == b"%PDF-1.5 normal\n%%EOF\n")
    check("a11y publish: the same through the fan-out's base twin",
          _crash_publish_case(True) == b"%PDF-1.5 normal\n%%EOF\n")

    # luamml sidecar hygiene, through the real commands() coroutine so the
    # sweeps run where the build puts them: before every tagged pass, and
    # only a TRUNCATED sidecar -- a complete one is the previous pass's
    # MathML, which the next pass is meant to read.
    _TRUNC_SIDECAR = "<html><body><math"          # cut mid-element, as observed
    _WHOLE_SIDECAR = "<html><body></body></html>\n"

    _cmds, _disp, _tmp = drive_builder(
        r"\documentclass{didactic}\begin{document}x\end{document}",
        options=["--texlib-mode=accessible"],
        seed_files={"doc-luamml-mathml.html": _TRUNC_SIDECAR,
                    "doc-mathml.html": _TRUNC_SIDECAR},
        # After the FIRST tagged pass (cmds[1]): one sidecar it left
        # truncated, one it finished. Only the truncated one may go.
        steps=[{}, {"write": {os.path.join("a11y", "doc-luamml-mathml.html"):
                              _TRUNC_SIDECAR,
                              os.path.join("a11y", "doc-mathml.html"):
                              _WHOLE_SIDECAR}}],
    )
    check("luamml sweep: three passes as before (normal + two tagged)",
          heads(_cmds) == ["pdflatex", "lualatex", "lualatex"], heads(_cmds))
    check("luamml sweep: a poisoned sidecar beside the source is gone before "
          "the tagged run",
          not os.path.exists(os.path.join(_tmp, "doc-luamml-mathml.html")),
          sorted(os.listdir(_tmp)))
    check("luamml sweep: the legacy sidecar name is swept too",
          not os.path.exists(os.path.join(_tmp, "doc-mathml.html")),
          sorted(os.listdir(_tmp)))
    check("luamml sweep: a sidecar pass 1 left truncated is discarded before "
          "pass 2",
          not os.path.exists(
              os.path.join(_tmp, "a11y", "doc-luamml-mathml.html")),
          sorted(os.listdir(os.path.join(_tmp, "a11y"))))
    check("luamml sweep: a sidecar pass 1 FINISHED survives for pass 2 to read",
          os.path.exists(os.path.join(_tmp, "a11y", "doc-mathml.html")),
          sorted(os.listdir(os.path.join(_tmp, "a11y"))))

    _cmds, _disp, _tmp = drive_builder(
        r"\documentclass{didactic}\begin{document}x\end{document}",
        seed_files={"doc-luamml-mathml.html": _TRUNC_SIDECAR})
    check("luamml sweep: a build with no tagged pass leaves the sidecar alone",
          os.path.exists(os.path.join(_tmp, "doc-luamml-mathml.html")),
          sorted(os.listdir(_tmp)))

    _cmds, _disp, _tmp = drive_builder(
        _FAN_DOC, options=["--texlib-mode=default"],
        seed_files={"variants/base-a11y/doc-luamml-mathml.html":
                    _TRUNC_SIDECAR})
    check("luamml sweep: the fan-out's serial base twin is swept too",
          not os.path.exists(os.path.join(
              _tmp, "variants", "base-a11y", "doc-luamml-mathml.html")),
          sorted(os.listdir(os.path.join(_tmp, "variants", "base-a11y"))))

    # A parallel lane runs both of its passes inside the host, so its sweep
    # happens before the wave is handed over.
    _at_wave = {}

    def _wave_runner(lanes, n):
        for _label, _lcmds, out_dir in lanes:
            _at_wave.setdefault(os.path.basename(out_dir), lane_files(out_dir))

    drive_lanes(["--texlib-mode=default"], lambda item, out_dir: "",
                doc=PSET, meta=FULL_META, runner=_wave_runner,
                seed={"variants/student-a11y/doc-luamml-mathml.html":
                      _TRUNC_SIDECAR,
                      "variants/solutions-a11y/doc-luamml-mathml.html":
                      _WHOLE_SIDECAR})
    check("luamml sweep: a parallel tagged lane is swept before its wave",
          "doc-luamml-mathml.html" not in _at_wave.get("student-a11y", {"x": 1})
          and "student-a11y" in _at_wave, sorted(_at_wave))
    check("luamml sweep: a parallel lane keeps a complete sidecar",
          _at_wave.get("solutions-a11y", {}).get("doc-luamml-mathml.html")
          == _WHOLE_SIDECAR, sorted(_at_wave.get("solutions-a11y", {})))

    # (k1e) THE SETTLE RULE. tagpdf numbers the parent tree from the page count
    # the previous pass recorded, so a tagged pass that ships a page more than
    # its predecessor writes a PDF whose last page fails PDF/UA (clause 8.2.2).
    # The kernel says so in that pass's log, and the pass is run again. Two
    # fixed passes kept that PDF whenever the second was the first to read a
    # complete table of contents.
    _WRONG = ("LaTeX Warning: Hook 'shipout/lastpage' executed on wrong page "
              "(5 not 6).\n               Rerun to correct this.\n")
    _EXTRA = ("LaTeX Warning: Temporary extra page added at the end. Rerun to "
              "get it removed.\n")
    _LABELS = ("LaTeX Warning: Label(s) may have changed. Rerun to get "
               "cross-references right.\n")

    def tagged_outputs(outs, then=""):
        """A script feeding outs[i] to the i-th tagged pass, `then` after."""
        count = [0]

        def script(item, out_dir):
            if not is_tagged(item):
                return ""
            i, count[0] = count[0], count[0] + 1
            return outs[i] if i < len(outs) else then
        return script

    def tagged_of(cmds):
        return [c for c in cmds if is_tagged(c)]

    cmds, disp = drive_lanes(_ACC_OPT, tagged_outputs(["", _WRONG]))
    tagged = tagged_of(cmds)
    check("settle: a second pass on the wrong last page buys a third",
          len(tagged) == 3, [c[1] for c in tagged])
    check("settle: the third pass is labelled as one",
          len(tagged) == 3 and "run 3 (settle)" in tagged[2][1],
          [c[1] for c in tagged])
    check("settle: and is the same command as the second",
          len(tagged) == 3 and tagged[2][0] == tagged[1][0],
          tagged[2][0] if len(tagged) == 3 else "")
    check("settle: a lane that settles on its third pass reports no ceiling",
          len(tagged) == 3 and "unsettled" not in disp, repr(disp))

    cmds, _ = drive_lanes(_ACC_OPT, tagged_outputs(["", _EXTRA]))
    check("settle: a temporary extra page buys a third pass too",
          len(tagged_of(cmds)) == 3, [c[1] for c in tagged_of(cmds)])

    #   The page count is the only trigger. Changed labels are not one.
    cmds, _ = drive_lanes(_ACC_OPT, tagged_outputs(["", _LABELS]))
    check("settle: changed labels alone do not buy a pass",
          len(tagged_of(cmds)) == 2, [c[1] for c in tagged_of(cmds)])

    #   Only the last pass's verdict counts. On a cold lane half the example
    #   corpus ends run 1 with one of the two messages and run 2 clean.
    cmds, _ = drive_lanes(_ACC_OPT, tagged_outputs([_WRONG, ""]))
    check("settle: a wrong last page in run 1 alone costs nothing",
          len(tagged_of(cmds)) == 2, [c[1] for c in tagged_of(cmds)])

    #   After an abort on a cold lane: probe, AF, AF with a page more, AF.
    cmds, _ = drive_lanes(_ACC_OPT, tagged_outputs([_ABORT, "", _WRONG, ""]))
    tagged = tagged_of(cmds)
    check("settle: abort on a cold lane -> probe plus three AF passes",
          len(tagged) == 4
          and "mathml-SE" in tagged[0][0][-1]
          and all("mathml-SE" not in c[0][-1] for c in tagged[1:]),
          [c[1] for c in tagged])
    check("settle: the passes are numbered through the retry",
          [c[1].split("] ", 1)[-1] for c in tagged]
          == ["run 1...", "run 1 (MathML-AF)...", "run 2 (settle)...",
              "run 3 (settle)..."],
          [c[1] for c in tagged])

    #   A document that never settles stops at the ceiling and says so.
    cmds, disp = drive_lanes(_ACC_OPT, tagged_outputs([], then=_WRONG))
    check("settle: a lane that never settles stops at MAX_RERUNS passes",
          len(tagged_of(cmds)) == MAX_RERUNS,
          "%d tagged passes" % len(tagged_of(cmds)))
    check("settle: and the ceiling is reported",
          "still unsettled after %d passes" % MAX_RERUNS in disp, repr(disp))
    cmds, _ = drive_lanes(_ACC_OPT, tagged_outputs([_ABORT], then=_WRONG))
    check("settle: the aborted probe does not count toward the ceiling",
          len(tagged_of(cmds)) == 1 + MAX_RERUNS,
          "%d tagged passes" % len(tagged_of(cmds)))

    #   The fan-out, serial: tagged twins only.
    def by_message(outs):
        """A script feeding outs[key] to the pass whose message holds key."""
        def script(item, out_dir):
            return next((o for key, o in outs.items() if key in item[1]), "")
        return script

    cmds, _ = drive_lanes(
        ["--texlib-mode=default"],
        by_message({"[student-a11y] run 2": _WRONG,
                    "[student] run 2": _WRONG}),
        doc=PSET, meta=FULL_META)
    msgs = [c[1] for c in cmds]
    check("settle/fan-out: an unsettled tagged twin runs a third pass",
          any("[student-a11y] run 3 (settle)" in m for m in msgs), msgs)
    check("settle/fan-out: an untagged variant never does",
          any("[student] run 2" in m for m in msgs)
          and not any("[student] run 3" in m for m in msgs), msgs)
    check("settle/fan-out: the settled twins keep their two passes",
          all(any("[%s-a11y] run 2" % v in m for m in msgs)
              and not any("[%s-a11y] run 3" % v in m for m in msgs)
              for v in ("base", "solutions", "instructor")),
          msgs)

    #   The fan-out, parallel: a lane is a fixed list the host runs, so its
    #   verdict is read back from the lane's own log once the wave returns.
    def lane_runner(waves, logs):
        """A run_parallel that records each wave and leaves every lane the log
        its last pass would have written: logs(label, wave number) -> text."""
        def runner(lanes, jobs):
            waves.append((list(lanes), jobs))
            for label, _cmds, lane_dir in lanes:
                put(lane_dir, "doc.log", logs(label, len(waves)))
        return runner

    def quiet(item, out_dir):
        return ""

    waves = []
    drive_lanes(["--texlib-mode=default"], quiet, doc=PSET, meta=FULL_META,
                runner=lane_runner(
                    waves, lambda label, n: _WRONG
                    if "student-a11y" in label and n == 1 else ""))
    check("settle/parallel: one unsettled twin costs one more wave",
          len(waves) == 2, len(waves))
    first = {l: (c, a) for l, c, a in waves[0][0]} if waves else {}
    again = waves[1][0] if len(waves) > 1 else []
    check("settle/parallel: the wave holds that lane alone",
          len(again) == 1 and "student-a11y" in again[0][0],
          [l for l, _c, _a in again])
    planned = next((v for l, v in first.items() if "student-a11y" in l),
                   ([], None))
    check("settle/parallel: one pass of the command the lane was planned with",
          len(again) == 1 and again[0][1] == planned[0][:1],
          again[0][1] if again else "")
    check("settle/parallel: into the lane's own directory",
          len(again) == 1 and again[0][2] == planned[1],
          again[0][2] if again else "")

    waves = []
    drive_lanes(["--texlib-mode=default"], quiet, doc=PSET, meta=FULL_META,
                runner=lane_runner(
                    waves, lambda label, n: _WRONG
                    if label.endswith("[student]") else ""))
    check("settle/parallel: an untagged lane is never run again",
          len(waves) == 1
          and any(l.endswith("[student]") for l, _c, _a in waves[0][0]),
          [[l for l, _c, _a in w] for w, _n in waves])

    waves = []
    _, disp = drive_lanes(
        ["--texlib-mode=default"], quiet, doc=PSET, meta=FULL_META,
        runner=lane_runner(waves, lambda label, n: _WRONG))
    check("settle/parallel: lanes that never settle stop at MAX_RERUNS passes",
          len(waves) == 1 + (MAX_RERUNS - 2), len(waves))
    check("settle/parallel: every later wave is the three tagged twins",
          len(waves) > 1
          and all(len(w) == 3 and all("-a11y" in l for l, _c, _a in w)
                  for w, _n in waves[1:]),
          [[l for l, _c, _a in w] for w, _n in waves[1:]])
    check("settle/parallel: the ceiling is reported once per lane",
          disp.count("still unsettled after %d passes" % MAX_RERUNS) == 3,
          disp.count("still unsettled"))

    # (k1c) solutions-inline has to be DISCOVERABLE. It is deliberately never
    # planned into a default set -- it is a layout preference, and
    # PLANNED_VARIANTS excludes it -- so the planner's one job here is to say
    # the mode exists when the document uses {partsolution}. That notice is
    # gated on the class DECLARING solutions-inline, and for a long time no
    # class did, so it never fired: a quiz whose parts carry {partsolution}
    # produced a `solutions' copy whose answer space had collapsed (
    # texlib-solutions.sty keys \workbox and \stretch off \ifsolinline) and
    # never mentioned the mode that keeps the geometry.
    INLINE_META = ("variants=solutions,instructor,solutions-inline\n"
                   "has-solutions=1\nhas-rubric=0\n"
                   "has-commonerrors=0\nhas-partsolution=1\n")
    QUIZ = r"\documentclass{quiz}\begin{document}x\end{document}"
    cmds, disp = run_builder(QUIZ, options=["--texlib-mode=default"],
                             aux_files={"doc.buildmeta": INLINE_META})
    check("inline: a document using {partsolution} is TOLD the mode exists",
          "solutions-inline" in disp, repr(disp[-300:]))
    check("inline: and told it is a layout choice to build explicitly",
          "layout preference" in disp, repr(disp[-300:]))
    # Announced, not built: it must cost no compile.
    check("inline: announcing it does NOT spend a compile",
          not any("ShowKeyInline" in str(x) for c in cmds for x in c[0]),
          [x for c in cmds for x in c[0] if "ShowKeyInline" in str(x)])
    # And it stays quiet for a document that cannot use it.
    NOINLINE_META = INLINE_META.replace("has-partsolution=1",
                                        "has-partsolution=0")
    _, disp2 = run_builder(QUIZ, options=["--texlib-mode=default"],
                           aux_files={"doc.buildmeta": NOINLINE_META})
    check("inline: silent when the document has no {partsolution}",
          "solutions-inline" not in disp2, repr(disp2[-200:]))

    # (k1d) The exam overview is an OPT-IN, not a detection: autoexam declares
    # it, and the engine notes has-overview only when exam-overview = true.
    # Planned and compiled with \ShowOverview when on; reported and not built
    # when off, and `full' (which skips the content gates) does not force it.
    OV_META = ("variants=solutions,instructor,solutions-inline,overview\n"
               "has-solutions=0\nhas-rubric=0\n"
               "has-commonerrors=0\nhas-partsolution=0\nhas-overview=%s\n")
    EXAM = r"\documentclass{autoexam}\begin{document}x\end{document}"
    cmds, disp = run_builder(EXAM, options=["--texlib-mode=default"],
                             aux_files={"doc.buildmeta": OV_META % "1"})
    check("overview: planned and compiled with \\ShowOverview when on",
          any("ShowOverview" in str(x) for c in cmds for x in c[0]),
          [c[0][-1] for c in cmds])
    for mode in ("default", "full"):
        cmds, disp = run_builder(EXAM, options=["--texlib-mode=" + mode],
                                 aux_files={"doc.buildmeta": OV_META % "0"})
        check("overview: %s does not build it when exam-overview is off" % mode,
              not any("ShowOverview" in str(x) for c in cmds for x in c[0]),
              [c[0][-1] for c in cmds])
        check("overview: %s says why it skipped it" % mode,
              "exam-overview is not set to true" in disp, repr(disp[-300:]))

    # The declaration and the rendering must not drift apart: a class that keys
    # anything off \ifsolinline should declare the variant, and one that does
    # not should not claim it.
    _here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _cls, _want in (("Quizzes/texlib-quiz.cls", True),
                        ("Exams/texlib-autoexam.cls", True),
                        ("Notes/texlib-didactic.cls", False)):
        _p = os.path.join(_here, *_cls.split("/"))
        _src = open(_p, encoding="utf-8", errors="replace").read()
        _decl = [l for l in _src.splitlines()
                 if "\\TeXLibDeclareVariants" in l]
        _has = any("solutions-inline" in l for l in _decl)
        check("inline: %s %s solutions-inline"
              % (os.path.basename(_cls), "declares" if _want else "does not claim"),
              _has == _want, _decl)

    # (k2) a lualatex class in accessible mode: same pairing, one engine.
    cmds, _ = run_builder(
        r"\documentclass{quiz}\begin{document}x\end{document}",
        options=["--texlib-mode=accessible"])
    check("accessible (lua class) -> still produces both halves",
          any(r"\DocumentMetadata" not in str(c[0][-1]) for c in cmds)
          and any(r"\DocumentMetadata" in str(c[0][-1]) for c in cmds),
          [c[1] for c in cmds])
    check("accessible (lua class) -> every pass is lualatex",
          all(c[0][0] == "lualatex" for c in cmds), cmds)

    # (j3) biber change-detection
    BCF = "<bcf>cite-keys</bcf>"
    BCF_HASH = _fp(BCF)   # full fingerprint (bcf md5 + biber version if present)

    #   first build: .bcf present, no .bbl yet -> biber runs + forced re-pass
    cmds, _ = run_builder(
        r"\documentclass{article}\begin{document}x\end{document}",
        aux_files={"doc.bcf": BCF})
    biber_cmds = [c for c in cmds if c[0][0] == "biber"]
    check("biber: fresh .bcf, no .bbl -> biber runs", len(biber_cmds) == 1, cmds)
    check("biber: fresh .bcf -> forced post-biber re-pass (3 cmds)",
          len(cmds) == 3, f"{len(cmds)} cmds")

    #   unchanged rebuild: .bcf + matching .bbl + hash -> biber skipped
    cmds, _ = run_builder(
        r"\documentclass{article}\begin{document}x\end{document}",
        aux_files={"doc.bcf": BCF, "doc.bbl": "...", "doc.bcf.texlibhash": BCF_HASH})
    check("biber: unchanged .bcf -> biber skipped (1 cmd)",
          len(cmds) == 1 and not any(c[0][0] == "biber" for c in cmds),
          f"{len(cmds)} cmds")

    #   changed citations: .bbl present but stale hash -> biber re-runs
    cmds, _ = run_builder(
        r"\documentclass{article}\begin{document}x\end{document}",
        aux_files={"doc.bcf": BCF, "doc.bbl": "...", "doc.bcf.texlibhash": "stale"})
    check("biber: changed .bcf (stale hash) -> biber re-runs",
          any(c[0][0] == "biber" for c in cmds), cmds)

    # (j4) _force_remove deletes a Hidden file (the synctex copy-back / decompress
    # fix: open('wb')/copy2 over a hidden file is Errno 13 on Windows).
    tmp = tempfile.mkdtemp(prefix="texlib_fr_")
    hidden = os.path.join(tmp, "hidden.synctex")
    with open(hidden, "w", encoding="utf-8") as fh:
        fh.write("x")
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(hidden, 0x2)  # FILE_ATTRIBUTE_HIDDEN
    TexlibBuilder._force_remove(hidden)
    check("_force_remove: hidden file is deleted", not os.path.exists(hidden), hidden)
    TexlibBuilder._force_remove(hidden)  # idempotent: no error when absent
    check("_force_remove: no-op when file already gone", not os.path.exists(hidden))

    # (j5) rerun detection recognizes every "run LaTeX again" signal, but NOT a
    # bare undefined-reference warning (which may never resolve -> avoid looping
    # to MAX_RERUNS on a genuinely-missing label).
    rb = TexlibBuilder()
    rerun_cases = [
        ("Label(s) may have changed. Rerun to get cross-references right.", True),
        ("Package biblatex Warning: Please rerun LaTeX.", True),
        ("Package rerunfilecheck Warning: Rerun to get outlines right.", True),
        ("LaTeX Warning: There were undefined references.", False),
        ("Output written. No warnings.", False),
    ]
    for msg, want in rerun_cases:
        rb.out = msg
        check(f"rerun-detect: {msg[:34]!r} -> {want}",
              rb._needs_another_run() == want, msg)

    # (k) schedule .schedmap -> synctex.gz rewrite
    import gzip
    tmp = tempfile.mkdtemp(prefix="texlib_bt_synctex_")
    base = "doc"
    src_path = os.path.join(tmp, "doc.tex").replace("\\", "/")
    grid_path = os.path.join(tmp, "doc_schedule_grid.tex").replace("\\", "/")

    # Fake synctex stream: one source-file Input + two grid-file Inputs
    # (LuaTeX usually emits >1 due to its kpse lookup pass), plus typeset
    # records referencing the grid IDs at various grid_lines.
    fake_synctex = (
        f"SyncTeX Version:1\n"
        f"Input:1:{src_path}\n"
        f"Input:7:{grid_path}\n"
        f"Input:8:{grid_path}\n"
        f"!17\n"
        f"{{0\n"
        f"(7,1:1000,2000:5000,500,100\n"
        f"h7,1:1500,2200:3000,400,80\n"
        f"x7,1:1700,2200\n"
        f"(7,2:1000,5000:5000,500,100\n"
        f"h8,3:2000,8000:3000,400,80\n"
        f"(1,12:500,600:9000,500,0\n"           # NOT a grid record; leave alone
        f"}}0\n"
        f"Postamble:\n"
    )
    with gzip.open(os.path.join(tmp, base + ".synctex.gz"), "wt", encoding="utf-8") as fh:
        fh.write(fake_synctex)
    with open(os.path.join(tmp, base + ".schedmap"), "w", encoding="utf-8") as fh:
        fh.write("# schedule source map v1\n")
        fh.write("# grid_line|user_source_line\n")
        fh.write("1|34\n")
        fh.write("2|24\n")
        fh.write("3|38\n")

    b = TexlibBuilder()
    b._rewrite_synctex_for_schedmap(tmp, tmp, base)

    with gzip.open(os.path.join(tmp, base + ".synctex.gz"), "rt", encoding="utf-8") as fh:
        out = fh.read()

    check("schedmap rewrite: grid Input records repointed to source",
          out.count(f"Input:7:{src_path}") == 1 and out.count(f"Input:8:{src_path}") == 1,
          out)
    check("schedmap rewrite: grid_line 1 -> source line 34",
          "(7,34:1000,2000:" in out, out)
    check("schedmap rewrite: grid_line 2 -> source line 24",
          "(7,24:1000,5000:" in out, out)
    check("schedmap rewrite: cross-ID grid_line 3 -> source line 38",
          "h8,38:2000,8000:" in out, out)
    check("schedmap rewrite: non-grid record (1,12) left alone",
          "(1,12:500,600:" in out, out)
    check("schedmap rewrite: no orphan references to grid_lines remain",
          "(7,1:" not in out and "(7,2:" not in out and "h8,3:" not in out, out)

    # (l-pre) rewrite finds schedmap in source dir + synctex in separate aux dir
    src_dir = tempfile.mkdtemp(prefix="texlib_bt_synctex_src_")
    aux_dir = tempfile.mkdtemp(prefix="texlib_bt_synctex_aux_")
    src_path = os.path.join(src_dir, "doc.tex").replace("\\", "/")
    grid_path = os.path.join(src_dir, "doc_schedule_grid.tex").replace("\\", "/")
    fake = (
        f"SyncTeX Version:1\n"
        f"Input:1:{src_path}\n"
        f"Input:7:{grid_path}\n"
        f"!17\n"
        f"{{0\n"
        f"(7,1:1000,2000:5000,500,100\n"
        f"}}0\n"
        f"Postamble:\n"
    )
    # schedmap lands in source dir (lualatex's CWD)
    with open(os.path.join(src_dir, "doc.schedmap"), "w", encoding="utf-8") as fh:
        fh.write("1|34\n")
    # synctex.gz lands in aux dir (-output-directory route)
    with gzip.open(os.path.join(aux_dir, "doc.synctex.gz"), "wt", encoding="utf-8") as fh:
        fh.write(fake)
    b = TexlibBuilder()
    b._rewrite_synctex_for_schedmap(aux_dir, src_dir, "doc")
    with gzip.open(os.path.join(aux_dir, "doc.synctex.gz"), "rt", encoding="utf-8") as fh:
        split_out = fh.read()
    check("schedmap rewrite: handles schedmap-in-src + synctex-in-aux split",
          "(7,34:" in split_out and f"Input:7:{src_path}" in split_out,
          split_out)

    # (l) rewrite no-op when schedmap is missing
    tmp2 = tempfile.mkdtemp(prefix="texlib_bt_synctex_noop_")
    with gzip.open(os.path.join(tmp2, base + ".synctex.gz"), "wt", encoding="utf-8") as fh:
        fh.write(fake_synctex)
    b = TexlibBuilder()
    b._rewrite_synctex_for_schedmap(tmp2, tmp2, base)
    with gzip.open(os.path.join(tmp2, base + ".synctex.gz"), "rt", encoding="utf-8") as fh:
        unchanged = fh.read()
    check("schedmap rewrite: no-op when .schedmap is missing",
          unchanged == fake_synctex, "stream changed despite missing schedmap")
    check("schedmap rewrite: silent (no display) when schedmap is missing",
          b._displayed == "", b._displayed)

    # (m) diagnostic when schedmap is present but no grid-file Input record
    # is found in the synctex stream (the stale-builder / path-mismatch case).
    tmp3 = tempfile.mkdtemp(prefix="texlib_bt_synctex_diag_")
    src_path = os.path.join(tmp3, "doc.tex").replace("\\", "/")
    # synctex stream WITHOUT any grid-file Input record
    fake_no_grid = (
        f"SyncTeX Version:1\n"
        f"Input:1:{src_path}\n"
        f"!17\n{{0\n(1,5:1000,2000:5000,500,100\n}}0\nPostamble:\n"
    )
    with gzip.open(os.path.join(tmp3, base + ".synctex.gz"), "wt", encoding="utf-8") as fh:
        fh.write(fake_no_grid)
    with open(os.path.join(tmp3, base + ".schedmap"), "w", encoding="utf-8") as fh:
        fh.write("1|34\n")
    b = TexlibBuilder()
    b._rewrite_synctex_for_schedmap(tmp3, tmp3, base)
    check("schedmap rewrite: warns when grid Input record is missing",
          "no grid-file Input record" in b._displayed, b._displayed)
    with gzip.open(os.path.join(tmp3, base + ".synctex.gz"), "rt", encoding="utf-8") as fh:
        unchanged_diag = fh.read()
    check("schedmap rewrite: stream unchanged when grid Input is missing",
          unchanged_diag == fake_no_grid, "stream unexpectedly changed")

    # (n) diagnostic when schedmap is present but synctex.gz is missing
    tmp4 = tempfile.mkdtemp(prefix="texlib_bt_synctex_nosync_")
    with open(os.path.join(tmp4, base + ".schedmap"), "w", encoding="utf-8") as fh:
        fh.write("1|34\n")
    b = TexlibBuilder()
    b._rewrite_synctex_for_schedmap(tmp4, tmp4, base)
    check("schedmap rewrite: warns when .synctex.gz is missing",
          "no .synctex.gz" in b._displayed, b._displayed)

    # (n2) real-world xltabular case: every cell's raw line collapses to ONE
    # value absent from the schedmap (xltabular defers real box shipout to
    # end-of-file, so every typeset record lands on the grid file's own last
    # line -- see the docstring on _rewrite_synctex_for_schedmap). The Input
    # record must NOT be swapped in this case: doing so would repoint every
    # still-wrong grid-file line at the real source, turning an honestly
    # broken click target into a confidently WRONG one.
    tmp5 = tempfile.mkdtemp(prefix="texlib_bt_synctex_collapse_")
    src_path5 = os.path.join(tmp5, "doc.tex").replace("\\", "/")
    grid_path5 = os.path.join(tmp5, "doc_schedule_grid.tex").replace("\\", "/")
    # Every CELL record lands on grid_line 99 (the grid file's own EOF line),
    # which is NOT a key in the schedmap below -- but a source-file (fid=1)
    # record past boilerplate-after-line is ALSO present, mirroring the real
    # build this was modeled on (rewrites=0, boilerplate_rewrites>0), so the
    # early "nothing at all happened" return doesn't mask the cell-level
    # fallback path this case exists to test.
    fake_collapsed = (
        f"SyncTeX Version:1\n"
        f"Input:1:{src_path5}\n"
        f"Input:7:{grid_path5}\n"
        f"!17\n"
        f"{{0\n"
        f"(7,99:1000,2000:5000,500,100\n"
        f"h7,99:1500,2200:3000,400,80\n"
        f"(7,99:1000,5000:5000,500,100\n"
        f"(1,97:500,600:9000,500,0\n"
        f"}}0\n"
        f"Postamble:\n"
    )
    with gzip.open(os.path.join(tmp5, base + ".synctex.gz"), "wt", encoding="utf-8") as fh:
        fh.write(fake_collapsed)
    with open(os.path.join(tmp5, base + ".schedmap"), "w", encoding="utf-8") as fh:
        fh.write("# schedule source map v1\n")
        fh.write("# boilerplate-after-line: 96\n")
        fh.write("# boilerplate-target-line: 93\n")
        fh.write("4|34\n5|24\n6|38\n")  # grid_line 99 deliberately absent
    b = TexlibBuilder()
    b._rewrite_synctex_for_schedmap(tmp5, tmp5, base)
    with gzip.open(os.path.join(tmp5, base + ".synctex.gz"), "rt", encoding="utf-8") as fh:
        collapsed_out = fh.read()
    check("schedmap rewrite: Input record left pointing at the grid file "
          "when every cell line collapses to one value absent from the "
          "schedmap (honest fallback, not a confidently wrong source line)",
          f"Input:7:{grid_path5}" in collapsed_out
          and f"Input:7:{src_path5}" not in collapsed_out,
          collapsed_out)
    check("schedmap rewrite: reports the per-cell-unavailable fallback, "
          "not a false 'rewrote N records' success message",
          "per-cell SyncTeX could not be applied" in b._displayed, b._displayed)

    # ====================================================================== #
    # (o) Multi-pass orchestration sequences (simulation harness).
    #     These exercise the biber + rerun branches end-to-end by scripting
    #     the per-pass output and the aux files each pass produces.
    # ====================================================================== #
    ART = r"\documentclass{article}\begin{document}x\end{document}"
    RERUN = "Label(s) may have changed. Rerun to get cross-references right."

    # No bibliography, clean first pass -> exactly one engine run, no biber.
    cmds, _, _ = drive_builder(ART)
    check("seq: plain + clean -> 1 pass, no biber",
          heads(cmds) == ["pdflatex"], heads(cmds))

    # Cross-ref churn: rerun signal once, then clean -> two passes. The pass
    # must also MOVE the aux state, which is what really makes LaTeX print that
    # warning -- a rerun request over byte-stable state is vetoed (below).
    cmds, _, _ = drive_builder(ART, steps=[{"out": RERUN,
                                            "write": {"doc.aux": "v1"}},
                                           {"out": ""}])
    check("seq: rerun signal then clean -> 2 passes",
          heads(cmds) == ["pdflatex", "pdflatex"], heads(cmds))

    # Persistent rerun signal over genuinely churning state -> capped at
    # MAX_RERUNS passes, never looping, and the cap is reported.
    cmds, disp, _ = drive_builder(
        ART, steps=[{"out": RERUN, "write": {"doc.aux": f"v{n}"}}
                    for n in range(MAX_RERUNS + 2)])
    check(f"seq: persistent rerun -> capped at {MAX_RERUNS} passes",
          heads(cmds) == ["pdflatex"] * MAX_RERUNS, f"{len(cmds)} passes")
    check("seq: hitting the pass ceiling is reported",
          "unsettled after" in disp, disp)

    # The veto: the log keeps asking but the state never moved. Another pass
    # would consume identical input and produce identical output, so it is
    # skipped -- this is where the rerun loop stops costing passes for nothing.
    cmds, _, _ = drive_builder(ART, steps=[{"out": RERUN}] * 6)
    check("seq: stable state vetoes a log-requested rerun -> 1 pass",
          heads(cmds) == ["pdflatex"], heads(cmds))

    # The log's blind spot: no warning at all, but the aux state moved (an
    # autoexam footer label shifting pages -- the class defines \@testdef away,
    # so nothing is printed). Earns a settling pass on the state alone.
    cmds, _, _ = drive_builder(
        ART, steps=[{"out": "", "write": {"doc.aux": r"\newlabel{@lastqpage}{{}{4}}"}},
                    {"out": ""}])
    check("seq: silent log + moved state -> settling pass",
          heads(cmds) == ["pdflatex", "pdflatex"], heads(cmds))

    # ...but a document that never converges with a silent log (problem_engine
    # re-randomizes an unversioned bank doc every pass) is bounded well short of
    # MAX_RERUNS.
    cmds, _, _ = drive_builder(
        ART, steps=[{"out": "", "write": {"doc.aux": f"r{n}"}} for n in range(6)])
    check("seq: silent-log churn stops at STATE_ONLY_RERUNS",
          heads(cmds) == ["pdflatex"] * (1 + STATE_ONLY_RERUNS), f"{len(cmds)} passes")

    # biblatex 'Please rerun LaTeX' is honored (the bug that shipped ?? refs).
    cmds, _, _ = drive_builder(
        ART, steps=[{"out": "Package biblatex Warning: Please rerun LaTeX.",
                     "write": {"doc.aux": "v1"}},
                    {"out": ""}])
    check("seq: 'Please rerun LaTeX' triggers another pass",
          heads(cmds) == ["pdflatex", "pdflatex"], heads(cmds))

    # Fresh bibliography: pass1 emits .bcf, biber runs, post-biber pass needs a
    # further rerun, then settles -> run, biber, run, run. Hash gets recorded.
    BCF = "<bcf>v1</bcf>"
    cmds, _, tmp = drive_builder(
        ART,
        steps=[
            {"write": {"doc.bcf": BCF}},                 # pass 1 wrote the .bcf
            {"write": {"doc.bbl": "bbl-v1"}},            # biber wrote the .bbl
            {"out": "Package biblatex Warning: Please rerun LaTeX.",
             "write": {"doc.aux": "cites-resolved"}},    # post-biber pass
            {"out": ""},
        ])
    check("seq: fresh bib -> run, biber, run, run",
          heads(cmds) == ["pdflatex", "biber", "pdflatex", "pdflatex"], heads(cmds))
    check("seq: fresh bib -> .bcf hash recorded for next build",
          os.path.exists(os.path.join(tmp, "doc.bcf.texlibhash")))

    # The post-biber re-pass is unconditional (needed to read the new .bbl) even
    # if pass 1 reported nothing -> run, biber, run (then stops, output clean).
    cmds, _, _ = drive_builder(
        ART,
        steps=[{"write": {"doc.bcf": BCF}}, {"write": {"doc.bbl": "b"}}, {"out": ""}])
    check("seq: biber always forces one post-biber pass",
          heads(cmds) == ["pdflatex", "biber", "pdflatex"], heads(cmds))

    # Unchanged rebuild: .bcf + matching .bbl + hash already present -> biber and
    # its re-pass are BOTH skipped. This is the headline optimization.
    cmds, _, _ = drive_builder(
        ART,
        seed_files={"doc.bcf": BCF, "doc.bbl": "bbl-v1",
                    "doc.bcf.texlibhash": _fp(BCF)},
        steps=[{"out": ""}])
    check("seq: unchanged bib rebuild -> 1 pass, biber skipped",
          heads(cmds) == ["pdflatex"], heads(cmds))

    # Changed citations: stale hash -> biber re-runs even though a .bbl exists.
    cmds, _, _ = drive_builder(
        ART,
        seed_files={"doc.bcf": "<bcf>v2</bcf>", "doc.bbl": "bbl-v1",
                    "doc.bcf.texlibhash": _md5("<bcf>v1</bcf>")},
        steps=[{"out": ""}, {"out": ""}])
    check("seq: changed bib rebuild -> biber re-runs",
          "biber" in heads(cmds), heads(cmds))

    # biber + a bare undefined-references warning (no rerun hint) -> the loop
    # stops after the post-biber pass instead of churning to MAX_RERUNS.
    cmds, _, _ = drive_builder(
        ART,
        steps=[{"write": {"doc.bcf": BCF}}, {"write": {"doc.bbl": "b"}},
               {"out": "LaTeX Warning: There were undefined references."},
               {"out": ""}])
    check("seq: biber + bare undefined-refs -> no extra pass",
          heads(cmds) == ["pdflatex", "biber", "pdflatex"], heads(cmds))

    # ====================================================================== #
    # (p) biber change-detection helpers, exercised directly.
    # ====================================================================== #
    tmpc = tempfile.mkdtemp(prefix="texlib_cache_")
    bc = TexlibBuilder()
    bc.tex_dir = tmpc
    bc._aux_target = None
    check("cache: nothing present -> not current", not bc._biber_is_current("doc"))
    with open(os.path.join(tmpc, "doc.bcf"), "w") as fh:
        fh.write("X")
    check("cache: .bcf only (no .bbl) -> not current",
          not bc._biber_is_current("doc"))
    with open(os.path.join(tmpc, "doc.bbl"), "w") as fh:
        fh.write("b")
    check("cache: .bcf+.bbl but no hash -> not current",
          not bc._biber_is_current("doc"))
    bc._record_biber_hash("doc")
    check("cache: after record_biber_hash -> current",
          bc._biber_is_current("doc"))
    with open(os.path.join(tmpc, "doc.bcf"), "w") as fh:
        fh.write("Y")  # citations changed
    check("cache: .bcf changed -> not current",
          not bc._biber_is_current("doc"))

    # The fingerprint also tracks .bib datasource CONTENTS, so fixing a typo in
    # a bibliography entry (without touching a \cite) invalidates the cache.
    tmpb = tempfile.mkdtemp(prefix="texlib_bibdep_")
    bb = TexlibBuilder()
    bb.tex_dir = tmpb
    bb._aux_target = None
    with open(os.path.join(tmpb, "doc.bcf"), "w", encoding="utf-8") as fh:
        fh.write('<bcf:datasource type="file">refs.bib</bcf:datasource>')
    with open(os.path.join(tmpb, "doc.bbl"), "w", encoding="utf-8") as fh:
        fh.write("b")
    with open(os.path.join(tmpb, "refs.bib"), "w", encoding="utf-8") as fh:
        fh.write("@article{k, title={A}}")
    bb._record_biber_hash("doc")
    check("bibdep: after record -> current", bb._biber_is_current("doc"))
    with open(os.path.join(tmpb, "refs.bib"), "w", encoding="utf-8") as fh:
        fh.write("@article{k, title={B}}")  # edited .bib, same cite key
    check("bibdep: editing .bib invalidates the cache",
          not bb._biber_is_current("doc"))

    # An unresolvable datasource -> conservatively NOT current (re-run biber).
    tmpu = tempfile.mkdtemp(prefix="texlib_bibmiss_")
    bu = TexlibBuilder()
    bu.tex_dir = tmpu
    bu._aux_target = None
    with open(os.path.join(tmpu, "doc.bcf"), "w", encoding="utf-8") as fh:
        fh.write('<bcf:datasource type="file">nowhere.bib</bcf:datasource>')
    with open(os.path.join(tmpu, "doc.bbl"), "w", encoding="utf-8") as fh:
        fh.write("b")
    with open(os.path.join(tmpu, "doc.bcf.texlibhash"), "w", encoding="utf-8") as fh:
        fh.write("anything")
    check("bibdep: unresolvable .bib -> not current (safe re-run)",
          not bu._biber_is_current("doc"))
    with open(os.path.join(tmpu, "extra.bib"), "w", encoding="utf-8") as fh:
        fh.write("x")
    check("bibdep: datasource resolved with added .bib extension",
          bu._resolve_datasource("extra") is not None)
    check("bibdep: datasource resolved by exact name",
          bu._resolve_datasource("extra.bib") is not None)
    check("bibdep: genuinely missing datasource -> None",
          bu._resolve_datasource("ghost.bib") is None)

    # ====================================================================== #
    # (q) biber command construction (aux-directory routing).
    # ====================================================================== #
    bcmd = TexlibBuilder()
    bcmd.tex_dir = os.path.join(tempfile.gettempdir(), "texlib_q_src")
    bcmd._aux_target = None
    check("biber-cmd: no aux routing -> ['biber', jobname]",
          bcmd._biber_command("doc") == ["biber", "doc"],
          bcmd._biber_command("doc"))
    bcmd._aux_target = os.path.join(tempfile.gettempdir(), "texlib_q_aux")
    qcmd = bcmd._biber_command("doc")
    check("biber-cmd: aux routing -> --input/--output-directory + jobname",
          qcmd[0] == "biber" and qcmd[-1] == "doc"
          and any(str(a).startswith("--input-directory=") for a in qcmd)
          and any(str(a).startswith("--output-directory=") for a in qcmd),
          qcmd)

    # ====================================================================== #
    # (r) aux_directory resolution.
    # ====================================================================== #
    ab = TexlibBuilder()
    ab.tex_root = os.path.join(tempfile.gettempdir(), "proj", "doc.tex")
    proj = os.path.join(tempfile.gettempdir(), "proj")
    ab.aux_directory = ""
    check("aux-dir: empty -> None (routing disabled)",
          ab._resolve_aux_directory(proj) is None)
    ab.aux_directory = "<<root>>"
    check("aux-dir: <<root>> -> None", ab._resolve_aux_directory(proj) is None)
    ab.aux_directory = "<<temp>>"
    tdir = ab._resolve_aux_directory(proj)
    check("aux-dir: <<temp>> -> existing temp subdir",
          bool(tdir) and os.path.isdir(tdir), tdir)
    abs_dir = os.path.join(tempfile.gettempdir(), "texlib_abs_aux")
    ab.aux_directory = abs_dir
    check("aux-dir: absolute path passed through",
          ab._resolve_aux_directory(proj) == abs_dir,
          ab._resolve_aux_directory(proj))
    ab.aux_directory = "build"
    check("aux-dir: relative path joined onto tex dir",
          ab._resolve_aux_directory(proj) == os.path.normpath(
              os.path.join(proj, "build")),
          ab._resolve_aux_directory(proj))

    # ====================================================================== #
    # (r2) _set_aux_target resolves the aux dir onto the PER-BUILD instance
    # (self._aux_target). The runner injects THAT into each engine subprocess's
    # own env as TEXLIB_AUX_DIR (so raw-Lua-io.open engine scratch follows the
    # routing) rather than a shared os.environ -- concurrent builds of different
    # documents must not race one global. Here we assert the per-instance
    # resolution; the per-subprocess env injection is covered in
    # test_texlib_runner.py ("aux env: ...injected into ITS subprocess env").
    # ====================================================================== #
    ab.aux_directory = ""
    check("aux-dir: _aux_target is None when routing disabled",
          ab._set_aux_target(proj) is None and ab._aux_target is None,
          repr(ab._aux_target))
    ab.aux_directory = abs_dir
    check("aux-dir: _aux_target matches the resolved aux dir",
          ab._set_aux_target(proj) == abs_dir and ab._aux_target == abs_dir,
          repr(ab._aux_target))

    # ====================================================================== #
    # (s) _force_remove also clears a ReadOnly file (the other Errno-13 cause).
    # ====================================================================== #
    tmpr = tempfile.mkdtemp(prefix="texlib_ro_")
    ro = os.path.join(tmpr, "doc.synctex")
    with open(ro, "w") as fh:
        fh.write("x")
    os.chmod(ro, 0o444)  # read-only
    TexlibBuilder._force_remove(ro)
    check("_force_remove: read-only file is deleted", not os.path.exists(ro), ro)

    # ====================================================================== #
    # (u) biber hash is recorded AFTER the final pass, not mid-build.
    #     Regression: if the post-biber pass rewrites the .bcf, recording the
    #     hash right after biber captures the stale (pre-final) .bcf, so the
    #     NEXT build sees "not current" and re-runs biber needlessly. Recording
    #     in _postprocess (after the last pass settled the .bcf) fixes it.
    # ====================================================================== #
    BCF_V1 = "<bcf>v1</bcf>"
    BCF_SETTLED = "<bcf>v1-settled</bcf>"   # post-biber pass rewrote the .bcf
    _, _, tmp = drive_builder(
        ART,
        steps=[
            {"write": {"doc.bcf": BCF_V1}},              # pass 1 wrote the .bcf
            {"write": {"doc.bbl": "bbl-v1"}},            # biber wrote the .bbl
            {"out": "Package biblatex Warning: Please rerun LaTeX.",
             "write": {"doc.bcf": BCF_SETTLED}},         # post-biber pass settles .bcf
            {"out": ""},                                 # final pass, clean
        ])
    nb = TexlibBuilder()
    nb.tex_dir = tmp
    nb._aux_target = None
    check("biber-timing: recorded hash matches the FINAL .bcf "
          "(no spurious re-run next build)",
          nb._biber_is_current("doc"),
          "hash recorded against pre-final .bcf -> next build re-runs biber")

    # ====================================================================== #
    # (v) PDF split honoring a <base>.spl 'split_page=N' signal.
    # ====================================================================== #
    try:
        from pypdf import PdfReader, PdfWriter
        _have_pypdf = True
    except ImportError:
        _have_pypdf = False

    if _have_pypdf:
        tmps = tempfile.mkdtemp(prefix="texlib_spl_")

        def _blank_pdf(path, pages):
            w = PdfWriter()
            for _ in range(pages):
                w.add_blank_page(width=72, height=72)
            with open(path, "wb") as fh:
                w.write(fh)
            w.close()

        bp = os.path.join(tmps, "doc")
        _blank_pdf(bp + ".pdf", 5)
        with open(bp + ".spl", "w", encoding="utf-8") as fh:
            fh.write("split_page=2")
        sb = TexlibBuilder(); sb.tex_dir = tmps; sb._aux_target = None
        sb._split_pdf_if_signaled(bp)
        check("split: _Exam.pdf gets the first 2 pages",
              os.path.exists(bp + "_Exam.pdf")
              and len(PdfReader(bp + "_Exam.pdf").pages) == 2)
        check("split: _Solutions.pdf gets the remaining 3 pages",
              os.path.exists(bp + "_Solutions.pdf")
              and len(PdfReader(bp + "_Solutions.pdf").pages) == 3)
        check("split: .spl signal consumed", not os.path.exists(bp + ".spl"))

        bp2 = os.path.join(tmps, "doc2")
        _blank_pdf(bp2 + ".pdf", 3)
        with open(bp2 + ".spl", "w", encoding="utf-8") as fh:
            fh.write("split_page=9")   # out of range
        sb2 = TexlibBuilder(); sb2.tex_dir = tmps; sb2._aux_target = None
        sb2._split_pdf_if_signaled(bp2)
        check("split: out-of-range page -> no split files",
              not os.path.exists(bp2 + "_Exam.pdf"))
        check("split: out-of-range page -> warning shown",
              "out of range" in sb2._displayed, sb2._displayed)

        # aux routing active + .spl only in the aux dir (copy-back failed) -> warn.
        auxd = tempfile.mkdtemp(prefix="texlib_spl_aux_")
        bp3 = os.path.join(tmps, "doc3")
        with open(os.path.join(auxd, "doc3.spl"), "w", encoding="utf-8") as fh:
            fh.write("split_page=1")
        sb3 = TexlibBuilder(); sb3.tex_dir = tmps; sb3._aux_target = auxd
        sb3._split_pdf_if_signaled(bp3)
        check("split: warns when .spl is in aux but not copied back",
              "not copied back" in sb3._displayed, sb3._displayed)

        # ================================================================== #
        # (v2) Multi-copy PDF slicing honoring a <base>.vmap sidecar
        # (autoexam_run_versions / \AutoExamVmapRecord).
        # ================================================================== #
        tmpv = tempfile.mkdtemp(prefix="texlib_vmap_")
        bpv = os.path.join(tmpv, "doc")
        _blank_pdf(bpv + ".pdf", 6)
        with open(bpv + ".vmap", "w", encoding="utf-8") as fh:
            fh.write("A|stu|1\nB|stu|3\nA|sol|5\n")
        vb = TexlibBuilder(); vb.tex_dir = tmpv; vb.base_name = "doc"
        vb._aux_target = None
        vb._slice_versions_from_vmap(tmpv, bpv)
        check("vmap: doc_A.pdf gets pages 1-2",
              os.path.exists(bpv + "_A.pdf")
              and len(PdfReader(bpv + "_A.pdf").pages) == 2)
        check("vmap: doc_B.pdf gets pages 3-4",
              os.path.exists(bpv + "_B.pdf")
              and len(PdfReader(bpv + "_B.pdf").pages) == 2)
        check("vmap: doc_A_solutions.pdf gets the last 2 pages (no next record)",
              os.path.exists(bpv + "_A_solutions.pdf")
              and len(PdfReader(bpv + "_A_solutions.pdf").pages) == 2)
        check("vmap: .vmap consumed after slicing", not os.path.exists(bpv + ".vmap"))

        # A VARIANT's combined PDF is sliced too. Before this, only the base
        # build's .vmap was read -- a variant writes its map into its own output
        # directory -- so a \versions document's <base>_instructor.pdf came out
        # as one collated blob while the base came out per version.
        #
        # The suffix is what keeps the two apart: the instructor copies must not
        # be written over the key's <base>_A_solutions.pdf, which is the name
        # collate_keys.py and the SyncTeX slicer look for.
        tmpvv = tempfile.mkdtemp(prefix="texlib_vmapvar_")
        outv = os.path.join(tmpvv, "variants", "instructor")
        os.makedirs(outv)
        variant_pdf = os.path.join(tmpvv, "doc_instructor.pdf")
        _blank_pdf(variant_pdf, 4)
        with open(os.path.join(outv, "doc.vmap"), "w", encoding="utf-8") as fh:
            fh.write("A|sol|1\nB|sol|3\n")
        vv = TexlibBuilder(); vv.tex_dir = tmpvv; vv.base_name = "doc"
        vv._aux_target = None
        vv._slice_variant_versions("instructor", outv, tmpvv, variant_pdf)
        check("variant vmap: instructor slices carry _instructor, not _solutions",
              os.path.exists(os.path.join(tmpvv, "doc_A_instructor.pdf"))
              and os.path.exists(os.path.join(tmpvv, "doc_B_instructor.pdf")),
              sorted(os.listdir(tmpvv)))
        check("variant vmap: does NOT overwrite the key's _solutions names",
              not os.path.exists(os.path.join(tmpvv, "doc_A_solutions.pdf")),
              sorted(os.listdir(tmpvv)))
        check("variant vmap: each slice gets its 2 pages",
              len(PdfReader(os.path.join(tmpvv, "doc_A_instructor.pdf")).pages) == 2)
        check("variant vmap: the variant's map is consumed",
              not os.path.exists(os.path.join(outv, "doc.vmap")))

        # The `solutions' variant keeps the historic name -- those copies ARE
        # the answer key, and downstream tooling is built on that spelling.
        tmpvs = tempfile.mkdtemp(prefix="texlib_vmapsol_")
        outs = os.path.join(tmpvs, "variants", "solutions")
        os.makedirs(outs)
        sol_pdf = os.path.join(tmpvs, "doc_solutions.pdf")
        _blank_pdf(sol_pdf, 4)
        with open(os.path.join(outs, "doc.vmap"), "w", encoding="utf-8") as fh:
            fh.write("A|sol|1\nB|sol|3\n")
        vs = TexlibBuilder(); vs.tex_dir = tmpvs; vs.base_name = "doc"
        vs._aux_target = None
        vs._slice_variant_versions("solutions", outs, tmpvs, sol_pdf)
        check("variant vmap: solutions slices keep _solutions",
              os.path.exists(os.path.join(tmpvs, "doc_A_solutions.pdf"))
              and os.path.exists(os.path.join(tmpvs, "doc_B_solutions.pdf")),
              sorted(os.listdir(tmpvs)))

        # A single-version document writes no .vmap at all: the common case must
        # stay a silent no-op, not an error.
        tmpvn = tempfile.mkdtemp(prefix="texlib_vmapnone_")
        none_pdf = os.path.join(tmpvn, "doc_solutions.pdf")
        _blank_pdf(none_pdf, 2)
        vn = TexlibBuilder(); vn.tex_dir = tmpvn; vn.base_name = "doc"
        vn._aux_target = None
        vn._slice_variant_versions("solutions", tmpvn, tmpvn, none_pdf)
        check("variant vmap: no .vmap -> no-op, PDF untouched",
              len(os.listdir(tmpvn)) == 1)

        # No \versions{} (empty version label) -> no "_" version segment, just
        # <base>.pdf / <base>_solutions.pdf.
        tmpv2 = tempfile.mkdtemp(prefix="texlib_vmap_")
        bpv2 = os.path.join(tmpv2, "doc")
        _blank_pdf(bpv2 + ".pdf", 4)
        with open(bpv2 + ".vmap", "w", encoding="utf-8") as fh:
            fh.write("|stu|1\n|sol|3\n")
        vb2 = TexlibBuilder(); vb2.tex_dir = tmpv2; vb2.base_name = "doc"
        vb2._aux_target = None
        vb2._slice_versions_from_vmap(tmpv2, bpv2)
        check("vmap: empty version label -> doc.pdf (student, no suffix)",
              os.path.exists(bpv2 + ".pdf") and len(PdfReader(bpv2 + ".pdf").pages) == 4,
              "the ORIGINAL combined doc.pdf must survive untouched")
        check("vmap: empty version label -> doc_solutions.pdf",
              os.path.exists(bpv2 + "_solutions.pdf")
              and len(PdfReader(bpv2 + "_solutions.pdf").pages) == 2)

        # A record whose computed range is out of bounds is skipped, not fatal.
        tmpv3 = tempfile.mkdtemp(prefix="texlib_vmap_")
        bpv3 = os.path.join(tmpv3, "doc")
        _blank_pdf(bpv3 + ".pdf", 2)
        with open(bpv3 + ".vmap", "w", encoding="utf-8") as fh:
            fh.write("A|stu|1\nB|stu|9\n")   # B starts past the PDF's own length
        vb3 = TexlibBuilder(); vb3.tex_dir = tmpv3; vb3.base_name = "doc"
        vb3._aux_target = None
        vb3._slice_versions_from_vmap(tmpv3, bpv3)
        check("vmap: valid record still sliced when a later one is out of range",
              os.path.exists(bpv3 + "_A.pdf"))
        check("vmap: out-of-range record skipped, not fatal",
              not os.path.exists(bpv3 + "_B.pdf") and "out of" in vb3._displayed,
              vb3._displayed)

        # No .vmap present at all (the common single-copy build) -> silent no-op.
        tmpv4 = tempfile.mkdtemp(prefix="texlib_vmap_")
        bpv4 = os.path.join(tmpv4, "doc")
        _blank_pdf(bpv4 + ".pdf", 2)
        vb4 = TexlibBuilder(); vb4.tex_dir = tmpv4; vb4.base_name = "doc"
        vb4._aux_target = None
        vb4._slice_versions_from_vmap(tmpv4, bpv4)
        check("vmap: no .vmap file -> no-op, no error",
              vb4._displayed == "", vb4._displayed)

        # aux routing active + .vmap only in the aux dir (the normal case,
        # since \write is kpathsea-routed like .aux/.log) -> still found and sliced.
        tmpv5 = tempfile.mkdtemp(prefix="texlib_vmap_")
        auxv5 = tempfile.mkdtemp(prefix="texlib_vmap_aux_")
        bpv5 = os.path.join(tmpv5, "doc")
        _blank_pdf(bpv5 + ".pdf", 2)
        with open(os.path.join(auxv5, "doc.vmap"), "w", encoding="utf-8") as fh:
            fh.write("A|stu|1\n")
        vb5 = TexlibBuilder(); vb5.tex_dir = tmpv5; vb5.base_name = "doc"
        vb5._aux_target = auxv5
        vb5._slice_versions_from_vmap(tmpv5, bpv5)
        check("vmap: found in the aux dir when aux routing is active",
              os.path.exists(bpv5 + "_A.pdf"))

        # ================================================================== #
        # (v3) External-Python fallback plumbing. Under Sublime the in-process
        # `import pypdf` fails, so slicing/splitting is delegated to
        # texlib_pdfpost.py run under an external Python. Exercise that exact
        # path here (the CLI + interpreter discovery), since the tests above
        # only cover the in-process branch.
        # ================================================================== #
        import subprocess as _sp
        # The one copy lives inside the plugin package (texlib_build.py locates
        # it as dirname(__file__)/texlib_pdfpost.py). A sibling copy used to sit
        # next to the legacy builder for the LaTeXTools-era shell-out; that
        # usage died in the Phase 2 native cutover and the byte-identical
        # duplicate is gone.
        pdfpost = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "texlib", "texlib_pdfpost.py")
        check("pdfpost: helper module ships inside the plugin package",
              os.path.exists(pdfpost), pdfpost)

        # _external_python() must find a pypdf-capable interpreter (the one
        # running this test qualifies), and it must be cached.
        TexlibBuildCore._ext_python_cache = False  # reset (cache lives on the core)
        eb = TexlibBuilder()
        extpy = eb._external_python()
        check("external python: a pypdf-capable interpreter is found",
              bool(extpy), extpy)
        check("external python: result is cached",
              getattr(TexlibBuildCore, "_ext_python_cache", False) == extpy)

        # The CLI is what the fallback actually invokes: run it via subprocess
        # and confirm it slices + emits JSON, just as Sublime's build would.
        tmpc = tempfile.mkdtemp(prefix="texlib_cli_")
        bpc = os.path.join(tmpc, "doc")
        _blank_pdf(bpc + ".pdf", 6)
        with open(bpc + ".vmap", "w", encoding="utf-8") as fh:
            fh.write("A|stu|1\nB|stu|3\nA|sol|5\n")
        cli = _sp.run(
            (extpy or [sys.executable]) +
            [pdfpost, "slice", bpc + ".vmap", bpc + ".pdf", tmpc, "doc"],
            capture_output=True, text=True)
        check("pdfpost CLI: exit 0", cli.returncode == 0, cli.stderr)
        check("pdfpost CLI: sliced doc_A/doc_B/doc_A_solutions via subprocess",
              os.path.exists(bpc + "_A.pdf")
              and os.path.exists(bpc + "_B.pdf")
              and os.path.exists(bpc + "_A_solutions.pdf"))
        _cli_out = json.loads(cli.stdout or "{}")
        check("pdfpost CLI: JSON lists the produced files",
              sorted(_cli_out.get("produced", []))
              == ["doc_A.pdf", "doc_A_solutions.pdf", "doc_B.pdf"],
              _cli_out.get("produced"))

        # _run_pdfpost end to end (in-process branch here) returns produced.
        rb = TexlibBuilder(); rb.tex_dir = tmpc
        _blank_pdf(bpc + ".pdf", 6)
        with open(bpc + ".vmap", "w", encoding="utf-8") as fh:
            fh.write("A|stu|1\nB|stu|4\n")
        _produced, _msgs = rb._run_pdfpost(
            "slice", bpc + ".vmap", bpc + ".pdf", tmpc)
        check("_run_pdfpost: returns produced names",
              sorted(_produced) == ["doc_A.pdf", "doc_B.pdf"], _produced)
        check("_run_pdfpost: absorbs the produced names in typeset order",
              rb.produced_pdfs == ["doc_A.pdf", "doc_B.pdf"], rb.produced_pdfs)
        check("_run_pdfpost: absorbs each copy's page span",
              rb._copy_ranges == {"doc_A.pdf": (1, 3), "doc_B.pdf": (4, 6)},
              rb._copy_ranges)

        # ================================================================== #
        # (v4) preferred_pdf resolution against what the build produced.
        # ================================================================== #
        tmpp = tempfile.mkdtemp(prefix="texlib_pref_")
        bpp = os.path.join(tmpp, "doc")
        _blank_pdf(bpp + ".pdf", 6)
        with open(bpp + ".vmap", "w", encoding="utf-8") as fh:
            fh.write("A|stu|1\nB|stu|2\nA|sol|3\nB|sol|5\n")
        pb = TexlibBuilder(); pb.tex_dir = tmpp; pb.base_name = "doc"
        pb._aux_target = None
        pb.produced_pdfs, pb._copy_ranges = [], {}
        pb._slice_versions_from_vmap(tmpp, bpp)
        check("preferred_pdf: 'solutions' -> the FIRST solutions copy",
              pb.preferred_pdf_path("solutions") == bpp + "_A_solutions.pdf",
              pb.preferred_pdf_path("solutions"))
        check("preferred_pdf: 'student' -> the first student copy",
              pb.preferred_pdf_path("student") == bpp + "_A.pdf")
        check("preferred_pdf: an explicit suffix resolves against <base>",
              pb.preferred_pdf_path("_B_solutions") == bpp + "_B_solutions.pdf")
        check("preferred_pdf: unset -> the combined PDF",
              pb.preferred_pdf_path(None) == bpp + ".pdf")
        check("preferred_pdf: 'combined' -> the combined PDF",
              pb.preferred_pdf_path("combined") == bpp + ".pdf")
        check("preferred_pdf: a suffix that wasn't produced falls back",
              pb.preferred_pdf_path("_Z_solutions") == bpp + ".pdf")
        check("preferred_pdf: the combined PDF survives the slicing",
              len(PdfReader(bpp + ".pdf").pages) == 6,
              "<base>.pdf must still be produced whatever the preference")

        # A student-mode build slices no solutions copy: the preference must
        # fall back rather than open nothing.
        tmpp2 = tempfile.mkdtemp(prefix="texlib_pref_")
        bpp2 = os.path.join(tmpp2, "doc")
        _blank_pdf(bpp2 + ".pdf", 4)
        with open(bpp2 + ".vmap", "w", encoding="utf-8") as fh:
            fh.write("A|stu|1\nB|stu|3\n")
        pb2 = TexlibBuilder(); pb2.tex_dir = tmpp2; pb2.base_name = "doc"
        pb2._aux_target = None
        pb2.produced_pdfs, pb2._copy_ranges = [], {}
        pb2._slice_versions_from_vmap(tmpp2, bpp2)
        check("preferred_pdf: no solutions copy produced -> combined PDF",
              pb2.preferred_pdf_path("solutions") == bpp2 + ".pdf")

        # And a build that produced no copies at all (any ordinary document).
        pb3 = TexlibBuilder(); pb3.tex_dir = tmpp2; pb3.base_name = "doc"
        check("preferred_pdf: nothing sliced at all -> combined PDF",
              pb3.preferred_pdf_path("solutions") == bpp2 + ".pdf")
    else:
        print("  SKIP  pypdf not installed -- PDF split/vmap tests skipped")

    # ====================================================================== #
    # (v5) SyncTeX maps for the sliced copies. Needs no pypdf -- the page spans
    # are handed over by the slicer, and the cut is pure text surgery.
    # ====================================================================== #

    def _synthetic_synctex(pages, eol="\n"):
        """A minimal but structurally real .synctex: preamble, Content: with one
        sheet per page (an Input: row between sheets, as a real one has),
        Postamble. Anchors deliberately WRONG so a correct rewrite is visible."""
        out = ["SyncTeX Version:1",
               "Input:1:/tmp/doc.tex",
               "Output:pdf", "Magnification:1000", "Unit:1",
               "X Offset:0", "Y Offset:0", "Content:"]
        for p in range(1, pages + 1):
            out += ["!999", "{%d" % p,
                    "[1,%d:0,0:100,100,0" % (10 * p), "]", "!999", "}%d" % p]
            if p < pages:
                out.append("Input:%d:/tmp/bank%d.tex" % (p + 1, p))
        out += ["!999", "Postamble:", "Count:%d" % (pages * 2),
                "!999", "Post scriptum:", ""]
        return eol.join(out).encode("utf-8")

    _cut = TexlibBuildCore._synctex_page_slice

    def _sheets(blob, eol=b"\n"):
        return [l for l in blob.split(eol)
                if l[:1] in (b"{", b"}") and l[1:].isdigit()]

    def _anchors_consistent(blob, eol=b"\n"):
        """Each !N must equal its own byte offset minus the previous anchor's."""
        off = last = 0
        for line in blob.split(eol):
            if line.startswith(b"!"):
                if int(line[1:]) != off - last:
                    return False
                last = off
            off += len(line) + len(eol)
        return True

    six = _synthetic_synctex(6)
    cut = _cut(six, 3, 4)
    check("synctex cut: keeps only the requested pages, renumbered from 1",
          _sheets(cut) == [b"{1", b"}1", b"{2", b"}2"], _sheets(cut))
    check("synctex cut: the kept records travel with their page",
          b"[1,30:" in cut and b"[1,40:" in cut
          and b"[1,10:" not in cut and b"[1,50:" not in cut)
    check("synctex cut: anchors are recomputed, not copied", _anchors_consistent(cut))
    check("synctex cut: every Input: row survives (they are the tag table)",
          cut.count(b"Input:") == six.count(b"Input:"),
          "%d vs %d" % (cut.count(b"Input:"), six.count(b"Input:")))
    check("synctex cut: postamble survives",
          b"Postamble:" in cut and b"Post scriptum:" in cut)
    check("synctex cut: a span holding no page -> None", _cut(six, 9, 9) is None)
    check("synctex cut: not a SyncTeX file -> None",
          _cut(b"hello\nworld\n", 1, 1) is None)
    _crlf = _synthetic_synctex(3, eol="\r\n")
    check("synctex cut: CRLF map stays CRLF",
          b"\n" not in _cut(_crlf, 2, 2).replace(b"\r\n", b""))
    check("synctex cut: CRLF anchors measured in CRLF bytes",
          _anchors_consistent(_cut(_crlf, 2, 3), eol=b"\r\n"))

    # Round-trip: keeping every page must reproduce a REAL map byte-for-byte,
    # which is the strongest available statement that the rewrite is faithful.
    _real = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "Exams", "template.synctex")
    if os.path.exists(_real):
        with open(_real, "rb") as fh:
            _rd = fh.read()
        _npages = sum(1 for l in _rd.split(b"\n")
                      if l[:1] == b"{" and l[1:].isdigit())
        check("synctex cut: keeping every page round-trips a real map exactly",
              _cut(_rd, 1, _npages) == _rd)
    else:
        print("  SKIP  Exams/template.synctex absent -- round-trip check skipped")

    # The build step: one .synctex per sliced copy, beside the source.
    tmps = tempfile.mkdtemp(prefix="texlib_synccut_")
    with open(os.path.join(tmps, "doc.synctex"), "wb") as fh:
        fh.write(_synthetic_synctex(6))
    sb = TexlibBuilder(); sb.tex_dir = tmps; sb.base_name = "doc"
    sb._copy_ranges = {"doc_A.pdf": (1, 2), "doc_A_solutions.pdf": (3, 6)}
    sb._slice_synctex_for_copies(tmps)
    check("synctex cut: a map is written for each sliced copy",
          os.path.exists(os.path.join(tmps, "doc_A.synctex"))
          and os.path.exists(os.path.join(tmps, "doc_A_solutions.synctex")))
    with open(os.path.join(tmps, "doc_A_solutions.synctex"), "rb") as fh:
        _sol = fh.read()
    check("synctex cut: the solutions map holds its own 4 pages",
          _sheets(_sol) == [b"{1", b"}1", b"{2", b"}2", b"{3", b"}3", b"{4", b"}4"],
          _sheets(_sol))
    check("synctex cut: the parent map is left alone",
          _sheets(open(os.path.join(tmps, "doc.synctex"), "rb").read())
          == _sheets(_synthetic_synctex(6)))
    check("synctex cut: no complaint on the happy path", sb._displayed == "",
          sb._displayed)

    # Nothing was sliced (the ordinary single-copy build) -> silent no-op.
    tmps2 = tempfile.mkdtemp(prefix="texlib_synccut_")
    with open(os.path.join(tmps2, "doc.synctex"), "wb") as fh:
        fh.write(_synthetic_synctex(2))
    sb2 = TexlibBuilder(); sb2.tex_dir = tmps2; sb2.base_name = "doc"
    sb2._slice_synctex_for_copies(tmps2)
    check("synctex cut: no sliced copies -> no-op, no stray maps",
          os.listdir(tmps2) == ["doc.synctex"] and sb2._displayed == "",
          os.listdir(tmps2))

    # A build with -synctex=0 (or a map that never landed) must not complain:
    # the copies simply have no inverse search, as before this existed.
    tmps3 = tempfile.mkdtemp(prefix="texlib_synccut_")
    sb3 = TexlibBuilder(); sb3.tex_dir = tmps3; sb3.base_name = "doc"
    sb3._copy_ranges = {"doc_A.pdf": (1, 2)}
    sb3._slice_synctex_for_copies(tmps3)
    check("synctex cut: no parent map -> silent no-op",
          os.listdir(tmps3) == [] and sb3._displayed == "", sb3._displayed)

    # ====================================================================== #
    # (w) gradebook xlsx -> report-view CSV conversion (report-card class).
    # ====================================================================== #
    import zipfile as _zip
    MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    PREL = "http://schemas.openxmlformats.org/package/2006/relationships"
    OREL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

    def _mini_xlsx(path):
        """A 2-sheet workbook: Roster + Report View. The Report View 'Score'
        cell is a FORMULA carrying a cached <v>, and the name cell is a shared
        string -- so the test exercises both the cached-value and shared-string
        read paths."""
        wb = (f'<workbook xmlns="{MAIN}" xmlns:r="{OREL}"><sheets>'
              '<sheet name="Roster" sheetId="1" r:id="rId1"/>'
              '<sheet name="Report View" sheetId="2" r:id="rId2"/>'
              '</sheets></workbook>')
        rels = (f'<Relationships xmlns="{PREL}">'
                f'<Relationship Id="rId1" Type="{OREL}/worksheet" '
                'Target="worksheets/sheet1.xml"/>'
                f'<Relationship Id="rId2" Type="{OREL}/worksheet" '
                'Target="worksheets/sheet2.xml"/></Relationships>')
        sst = (f'<sst xmlns="{MAIN}" count="1" uniqueCount="1">'
               '<si><t>Tester</t></si></sst>')
        sheet1 = (f'<worksheet xmlns="{MAIN}"><sheetData>'
                  '<row r="1"><c r="A1" t="inlineStr"><is><t>Name</t></is></c>'
                  '</row></sheetData></worksheet>')
        sheet2 = (f'<worksheet xmlns="{MAIN}"><sheetData>'
                  '<row r="1">'
                  '<c r="A1" t="inlineStr"><is><t>Name</t></is></c>'
                  '<c r="B1" t="inlineStr"><is><t>Homework Avg. Weight</t></is></c>'
                  '<c r="C1" t="inlineStr"><is><t>Homework Avg. Score</t></is></c>'
                  '<c r="D1" t="inlineStr"><is><t>Current Total</t></is></c>'
                  '</row>'
                  '<row r="2">'
                  '<c r="A2" t="s"><v>0</v></c>'
                  '<c r="B2"><v>15</v></c>'
                  '<c r="C2"><f>AVERAGE(Roster!B2:D2)</f><v>85</v></c>'
                  '<c r="D2"><v>86</v></c>'
                  '</row></sheetData></worksheet>')
        ct = (f'<Types xmlns="{PREL.replace("relationships","content-types")}">'
              '<Default Extension="rels" ContentType="application/vnd.'
              'openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/></Types>')
        root_rels = (f'<Relationships xmlns="{PREL}"><Relationship Id="rIdW" '
                     f'Type="{OREL}/officeDocument" Target="xl/workbook.xml"/>'
                     '</Relationships>')
        with _zip.ZipFile(path, "w") as z:
            z.writestr("[Content_Types].xml", ct)
            z.writestr("_rels/.rels", root_rels)
            z.writestr("xl/workbook.xml", wb)
            z.writestr("xl/_rels/workbook.xml.rels", rels)
            z.writestr("xl/sharedStrings.xml", sst)
            z.writestr("xl/worksheets/sheet1.xml", sheet1)
            z.writestr("xl/worksheets/sheet2.xml", sheet2)

    tmpg = tempfile.mkdtemp(prefix="texlib_gb_")
    xlsx = os.path.join(tmpg, "gradebook.xlsx")
    _mini_xlsx(xlsx)

    # _xlsx_rows picks "Report View" and reads cached values + shared strings.
    rows = TexlibBuilder._xlsx_rows(xlsx, GRADEBOOK_SHEETS)
    check("gradebook: picks the Report View sheet (not Roster)",
          rows and rows[0] == ["Name", "Homework Avg. Weight",
                               "Homework Avg. Score", "Current Total"], rows)
    check("gradebook: shared string read for the name cell",
          len(rows) > 1 and rows[1][0] == "Tester", rows)
    check("gradebook: cached formula value read (Score=85, not the formula)",
          len(rows) > 1 and rows[1][2] == "85", rows)
    check("gradebook: plain numeric cell read (Current Total=86)",
          len(rows) > 1 and rows[1][3] == "86", rows)

    # _convert_gradebooks writes a sibling CSV for a report-card document.
    gb = TexlibBuilder()
    gb.tex_dir = tmpg
    gb._convert_gradebooks(r"\documentclass{report-card}\begin{document}\end{document}")
    csv_out = os.path.join(tmpg, "gradebook.csv")
    check("gradebook: report-card doc -> sibling gradebook.csv written",
          os.path.exists(csv_out), csv_out)
    if os.path.exists(csv_out):
        with open(csv_out, encoding="utf-8") as fh:
            text = fh.read()
        check("gradebook: CSV contains the student row",
              "Tester" in text and "85" in text and "86" in text, text)

    # Non-gradebook class -> no conversion (article must not get a CSV).
    tmgn = tempfile.mkdtemp(prefix="texlib_gbn_")
    _mini_xlsx(os.path.join(tmgn, "gradebook.xlsx"))
    gn = TexlibBuilder()
    gn.tex_dir = tmgn
    gn._convert_gradebooks(r"\documentclass{article}\begin{document}\end{document}")
    check("gradebook: non-report-card class -> no CSV emitted",
          not os.path.exists(os.path.join(tmgn, "gradebook.csv")))

    # report-card is in the lualatex-forced set (it uses \directlua).
    cmds, _ = run_builder(
        r"\documentclass{report-card}\begin{document}\end{document}",
        engine="pdflatex")
    check("report-card + pdflatex -> overridden to lualatex",
          bool(cmds) and cmds[0][0][0] == "lualatex", cmds)

    # (bank fragment) no \documentclass but \begin{problem} blocks -> a
    # synthesized quiz.cls \printbankcatalog harness, forced lualatex,
    # --jobname pinned to base_name so copy-back needs no changes.
    bank_src = r"\begin{problem}{sample}[topic=x]Stem text.\end{problem}"
    cmds, disp = run_builder(bank_src, engine="pdflatex")
    check("bank fragment -> forced lualatex",
          bool(cmds) and cmds[0][0][0] == "lualatex", cmds)
    check("bank fragment -> --jobname=doc",
          bool(cmds) and "--jobname=doc" in cmds[0][0], cmds)
    arg = cmds[0][0][-1] if cmds else ""
    check("bank fragment -> \\loadbank{doc.tex} in synthesized arg",
          r"\loadbank{doc.tex}" in arg, arg)
    check("bank fragment -> \\printbankcatalog in synthesized arg",
          r"\printbankcatalog" in arg, arg)
    check("bank fragment -> bank.cls catalog harness synthesized",
          r"\documentclass{bank}" in arg, arg)
    check("bank fragment -> detection message shown",
          "printbankcatalog listing" in disp, repr(disp))

    # A real document that happens to define a \begin{problem} inline must NOT
    # be treated as a bank fragment -- \documentclass wins the check.
    cmds, _ = run_builder(
        r"\documentclass{quiz}\begin{document}"
        r"\begin{problem}{sample}Stem\end{problem}"
        r"\end{document}"
    )
    check("real document with inline \\begin{problem} -> normal build",
          bool(cmds) and without_defer(cmds[0][0][-1]) == "doc.tex", cmds)

    # ====================================================================== #
    # (x) Publish step: shareable copies + desktop shortcut, driven by the
    #     <base>.pubmeta sidecar course-metadata.sty writes for a publishable
    #     class (syllabus, schedule). Shortcut/clipboard are stubbed so tests
    #     never touch the real desktop or clipboard.
    # ====================================================================== #
    # _coded_basename derivation -- the Math & Stat Office submission convention
    # "MATH XXX.YYYY_Fall 2026_InstructorLastName" (department mail of 2026-08-20,
    # in force since August 2025). Spaces are part of the convention and are kept.
    check("coded: department convention (subject upper, spaces kept, surname)",
          TexlibBuilder._coded_basename("Math 181", "1001", "Fall 2026",
                                        "Landon Fox")
          == "MATH 181.1001_Fall 2026_Fox")
    check("coded: STAT courses take the same shape",
          TexlibBuilder._coded_basename("Stat 152", "1002", "Fall 2026",
                                        "Landon Fox")
          == "STAT 152.1002_Fall 2026_Fox")
    check("coded: lettered course number stays upper ('126EE')",
          TexlibBuilder._coded_basename("Math 126EE", "1001", "Spring 2026",
                                        "Landon Fox")
          == "MATH 126EE.1001_Spring 2026_Fox")
    check("coded: no section -> no stray dot",
          TexlibBuilder._coded_basename("Math 181", "", "Fall 2026",
                                        "Landon Fox")
          == "MATH 181_Fall 2026_Fox")
    check("coded: no instructor -> no trailing underscore",
          TexlibBuilder._coded_basename("Math 181", "1001", "Fall 2026", "")
          == "MATH 181.1001_Fall 2026")
    check("coded: filename-illegal chars stripped, legal spaces kept",
          TexlibBuilder._coded_basename("Math 18/1", "10:01", "Fall 2026",
                                        "Landon Fox")
          == "MATH 181.1001_Fall 2026_Fox")

    # _surname: the free-text `instructor` field, reduced to the last name the
    # department convention wants.
    for raw, want in (("Landon Fox", "Fox"), ("Dr. Landon Fox", "Fox"),
                      ("Fox, Landon", "Fox"), ("Landon Fox, Ph.D.", "Fox"),
                      ("Landon Fox Jr.", "Fox"), ("  Landon   Fox  ", "Fox"),
                      ("Fox", "Fox"), ("", "")):
        check("surname: %r -> %r" % (raw, want),
              _surname(raw) == want, _surname(raw))

    # _read_pubmeta: parse + consume, checked in the aux dir first.
    tmpp = tempfile.mkdtemp(prefix="texlib_pub_")
    auxp = tempfile.mkdtemp(prefix="texlib_pub_aux_")
    with open(os.path.join(auxp, "doc.pubmeta"), "w", encoding="utf-8") as fh:
        fh.write("kind=syllabus\ngeneric=Syllabus\nnoun=Syllabus\n"
                 "course=Math 181\nsection=1001\nterm=Fall 2026\npublish-name=\n")
    pb = TexlibBuilder(); pb.tex_dir = tmpp; pb.base_name = "doc"
    pb._aux_target = auxp
    meta = pb._read_pubmeta(tmpp)
    check("pubmeta: parsed key=value map",
          bool(meta) and meta.get("course") == "Math 181"
          and meta.get("term") == "Fall 2026", meta)
    check("pubmeta: sidecar consumed (deleted) after read",
          not os.path.exists(os.path.join(auxp, "doc.pubmeta")))
    check("pubmeta: absent -> None", pb._read_pubmeta(tmpp) is None)

    def _publish_case(base, kind, generic, noun, course, section, term,
                      settings=None, publish_name="",
                      accessible_build=False, tagged_present=False,
                      instructor="Landon Fox", coded_suffix="",
                      tagged_copied=None, test_build=False):
        d = tempfile.mkdtemp(prefix="texlib_pub_")
        with open(os.path.join(d, base + ".pdf"), "wb") as fh:
            fh.write(b"%PDF-1.5 normal")
        # tagged_present is deliberately independent of accessible_build so the
        # stale case (file left by an EARLIER accessible run, current build
        # normal) can be pinned: it must never be published.
        if tagged_present:
            with open(os.path.join(d, base + "_accessible.pdf"), "wb") as fh:
                fh.write(b"%PDF-1.5 tagged")
        with open(os.path.join(d, base + ".pubmeta"), "w", encoding="utf-8") as fh:
            fh.write(f"kind={kind}\ngeneric={generic}\nnoun={noun}\n"
                     f"coded-suffix={coded_suffix}\n"
                     f"course={course}\nsection={section}\nterm={term}\n"
                     f"instructor={instructor}\n"
                     f"publish-name={publish_name}\n")
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = base
        b._aux_target = None
        b._accessible_build = accessible_build
        # Whether THIS build copied the tagged file out; by default it did
        # whenever it is an accessible build and the file is there.
        b._tagged_base_copied = (accessible_build and tagged_present
                                 if tagged_copied is None else tagged_copied)
        if settings is not None:
            b.builder_settings = settings
        # This folder is temporary, which is what a test build is. Every case but
        # the test-build ones has it stand in for a course folder.
        if not test_build:
            b._test_build_reason = lambda folder: ""
        shortcuts, clips = [], []
        b._make_desktop_shortcut = lambda label, target: (
            shortcuts.append((label, os.path.basename(target))) or True)
        b._copy_to_clipboard = lambda text: clips.append(os.path.basename(text))
        b._publish_shareable_copies(d, os.path.join(d, base))
        pdfs = sorted(f for f in os.listdir(d) if f.endswith(".pdf"))
        return d, pdfs, shortcuts, clips, b._displayed

    # Distinct source/generic names -> both copies + shortcut + clipboard.
    d, pdfs, shortcuts, clips, disp = _publish_case(
        "schedule", "schedule", "Tentative Schedule", "Schedule",
        "Math 181", "1001", "Fall 2026", coded_suffix="Schedule")
    check("publish: coded + generic copies made (source name distinct)",
          "MATH 181.1001_Fall 2026_Fox_Schedule.pdf" in pdfs
          and "Tentative Schedule.pdf" in pdfs and "schedule.pdf" in pdfs, pdfs)
    check("publish: shortcut label is '<course> <term> <noun>' -> coded copy",
          shortcuts == [("Math 181 Fall 2026 Schedule",
                         "MATH 181.1001_Fall 2026_Fox_Schedule.pdf")], shortcuts)
    check("publish: shareable path put on the clipboard",
          clips == ["MATH 181.1001_Fall 2026_Fox_Schedule.pdf"], clips)
    check("publish: sidecar consumed", not os.path.exists(
        os.path.join(d, "schedule.pubmeta")))

    # The coded name is course-identified but not kind-identified, so every
    # publishable class BUT the syllabus declares a coded-suffix. Without it the
    # syllabus and schedule of one course clone to a single filename and the
    # later build silently wins -- and the loser is what gets mailed to the
    # department. Pin that they differ, and that the syllabus keeps the bare
    # convention name.
    _, syl_pdfs, _, _, _ = _publish_case(
        "syllabus-doc", "syllabus", "Syllabus", "Syllabus",
        "Math 181", "1001", "Fall 2026")
    _, sch_pdfs, _, _, _ = _publish_case(
        "schedule-doc", "schedule", "Tentative Schedule", "Schedule",
        "Math 181", "1001", "Fall 2026", coded_suffix="Schedule")
    check("publish: syllabus coded name is the bare department convention",
          "MATH 181.1001_Fall 2026_Fox.pdf" in syl_pdfs, syl_pdfs)
    check("publish: schedule coded name does not collide with the syllabus",
          "MATH 181.1001_Fall 2026_Fox.pdf" not in sch_pdfs
          and "MATH 181.1001_Fall 2026_Fox_Schedule.pdf" in sch_pdfs, sch_pdfs)

    # Case-only collision (source syllabus.pdf vs generic Syllabus.pdf): the
    # source must survive and the coded copy must still be made. (On a case-
    # insensitive volume the generic copy is skipped as the same file; on a
    # case-sensitive one both exist -- either way these invariants hold.)
    d, pdfs, shortcuts, clips, disp = _publish_case(
        "syllabus", "syllabus", "Syllabus", "Syllabus",
        "Math 181", "1001", "Fall 2026")
    check("publish: source PDF preserved on case-only generic collision",
          "syllabus.pdf" in pdfs, pdfs)
    check("publish: coded copy still made alongside the collision",
          "MATH 181.1001_Fall 2026_Fox.pdf" in pdfs, pdfs)
    check("publish: no spurious 'could not write' on collision",
          "could not write" not in disp, disp)

    # Sanity guard: term unset -> no copies, explanatory message.
    d, pdfs, shortcuts, clips, disp = _publish_case(
        "doc", "syllabus", "Syllabus", "Syllabus", "Math 181", "1001", "")
    check("publish: guard skips copies when term is unset",
          pdfs == ["doc.pdf"] and not shortcuts, pdfs)
    check("publish: guard explains the skip", "publish skipped" in disp, disp)

    # publish-name override names the coded copy.
    d, pdfs, shortcuts, clips, disp = _publish_case(
        "doc", "syllabus", "Syllabus", "Syllabus", "Math 181", "1001",
        "Fall 2026", publish_name="M181-Syllabus-F26")
    check("publish: publish-name overrides the coded basename",
          "M181-Syllabus-F26.pdf" in pdfs, pdfs)

    # publish-name is course-wide, so the kind-discriminating suffix has to ride
    # on the override too -- otherwise setting the key re-collides every
    # publishable class in the course onto one filename.
    d, pdfs, shortcuts, clips, disp = _publish_case(
        "doc", "schedule", "Tentative Schedule", "Schedule", "Math 181", "1001",
        "Fall 2026", publish_name="M181-F26", coded_suffix="Schedule")
    check("publish: coded-suffix still applies over a publish-name override",
          "M181-F26_Schedule.pdf" in pdfs, pdfs)

    # Disabled via builder_settings -> sidecar still consumed, no copies made.
    d, pdfs, shortcuts, clips, disp = _publish_case(
        "doc", "syllabus", "Syllabus", "Syllabus", "Math 181", "1001",
        "Fall 2026", settings={"publish_shareable_copies": False})
    check("publish: disabled -> only source PDF, sidecar still consumed",
          pdfs == ["doc.pdf"]
          and not os.path.exists(os.path.join(d, "doc.pubmeta")), pdfs)

    # A test build: the copies are made beside it, and the desktop and clipboard
    # stay as they were. The shortcut is named for the course and term, so a
    # scratch copy of a real course used to take over the real shortcut.
    d, pdfs, shortcuts, clips, disp = _publish_case(
        "schedule", "schedule", "Tentative Schedule", "Schedule",
        "Math 182", "5802", "Winter 2027", coded_suffix="Schedule",
        test_build=True)
    check("publish (test build): no desktop shortcut", shortcuts == [], shortcuts)
    check("publish (test build): clipboard left alone", clips == [], clips)
    check("publish (test build): copies still made beside the source",
          pdfs == ["MATH 182.5802_Winter 2027_Fox_Schedule.pdf",
                   "Tentative Schedule.pdf", "schedule.pdf"], pdfs)
    check("publish (test build): says the shortcut was left alone, and why",
          "shortcut and clipboard left alone (built in a temporary folder)"
          in disp, repr(disp))

    # Which folders count. A folder that is neither is made by pointing every
    # temporary-folder variable somewhere else for the length of the check.
    reason = TexlibBuilder._test_build_reason
    root = tempfile.mkdtemp(prefix="texlib_where_")
    fake_temp = os.path.join(root, "Temp")
    course = os.path.join(root, "Teaching", "Math 182", "Winter 27", "Schedule")
    lookalike = os.path.join(root, "Temp files", "Schedule")
    checkout = os.path.join(root, "TeXLib")
    example = os.path.join(checkout, "examples", "templates", "Schedule")
    scenario = os.path.join(checkout, "tests", "scenarios", "schedule")
    module = os.path.join(checkout, "Schedule")
    own_examples = os.path.join(root, "Teaching", "examples", "Schedule")
    for folder in (os.path.join(fake_temp, "copy", "Schedule"), course, lookalike,
                   example, scenario, module, own_examples):
        os.makedirs(folder)
    with open(os.path.join(checkout, "texlib-corepkg.sty"), "w") as fh:
        fh.write("")
    names = ("TMPDIR", "TEMP", "TMP", "LOCALAPPDATA")
    saved_env = {n: os.environ.pop(n, None) for n in names}
    saved_tempdir = tempfile.tempdir
    try:
        tempfile.tempdir = fake_temp
        check("test build: a copy in a temporary folder",
              "temporary" in reason(os.path.join(fake_temp, "copy", "Schedule")))
        check("test build: the temporary folder itself",
              "temporary" in reason(fake_temp))
        check("test build: a course folder is not one", reason(course) == "",
              reason(course))
        check("test build: a sibling whose name starts the same is not one",
              reason(lookalike) == "", reason(lookalike))
        check("test build: TeXLib's own examples", "own examples" in reason(example))
        check("test build: TeXLib's own tests", "own examples" in reason(scenario))
        check("test build: elsewhere in a checkout is not one",
              reason(module) == "", reason(module))
        check("test build: an examples folder outside a checkout is not one",
              reason(own_examples) == "", reason(own_examples))
        os.environ["TEMP"] = os.path.join(root, "Teaching")
        check("test build: a TEMP set apart from the default counts too",
              "temporary" in reason(course))
        os.environ["TEMP"] = os.path.splitdrive(root)[0] + os.sep
        check("test build: TEMP at a drive root does not claim the drive",
              reason(course) == "", reason(course))
        os.environ["TEMP"] = "."
        check("test build: a relative TEMP is ignored", reason(course) == "",
              reason(course))
    finally:
        tempfile.tempdir = saved_tempdir
        for n in names:
            os.environ.pop(n, None)
            if saved_env[n] is not None:
                os.environ[n] = saved_env[n]
        shutil.rmtree(root, ignore_errors=True)

    # Publish source selection. The shareable copies are the files that go up to
    # WebCampus, so an accessible build publishes its TAGGED half -- an untagged
    # PDF is exactly what the LMS accessibility checker flags.
    def _published_bytes(d, name):
        with open(os.path.join(d, name), "rb") as fh:
            return fh.read()

    d, pdfs, _, _, disp = _publish_case(
        "schedule", "schedule", "Tentative Schedule", "Schedule",
        "Math 181", "1001", "Fall 2026", coded_suffix="Schedule",
        accessible_build=True, tagged_present=True)
    check("publish (accessible): generic copy carries the TAGGED bytes",
          _published_bytes(d, "Tentative Schedule.pdf") == b"%PDF-1.5 tagged",
          _published_bytes(d, "Tentative Schedule.pdf"))
    check("publish (accessible): coded copy carries the TAGGED bytes",
          _published_bytes(d, "MATH 181.1001_Fall 2026_Fox_Schedule.pdf")
          == b"%PDF-1.5 tagged",
          _published_bytes(d, "MATH 181.1001_Fall 2026_Fox_Schedule.pdf"))
    check("publish (accessible): both halves survive next to the source",
          "schedule.pdf" in pdfs and "schedule_accessible.pdf" in pdfs, pdfs)
    check("publish (accessible): says so", "tagged PDF" in disp, repr(disp))

    # A stale <base>_accessible.pdf from an earlier run must NOT hijack a normal
    # build's publish -- it would ship content from whenever that run happened.
    d, pdfs, _, _, _ = _publish_case(
        "schedule", "schedule", "Tentative Schedule", "Schedule",
        "Math 181", "1001", "Fall 2026",
        accessible_build=False, tagged_present=True)
    check("publish (normal build, stale tagged file): publishes the NORMAL bytes",
          _published_bytes(d, "Tentative Schedule.pdf") == b"%PDF-1.5 normal",
          _published_bytes(d, "Tentative Schedule.pdf"))

    # Accessible build whose tagged half failed to appear: fall back rather than
    # publishing nothing.
    d, pdfs, _, _, _ = _publish_case(
        "schedule", "schedule", "Tentative Schedule", "Schedule",
        "Math 181", "1001", "Fall 2026",
        accessible_build=True, tagged_present=False)
    check("publish (accessible, tagged missing): falls back to the normal PDF",
          _published_bytes(d, "Tentative Schedule.pdf") == b"%PDF-1.5 normal",
          _published_bytes(d, "Tentative Schedule.pdf"))

    # Accessible build whose tagged half did not finish, beside the tagged PDF
    # an EARLIER build copied out. The copy-back leaves that file alone, so its
    # presence proves nothing; it went to WebCampus as this build's output.
    d, pdfs, _, _, disp = _publish_case(
        "schedule", "schedule", "Tentative Schedule", "Schedule",
        "Math 181", "1001", "Fall 2026",
        accessible_build=True, tagged_present=True, tagged_copied=False)
    check("publish (accessible, tagged half unfinished): an earlier build's "
          "tagged PDF is not published",
          _published_bytes(d, "Tentative Schedule.pdf") == b"%PDF-1.5 normal",
          _published_bytes(d, "Tentative Schedule.pdf"))
    check("publish (accessible, tagged half unfinished): says the copies are "
          "untagged",
          "publishing the untagged PDF" in disp, repr(disp))

    # _setting_on precedence: builder_settings > env > default.
    so = TexlibBuilder()
    so.builder_settings = {"k": False}
    check("setting: builder_settings wins over default",
          so._setting_on("k", "TEXLIB_UNUSED_ENV", True) is False)
    so.builder_settings = {}
    check("setting: default applies when unset and no env",
          so._setting_on("k", "TEXLIB_UNUSED_ENV_XYZ", True) is True)
    os.environ["TEXLIB_TESTTOGGLE"] = "off"
    try:
        check("setting: env override 'off' -> False",
              so._setting_on("k", "TEXLIB_TESTTOGGLE", True) is False)
    finally:
        os.environ.pop("TEXLIB_TESTTOGGLE", None)

    # _human_size formatting.
    check("human-size: bytes", TexlibBuilder._human_size(512) == "512 B")
    check("human-size: KB", TexlibBuilder._human_size(2048) == "2.0 KB")

    # ====================================================================== #
    # Copy-back from the aux dir. The .schedmeta case is the one with an
    # out-of-build consumer: Kalends reads it from beside the source, so a
    # builder build that left it in %TEMP% would look to that tool like "the
    # schedule was never built" -- or worse, hand it a stale in-place copy.
    # ====================================================================== #
    tmpc = tempfile.mkdtemp(prefix="texlib_copyback_")
    src_dir = os.path.join(tmpc, "src")
    aux_dir = os.path.join(tmpc, "aux")
    os.makedirs(src_dir)
    os.makedirs(aux_dir)
    for name in ("doc.pdf", "doc.synctex.gz", "doc.spl", "doc.schedmeta",
                 "doc_A.pdf", "doc.aux", "doc.log", "doc.schedmap"):
        with open(os.path.join(aux_dir, name), "w", encoding="utf-8") as fh:
            fh.write("x")

    cb = TexlibBuilder()
    cb.base_name = "doc"
    cb._aux_target = aux_dir
    cb.display = lambda *a, **k: None
    cb._copy_back_from_aux(src_dir)

    landed = set(os.listdir(src_dir))
    check("copy-back: .schedmeta lands next to the source",
          "doc.schedmeta" in landed, sorted(landed))
    check("copy-back: pdf/synctex/spl still land",
          {"doc.pdf", "doc.synctex.gz", "doc.spl", "doc_A.pdf"} <= landed,
          sorted(landed))
    check("copy-back: aux files stay in the aux dir",
          not ({"doc.aux", "doc.log"} & landed), sorted(landed))
    check("copy-back: .schedmap is NOT copied (its consumer is the builder, "
          "which probes both dirs)",
          "doc.schedmap" not in landed, sorted(landed))
    for d in (src_dir, aux_dir):
        for n in os.listdir(d):
            os.remove(os.path.join(d, n))
        os.rmdir(d)
    os.rmdir(tmpc)

    # -----------------------------------------------------------------------
    # Build spec is single-sourced.
    #
    # LUALATEX_CLASSES / ACCESSIBLE_DOCMETA / ACCESSIBLE_MACRO were literals in
    # BOTH texlib_build.py and smoke_test.py and had drifted: bingo was in the
    # harness copy and not the builder's. A class missing from the builder's set
    # silently gets pdflatex, and every lua class fatals under it -- that is the
    # failure that cost a session when thesis was missing from both. They now
    # live once in texlib_buildspec.py; assert no copy creeps back.
    # -----------------------------------------------------------------------
    _repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _spec_path = os.path.join(_repo, "Sublime", "texlib", "texlib_buildspec.py")
    check("buildspec: the single source exists", os.path.isfile(_spec_path))

    _redefiners, _spec_scanned = [], set()
    for _dirpath, _dirnames, _filenames in os.walk(_repo):
        # Pruned by NAME below the root. Matching on the absolute path skipped
        # every directory of a checkout that itself lives under .claude/, the
        # root included, and the check passed having read no file.
        _dirnames[:] = [d for d in _dirnames if d not in (".git", ".claude")]
        for _fn in _filenames:
            if not _fn.endswith(".py") or _fn == "texlib_buildspec.py":
                continue
            _p = os.path.join(_dirpath, _fn)
            try:
                _txt = open(_p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            _spec_scanned.add(os.path.relpath(_p, _repo).replace(os.sep, "/"))
            # Markers assembled at runtime: spelled out literally, this file
            # would match itself and the check would fail on its own source.
            for _marker in ("LUALATEX_CLASSES = " + "{",
                            "ACCESSIBLE_DOCMETA = " + "(",
                            "ACCESSIBLE_MACRO = " + "ACCESSIBLE_DOCMETA"):
                if _marker in _txt:
                    _redefiners.append(os.path.relpath(_p, _repo) + " :: " + _marker)
    check("buildspec: no module redefines the shared constants",
          not _redefiners, "; ".join(_redefiners))
    # The two modules that once held the copies, and this file.
    check("buildspec: that scan reached the harness and the builder",
          {"smoke_test.py", "Sublime/texlib/texlib_build.py",
           "Sublime/test_texlib_builder.py"} <= _spec_scanned,
          "%d files scanned" % len(_spec_scanned))

    # Every lua class must actually be one -- bingo and schedule \directlua at
    # class load, thesis loads fontspec; pdflatex cannot compile any of them.
    sys.path.insert(0, os.path.join(_repo, "Sublime", "texlib"))
    import texlib_buildspec as _bs  # noqa: E402
    check("buildspec: bingo is in LUALATEX_CLASSES",
          "bingo" in _bs.LUALATEX_CLASSES)
    check("buildspec: thesis is in LUALATEX_CLASSES",
          "thesis" in _bs.LUALATEX_CLASSES)
    check("buildspec: accessible macro carries MathML AF",
          "mathml-AF" in _bs.ACCESSIBLE_MACRO)
    check("buildspec: accessible macro carries MathML SE",
          "mathml-SE" in _bs.ACCESSIBLE_MACRO)
    # The fallback prefix differs from the attempt in exactly one thing.
    check("buildspec: AF-only fallback drops SE and nothing else",
          "mathml-SE" not in _bs.ACCESSIBLE_MACRO_AF_ONLY
          and _bs.ACCESSIBLE_MACRO_AF_ONLY
          == _bs.ACCESSIBLE_MACRO.replace(",mathml-SE", ""),
          _bs.ACCESSIBLE_MACRO_AF_ONLY)
    # Each MathML file stays in its Formula's /AF and leaves the EmbeddedFiles
    # name tree, which viewers list as the document's attachments -- SumatraPDF
    # in its bookmarks pane, one entry per distinct formula.
    check("buildspec: MathML files stay out of the attachment list",
          "viewer/pane/mathml=false" in _bs.ACCESSIBLE_MACRO
          and "viewer/pane/mathml=false" in _bs.ACCESSIBLE_MACRO_AF_ONLY)
    # The thesis templates bring their own \DocumentMetadata, which the prefix
    # never reaches, so they have to set the key themselves.
    for _tpl in (("examples", "templates", "Thesis", "thesis-template.tex"),
                 ("examples", "scenarios", "thesis", "frontmatter",
                  "template.tex")):
        with open(os.path.join(_repo, *_tpl), encoding="utf-8") as _f:
            _tpl_src = _f.read()
        check("buildspec: %s keeps MathML out of the attachment list"
              % "/".join(_tpl), "viewer/pane/mathml=false" in _tpl_src)
    # The retry fires on luamml's abort and on nothing else -- an ordinary
    # LaTeX error must stay the document's own failure.
    check("buildspec: luamml_se_aborted recognises the abort",
          _bs.luamml_se_aborted(
              "! error:  (nodes): trying to delete an attribute reference of "
              "a non attribute node"))
    check("buildspec: luamml_se_aborted ignores an ordinary error",
          not _bs.luamml_se_aborted("! Undefined control sequence.\nl.7 \\foo")
          and not _bs.luamml_se_aborted("")
          and not _bs.luamml_se_aborted(None))
    # The engine hard-wraps that message at 79 columns, and the break lands
    # mid-word wherever the "<file>:<line>: " prefix puts it -- so it MOVES with
    # the filename. These are the real wrapped forms from two documents whose
    # names differ in length; a plain substring test passes the first and fails
    # the second, which would leave the fallback dead for longer filenames.
    check("buildspec: recognises the abort wrapped after 'of a'",
          _bs.luamml_se_aborted(
              "./radicals.tex:5: error:  (nodes): trying to delete an "
              "attribute reference of a\nnon attribute node"))
    check("buildspec: recognises the abort wrapped mid-word ('refere/nce')",
          _bs.luamml_se_aborted(
              "./nth-root-mathml.tex:31: error:  (nodes): trying to delete an "
              "attribute refere\nnce of a non attribute node"))
    check("buildspec: recognises it split at EVERY position",
          all(_bs.luamml_se_aborted(
              _bs.LUAMML_SE_ABORT[:i] + "\n" + _bs.LUAMML_SE_ABORT[i:])
              for i in range(1, len(_bs.LUAMML_SE_ABORT))))

    # lastpage_unsettled: the kernel's two verdicts on its own last-page guess,
    # in the form the engine printed them (TeX Live 2026), and nothing else.
    # "Label(s) may have changed" has to stay out: a tagged pass prints it
    # whenever a recorded count moves, and the settle rule would then spend a
    # pass on documents whose PDF is already right.
    check("buildspec: lastpage_unsettled recognises the wrong-page warning",
          _bs.lastpage_unsettled(
              "LaTeX Warning: Hook 'shipout/lastpage' executed on wrong page "
              "(37 not 38).\n               Rerun to correct this.\n"))
    check("buildspec: lastpage_unsettled recognises the temporary page",
          _bs.lastpage_unsettled(
              "LaTeX Warning: Temporary extra page added at the end. Rerun to "
              "get it removed.\n"))
    check("buildspec: lastpage_unsettled ignores every other rerun request",
          not _bs.lastpage_unsettled(
              "LaTeX Warning: Label(s) may have changed. Rerun to get "
              "cross-references right.\n"
              "Package rerunfilecheck Warning: Rerun to get outlines right.\n")
          and not _bs.lastpage_unsettled("Output written on doc.pdf (6 pages).")
          and not _bs.lastpage_unsettled("")
          and not _bs.lastpage_unsettled(None))
    check("buildspec: lastpage_unsettled survives a wrap at any position",
          all(_bs.lastpage_unsettled(m[:i] + "\n" + m[i:])
              for m in (_bs.LASTPAGE_WRONG_PAGE, _bs.LASTPAGE_EXTRA_PAGE)
              for i in range(1, len(m))))

    # accessible_macro_for: a document with its OWN \DocumentMetadata (the
    # thesis template's layout) must get the marker only -- the TL2026 kernel
    # fatals on a second declaration -- while everything else keeps the full
    # injected prefix, and a commented-out declaration does not count.
    with tempfile.TemporaryDirectory() as _amd:
        _own = os.path.join(_amd, "own.tex")
        with open(_own, "w", encoding="utf-8") as f:
            f.write("\\DocumentMetadata{tagging=on}\n\\documentclass{thesis}\n")
        _plain = os.path.join(_amd, "plain.tex")
        with open(_plain, "w", encoding="utf-8") as f:
            f.write("\\documentclass{didactic}\n")
        _commented = os.path.join(_amd, "commented.tex")
        with open(_commented, "w", encoding="utf-8") as f:
            f.write("% \\DocumentMetadata{tagging=on}\n\\documentclass{pset}\n")
        check("buildspec: own \\DocumentMetadata -> marker only, no second declaration",
              _bs.accessible_macro_for(_own) == _bs.ACCESSIBLE_MARKER_ONLY)
        check("buildspec: no declaration -> full accessible prefix",
              _bs.accessible_macro_for(_plain) == _bs.ACCESSIBLE_MACRO)
        check("buildspec: commented-out declaration still gets the full prefix",
              _bs.accessible_macro_for(_commented) == _bs.ACCESSIBLE_MACRO)
        check("buildspec: unreadable path falls back to the full prefix",
              _bs.accessible_macro_for(os.path.join(_amd, "missing.tex"))
              == _bs.ACCESSIBLE_MACRO)
        check("buildspec: se=False asks for the AF-only prefix",
              _bs.accessible_macro_for(_plain, se=False)
              == _bs.ACCESSIBLE_MACRO_AF_ONLY)
        # A document with its own \DocumentMetadata picks its own MathML
        # methods, so the retry has nothing to change for it.
        check("buildspec: se=False still yields marker only for an own declaration",
              _bs.accessible_macro_for(_own, se=False)
              == _bs.ACCESSIBLE_MARKER_ONLY)

    # -----------------------------------------------------------------------
    # The example corpus is declared once, and every declared file exists.
    #
    # A manifest that lists a path which is not there fails silently in the
    # worst way: the example never runs, and a green suite reports nothing.
    # -----------------------------------------------------------------------
    sys.path.insert(0, os.path.join(_repo, "examples"))
    import manifest as _mf  # noqa: E402

    _missing = []
    for _e in _mf.EXAMPLES:
        _p = os.path.join(_repo, _e.module.replace("/", os.sep), _e.template)
        if not os.path.isfile(_p):
            _missing.append(os.path.relpath(_p, _repo))
    check("manifest: every declared example file exists", not _missing,
          "; ".join(_missing))

    check("manifest: smoke corpus is non-empty", len(_mf.modules("smoke")) > 0)
    check("manifest: showcase corpus is non-empty", len(_mf.showcase()) > 0)

    # Visual diffing only makes sense for deterministic output. autoexam and
    # quiz shuffle versions and pull random bank problems, so a pixel diff of
    # them is pure noise -- if either is ever tagged visual, that is a mistake.
    _nondet = {"Exams", "Quizzes"} & _mf.visual_modules()
    check("manifest: randomized modules are not tagged visual", not _nondet,
          str(sorted(_nondet)))

    # Every scenario area must map to a module, or its scenarios stage without
    # the class assets they need and fail for a reason that looks unrelated.
    _areas = set()
    _sc = os.path.join(_repo, "examples", "scenarios")
    if os.path.isdir(_sc):
        _areas = {d for d in os.listdir(_sc)
                  if os.path.isdir(os.path.join(_sc, d))}
    _unmapped = _areas - set(_mf.SCENARIO_AREA_MODULE)
    check("manifest: every scenario area maps to a module", not _unmapped,
          str(sorted(_unmapped)))

    # Expectations are keyed by (module, template), so two examples sharing ONE
    # module directory keep BOTH sets. Under the old module-only key the later
    # declaration REPLACED the earlier one: the earlier document's assertions
    # vanished and the survivor's tokens were checked against the earlier
    # document's PDF -- silently, in a suite that stayed green. That is what a
    # second fixture beside examples/fixtures/Notes/theorem-numbering.tex did
    # on 2026-08-31. Exercised on a synthetic pair because the real corpus is
    # (correctly) free of the collision, and a guard that only holds while the
    # hazard is absent guards nothing.
    _pair = [
        _mf.Example("examples/fixtures/Shared", "first.tex", "fixture", ("smoke",),
                    expect=["FIRSTMARK"], absent=["FIRSTLEAK"],
                    artifact=["*_first_grid.tex"], tagged={"L": 1}),
        _mf.Example("examples/fixtures/Shared", "second.tex", "fixture", ("smoke",),
                    expect=["SECONDMARK"], absent=["SECONDLEAK"],
                    artifact=["*_second_grid.tex"], tagged={"LI": 2}),
    ]
    _k1 = ("examples/fixtures/Shared", "first.tex")
    _k2 = ("examples/fixtures/Shared", "second.tex")
    _real_examples = _mf.EXAMPLES
    try:
        _mf.EXAMPLES = _pair
        _v_text = _mf.expect_text()
        _v_absent = _mf.expect_absent()
        _v_artifact = _mf.expect_artifact_nonempty()
        _v_tagged = _mf.expect_tagged()
    finally:
        _mf.EXAMPLES = _real_examples

    check("manifest: two examples in one module keep both expect sets",
          _v_text.get(_k1) == ["FIRSTMARK"] and _v_text.get(_k2) == ["SECONDMARK"],
          str(_v_text))
    check("manifest: two examples in one module keep both absent sets",
          _v_absent.get(_k1) == ["FIRSTLEAK"] and _v_absent.get(_k2) == ["SECONDLEAK"],
          str(_v_absent))
    check("manifest: two examples in one module keep both artifact sets",
          _v_artifact.get(_k1) == ["*_first_grid.tex"]
          and _v_artifact.get(_k2) == ["*_second_grid.tex"],
          str(_v_artifact))
    check("manifest: two examples in one module keep both tagged sets",
          _v_tagged.get(_k1) == {"L": 1} and _v_tagged.get(_k2) == {"LI": 2},
          str(_v_tagged))

    # The same claim against the REAL corpus, as a conservation law: every
    # declared assertion set survives into its view. This is the form that
    # keeps holding as examples are added, without anyone re-reading this test.
    _lost = [name for name, view, declared in (
        ("expect", _mf.expect_text(), [e for e in _mf.EXAMPLES if e.expect]),
        ("absent", _mf.expect_absent(), [e for e in _mf.EXAMPLES if e.absent]),
        ("artifact", _mf.expect_artifact_nonempty(),
         [e for e in _mf.EXAMPLES if e.artifact]),
        ("tagged", _mf.expect_tagged(), [e for e in _mf.EXAMPLES if e.tagged]),
    ) if len(view) != len(declared)]
    check("manifest: no declared assertion set is dropped by its view", not _lost,
          "collapsed views: " + ", ".join(_lost))

    # And the declaration self-check itself: two entries naming the SAME
    # document would still overwrite, so the manifest refuses to import.
    try:
        _mf._check_unique_documents(list(_mf.EXAMPLES) + [_mf.EXAMPLES[0]])
        _dupe_raised = False
    except ValueError:
        _dupe_raised = True
    check("manifest: a duplicated (module, template) declaration is a hard error",
          _dupe_raised)

    # -----------------------------------------------------------------------
    # The tagged-structure check behind a manifest entry's `tagged=`.
    #
    # It counts structure elements by STANDARD type, so it has to resolve the
    # LaTeX tagging code's own tag names ("item", "itembody") through their
    # namespace -- and it has to do so WITHOUT the document-level /RoleMap,
    # which is the PDF 1.7 fallback and maps Artifact down to Private. The
    # synthetic tree carries both maps, laid out the way tagpdf writes them, an
    # item whose label comes first and an item whose body does.
    # -----------------------------------------------------------------------
    if _have_pypdf:
        from pypdf.generic import (ArrayObject, DictionaryObject, NameObject,
                                   NumberObject, TextStringObject)
        sys.path.insert(0, _repo)
        import smoke_test as _st  # noqa: E402

        def _pn(s):
            return NameObject("/" + s)

        _ns_pdf2 = DictionaryObject({
            _pn("Type"): _pn("Namespace"),
            _pn("NS"): TextStringObject("http://iso.org/pdf2/ssn"),
        })
        _ns_latex = DictionaryObject({
            _pn("Type"): _pn("Namespace"),
            _pn("NS"): TextStringObject("https://www.latex-project.org/ns/dflt"),
            _pn("RoleMapNS"): DictionaryObject({
                _pn(_tag): ArrayObject([_pn(_role), _ns_pdf2])
                for _tag, _role in (("enumerate", "L"), ("item", "LI"),
                                    ("itemlabel", "Lbl"), ("itembody", "LBody"))
            }),
        })

        def _se(tag, ns, *kids):
            return DictionaryObject({
                _pn("Type"): _pn("StructElem"), _pn("S"): _pn(tag),
                _pn("NS"): ns, _pn("K"): ArrayObject(kids),
            })

        # Marked content sits among the children as a bare id or as an /MCR
        # dictionary. Neither is a structure element and neither is counted.
        _mcr = DictionaryObject({_pn("Type"): _pn("MCR"),
                                 _pn("MCID"): NumberObject(1)})
        _tw = PdfWriter()
        _tw.add_blank_page(width=72, height=72)
        _tw.root_object[_pn("StructTreeRoot")] = DictionaryObject({
            _pn("Type"): _pn("StructTreeRoot"),
            _pn("RoleMap"): DictionaryObject({_pn("Artifact"): _pn("Private"),
                                              _pn("item"): _pn("LI")}),
            _pn("K"): _se(
                "Document", _ns_pdf2,
                _se("enumerate", _ns_latex,
                    _se("item", _ns_latex,
                        _se("itemlabel", _ns_latex, NumberObject(0)),
                        _se("itembody", _ns_latex, _mcr)),
                    _se("item", _ns_latex,
                        _se("itembody", _ns_latex),
                        _se("itemlabel", _ns_latex))),
                _se("Artifact", _ns_pdf2)),
        })
        _tagged_pdf = os.path.join(tempfile.mkdtemp(prefix="texlib_tagged_"),
                                   "tagged.pdf")
        with open(_tagged_pdf, "wb") as fh:
            _tw.write(fh)
        _tw.close()

        _tk = ("examples/fixtures/Synthetic", "tagged.tex")

        def _tagged_case(expected):
            _st.EXPECT_TAGGED[_tk] = expected
            try:
                return _st.check_tagged_structure(_tk[0], _tk[1], _tagged_pdf)
            finally:
                del _st.EXPECT_TAGGED[_tk]

        _tprobs, _tskip = _tagged_case(
            {"Document": 1, "L": 1, "LI": 2, "Lbl": 2, "LBody": 2,
             "Artifact": 1, "Private": 0})
        check("tagged: tags resolve through their namespace, not the 1.7 RoleMap",
              not _tskip and len(_tprobs) == 1 and " x" not in _tprobs[0],
              str(_tprobs))
        check("tagged: an item whose body precedes its label is reported",
              _tprobs == ["tagged structure: 1 list item(s) not a label then a body"],
              str(_tprobs))
        _tprobs, _ = _tagged_case({"LI": 3})
        check("tagged: a wrong count names the type, the count and the expectation",
              len(_tprobs) == 1 and "LI x2 (expected 3)" in _tprobs[0],
              str(_tprobs))
        check("tagged: a document that declares nothing is not opened",
              _st.check_tagged_structure("examples/fixtures/Synthetic",
                                         "undeclared.tex",
                                         os.path.join(_repo, "no-such.pdf"))
              == ([], False))
    else:
        print("  SKIP  pypdf not installed -- tagged-structure tests skipped")

    # -----------------------------------------------------------------------
    # (y) Accessibility report. The accessible build writes veraPDF's
    # conformance report beside <base>_accessible.pdf. veraPDF is NOT required
    # to run these: the binary and the subprocess are both stubbed, because this
    # suite is the builder's logic harness and must stay runnable on a machine
    # with no JRE. smoke_test --accessible is what exercises the real tool.
    # -----------------------------------------------------------------------
    class _Proc:
        def __init__(self, returncode, stdout):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = b"boom"

    def _folder(d):
        """{name: contents} for the files in `d`, so a case can ask both what
        a build left there and what it wrote into it."""
        found = {}
        for name in sorted(os.listdir(d)):
            path = os.path.join(d, name)
            if os.path.isfile(path):
                with open(path, "rb") as fh:
                    found[name] = fh.read()
        return found

    # The two rows veraPDF 1.30.2 prints under "Validation information" in the
    # HTML report of one file, as it prints them. A failing copy's count is
    # read from the second.
    def _report_html(failed, passed=7963):
        return ('            <tr>\n'
                '               <td width="250"><b>Passed Checks:</b></td>\n'
                '               <td>%d</td>\n'
                '            </tr>\n'
                '            <tr>\n'
                '               <td width="250"><b>Failed Checks:</b></td>\n'
                '               <td>%d</td>\n'
                '            </tr>\n' % (passed, failed)).encode("utf-8")

    # What the report of an earlier build holds, in the cases that put one in
    # the folder before this build's copies land.
    _EARLIER = b"left by an earlier build"

    def _report_case(returncode=0, settings=None, exe="VP", stdout=b"<html/>",
                     copies=("base",), results=None, run=None, blocked=(),
                     earlier=(), stuck=False):
        """Queue one tagged PDF per variant in `copies`, then run the check and
        print its summary, with veraPDF stubbed.

        Each fake run exits `returncode` and prints `stdout`, unless `results`
        gives its variant another (exit status, output). `run`, if given, is
        called with the command first, on the thread the check runs on.
        `blocked` names reports that cannot be written. `earlier` names the
        variants whose report an earlier build left, each holding _EARLIER.
        `stuck` makes the files in the folder impossible to delete, or, as
        "once", makes the first attempt on each fail and the next succeed.
        -> ({file: contents} left in the folder, the command lines, the display)
        """
        d = tempfile.mkdtemp(prefix="texlib_a11y_")
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = "doc"
        if settings is not None:
            b.builder_settings = settings
        if stuck:
            tried, really = set(), b._force_remove

            def _held(path):
                if stuck == "once" and path in tried:
                    really(path)
                tried.add(path)

            b._force_remove = _held
        for name in blocked:
            os.makedirs(os.path.join(d, name))
        for variant in earlier:
            with open(os.path.join(
                    d, b._variant_report_name("doc", variant)), "wb") as fh:
                fh.write(_EARLIER)
        answers = {}
        for variant in copies:
            pdf = os.path.join(d, b._variant_pdf_name("doc", variant, True))
            with open(pdf, "wb") as fh:
                fh.write(b"%PDF-1.7 tagged")
            b._note_tagged_copy(variant, pdf)
            answers[pdf] = (results or {}).get(variant, (returncode, stdout))
        calls = []

        def _fake_run(cmd, **kw):
            calls.append(cmd)
            if run is not None:
                run(cmd)
            return _Proc(*answers[cmd[-1]])

        _old_find, _old_run = _tb.find_verapdf, _tb.subprocess.run
        _tb.find_verapdf = lambda: exe
        _tb.subprocess.run = _fake_run
        try:
            b._check_tagged_copies(d)
            b._display_conformance_summary()
        finally:
            _tb.find_verapdf, _tb.subprocess.run = _old_find, _old_run
        return _folder(d), calls, "".join(b._displayed)

    files, calls, disp = _report_case(0)
    check("a11y report: written beside the tagged PDF, on by default",
          "doc_accessible-report.html" in files, files)
    check("a11y report: a conforming file is reported PASSED",
          "PASSED" in disp and "FAILED" not in disp, repr(disp))
    check("a11y report: validated as PDF/UA-2",
          calls and "ua2" in calls[0], calls)
    check("a11y report: lean by default (no --success)",
          calls and "--success" not in calls[0], calls)
    check("a11y report: points at the itemized form",
          "accessible_report_full" in disp, repr(disp))
    check("a11y report: a conforming file's line gives its count and its report",
          "    doc_accessible.pdf  PASSED, 0 failed checks  "
          "-> doc_accessible-report.html\n" in disp, repr(disp))

    # The report matters MOST when it fails, so exit 1 -- veraPDF's
    # "non-conformant" status, not an error -- must still write the file.
    files, calls, disp = _report_case(1)
    check("a11y report: a NON-conforming file still gets its report",
          "doc_accessible-report.html" in files, files)
    check("a11y report: non-conformance is reported FAILED",
          "FAILED" in disp, repr(disp))
    # That fake report states no total. The verdict is the exit status alone,
    # and the line says the count is missing; it does not print a 0.
    check("a11y report: a failing report with no total is FAILED with no count",
          "FAILED, failed-check count not found" in disp
          and "0 failed" not in disp, repr(disp))

    # The count comes from the report veraPDF printed, on the same run.
    files, calls, disp = _report_case(1, stdout=_report_html(17))
    check("a11y report: the failed-check count is on the verdict line",
          "    doc_accessible.pdf  FAILED, 17 failed checks  "
          "-> doc_accessible-report.html\n" in disp, repr(disp))
    check("a11y report: the count costs no second veraPDF run",
          len(calls) == 1, calls)
    files, calls, disp = _report_case(1, stdout=_report_html(1))
    check("a11y report: one failed check is singular",
          "FAILED, 1 failed check  ->" in disp, repr(disp))
    check("a11y report: the count is read from veraPDF's own markup",
          _tb.verapdf_failed_checks(_report_html(315)) == 315)
    check("a11y report: the count is read from text as well as bytes",
          _tb.verapdf_failed_checks(_report_html(315).decode("utf-8")) == 315)
    check("a11y report: the passed-check row is not taken for the count",
          _tb.verapdf_failed_checks(_report_html(0, passed=11855)) == 0)
    check("a11y report: a report with no such row gives None, not 0",
          _tb.verapdf_failed_checks(b"<html/>") is None
          and _tb.verapdf_failed_checks(b"") is None)

    # Exit >1 is veraPDF itself failing; there is no report to write.
    files, calls, disp = _report_case(2)
    check("a11y report: a veraPDF tool error writes no report",
          "doc_accessible-report.html" not in files, files)
    check("a11y report: the tool error names its exit code",
          "exit 2" in disp, repr(disp))
    check("a11y report: a copy veraPDF could not read still has its line",
          "    doc_accessible.pdf  NOT CHECKED -- " in disp
          and "PASSED" not in disp, repr(disp))

    # Never fails the build: a launch that raises is that copy's line too.
    def _no_java(cmd):
        raise OSError("no such file")

    def _broken(cmd):
        raise ValueError("unexpected")

    files, calls, disp = _report_case(0, run=_no_java)
    check("a11y report: a launch that fails is a line, not an exception",
          "NOT CHECKED -- veraPDF did not run (no such file)" in disp
          and "doc_accessible-report.html" not in files, repr(disp))
    files, calls, disp = _report_case(0, run=_broken)
    check("a11y report: nor does any other failure inside a check raise",
          "NOT CHECKED -- the check did not finish (unexpected)" in disp,
          repr(disp))
    files, calls, disp = _report_case(
        0, blocked=("doc_accessible-report.html",))
    check("a11y report: a report that cannot be written keeps its verdict",
          "    doc_accessible.pdf  PASSED, 0 failed checks  "
          "-- could not write " in disp, repr(disp))

    files, calls, disp = _report_case(0, settings={"accessible_report_full": True})
    check("a11y report: accessible_report_full adds --success",
          calls and "--success" in calls[0], calls)
    check("a11y report: an itemized build drops the pointer to itself",
          "PASSED" in disp and "accessible_report_full" not in disp, repr(disp))

    files, calls, disp = _report_case(0, settings={"accessible_report": False})
    check("a11y report: accessible_report off writes nothing",
          "doc_accessible-report.html" not in files, files)
    check("a11y report: accessible_report off does not run veraPDF",
          not calls, calls)
    check("a11y report: accessible_report off prints no verdict",
          "PDF/UA-2" not in disp, repr(disp))

    files, calls, disp = _report_case(0, exe=None)
    check("a11y report: a missing veraPDF is a soft skip, not a failure",
          "doc_accessible-report.html" not in files and "veraPDF not found" in disp,
          repr(disp))

    # The variant fan-out (a plain Ctrl+B) copies its tagged twins out through
    # _copy_back_variant, NOT _copy_back_accessible -- which finds nothing,
    # since the variant builds write to <aux>/<variant>-a11y/ and it looks in
    # <aux>/a11y/. Without a hook there the primary workflow produced tagged
    # PDFs and no report at all. Every tagged twin is queued there. Only the
    # base was until 2026-10, on the premise that a variant has the base copy's
    # tag structure. A key's solutions are structure the base copy never has:
    # each shown {partsolution} failed five checks in a tagged key, beside a
    # base report that passed.
    def _variant_case(variant, tagged):
        d = tempfile.mkdtemp(prefix="texlib_var_")
        out = os.path.join(d, "out"); os.makedirs(out)
        with open(os.path.join(out, "doc.pdf"), "wb") as fh:
            fh.write(b"%PDF-1.7 tagged\n%%EOF\n")
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = "doc"
        b._variant_pdfs = []
        b._copy_back_variant(d, variant, tagged, out)
        return [(v, os.path.basename(p))
                for v, p in getattr(b, "_tagged_copies", [])]

    queued = _variant_case("base", True)
    check("a11y report: the fan-out's BASE tagged PDF is queued for veraPDF",
          queued == [("base", "doc_accessible.pdf")], queued)
    queued = _variant_case("base", False)
    check("a11y report: the untagged base is not queued", not queued, queued)
    for _v in sorted(_tb.VARIANT_MACROS):
        queued = _variant_case(_v, True)
        check(f"a11y report: the tagged {_v} twin is queued too",
              queued == [(_v, f"doc_{_v}_accessible.pdf")], queued)
        queued = _variant_case(_v, False)
        check(f"a11y report: the untagged {_v} copy is not queued",
              not queued, queued)

    # One build, three tagged copies, and the case this exists for: the base
    # copy conforms and both keys fail.
    _KEY = _report_html(17, passed=11855)
    _TWINS = ("doc_accessible", "doc_solutions_accessible",
              "doc_instructor_accessible")
    files, calls, disp = _report_case(
        copies=("base", "solutions", "instructor"),
        results={"solutions": (1, _KEY), "instructor": (1, _KEY)},
        settings={"build_jobs": 4})
    check("a11y report: one veraPDF run per tagged copy",
          sorted(os.path.basename(c[-1]) for c in calls)
          == sorted(t + ".pdf" for t in _TWINS), calls)
    check("a11y report: every copy's report is beside it, under its own name",
          all(t + "-report.html" in files for t in _TWINS), sorted(files))
    check("a11y report: each report holds its own copy's output",
          files.get("doc_accessible-report.html") == b"<html/>"
          and files.get("doc_solutions_accessible-report.html") == _KEY
          and files.get("doc_instructor_accessible-report.html") == _KEY,
          sorted(files))
    check("a11y report: a verdict line per copy, each with its count, in "
          "build order",
          [ln for ln in disp.splitlines() if ln.startswith("    ")] == [
              "    doc_accessible.pdf  PASSED, 0 failed checks  "
              "-> doc_accessible-report.html",
              "    doc_solutions_accessible.pdf  FAILED, 17 failed checks  "
              "-> doc_solutions_accessible-report.html",
              "    doc_instructor_accessible.pdf  FAILED, 17 failed checks  "
              "-> doc_instructor_accessible-report.html"],
          repr(disp))
    check("a11y report: the verdicts are one block under one heading",
          disp.count("TeXLib: PDF/UA-2 conformance") == 1, repr(disp))

    files, calls, disp = _report_case(
        copies=("base", "solutions", "instructor"),
        results={"solutions": (2, b"")}, settings={"build_jobs": 4})
    check("a11y report: one copy's tool error leaves the others' verdicts",
          disp.count("PASSED, 0 failed checks") == 2
          and "    doc_solutions_accessible.pdf  NOT CHECKED" in disp
          and "doc_solutions_accessible-report.html" not in files,
          repr(disp))

    files, calls, disp = _report_case(
        exe=None, copies=("base", "solutions", "instructor"))
    check("a11y report: a missing veraPDF is said once per build, not per copy",
          disp.count("veraPDF not found") == 1 and not calls, repr(disp))

    # The launches overlap, build_jobs wide: most of one is the JVM starting.
    # Each fake run waits at a barrier, which proves either case without timing
    # anything. Three runs that are in flight together all pass a barrier of
    # three; run one after another, the first waits at it alone until it
    # breaks. And with build_jobs=1 no two runs may ever meet at a barrier of
    # two.
    import threading

    def _overlap_case(jobs, parties, wait):
        gate, met, alone = threading.Barrier(parties), [], []

        def _run(cmd):
            try:
                gate.wait(timeout=wait)
                met.append(os.path.basename(cmd[-1]))
            except threading.BrokenBarrierError:
                alone.append(os.path.basename(cmd[-1]))

        _report_case(copies=("base", "solutions", "instructor"),
                     settings={"build_jobs": jobs}, run=_run)
        return met, alone

    met, alone = _overlap_case(3, parties=3, wait=30)
    check("a11y report: the copies are checked at once, build_jobs wide",
          len(met) == 3 and not alone, (met, alone))
    met, alone = _overlap_case(1, parties=2, wait=0.5)
    check("a11y report: build_jobs=1 checks them one at a time",
          not met and len(alone) == 3, (met, alone))

    _b = TexlibBuilder(); _b.tex_dir = tempfile.mkdtemp(prefix="texlib_a11y_")
    _b.base_name = "doc"; _b.builder_settings = {"accessible_report": False}
    _b._note_tagged_copy("base", os.path.join(_b.tex_dir, "doc_accessible.pdf"))
    _b._check_tagged_copies(_b.tex_dir)
    check("a11y report: the queue is emptied even when the check is off",
          _b._tagged_copies == [] and _b._conformance == [],
          (_b._tagged_copies, _b._conformance))

    # A report describes the PDF it was written for. The sweep further down
    # takes one away when a build stops producing its PDF. These cases are the
    # other half: a build REPLACES a tagged PDF and does not check the new
    # copy. Until 2026-10 the earlier build's report stayed beside the new PDF
    # in each of the three ways that happens (the switch off, veraPDF missing,
    # a tool error), and nothing in the build output said so.
    _R = "doc_accessible-report.html"
    _RS = "doc_solutions_accessible-report.html"
    _RI = "doc_instructor_accessible-report.html"
    _ONE = "a stale accessibility report (its PDF was rebuilt %s): "

    def _removal_lines(disp):
        """The lines about an earlier build's reports. The sweep's own line
        ("removed stale artifacts no longer planned") is not one of them."""
        return [ln for ln in disp.splitlines()
                if "stale accessibility report" in ln]

    # A check that writes a report, passing or failing, writes it over the
    # earlier one, and there is no removal to announce.
    files, calls, disp = _report_case(0, earlier=("base",))
    check("a11y report: a passing check replaces an earlier build's report",
          files.get(_R) == b"<html/>" and not _removal_lines(disp),
          (files, disp))
    files, calls, disp = _report_case(
        1, stdout=_report_html(17), earlier=("base",))
    check("a11y report: a failing check replaces it too",
          files.get(_R) == _report_html(17) and not _removal_lines(disp),
          (files, disp))

    # 1. The switch is off. Nothing is run, and the one line printed is the
    # removal. With no earlier report there is nothing to say.
    files, calls, disp = _report_case(
        0, settings={"accessible_report": False}, earlier=("base",))
    check("a11y report: accessible_report off removes the report of a PDF "
          "the build replaced", _R not in files and not calls, (files, calls))
    check("a11y report: accessible_report off says so in one line, and names "
          "the switch",
          disp == "TeXLib: removed " + _ONE % "with accessible_report off"
          + _R + "\n", repr(disp))
    files, calls, disp = _report_case(0, settings={"accessible_report": False})
    check("a11y report: accessible_report off with no earlier report prints "
          "nothing", disp == "", repr(disp))
    _prev = os.environ.get("TEXLIB_A11Y_REPORT")
    os.environ["TEXLIB_A11Y_REPORT"] = "0"
    try:
        files, calls, disp = _report_case(0, earlier=("base",))
    finally:
        if _prev is None:
            os.environ.pop("TEXLIB_A11Y_REPORT", None)
        else:
            os.environ["TEXLIB_A11Y_REPORT"] = _prev
    check("a11y report: TEXLIB_A11Y_REPORT=0 removes it the same way",
          _R not in files and not calls and len(_removal_lines(disp)) == 1,
          (files, calls, disp))

    # 2. veraPDF is not installed.
    files, calls, disp = _report_case(0, exe=None, earlier=("base",))
    check("a11y report: a missing veraPDF removes the earlier report",
          _R not in files, files)
    check("a11y report: a missing veraPDF names the report it removed",
          _removal_lines(disp)
          == ["TeXLib: removed " + _ONE % "without a new report" + _R]
          and disp.count("veraPDF not found") == 1, repr(disp))

    # 3. veraPDF fails: an exit above 1, a launch that raises, anything else
    # that stops a check from finishing.
    for _label, _how in (
            ("a veraPDF tool error", {"returncode": 2}),
            ("a launch that fails", {"run": _no_java}),
            ("a check that does not finish", {"run": _broken})):
        files, calls, disp = _report_case(earlier=("base",), **_how)
        check(f"a11y report: {_label} removes the earlier report",
              _R not in files, files)
        check(f"a11y report: {_label} names the report it removed, above the "
              "copy's NOT CHECKED line",
              _removal_lines(disp)
              == ["TeXLib: removed " + _ONE % "without a new report" + _R]
              and 0 <= disp.find("TeXLib: removed")
              < disp.find("    doc_accessible.pdf  NOT CHECKED"), repr(disp))

    # Several copies. Only a copy left without a report from this build loses
    # the earlier one, and one line names every report removed.
    files, calls, disp = _report_case(
        copies=("base", "solutions", "instructor"),
        earlier=("base", "solutions", "instructor"),
        results={"solutions": (2, b"")}, settings={"build_jobs": 4})
    check("a11y report: beside checked copies, the unchecked one alone loses "
          "its report",
          files.get(_R) == b"<html/>" and files.get(_RI) == b"<html/>"
          and _RS not in files, sorted(files))
    check("a11y report: and it alone is named",
          _removal_lines(disp)
          == ["TeXLib: removed " + _ONE % "without a new report" + _RS],
          repr(disp))
    files, calls, disp = _report_case(
        exe=None, copies=("base", "solutions", "instructor"),
        earlier=("base", "solutions", "instructor"))
    check("a11y report: with veraPDF missing, every rebuilt copy loses its "
          "report", not [n for n in files if n.endswith("-report.html")],
          sorted(files))
    check("a11y report: the removals are one line, in build order",
          _removal_lines(disp) == [
              "TeXLib: removed stale accessibility reports (their PDFs were "
              "rebuilt without a new report): " + ", ".join((_R, _RS, _RI))]
          and disp.count("veraPDF not found") == 1, repr(disp))

    # The report of a PDF this build did not copy out still describes the file
    # beside it, and is not this check's to touch.
    files, calls, disp = _report_case(
        exe=None, copies=("base",), earlier=("base", "solutions"))
    check("a11y report: the report of a PDF the build did not replace is "
          "left alone",
          _R not in files and files.get(_RS) == _EARLIER
          and _RS not in disp, (sorted(files), disp))

    # A report that cannot be deleted is still stale, and the build says that
    # instead. A check that then writes over it has nothing to say.
    files, calls, disp = _report_case(2, earlier=("base",), stuck=True)
    check("a11y report: a report that cannot be removed is reported as stale",
          files.get(_R) == _EARLIER and _removal_lines(disp)
          == ["TeXLib: could not remove " + _ONE % "without a new report" + _R],
          (files, disp))
    files, calls, disp = _report_case(0, earlier=("base",), stuck=True)
    check("a11y report: a check that writes over such a report says nothing "
          "of it", files.get(_R) == b"<html/>" and not _removal_lines(disp),
          (files, disp))
    # A file held for a moment at the copy (a sync client, a scanner) may be
    # free by the time the check ends, so the removal is tried again there.
    files, calls, disp = _report_case(2, earlier=("base",), stuck="once")
    check("a11y report: a report that could not be removed at the copy is "
          "tried again after the check",
          _R not in files and _removal_lines(disp)
          == ["TeXLib: removed " + _ONE % "without a new report" + _R],
          (files, disp))

    # The list of earlier reports is this build's, like the queue.
    _b = TexlibBuilder(); _b.tex_dir = tempfile.mkdtemp(prefix="texlib_a11y_")
    _b.base_name = "doc"; _b.builder_settings = {"accessible_report": False}
    with open(os.path.join(_b.tex_dir, _R), "wb") as _fh:
        _fh.write(_EARLIER)
    _b._note_tagged_copy("base", os.path.join(_b.tex_dir, "doc_accessible.pdf"))
    _noted = list(getattr(_b, "_earlier_reports", ()))
    _b._check_tagged_copies(_b.tex_dir)
    check("a11y report: the earlier reports are noted at the copy and "
          "forgotten once they are reported",
          _noted == [_R] and getattr(_b, "_earlier_reports", None) == [],
          (_noted, getattr(_b, "_earlier_reports", None)))

    # A folder that has the report's name is not a report. It is still there
    # when the check writes (the write fails on it), and no removal is claimed.
    files, calls, disp = _report_case(0, blocked=(_R,))
    check("a11y report: a folder under the report's name is not removed or "
          "mentioned",
          "-- could not write " in disp and not _removal_lines(disp),
          repr(disp))

    # A copy can be checked and still end with no report: veraPDF gave its
    # verdict and the file could not be written. The earlier report is gone
    # all the same, and the line about it must not call that copy unchecked.
    def _in_the_way(cmd):
        os.makedirs(os.path.join(os.path.dirname(cmd[-1]), _R))

    files, calls, disp = _report_case(0, earlier=("base",), run=_in_the_way)
    check("a11y report: a checked copy whose report could not be written is "
          "not called unchecked",
          "    doc_accessible.pdf  PASSED, 0 failed checks  "
          "-- could not write " in disp
          and _removal_lines(disp)
          == ["TeXLib: removed " + _ONE % "without a new report" + _R]
          and "not checked" not in disp.lower(), repr(disp))

    # The report goes when its PDF is replaced, at the copy, and not when the
    # check runs: a serial build that is cancelled after the copy never
    # reaches the check, and must not leave the report either. Nothing is
    # printed at the copy, since the check usually writes the next report.
    def _copied_case(variant, tagged, produced=True):
        d = tempfile.mkdtemp(prefix="texlib_var_")
        out = os.path.join(d, "out"); os.makedirs(out)
        if produced:
            with open(os.path.join(out, "doc.pdf"), "wb") as fh:
                fh.write(b"%PDF-1.7 rebuilt\n%%EOF\n")
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = "doc"
        b._variant_pdfs = []
        for name in (b._variant_pdf_name("doc", variant, True),
                     b._variant_report_name("doc", variant)):
            with open(os.path.join(d, name), "wb") as fh:
                fh.write(_EARLIER)
        b._copy_back_variant(d, variant, tagged, out)
        return _folder(d), b._displayed

    for _v in ("base", "solutions"):
        _pdf = TexlibBuilder._variant_pdf_name("doc", _v, True)
        _rep = TexlibBuilder._variant_report_name("doc", _v)
        files, disp = _copied_case(_v, True)
        check(f"a11y report: copying the tagged {_v} PDF out removes its "
              "earlier report at once",
              files.get(_pdf) == b"%PDF-1.7 rebuilt\n%%EOF\n" and _rep not in files
              and disp == "", (sorted(files), disp))
        files, disp = _copied_case(_v, False)
        check(f"a11y report: copying the untagged {_v} PDF out leaves the "
              "tagged pair alone",
              files.get(_pdf) == _EARLIER and files.get(_rep) == _EARLIER,
              sorted(files))
        files, disp = _copied_case(_v, True, produced=False)
        check(f"a11y report: a tagged {_v} build that produced no PDF keeps "
              "the earlier pair",
              files.get(_pdf) == _EARLIER and files.get(_rep) == _EARLIER,
              sorted(files))

    # The stale sweep. A report is evidence about one PDF, so it goes when a
    # build stops producing that PDF, whichever copy it is. Only names the
    # variant scheme owns are touched.
    def _sweep_case(built, present):
        d = tempfile.mkdtemp(prefix="texlib_sweep_")
        for name in present:
            with open(os.path.join(d, name), "wb") as fh:
                fh.write(b"x")
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = "doc"
        b._variants_built = built
        b._sweep_stale_variants(d)
        return sorted(os.listdir(d)), "".join(b._displayed)

    # The rubrics came out of the document: the instructor copies are no
    # longer planned, and their report goes with them.
    left, disp = _sweep_case(
        [("base", False), ("base", True),
         ("solutions", False), ("solutions", True)],
        ["doc.pdf", "doc_accessible.pdf", "doc_accessible-report.html",
         "doc_solutions.pdf", "doc_solutions_accessible.pdf",
         "doc_solutions_accessible-report.html",
         "doc_instructor.pdf", "doc_instructor_accessible.pdf",
         "doc_instructor_accessible-report.html"])
    check("sweep: a twin that is no longer built loses its report with its PDF",
          not [n for n in left if "instructor" in n], left)
    check("sweep: the reports of the twins that were built stay",
          "doc_accessible-report.html" in left
          and "doc_solutions_accessible-report.html" in left, left)
    check("sweep: the removed report is named in the build output",
          "doc_instructor_accessible-report.html" in disp, repr(disp))

    # tagged_twins off: no tagged PDF is produced, so none keeps its report.
    left, disp = _sweep_case(
        [("base", False), ("solutions", False)],
        ["doc.pdf", "doc_solutions.pdf", "doc_accessible.pdf",
         "doc_accessible-report.html", "doc_solutions_accessible.pdf",
         "doc_solutions_accessible-report.html"])
    check("sweep: with no tagged twin built, every report goes",
          left == ["doc.pdf", "doc_solutions.pdf"], left)

    # A report whose PDF was deleted by hand is stale all the same, and a
    # different document that shares the prefix is not this build's to touch.
    left, disp = _sweep_case(
        [("base", False), ("base", True)],
        ["doc.pdf", "doc_accessible.pdf", "doc_accessible-report.html",
         "doc_solutions_accessible-report.html",
         "doc_review_accessible.pdf", "doc_review_accessible-report.html"])
    check("sweep: a report outlives no PDF, even one already deleted",
          "doc_solutions_accessible-report.html" not in left, left)
    check("sweep: another document's report is left alone",
          "doc_review_accessible.pdf" in left
          and "doc_review_accessible-report.html" in left
          and "doc_accessible-report.html" in left, left)

    # A single-compile build planned no set, and is no evidence about any twin.
    left, disp = _sweep_case(
        None, ["doc.pdf", "doc_solutions_accessible.pdf",
               "doc_solutions_accessible-report.html"])
    check("sweep: a build that planned no variant set removes nothing",
          len(left) == 3, left)

    # End to end through commands(), with stand-in engines that leave a PDF
    # wherever a pass was told to write: the serial base twin, the parallel
    # lanes, and the accessible pair's a11y/ directory. A whole PDF: a lane's
    # copy-back skips one with no %%EOF trailer as crash debris.
    _TYPESET = b"%PDF-1.7\n%%EOF\n"

    def _built_case(options, parallel=True, settings=None, seed=(),
                    results=None, exe="VP", cancel=None):
        """`cancel`, if given, is asked before each command after the first,
        with the folder; once it says yes the build is abandoned there, as a
        host does when it is cancelled: commands() is not resumed."""
        os.environ["TEXLIB_NO_FORMAT_CACHE"] = "1"
        tmp = tempfile.mkdtemp(prefix="texlib_twins_")
        for name, text in (("doc.tex", PSET), ("doc.buildmeta", FULL_META)):
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(text)
        for name in seed:
            with open(os.path.join(tmp, name), "wb") as fh:
                fh.write(_EARLIER)
        b = TexlibBuilder()
        b.tex_root = os.path.join(tmp, "doc.tex")
        b.tex_name, b.base_name, b.tex_dir = "doc.tex", "doc", tmp
        b.engine, b.out = "pdflatex", ""
        b.options = list(options)
        b.builder_settings = dict({"build_jobs": 4}, **(settings or {}))

        def _typeset(cmd):
            out_dir = tmp
            for arg in cmd:
                if str(arg).startswith("-output-directory="):
                    out_dir = str(arg).split("=", 1)[1]
            with open(os.path.join(out_dir, "doc.pdf"), "wb") as fh:
                fh.write(_TYPESET)

        if parallel:
            b.run_parallel = lambda lanes, n: [
                _typeset(cmd) for _l, cmds, _a in lanes for cmd in cmds]
        calls = []
        _old_find, _old_run = _tb.find_verapdf, _tb.subprocess.run

        def _fake_run(cmd, **kw):
            if not cmd or cmd[0] != "VP":
                return _old_run(cmd, **kw)
            calls.append(os.path.basename(cmd[-1]))
            return _Proc(*(results or {}).get(calls[-1], (0, b"<html/>")))

        _tb.find_verapdf = lambda: exe
        _tb.subprocess.run = _fake_run
        try:
            gen = b.commands()
            try:
                cmd, _msg = next(gen)
                while True:
                    _typeset(cmd)
                    cmd, _msg = gen.send(0)
                    if cancel is not None and cancel(tmp):
                        gen.close()
                        break
            except StopIteration:
                pass
        finally:
            _tb.find_verapdf, _tb.subprocess.run = _old_find, _old_run
        return _folder(tmp), calls, "".join(b._displayed)

    _ALL = ["doc_accessible.pdf", "doc_student_accessible.pdf",
            "doc_solutions_accessible.pdf", "doc_instructor_accessible.pdf"]
    _FAILS = {"doc_solutions_accessible.pdf": (1, _KEY),
              "doc_instructor_accessible.pdf": (1, _KEY)}
    for _host, _par in (("parallel host", True), ("serial host", False)):
        files, calls, disp = _built_case(
            ["--texlib-mode=default"], parallel=_par, results=_FAILS)
        check(f"fan-out ({_host}): veraPDF reads every tagged twin once",
              sorted(calls) == sorted(_ALL), calls)
        check(f"fan-out ({_host}): every tagged twin has its report",
              all(n[:-4] + "-report.html" in files for n in _ALL),
              sorted(files))
        check(f"fan-out ({_host}): the summary has a verdict line per twin",
              [ln.split("  ")[2:4] for ln in disp.splitlines()
               if "_accessible.pdf  " in ln and ", " in ln] == [
                  ["doc_accessible.pdf", "PASSED, 0 failed checks"],
                  ["doc_student_accessible.pdf", "PASSED, 0 failed checks"],
                  ["doc_solutions_accessible.pdf", "FAILED, 17 failed checks"],
                  ["doc_instructor_accessible.pdf", "FAILED, 17 failed checks"]],
              repr(disp[-900:]))
        check(f"fan-out ({_host}): the verdicts close the build summary",
              0 <= disp.find("TeXLib: build finished")
              < disp.find("TeXLib: variants produced")
              < disp.find("TeXLib: PDF/UA-2 conformance"), repr(disp[-900:]))

    files, calls, disp = _built_case(["--texlib-mode=accessible"])
    check("accessible pair: its one tagged PDF is read and reported",
          calls == ["doc_accessible.pdf"]
          and "doc_accessible-report.html" in files
          and "    doc_accessible.pdf  PASSED, 0 failed checks  "
              "-> doc_accessible-report.html" in disp,
          (calls, sorted(files), disp[-400:]))

    # tagged_twins off, over a folder an earlier full build left: the tagged
    # PDFs are swept, and so is every report that described one.
    files, calls, disp = _built_case(
        ["--texlib-mode=default"], settings={"tagged_twins": False},
        seed=[n for n in _ALL] + [n[:-4] + "-report.html" for n in _ALL])
    check("fan-out, tagged_twins off: veraPDF is not run",
          not calls and "PDF/UA-2 conformance" not in disp, (calls, disp[-400:]))
    check("fan-out, tagged_twins off: no tagged PDF and no report is left",
          not [n for n in files if "_accessible" in n], sorted(files))
    check("fan-out, tagged_twins off: the sweep's line is the only one about "
          "those reports",
          not _removal_lines(disp)
          and "removed stale artifacts no longer planned" in disp,
          repr(disp[-600:]))

    # The same folder, rebuilt by a build that cannot check what it writes.
    # Every tagged twin is replaced, so no earlier report may stay, and one
    # line names the four removed, in the order the twins were built.
    _REPORTS = [n[:-4] + "-report.html" for n in _ALL]
    for _host, _par in (("parallel host", True), ("serial host", False)):
        for _why, _kw, _said in (
                ("accessible_report off",
                 {"settings": {"accessible_report": False}},
                 "with accessible_report off"),
                ("veraPDF missing", {"exe": None}, "without a new report")):
            files, calls, disp = _built_case(
                ["--texlib-mode=default"], parallel=_par,
                seed=_ALL + _REPORTS, **_kw)
            check(f"fan-out ({_host}), {_why}: every twin is rebuilt and none "
                  "keeps the earlier report",
                  all(files.get(n) == _TYPESET for n in _ALL)
                  and not [n for n in files if n.endswith("-report.html")]
                  and not calls, (sorted(files), calls))
            check(f"fan-out ({_host}), {_why}: one line names the four "
                  "reports removed",
                  _removal_lines(disp) == [
                      "TeXLib: removed stale accessibility reports (their "
                      "PDFs were rebuilt " + _said + "): "
                      + ", ".join(_REPORTS)], repr(disp[-900:]))

    # One twin veraPDF could not read, beside three it could.
    files, calls, disp = _built_case(
        ["--texlib-mode=default"], seed=_ALL + _REPORTS,
        results={"doc_solutions_accessible.pdf": (2, b"")})
    check("fan-out, one tool error: that twin alone has no report, and the "
          "other three are this build's",
          [n for n in _REPORTS if n not in files]
          == ["doc_solutions_accessible-report.html"]
          and [files.get(n) for n in _REPORTS if n in files]
          == [b"<html/>"] * 3, sorted(files))
    check("fan-out, one tool error: its removed report is named, and its "
          "line in the summary says NOT CHECKED",
          _removal_lines(disp) == [
              "TeXLib: removed a stale accessibility report (its PDF was "
              "rebuilt without a new report): doc_solutions_accessible-report.html"]
          and "    doc_solutions_accessible.pdf  NOT CHECKED -- " in disp,
          repr(disp[-900:]))

    files, calls, disp = _built_case(
        ["--texlib-mode=accessible"], settings={"accessible_report": False},
        seed=["doc_accessible.pdf", "doc_accessible-report.html"])
    check("accessible pair, accessible_report off: the rebuilt PDF keeps no "
          "earlier report, and the build says so",
          files.get("doc_accessible.pdf") == _TYPESET
          and "doc_accessible-report.html" not in files and not calls
          and _removal_lines(disp) == [
              "TeXLib: removed a stale accessibility report (its PDF was "
              "rebuilt with accessible_report off): "
              "doc_accessible-report.html"], (sorted(files), disp[-400:]))

    # A serial build cancelled once the base twin has been copied out, before
    # any check. That twin is new and has no report. The twins the build never
    # reached are the earlier build's, and so are their reports.
    def _base_twin_rebuilt(tmp):
        with open(os.path.join(tmp, "doc_accessible.pdf"), "rb") as fh:
            return fh.read() != _EARLIER

    files, calls, disp = _built_case(
        ["--texlib-mode=default"], parallel=False, seed=_ALL + _REPORTS,
        cancel=_base_twin_rebuilt)
    check("fan-out (serial host), cancelled after the base twin: its earlier "
          "report is gone with no check run",
          files.get("doc_accessible.pdf") == _TYPESET
          and "doc_accessible-report.html" not in files and not calls,
          (sorted(files), calls))
    check("fan-out (serial host), cancelled after the base twin: the twins "
          "not yet rebuilt keep their reports",
          all(files.get(n) == _EARLIER for n in _ALL[1:] + _REPORTS[1:]),
          sorted(files))

    # A single compile writes no tagged PDF, so a tagged pair in the folder is
    # still a PDF and the report that describes it.
    files, calls, disp = _built_case(
        ["--texlib-mode=base"],
        seed=["doc_accessible.pdf", "doc_accessible-report.html"])
    check("single compile: a tagged pair it did not rebuild is left as it was",
          files.get("doc_accessible.pdf") == _EARLIER
          and files.get("doc_accessible-report.html") == _EARLIER
          and not calls and not _removal_lines(disp),
          (sorted(files), calls, disp[-400:]))

    # The finder must not regress to shutil.which: veraPDF's installer does not
    # put it on PATH, which is what made local conformance checks soft-skip.
    import texlib_buildspec as _bs
    check("a11y report: finder probes install roots, not just PATH",
          any("verapdf" in p for p in _bs._verapdf_candidates()))
    check("a11y report: report name pairs with the tagged PDF",
          _bs.VERAPDF_REPORT_SUFFIX.startswith("_accessible"),
          _bs.VERAPDF_REPORT_SUFFIX)

    # ====================================================================== #
    # Inline-key fit. texlib_keyfit.lua warns when a solution is taller than
    # its answer space; the build reads those warnings back out of each lane's
    # final log and gives them a block of the summary. The log text below is
    # the Lua's wording, continuation lines and all: the detail the summary
    # needs is on the lines a host's warning list never kept.
    # ====================================================================== #
    print("\n-- inline-key fit summary --")
    P = "(texlib-solutions)                "
    KEYFIT_LOG = "\n".join([
        "[1] (./bank.tex)",
        "Package texlib-solutions Warning: Page 2 (version B): 2 solutions are too tall.",
        P + "15b: 23pt too tall; what follows moved 23pt",
        P + "16: 4pt too tall; nothing after it moved",
        P + "The key no longer matches the student copy.",
        P + "Fix: more stretch (\\problem[pts][stretch]),",
        P + "a bigger \\workbox, or a shorter solution.",
        "",
        "LaTeX Warning: Reference `x' undefined on input line 5.",
        "[2] [3]",
        "Package texlib-solutions Warning: Page 4 cannot hold its solutions:",
        P + "they need 40.5pt more room than it has;",
        P + "the key continues on an added page.",
        P + "7a: 30pt too tall",
        "",
        "[4]",
    ])
    notices = _bs.keyfit_notices(KEYFIT_LOG)
    check("keyfit: one notice per warning, the unrelated warning ignored",
          len(notices) == 2, notices)
    if len(notices) == 2:
        made, added = notices
        check("keyfit: a page that made room -- page, version, each solution",
              made["page"] == 2 and made["version"] == "B"
              and not made["added"]
              and made["solutions"] == [
                  ("15b", 23, "what follows moved 23pt"),
                  ("16", 4, "nothing after it moved")], made)
        check("keyfit: a page that could not -- how short, and its solutions",
              added["page"] == 4 and added["version"] is None
              and added["added"] and added["short"] == "40.5"
              and added["solutions"] == [("7a", 30, "")], added)
        check("keyfit: the summary line names the problem and the move",
              _bs.keyfit_notice_text(made)
              == "version B, page 2: problem 15b is 23pt too tall (what "
                 "follows moved 23pt); problem 16 is 4pt too tall (nothing "
                 "after it moved)", _bs.keyfit_notice_text(made))
        check("keyfit: the summary line says the key has a page more",
              _bs.keyfit_notice_text(added)
              == "page 4 cannot hold its solutions (40.5pt short); the key "
                 "continues on an added page. Too tall: 7a (30pt)",
              _bs.keyfit_notice_text(added))
    # An instructor's copy whose grading notes did not fit: every answer does,
    # and no other copy is touched, so it is not a solution that is too tall.
    n = _bs.keyfit_notices("\n".join([
        "Package texlib-solutions Warning: Page 4 (version A): room for grading "
        "notes.",
        P + "9: 192pt over; nothing follows it",
        P + "Only the instructor's copy is affected.", ""]))
    check("keyfit: room made for grading notes is a notice of its own",
          len(n) == 1 and n[0]["notes"] and not n[0]["added"]
          and n[0]["solutions"] == [("9", 192, "nothing follows it")], n)
    if n:
        check("keyfit: its summary line blames the notes, not the solution",
              _bs.keyfit_notice_text(n[0])
              == "version A, page 4: room made for the grading notes of "
                 "problem 9, 192pt more than its blank (nothing follows it)",
              _bs.keyfit_notice_text(n[0]))
    # LuaTeX wrapped lines of these notices at 80 columns, not 79, in Math
    # 182's Exam 3, and the summary said nothing about a page the log named.
    n = _bs.keyfit_notices("\n".join([
        "Package texlib-solutions Warning: Page 4 (version A1234): room for "
        "grading notes", ".",
        P + "9: 192pt over; and a long effect clause, nothi", "ng follows it",
        P + "Only the instructor's copy is affected.", "",
        "x" * 79, "", "y"]))
    check("keyfit: a notice wrapped at 80 columns is read whole",
          len(n) == 1 and n[0]["notes"]
          and n[0]["solutions"] == [
              ("9", 192, "and a long effect clause, nothing follows it")], n)
    check("keyfit: a clean log has nothing to say",
          _bs.keyfit_notices("[1] [2]\nLaTeX Warning: x\n") == [])
    # The engine wraps a log line at 79 columns. A label long enough to push a
    # solution line past that must still be read whole.
    long_line = P + "Problem12-extra-long-label: 9pt too tall; what follows moved 9pt"
    wrapped = (long_line[:79] + "\n" + long_line[79:])
    n = _bs.keyfit_notices(
        "Package texlib-solutions Warning: Page 1: a solution is too tall.\n"
        + wrapped + "\n")
    check("keyfit: a solution line the engine wrapped is read whole",
          n and n[0]["solutions"] == [
              ("Problem12-extra-long-label", 9, "what follows moved 9pt")], n)

    def _keyfit_variant(variant, tagged, log):
        d = tempfile.mkdtemp(prefix="texlib_kf_")
        out = os.path.join(d, "out"); os.makedirs(out)
        # A finished lane: a whole PDF, and a log that says it wrote one.
        with open(os.path.join(out, "doc.pdf"), "wb") as fh:
            fh.write(b"%PDF-1.7\n%%EOF\n")
        with open(os.path.join(out, "doc.log"), "w", encoding="utf-8") as fh:
            fh.write(log + "\nOutput written on doc.pdf (2 pages, 1234 bytes).\n")
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = "doc"
        b._variant_pdfs = []; b._keyfit = []
        b._write_accessible_report = lambda td, p: None
        b._copy_back_variant(d, variant, tagged, out)
        return b

    b = _keyfit_variant("solutions", False, KEYFIT_LOG)
    check("keyfit: a key lane's log is read when its PDF is copied out",
          [pdf for pdf, _n in b._keyfit] == ["doc_solutions.pdf"] * 2,
          b._keyfit)
    check("keyfit: a tagged twin's is not -- it is the same key again",
          _keyfit_variant("solutions", True, KEYFIT_LOG)._keyfit == [])

    b._keyfit += [("doc_instructor.pdf", n) for n in notices]
    b._displayed = ""
    b._display_keyfit_summary()
    check("keyfit: one summary row per page, naming every PDF it is in",
          len(b.keyfit_summary) == 2 and b.keyfit_summary[0].startswith(
              "doc_solutions.pdf, doc_instructor.pdf  version B, page 2: "),
          b.keyfit_summary)
    check("keyfit: the block has a header and says how to fix it",
          b._displayed.startswith(
              "TeXLib: inline keys that do not match the student copy:\n"
              "    doc_solutions.pdf, doc_instructor.pdf  ")
          and "\\workbox" in b._displayed
          and "\\problem[pts][stretch]" in b._displayed, b._displayed)
    clean = _keyfit_variant("solutions", False, "[1] [2]\n")
    clean._displayed = ""
    clean._display_keyfit_summary()
    check("keyfit: a key whose solutions fit prints nothing extra",
          clean._displayed == "" and clean.keyfit_summary == [],
          clean._displayed)

    # ---- The key's page count against the student copy's. A multiple-choice
    # row that outgrows its page pushes a problem onto the next one, and no
    # solution is taller than its blank then, so the notices above say nothing:
    # Math 182's Exam 1, version B, had a 13-page key for a 12-page paper.
    def _written(pages, extra=""):
        return (extra + "\nOutput written on doc.pdf (%d page%s, 1234 bytes).\n"
                % (pages, "" if pages == 1 else "s"))

    check("pages: the log's page count", _bs.log_page_count(_written(37)) == 37
          and _bs.log_page_count(_written(1)) == 1
          and _bs.log_page_count("[1] no output") is None)
    far = "Output written on " + "d/" * 40 + "doc.pdf (12 pages, 99 bytes)."
    check("pages: read across the engine's 79-column wrap",
          _bs.log_page_count("x\n" + far[:79] + "\n" + far[79:] + "\n") == 12)

    def _keyfit_pages(base, lanes, layout="inline"):
        """base: (pages, vmap text or None); lanes: variant -> (pages, vmap,
        extra log text). Runs the same three calls a fan-out build makes."""
        d = tempfile.mkdtemp(prefix="texlib_kp_")
        aux = os.path.join(d, "aux")
        b = TexlibBuilder(); b.tex_dir = d; b.base_name = "doc"
        b._variant_pdfs = []; b._keyfit = []; b._displayed = ""
        b._aux_target = aux
        # Slicing needs pypdf and a real PDF; the count must not.
        b._run_pdfpost = lambda *a, **k: ([], [])

        def lane(out, pages, vmap, extra, kind):
            os.makedirs(out)
            with open(os.path.join(out, "doc.pdf"), "wb") as fh:
                fh.write(b"%PDF-1.7\n%%EOF\n")
            for ext, text in (
                    (".log", _written(pages, extra)), (".vmap", vmap),
                    (".buildmeta", "variants=solutions,instructor\n"
                     + (f"key-layout={layout}\ncopy={kind}\n" if layout else ""))):
                if text is not None:
                    with open(os.path.join(out, "doc" + ext), "w",
                              encoding="utf-8") as fh:
                        fh.write(text)

        lane(aux, base[0], base[1], "", "student")
        for variant, (pages, vmap, extra) in lanes.items():
            out = os.path.join(aux, "variants", variant)
            lane(out, pages, vmap, extra,
                 "student" if variant == "handout" else "key")
            b._copy_back_variant(d, variant, False, out)
        b._note_copy_pages("doc.pdf", aux)
        b._display_keyfit_summary()
        return b

    STU = "A|stu|1\nB|stu|14\nC|stu|26\n"
    SOL = "A|sol|1\nB|sol|14\nC|sol|27\n"
    b = _keyfit_pages((37, STU), {"solutions": (38, SOL, ""),
                                  "instructor": (38, SOL, "")})
    check("pages: a version whose key has a page more is named, with both counts",
          b.keyfit_summary == [
              "doc_solutions.pdf, doc_instructor.pdf  version B has 13 pages; "
              "the student copy has 12"], b.keyfit_summary)
    check("pages: ... in the block the hosts repeat",
          b._displayed.endswith(b.keyfit_summary[0] + "\n  "
                                + _tb.KEYFIT_ADVICE + "\n")
          if b.keyfit_summary else False, b._displayed)
    b = _keyfit_pages((37, STU), {"solutions": (37, STU.replace("stu", "sol"), "")})
    check("pages: equal counts say nothing",
          b.keyfit_summary == [] and b._displayed == "", b._displayed)
    b = _keyfit_pages((2, None), {"solutions": (3, None, "")})
    check("pages: a document of one version, which writes no .vmap",
          b.keyfit_summary == [
              "doc_solutions.pdf  has 3 pages; the student copy has 2"],
          b.keyfit_summary)
    b = _keyfit_pages((12, None), {"solutions": (13, None, "\n".join([
        "Package texlib-solutions Warning: Page 4 cannot hold its solutions:",
        P + "they need 40.5pt more room than it has;",
        P + "the key continues on an added page.",
        P + "7a: 30pt too tall", ""]))})
    check("pages: a page the fit pass added is not reported twice",
          len(b.keyfit_summary) == 1
          and "continues on an added page" in b.keyfit_summary[0],
          b.keyfit_summary)
    b = _keyfit_pages((37, STU), {"instructor": (
        40, "A|sol|1\nB|sol|15\nC|sol|28\n",
        "".join(f"TeXLib: instructor-only page (version {v})\n" for v in "ABC"))})
    check(r"pages: a \scorepage* page is the instructor's own",
          b.keyfit_summary == [], b.keyfit_summary)
    b = _keyfit_pages((12, None), {"instructor": (
        14, None, "TeXLib: instructor-only page\n")})
    check("pages: ... and is counted apart when another page is over",
          b.keyfit_summary == [
              "doc_instructor.pdf  has 14 pages (1 of them a score page); "
              "the student copy has 12"], b.keyfit_summary)
    b = _keyfit_pages((12, None), {"solutions": (9, None, "")}, layout="compact")
    check("pages: a compact key has a layout of its own",
          b.keyfit_summary == [], b.keyfit_summary)
    b = _keyfit_pages((12, None), {"solutions": (13, None, "")}, layout="")
    check("pages: a sidecar that does not say is not compared",
          b.keyfit_summary == [], b.keyfit_summary)
    b = _keyfit_pages((12, None), {"handout": (2, None, ""),
                                   "solutions": (12, None, "")})
    check("pages: the student copy is the base PDF, not a variant without a key",
          b.keyfit_summary == [], b.keyfit_summary)
    # \solutions in the source: one compile holds both copies of each version.
    b = _keyfit_pages((25, "A|stu|1\nA|sol|13\n"), {})
    check("pages: a dual build is compared with itself",
          b.keyfit_summary == [
              "doc.pdf  version A has 13 pages; the student copy has 12"],
          b.keyfit_summary)

    # A build of one key (no fan-out) reads the base compile's own log, at the
    # end of _postprocess, after the rest of the summary.
    _cmds, disp, _tmp = drive_builder(
        "\\documentclass{autoexam}\\begin{document}x\\end{document}",
        options=["--texlib-mode=solutions"], engine="lualatex",
        steps=[{"write": {"doc.log": KEYFIT_LOG, "doc.pdf": "%PDF"}}])
    tail = disp[disp.find("TeXLib: build finished"):]
    check("keyfit: a single key build ends its summary with the block",
          "TeXLib: inline keys that do not match the student copy:\n"
          "    doc.pdf  version B, page 2: problem 15b" in tail
          and _LAST_BUILDER[0].keyfit_summary, disp[-600:])

    # ====================================================================== #
    # Poppler lookup.
    #
    # A content suite that finds no poppler pdftotext soft-skips with exit 0,
    # so a lookup that misses an installed one fails nothing. Two ways it has
    # missed: Git Bash puts Git's xpdf pdftotext ahead of TeX Live's on PATH,
    # and the fallback path named TeX Live 2025 on a machine that has 2026.
    # ====================================================================== #
    print("\n-- poppler lookup --")
    _ptmp = tempfile.mkdtemp(prefix="texlib_poppler_")
    _sfx = ".exe" if os.name == "nt" else ""

    def _tool(*parts):
        p = os.path.join(_ptmp, *parts) + _sfx
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()
        return p

    _xpdf = _tool("git", "pdftotext")
    _engine = _tool("tl", "bin", "lualatex")
    _beside = _tool("tl", "bin", "pdftotext")
    _y2025 = _tool("texlive", "2025", "bin", "windows", "pdftotext")
    _y2026 = _tool("texlive", "2026", "bin", "windows", "pdftotext")
    _globs = [os.path.join(_ptmp, "texlive", "*", "bin", "windows")]

    def _find(on_path, globs=(), poppler=lambda p: p != _xpdf):
        _old = (_bs.shutil.which, _bs._texlive_bin_globs, _bs._is_poppler)
        _bs.shutil.which = lambda name, *a, **k: on_path.get(name)
        _bs._texlive_bin_globs = lambda: list(globs)
        _bs._is_poppler = poppler
        try:
            return _bs.find_poppler("pdftotext")
        finally:
            _bs.shutil.which, _bs._texlive_bin_globs, _bs._is_poppler = _old

    check("poppler: an xpdf pdftotext first on PATH loses to the one beside "
          "the engine",
          _find({"pdftotext": _xpdf, "lualatex": _engine}) == _beside)
    check("poppler: a poppler pdftotext on PATH still wins",
          _find({"pdftotext": _beside, "lualatex": _engine}, _globs) == _beside)
    check("poppler: with nothing on PATH the newest TeX Live year is taken",
          _find({}, _globs) == _y2026)
    os.remove(_y2026)
    check("poppler: an older year is found when it is the only one",
          _find({}, _globs) == _y2025)
    check("poppler: no candidate with a poppler banner means None",
          _find({"pdftotext": _xpdf}, _globs, poppler=lambda p: False) is None)
    check("poppler: a candidate that does not exist is never probed",
          _find({"lualatex": os.path.join(_ptmp, "gone", "lualatex" + _sfx)})
          is None)
    shutil.rmtree(_ptmp, ignore_errors=True)

    # The pinned year lived in six private copies of this lookup. A pattern
    # with the year spelled out matches no line of this file, so the check
    # cannot trip on its own source.
    _pinned_re = re.compile(r"texlive[\\/]+20\d\d[\\/]+bin", re.I)
    _pinned, _scanned = [], set()
    for _dirpath, _dirnames, _filenames in os.walk(_repo):
        # Pruned by NAME below the root. Matching on the absolute path would
        # skip every directory of a checkout that itself lives under .claude/.
        _dirnames[:] = [d for d in _dirnames if d not in (".git", ".claude")]
        for _fn in _filenames:
            if not _fn.endswith(".py"):
                continue
            _p = os.path.join(_dirpath, _fn)
            try:
                _txt = open(_p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            _scanned.add(os.path.relpath(_p, _repo).replace(os.sep, "/"))
            if _pinned_re.search(_txt):
                _pinned.append(os.path.relpath(_p, _repo))
    check("poppler: no Python file pins a TeX Live year in a bin path",
          not _pinned, "; ".join(_pinned))
    check("poppler: that scan reached the repo-root suites and the tools",
          {"test_mode_effects.py", "version_diff.py",
           "Sublime/_testkit.py"} <= _scanned,
          "%d files scanned" % len(_scanned))

    # ====================================================================== #
    # (y) Preamble deferral + the precompiled-preamble cache.
    #
    # Loading is always correct and deferring is the optimisation, so nearly
    # every case here is about the scanner REFUSING to defer. A false positive
    # costs a package load; a false negative costs a broken build.
    # ====================================================================== #
    print("\n-- preamble deferral --")
    import texlib_preamble_scan as _ps

    def scan_tmp(files, entry="doc.tex"):
        """Write `files` to a temp dir and scan `entry`; returns the name list."""
        tmp = tempfile.mkdtemp(prefix="texlib_scan_")
        for name, body in files.items():
            path = os.path.join(tmp, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(body)
        return _ps.deferrable_for(os.path.join(tmp, entry))

    PLAIN = r"\documentclass{didactic}\begin{document}x\end{document}"
    names = scan_tmp({"doc.tex": PLAIN})
    check("scan: a document using nothing defers the general set",
          set(names) == set(_ps.DEFERRABLE), names)

    SYLL = r"\documentclass{syllabus}\begin{document}x\end{document}"
    check("scan: a class off the tikz list defers the general set only",
          set(scan_tmp({"doc.tex": SYLL})) == set(_ps.DEFERRABLE),
          scan_tmp({"doc.tex": SYLL}))

    check("scan: tikz is not a general deferrable (internals reach it)",
          "Tikz" not in _ps.DEFERRABLE)

    # Tikz IS auto-deferrable for texlib-thesis, and only for it: that class
    # loads no tcolorbox and nothing in it draws, so a source scan sees every
    # use. Both halves of that asymmetry are asserted, because losing either one
    # is a silent regression -- deferring too widely breaks documents, deferring
    # nowhere quietly gives back the saving.
    THESIS = r"\documentclass{texlib-thesis}\begin{document}x\end{document}"
    check("scan: thesis with no drawing defers Tikz",
          "Tikz" in scan_tmp({"doc.tex": THESIS}), scan_tmp({"doc.tex": THESIS}))
    # Every teaching class reaches tcolorbox, which loads tikz itself AFTER the
    # bundle's deferral has skipped its own copy -- so deferring tikz there is
    # honoured and changes nothing. didactic and pset were briefly on the list on
    # the strength of a 0.12s reading that turned out to be noise. These assert
    # they stay off, so a future timing difference cannot put them back without
    # someone re-reading why.
    for cls in ("didactic", "pset", "report-card", "quiz", "autoexam", "bank"):
        check(f"scan: {cls} does NOT defer Tikz (tcolorbox loads it anyway)",
              "Tikz" not in scan_tmp(
                  {"doc.tex": "\\documentclass{%s}" % cls
                              + r"\begin{document}x\end{document}"}))
    check("scan: only thesis is on the tikz list",
          set(_ps.TIKZ_CLASSES) == {"thesis", "texlib-thesis"},
          _ps.TIKZ_CLASSES)
    for drawing in (r"\begin{tikzpicture}\end{tikzpicture}", r"\tikz\draw(0,0);",
                    r"\usetikzlibrary{calc}", r"\encircle{3}",
                    r"\begin{tikzcd}\end{tikzcd}"):
        names = scan_tmp({"doc.tex": r"\documentclass{texlib-thesis}"
                                     r"\begin{document}" + drawing +
                                     r"\end{document}"})
        check(f"scan: thesis using {drawing[:24]!r} keeps Tikz",
              "Tikz" not in names, names)
    check("scan: the thesis wrapper class counts too",
          "Tikz" in scan_tmp({"doc.tex": r"\documentclass{thesis}"
                                         r"\begin{document}x\end{document}"}))

    for cmd, kept in ((r"\cite{x}", "Bib"),
                      (r"\addbibresource{r.bib}", "Bib"),
                      (r"\printreferences", "Bib"),
                      (r"\begin{axis}\end{axis}", "Plots"),
                      (r"\addplot{x}", "Plots"),
                      (r"\SI{3}{\metre}", "Units"),
                      (r"\begin{tasks}\task a\end{tasks}", "Tasks"),
                      (r"\caption{c}", "Caption"),
                      (r"\fig{f}", "Caption")):
        names = scan_tmp({"doc.tex": r"\documentclass{didactic}\begin{document}"
                                     + cmd + r"\end{document}"})
        check(f"scan: {cmd!r} keeps {kept}", kept not in names, names)

    names = scan_tmp({"doc.tex": r"\documentclass{didactic}\begin{document}"
                                 r"% \cite{x} is commented out" "\n"
                                 r"\end{document}"})
    check("scan: a commented-out \\cite does not pin biblatex",
          "Bib" in names, names)

    names = scan_tmp({"doc.tex": r"\documentclass{didactic}"
                                 r"\input{shared}\begin{document}x\end{document}",
                      "shared.tex": r"\addbibresource{r.bib}"})
    check("scan: evidence inside an \\input'd file still counts",
          "Bib" not in names, names)

    names = scan_tmp({"doc.tex": r"\documentclass{didactic}"
                                 r"\input{missing}\begin{document}x\end{document}"})
    check("scan: an unresolvable \\input defers NOTHING",
          names == [], names)

    names = scan_tmp({"doc.tex": r"\documentclass{didactic}"
                                 r"\input{\coursedir/p}\begin{document}x\end{document}"})
    check("scan: a macro-built \\input path defers NOTHING",
          names == [], names)

    check("scan: the prefix is \\def-shaped and ordered",
          _ps.defer_macros(["Bib", "Plots"])
          == r"\def\TeXLibNoBib{}\def\TeXLibNoPlots{}",
          _ps.defer_macros(["Bib", "Plots"]))
    check("scan: no components -> empty prefix", _ps.defer_macros([]) == "")

    print("\n-- format cache --")
    import texlib_format_cache as _fc

    HERE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tmp = tempfile.mkdtemp(prefix="texlib_fc_")
    doc = os.path.join(tmp, "doc.tex")
    with open(doc, "w", encoding="utf-8") as fh:
        fh.write(PLAIN)

    k_base = _fc.format_key(doc, "pdflatex", "", HERE_ROOT)
    check("cache: the key is deterministic",
          k_base == _fc.format_key(doc, "pdflatex", "", HERE_ROOT))
    check("cache: a different engine is a different key",
          k_base != _fc.format_key(doc, "lualatex", "", HERE_ROOT))
    check("cache: a different prefix is a different key",
          k_base != _fc.format_key(doc, "pdflatex", r"\def\TeXLibNoBib{}",
                                   HERE_ROOT))
    check("cache: a different library fingerprint is a different key",
          k_base != _fc.format_key(doc, "pdflatex", "", tmp))

    # The key covers the PREAMBLE, because that is all mylatexformat dumps.
    # Editing the body must NOT move it -- that miss is the one the cache exists
    # to avoid (change a problem, press Ctrl+B) -- and editing the preamble must.
    with open(doc, "w", encoding="utf-8") as fh:
        fh.write(r"\documentclass{didactic}\begin{document}x y z\end{document}")
    check("cache: editing the BODY is the same key",
          k_base == _fc.format_key(doc, "pdflatex", "", HERE_ROOT))

    with open(doc, "w", encoding="utf-8") as fh:
        fh.write(r"\documentclass{didactic}\usepackage{amsmath}"
                 r"\begin{document}x\end{document}")
    check("cache: editing the PREAMBLE is a different key",
          k_base != _fc.format_key(doc, "pdflatex", "", HERE_ROOT))

    with open(doc, "w", encoding="utf-8") as fh:
        fh.write(PLAIN)

    check("cache: an unsupported engine yields no format",
          _fc.ensure(doc, "xelatex", "", HERE_ROOT) is None)
    # A dumped format restores TeX's state, not Lua's, so every TeXLib lua class
    # loses the engine its preamble built (problem_engine.lua's `texlib` global)
    # and dies at the first \directlua with no PDF. Refusing lualatex outright is
    # what keeps the cache from turning a slow build into a fast broken one.
    check("cache: lualatex is refused (Lua state does not survive a format)",
          "lualatex" not in _fc.INITEX and
          _fc.ensure(doc, "lualatex", "", HERE_ROOT) is None)
    check("cache: TEXFORMATS keeps a fallback entry",
          _fc.env_with_cache({"TEXFORMATS": ""})["TEXFORMATS"].endswith(
              ";" if os.name == "nt" else ":"))
    check("cache: compile_argv does NOT repeat the prefix",
          not any("TeXLibNo" in a
                  for a in _fc.compile_argv("pdflatex", "k", "doc.tex")),
          _fc.compile_argv("pdflatex", "k", "doc.tex"))
    check("cache: dump_argv DOES apply the prefix",
          any(r"\def\TeXLibNoBib{}" in a
              for a in _fc.dump_argv(doc, "pdflatex", r"\def\TeXLibNoBib{}", "k")))

    # ====================================================================== #
    # (z) Freshness: skipping a build that would change nothing.
    #
    # Skipping a build that WAS needed is far worse than running one that was
    # not, so almost every case here checks that a doubt produces False.
    # ====================================================================== #
    print("\n-- freshness --")
    import texlib_freshness as _fr

    KEY = _fr.build_key("pdflatex", "base", "")

    def make_project():
        """A temp dir with a fake PDF, .fls and one real input. Returns paths."""
        tmp = tempfile.mkdtemp(prefix="texlib_fresh_")
        src = os.path.join(tmp, "input.tex")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write("hello\n")
        pdf = os.path.join(tmp, "doc.pdf")
        with open(pdf, "wb") as fh:
            fh.write(b"%PDF-1.7\n")
        with open(os.path.join(tmp, "doc.fls"), "w", encoding="utf-8") as fh:
            fh.write("PWD %s\nINPUT %s\nOUTPUT doc.pdf\nINPUT doc.aux\n"
                     % (tmp, src))
        return tmp, src, pdf

    tmp, src, pdf = make_project()
    check("fresh: no stamp -> not fresh", not _fr.is_fresh(pdf, KEY))
    check("fresh: write_stamp succeeds with a .fls and a PDF",
          _fr.write_stamp(pdf, KEY))
    check("fresh: unchanged -> fresh", _fr.is_fresh(pdf, KEY))
    check("fresh: a different build key -> not fresh",
          not _fr.is_fresh(pdf, _fr.build_key("pdflatex", "quick", "")))
    check("fresh: a different deferral prefix -> not fresh",
          not _fr.is_fresh(pdf, _fr.build_key("pdflatex", "base",
                                              r"\def\TeXLibNoBib{}")))

    with open(src, "w", encoding="utf-8") as fh:
        fh.write("hello, edited\n")
    check("fresh: an edited input -> not fresh", not _fr.is_fresh(pdf, KEY))

    _fr.write_stamp(pdf, KEY)
    with open(pdf, "ab") as fh:
        fh.write(b"changed\n")
    check("fresh: a PDF changed underneath -> not fresh",
          not _fr.is_fresh(pdf, KEY))

    _fr.write_stamp(pdf, KEY)
    os.remove(pdf)
    check("fresh: a deleted PDF -> not fresh", not _fr.is_fresh(pdf, KEY))

    # mtime churn without a content change (what OneDrive sync does) must take
    # the content path and still say fresh -- the whole reason both exist.
    tmp2, src2, pdf2 = make_project()
    _fr.write_stamp(pdf2, KEY)
    stamp_before = _fr.read_stamp(pdf2)
    os.utime(src2, (1_000_000_000, 1_000_000_000))
    check("fresh: mtime churn alone is still fresh (content path)",
          _fr.is_fresh(pdf2, KEY))
    check("fresh: the stat fingerprint is refreshed after that",
          _fr.read_stamp(pdf2)["stat"] != stamp_before["stat"])

    check("fresh: .fls artifacts (.aux) are excluded from the input set",
          not any(p.endswith(".aux")
                  for p in _fr.fls_inputs(os.path.join(tmp2, "doc.fls"))))
    check("fresh: a missing .fls -> not fresh",
          (os.remove(os.path.join(tmp2, "doc.fls")) or True)
          and not _fr.is_fresh(pdf2, KEY))

    check("fresh: the builder passes -recorder",
          "-recorder" in TexlibBuilder._base_engine_cmd("pdflatex"))

    # The skip itself, on a real builder instance: a stamped, unchanged document
    # must yield NO commands at all, and the host must still be pointed at the
    # PDF (produced_pdfs empty -> preferred_pdf_path falls back to <base>.pdf).
    tmp3, src3, pdf3 = make_project()
    os.rename(pdf3, os.path.join(tmp3, "doc.pdf"))
    b = TexlibBuilder()
    b.tex_root = os.path.join(tmp3, "doc.tex")
    b.tex_name = "doc.tex"
    b.base_name = "doc"
    b.tex_dir = tmp3
    b._aux_target = tmp3
    b.display = lambda *a, **k: None
    with open(b.tex_root, "w", encoding="utf-8") as fh:
        fh.write(r"\documentclass{article}\begin{document}x\end{document}")
    _fr.write_stamp(os.path.join(tmp3, "doc.pdf"),
                    b._freshness_key("pdflatex", "base"))
    check("fresh: a stamped, unchanged document is skipped",
          b._skip_if_fresh("pdflatex", "base", tmp3))
    check("fresh: the skip leaves produced_pdfs empty (host opens <base>.pdf)",
          b.produced_pdfs == [])
    os.environ["TEXLIB_NO_FRESHNESS"] = "1"
    check("fresh: TEXLIB_NO_FRESHNESS=1 disables the skip",
          not b._skip_if_fresh("pdflatex", "base", tmp3))
    del os.environ["TEXLIB_NO_FRESHNESS"]

    b._aux_target = os.path.join(tmp3, "aux")
    check("fresh: a build routed to a separate aux dir is never skipped",
          not b._skip_if_fresh("pdflatex", "base", tmp3))

    print("\n-- benchmark corpus --")
    sys.path.insert(0, os.path.join(HERE_ROOT, "examples"))
    import manifest as _mf

    _bench = _mf.modules("bench")
    check("bench: the picture-density fixture is registered",
          any("Perf" in m for m, _t in _bench), _bench)

    # The whole point of the `bench' tag is that NO gate sees it. A fixture with
    # twelve pictures that quietly joined smoke/visual/accessible would slow
    # every CI build to serve one benchmark, and would be caught only by someone
    # noticing the build got slower.
    for tag in ("smoke", "accessible"):
        check(f"bench: Perf is NOT in the {tag} corpus",
              not any("Perf" in m for m, _t in _mf.modules(tag)))
    check("bench: Perf is NOT pixel-diffed",
          not any("Perf" in m for m in _mf.visual_modules()))
    check("bench: Perf is NOT in the gallery",
          not any("Perf" in e.module for e in _mf.showcase()))

    sys.path.insert(0, HERE_ROOT)
    import benchmark as _bm

    _perf = os.path.join(HERE_ROOT, "examples", "fixtures", "Perf",
                         "picture-density.tex")
    check("bench: the fixture carries twelve countable pictures",
          _bm.count_pictures(_perf) == 12, _bm.count_pictures(_perf))
    check("bench: a comment mentioning tikzpicture is not counted",
          _bm.count_pictures(_perf) < open(_perf, encoding="utf-8").read()
          .count("\\begin{tikzpicture}"))
    check("bench: the per-picture gate is looser than the class gate",
          _bm.PICTURE_TOLERANCE > _bm.TOLERANCE,
          (_bm.PICTURE_TOLERANCE, _bm.TOLERANCE))
    check("bench: the harness does NOT use a recursive TEXINPUTS",
          "//" not in _bm.texinputs(""), _bm.texinputs("")[:120])

    print("\n-- tikz externalisation --")
    b2 = TexlibBuilder()
    b2.tex_root = os.path.join(tmp3, "plain.tex")
    b2.tex_name = "plain.tex"
    b2.tex_dir = tmp3
    with open(b2.tex_root, "w", encoding="utf-8") as fh:
        fh.write(r"\documentclass{didactic}\begin{document}x\end{document}")
    check("extern: a document not asking for it gets no shell escape",
          not b2._wants_shell_escape())

    b3 = TexlibBuilder()
    b3.tex_root = os.path.join(tmp3, "ext.tex")
    b3.tex_name = "ext.tex"
    b3.tex_dir = tmp3
    with open(b3.tex_root, "w", encoding="utf-8") as fh:
        fh.write(r"\documentclass{didactic}\usepackage{texlib-tikzexternal}"
                 r"\begin{document}x\end{document}")
    check("extern: loading texlib-tikzexternal asks for shell escape",
          b3._wants_shell_escape())

    check("extern: the package disables itself in accessible builds",
          "tikzexternaldisable" in open(
              os.path.join(os.path.dirname(os.path.dirname(
                  os.path.abspath(__file__))), "texlib-tikzexternal.sty"),
              encoding="utf-8").read())

    print(f"\n{_PASS} passed, {_FAIL} failed")
    return _FAIL


if __name__ == "__main__":
    sys.exit(main())
