#!/usr/bin/env python
"""Fake-Popen coverage for the native async runner (texlib/texlib.py).

The parity test (test_texlib_build.py) drives the brain's coroutine directly and
never touches the runner. This one imports texlib.py with sublime/sublime_plugin
stubbed and a fake subprocess.Popen, so it exercises the ACTUAL driver surface --
the new, riskiest code (PLUGIN-DESIGN Risk #2): feeding each command's output
back to the brain (so a rerun signal actually re-runs THROUGH the runner), the
cancel->kill path, the PER-DOCUMENT build registry that lets distinct documents
build in parallel, and the per-build aux-env injection that keeps those parallel
builds from racing a shared TEXLIB_AUX_DIR. No Sublime, no TeX.

Every case here builds in `base' mode, not `default'. These exercise the rerun
driver, and `default' now fans out into a whole variant set -- the extra
compiles would swamp the command counts these assertions are made of. The
fan-out has its own coverage in test_texlib_builder.py.

Run:  python Sublime/test_texlib_runner.py
"""
import hashlib
import os
import re
import shutil
import sys
import tempfile
import threading
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "texlib"))  # texlib.py + texlib_build.py

from _testkit import check  # noqa: E402

# --- Stub the Sublime API so texlib.py imports outside the editor ------------
_sublime = types.ModuleType("sublime")
_sublime.set_timeout = lambda fn, ms=0: fn()  # run marshaled callbacks inline
_sublime.status_message = lambda *a, **k: None
_sublime.error_message = lambda *a, **k: None
_sublime.Region = lambda a, b: (a, b)
_sublime.platform = lambda: "windows"
_sublime.active_window = lambda: None  # the keep-focus hack no-ops headless


class _Settings:
    def get(self, key, default=None):
        return default


_sublime.load_settings = lambda name: _Settings()
sys.modules["sublime"] = _sublime

_plugin = types.ModuleType("sublime_plugin")
_plugin.WindowCommand = object
_plugin.TextCommand = object
_plugin.EventListener = object
sys.modules["sublime_plugin"] = _plugin

import texlib  # noqa: E402  (the runner)
import texlib_build  # noqa: E402  (the brain)


# --- Fake Popen --------------------------------------------------------------
class FakePopen:
    def __init__(self, lines):
        self._lines = iter(lines)
        self.killed = False
        self.stdout = self  # its own line iterator, with a close()

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._lines)

    def close(self):
        pass

    def kill(self):
        self.killed = True

    def wait(self):
        return 137 if self.killed else 0


class PopenFactory:
    """Returns one scripted FakePopen per call; records the argv AND env of each
    call (env is how we prove each build's aux dir reaches ITS own subprocess).

    `effects[i]`, when given, is a callable run as the i-th process starts: the
    aux files that pass leaves behind. The build brain fingerprints those to
    decide whether another pass is warranted, so a scripted rerun signal only
    re-runs if the pass it came from also moved the state -- as a real one does.
    """

    def __init__(self, scripts, effects=None):
        self.scripts = list(scripts)
        self.effects = list(effects or [])
        self.calls = []
        self.envs = []
        self.last = None

    def __call__(self, cmd, **kw):
        if self.effects:
            effect = self.effects.pop(0)
            if effect:
                effect()
        self.calls.append(cmd)
        self.envs.append(kw.get("env"))
        lines = self.scripts.pop(0) if self.scripts else []
        self.last = FakePopen(lines)
        return self.last


ok = True

# 1. _run_argv streams output, injects THIS build's aux dir into its subprocess
#    env, parks proc on the build's entry, and on cancel kills mid-stream.
factory = PopenFactory([["a\n", "b\n", "c\n"]])
texlib.subprocess.Popen = factory
cancel = threading.Event()
emitted = []
entry = {"thread": None, "cancel": cancel, "proc": None}


def _emit_then_cancel(text):
    emitted.append(text)
    cancel.set()  # cancel right after the first line


out = texlib._run_argv(
    ["lualatex", "doc.tex"], HERE, _emit_then_cancel, cancel, "",
    r"C:\aux\buildA", entry)
ok &= check(out == "a\n", "cancel: only the pre-cancel line was captured")
ok &= check(factory.last.killed, "cancel: process was killed")
ok &= check(len(emitted) == 1, "cancel: streaming stopped after the cancel")
ok &= check(entry["proc"] is None, "cancel: this build's proc slot cleared")
ok &= check(factory.envs[0].get("TEXLIB_AUX_DIR") == r"C:\aux\buildA",
            "aux env: the build's own aux dir is injected into ITS subprocess env")

# 2. _drive feeds output back so a rerun signal re-runs THROUGH the runner, and
#    clears the build's registry entry when it finishes.
msgs = []
with tempfile.TemporaryDirectory() as tmp:
    root = os.path.join(tmp, "doc.tex")
    with open(root, "w", encoding="utf-8") as fh:
        fh.write("\\documentclass{pset}\n\\begin{document}\nx\n\\end{document}\n")

    def _pass1_moves_the_aux():
        """The label shift that makes LaTeX ask for the rerun in the first place
        (aux_directory is <<root>>, so the aux dir is this tmp dir)."""
        with open(os.path.join(tmp, "doc.aux"), "w", encoding="utf-8") as fh:
            fh.write(r"\newlabel{x}{{1}{3}}")

    factory = PopenFactory(
        [["Rerun to get cross-references right.\n"],  # pass 1 -> ask for a rerun
         []],                                         # pass 2 -> settled
        effects=[_pass1_moves_the_aux, None],
    )
    texlib.subprocess.Popen = factory
    host = texlib_build.TexlibBuild(
        tex_root=root, engine="pdflatex",
        options=["--texlib-mode=base"], display=msgs.append,
        aux_directory="<<root>>",
    )
    ev = threading.Event()
    entry = {"thread": None, "cancel": ev, "proc": None}
    texlib._builds[root] = entry  # simulate run()'s registration
    inst = texlib.TexlibBuildCommand()
    inst._drive(host, tmp, msgs.append, ev, "", root, entry)
ok &= check(len(factory.calls) == 2, "rerun: driver ran 2 passes via _run_argv")
ok &= check(all("-file-line-error" in c for c in factory.calls),
            "rerun: every real engine invocation carried -file-line-error")
ok &= check(host.out == "", "rerun: last pass output fed back (settled)")
ok &= check(root not in texlib._builds, "rerun: registry entry removed on finish")

# 3. Per-document guard: the SAME document is seen as building (a second build is
#    refused); a DIFFERENT document is free to build in parallel (the point).
class _AliveThread:
    def is_alive(self):
        return True


rootA = os.path.join(HERE, "docA.tex")
rootB = os.path.join(HERE, "docB.tex")
texlib._builds[rootA] = {"thread": _AliveThread(), "cancel": None, "proc": None}
ok &= check(texlib._build_active(rootA), "guard: same document is seen as building")
ok &= check(not texlib._build_active(rootB),
            "guard: a DIFFERENT document is free to build in parallel")
ok &= check(texlib._panel_name(rootA) != texlib._panel_name(rootB),
            "panel: concurrent builds get distinct output panels")
texlib._builds.pop(rootA, None)  # reset


# 4. Post-build delegation (Tier C) fires only when the build completed AND a PDF
#    exists AND it wasn't cancelled.
def _drive_delegation(pdf_exists, cancel_on_pass1):
    fired = {"v": False}
    texlib.subprocess.Popen = PopenFactory([[]])  # one pass, settles immediately
    ev = threading.Event()
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "doc.tex")
        with open(root, "w", encoding="utf-8") as fh:
            fh.write("\\documentclass{pset}\n\\begin{document}\nx\n\\end{document}\n")
        if pdf_exists:
            open(os.path.join(tmp, "doc.pdf"), "wb").close()

        def emit(text):
            if cancel_on_pass1 and "run 1" in text:
                ev.set()

        host = texlib_build.TexlibBuild(
            tex_root=root, engine="pdflatex",
            options=["--texlib-mode=base"], display=lambda t: None,
            aux_directory="<<root>>",
        )
        entry = {"thread": None, "cancel": ev, "proc": None}
        texlib.TexlibBuildCommand()._drive(
            host, tmp, emit, ev, "", root, entry,
            on_success=lambda: fired.__setitem__("v", True))
    return fired["v"]


ok &= check(_drive_delegation(pdf_exists=True, cancel_on_pass1=False) is True,
            "delegation: on_success fires after a completed build with a PDF")
ok &= check(_drive_delegation(pdf_exists=False, cancel_on_pass1=False) is False,
            "delegation: on_success skipped when no PDF was produced")
ok &= check(_drive_delegation(pdf_exists=True, cancel_on_pass1=True) is False,
            "delegation: on_success skipped when the build was cancelled")

# 5. The post-build open targets the document that was BUILT, not whatever tab
#    happens to be active when the (async) build lands. LaTeXTools' jumpto_pdf
#    resolves its PDF from window.active_view(), so a tab switch mid-build used
#    to launch the viewer on the NEW tab's PDF -- or on nothing at all, if that
#    tab wasn't a .tex file.
class _FakeView:
    def __init__(self, path, text=""):
        self._path, self._text = path, text

    def file_name(self):
        return self._path

    def match_selector(self, point, selector):
        return False  # fall through to _is_tex's extension check

    def size(self):
        return len(self._text)

    def substr(self, region):
        return self._text


class _FakeWindow:
    def __init__(self, active):
        self.active, self.commands = active, []

    def active_view(self):
        return self.active

    def run_command(self, name, args=None):
        self.commands.append((name, args or {}))


def _post_build(active_view, built_root, pdf=None):
    win = _FakeWindow(active_view)
    texlib._post_build_view(win, built_root, pdf)
    return win.commands


built = os.path.join(HERE, "built.tex")
built_pdf = os.path.join(HERE, "built.pdf")

ok &= check(_post_build(_FakeView(built), built) == [("latextools_jumpto_pdf", {})],
            "post-build: still on the built document -> jumpto_pdf (forward sync)")
ok &= check(_post_build(_FakeView(os.path.join(HERE, "other.tex")), built)
            == [("latextools_view_pdf", {"file": built_pdf})],
            "post-build: switched to another .tex -> the BUILT pdf opens, by path")
ok &= check(_post_build(_FakeView(os.path.join(HERE, "notes.md")), built)
            == [("latextools_view_pdf", {"file": built_pdf})],
            "post-build: active tab isn't a .tex at all -> built pdf still opens")
ok &= check(_post_build(_FakeView(os.path.join(HERE, "ch1.tex"),
                                  "%!TeX root = built.tex\n"), built)
            == [("latextools_jumpto_pdf", {})],
            "post-build: an \\input child of the built root is the same document")

# preferred_pdf: a sliced copy is opened by path even while the cursor sits in
# the document that produced it -- jumpto_pdf can only ever resolve <root>.pdf,
# so taking that branch would silently undo the preference.
sol_pdf = os.path.join(HERE, "built_A_solutions.pdf")
ok &= check(_post_build(_FakeView(built), built, sol_pdf)
            == [("latextools_view_pdf", {"file": sol_pdf})],
            "post-build: a preferred slice opens by path, not via jumpto_pdf")
ok &= check(_post_build(_FakeView(os.path.join(HERE, "other.tex")), built, sol_pdf)
            == [("latextools_view_pdf", {"file": sol_pdf})],
            "post-build: the preferred slice wins after a tab switch too")

# Forward sync INTO the slice. jumpto_pdf can't be aimed at one, so the runner
# reaches the viewer plugin underneath it; stub that to check the three branches
# (it can't succeed headless -- there is no LaTeXTools to import -- which is
# exactly why the two checks above land on the view_pdf fallback).
_synced = []
_real_vfs = texlib._viewer_forward_sync
texlib._viewer_forward_sync = lambda view, pdf: (_synced.append(pdf), True)[1]
ok &= check(_post_build(_FakeView(built), built, sol_pdf) == [] and _synced == [sol_pdf],
            "post-build: cursor in the built doc -> forward-sync INTO the slice, no reopen")
_synced.clear()
ok &= check(_post_build(_FakeView(os.path.join(HERE, "other.tex")), built, sol_pdf)
            == [("latextools_view_pdf", {"file": sol_pdf})] and _synced == [],
            "post-build: cursor in another document -> open the slice, do NOT sync")


class _NoForwardSync:
    def get(self, key, default=None):
        return False if key == "forward_sync" else default


_saved_ls = _sublime.load_settings
_sublime.load_settings = lambda name: _NoForwardSync()
ok &= check(_post_build(_FakeView(built), built, sol_pdf)
            == [("latextools_view_pdf", {"file": sol_pdf})] and _synced == [],
            "post-build: LaTeXTools forward_sync:false is honored for a slice too")
_sublime.load_settings = _saved_ls
texlib._viewer_forward_sync = _real_vfs

# The build remembers what it opened, so View PDF / Forward Sync aim there too
# instead of snapping back to the combined PDF.
ok &= check(texlib._recall_preferred(built) is None,
            "recall: a slice that doesn't exist on disk is not offered")
_sol_real = os.path.join(tempfile.mkdtemp(prefix="texlib_pref_"), "built_A_solutions.pdf")
open(_sol_real, "wb").close()
_root_real = os.path.join(os.path.dirname(_sol_real), "built.tex")
texlib._remember_preferred(_root_real, _sol_real)
ok &= check(texlib._recall_preferred(_root_real) == _sol_real,
            "recall: the last build's preferred copy is offered back")
texlib._remember_preferred(_root_real, os.path.splitext(_root_real)[0] + ".pdf")
ok &= check(texlib._recall_preferred(_root_real) is None,
            "recall: <base>.pdf is not 'preferred' -- plain delegation handles it")
ok &= check(_post_build(_FakeView(built), built, built_pdf)
            == [("latextools_jumpto_pdf", {})],
            "post-build: preference resolved BACK to <base>.pdf keeps forward sync")
# Only where the filesystem folds case. os.path.normcase lowercases on Windows
# and is the identity on POSIX, so on Linux an uppercased path is a genuinely
# DIFFERENT file and resolving it to <base>.pdf would be the bug, not the fix.
# Probe the behaviour rather than the platform name -- that is the property the
# assertion actually rests on.
if os.path.normcase("A") == "a":
    ok &= check(_post_build(_FakeView(built), built, built_pdf.upper())
                == [("latextools_jumpto_pdf", {})],
                "post-build: the <base>.pdf comparison is case-insensitive (Windows)")


class _NoOpenSettings:
    def get(self, key, default=None):
        return False if key == "open_pdf_on_build" else default


_saved_load = _sublime.load_settings
_sublime.load_settings = lambda name: _NoOpenSettings()
ok &= check(_post_build(_FakeView(os.path.join(HERE, "other.tex")), built) == [],
            "post-build: open_pdf_on_build:false opens nothing, drifted or not")
_sublime.load_settings = _saved_load

# 6. Outcome classification + error collection (drives on_finish).
def _drive_finish(script_lines, core_errors=None):
    """`core_errors`, when given, are appended to the brain's build_errors as
    its coroutine ends -- what _check_lane_bibliography does after a compile,
    from the disk, with nothing in the engine stream to show for it."""
    captured = {}
    texlib.subprocess.Popen = PopenFactory([script_lines])
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "doc.tex")
        with open(root, "w", encoding="utf-8") as fh:
            fh.write("\\documentclass{pset}\n\\begin{document}\nx\n\\end{document}\n")
        host = texlib_build.TexlibBuild(
            tex_root=root, engine="pdflatex",
            options=["--texlib-mode=base"], display=lambda t: None,
            aux_directory="<<root>>")
        if core_errors:
            _inner = host.commands

            def commands():
                yield from _inner()
                host.build_errors.extend(core_errors)
            host.commands = commands

        def on_finish(state, errs, warns):
            captured["state"] = state
            captured["errs"] = errs
            captured["warns"] = warns

        ev = threading.Event()
        entry = {"thread": None, "cancel": ev, "proc": None}
        texlib.TexlibBuildCommand()._drive(
            host, tmp, lambda t: None, ev, "", root, entry,
            on_success=None, on_finish=on_finish)
    return captured


r = _drive_finish(["./doc.tex:14: Undefined control sequence.\n", "done\n"])
ok &= check(r["state"] == "error", "classify: a file:line error -> state 'error'")
ok &= check(r["errs"] == ["./doc.tex:14: Undefined control sequence."],
            "classify: the source error line is collected for the summary")

r = _drive_finish(["This is pdfTeX\n", "Output written on doc.pdf (1 page)\n"])
ok &= check(r["state"] == "ok" and r["errs"] == [],
            "classify: clean output -> state 'ok', no errors")

r = _drive_finish(["/tmp/aux/doc.aux:12: Undefined control sequence.\n"])
ok &= check(r["state"] == "error", "classify: an .aux error still marks failure")
# Excluded only while a source error explains the build. Alone, an .aux error
# IS the explanation -- a stale or corrupt aux read on the first pass -- and
# suppressing it left the summary empty behind a failed build.
ok &= check(any("doc.aux:12" in e for e in r["errs"]),
            "classify: an .aux error alone reaches the summary")
ok &= check(any("not in the source" in e for e in r["errs"]),
            "classify: the summary says the fault is in a generated file")

r = _drive_finish(["./doc.tex:14: Undefined control sequence.\n",
                   "/tmp/aux/doc.aux:12: Undefined control sequence.\n"])
ok &= check(r["errs"] == ["./doc.tex:14: Undefined control sequence."],
            "classify: .aux errors excluded when a source error explains it")

r = _drive_finish(["LaTeX Warning: Reference `x' undefined on input line 5.\n",
                   "Output written on doc.pdf\n"])
ok &= check(r["state"] == "ok", "classify: warnings alone do NOT fail the build")
ok &= check(len(r["warns"]) == 1, "classify: the warning is collected")

# 6b. A failure the CORE records after a compile (build_errors -- a lane whose
#     PDF has no bibliography) is not in the engine stream collect() reads, so
#     the driver has to fold it in when the coroutine ends; otherwise the build
#     is reported clean, the viewer opens, and the broken PDF ships.
r = _drive_finish(["Output written on doc.pdf (1 page)\n"],
                  core_errors=["variant 'student' has no doc.bbl in x although "
                               "the base build produced one"])
ok &= check(r["state"] == "error",
            "classify: a core-recorded build error -> state 'error'")
ok &= check(any("doc.bbl" in e for e in r["errs"]),
            "classify: the core's message reaches the error summary")

# 7. _aux_log_path reproduces the build's md5[:12] key; _build_report formats a
#    clickable full-log link and keeps error lines unprefixed.
log_path = texlib._aux_log_path("/some/doc.tex")
expect_tail = os.path.join(
    "texlib-aux", hashlib.md5(b"/some/doc.tex").hexdigest()[:12], "doc.log")
ok &= check(log_path.endswith(expect_tail),
            "aux log path: <tempdir>/texlib-aux/<md5[:12]>/doc.log")
report = texlib._build_report(
    "doc", ["./doc.tex:14: Undefined control sequence."],
    ["LaTeX Warning: Reference `x' undefined on input line 5."], log_path)
ok &= check("1 error(s), 1 warning(s)" in report, "report: header counts")
ok &= check("\n./doc.tex:14: Undefined control sequence.\n" in report,
            "report: error line kept unprefixed (stays clickable)")
ok &= check(("%s:1: [full build log" % log_path) in report,
            "report: full-log link is a clickable path:1: line")
ok &= check("inline key" not in report,
            "report: no keyfit block when every key solution fit")

# 7. The core's keyfit_summary gets a block of its own, above the warnings:
#    as a warning it was one first line in a list capped at MAX_WARNINGS.
_kf_row = "doc_solutions.pdf  page 2: problem 15b is 23pt too tall"
report = texlib._build_report(
    "doc", [], ["LaTeX Warning: x"] * (texlib.MAX_WARNINGS + 5), log_path,
    [_kf_row])
_kf_at = report.find("TeXLib: inline keys that do not match the student copy:")
ok &= check(_kf_at != -1 and ("\n    " + _kf_row + "\n") in report
            and texlib_build.KEYFIT_ADVICE in report,
            "report: keyfit rows get their own block, with the fix")
ok &= check(_kf_at < report.find("LaTeX Warning: x"),
            "report: the keyfit block comes before the capped warnings")

# 7. Regression: that link has to name the log the ENGINE actually writes. It is
#    built from the tex root alone, so it must agree with the -output-directory
#    and jobname of a REAL invocation -- both read back off the recorded argv
#    here, never hand-written, since a hand-written "doc.log" is exactly what let
#    the call site pass the basename WITH its extension and link "doc.tex.log".
with tempfile.TemporaryDirectory() as tmp:
    root = os.path.join(tmp, "doc.tex")
    with open(root, "w", encoding="utf-8") as fh:
        fh.write("\\documentclass{pset}\n\\begin{document}\nx\n\\end{document}\n")
    factory = PopenFactory([[]])  # one pass, settles immediately
    texlib.subprocess.Popen = factory
    host = texlib_build.TexlibBuild(          # aux_directory defaults to <<temp>>
        tex_root=root, engine="pdflatex",
        options=["--texlib-mode=base"], display=lambda t: None)
    ev = threading.Event()
    texlib.TexlibBuildCommand()._drive(
        host, tmp, lambda t: None, ev, "", root,
        {"thread": None, "cancel": ev, "proc": None})
    shutil.rmtree(getattr(host, "_aux_target", "") or os.devnull,
                  ignore_errors=True)

argv = [str(a) for a in factory.calls[0]]
out_dir = next(a.split("=", 1)[1] for a in argv
               if a.startswith("-output-directory="))
# The jobname the engine is given: pinned as --jobname= on the modes that pin one
# (bank catalog, accessible), else derived by TeX from the file argument.
#
# That last argument is not always a bare filename. A build carrying injected
# macros -- a mode flag, or the deferral prefix the preamble scanner produces --
# passes `<macros>\input{doc.tex}` instead, and TeX takes the jobname from the
# file it \inputs. Deriving it here with a plain basename() would read the whole
# macro string as a filename, which is what this helper used to do: it happened
# to work only while plain builds passed a bare name.
_last = argv[-1]
_m = re.search(r"\\input\{([^}]*)\}", _last)
jobname = next((a.split("=", 1)[1] for a in argv if a.startswith("--jobname=")),
               os.path.splitext(os.path.basename(_m.group(1) if _m else _last))[0])
engine_log = os.path.join(out_dir, jobname + ".log")
ok &= check(texlib._aux_log_path(root) == engine_log,
            "aux log path: resolves to the engine's own <jobname>.log")
ok &= check(("%s:1: [full build log" % engine_log)
            in texlib._build_report(os.path.basename(root),
                                    ["./doc.tex:14: Undefined control sequence."],
                                    [], texlib._aux_log_path(root)),
            "report: the full-log link points at the file the engine writes")

# ----------------------------------------------------------------------------
# 8. Every build setting the brain reads reaches it from the editor. The native
# host has no LaTeXTools builder_settings, so the build command copies the keys
# in texlib.BUILD_SETTINGS out of TeXLib.sublime-settings, and a key that list
# lacks does nothing in the editor. accessible_report and accessible_report_full
# were that until 2026-10: the settings file documented an off switch for the
# veraPDF report that only the TEXLIB_A11Y_REPORT environment variable worked.
# The brain's keys are read off its source, so the next one it starts reading
# is held to the same list without anyone editing this test.
# ----------------------------------------------------------------------------
import inspect  # noqa: E402

with open(texlib_build.__file__, "r", encoding="utf-8") as fh:
    _brain_src = fh.read()
_brain_keys = set()
for _tok in (re.findall(r"self\._setting_on\(\s*(\"?[A-Za-z_]+\"?)", _brain_src)
             + re.findall(r"getter\.get\(\s*([A-Z_]+)\s*\)", _brain_src)):
    _brain_keys.add(_tok.strip('"') if _tok.startswith('"')
                    else getattr(texlib_build, _tok, None))
ok &= check(len(_brain_keys) >= 9 and None not in _brain_keys,
            "settings: the brain's builder_settings keys are found in its source")
_unpassed = sorted(k for k in _brain_keys if k and k not in texlib.BUILD_SETTINGS)
ok &= check(not _unpassed,
            "settings: the editor passes every build setting the brain reads"
            + (" (not passed: %s)" % ", ".join(_unpassed) if _unpassed else ""))
ok &= check("accessible_report" in texlib.BUILD_SETTINGS
            and "accessible_report_full" in texlib.BUILD_SETTINGS,
            "settings: the veraPDF report's two switches are among them")
ok &= check("in BUILD_SETTINGS" in inspect.getsource(texlib.TexlibBuildCommand.run),
            "settings: the build command copies that list, and no other")

print("\nALL PASS" if ok else "\nFAILURES ABOVE")
sys.exit(0 if ok else 1)
