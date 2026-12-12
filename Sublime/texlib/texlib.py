# texlib.py
# ============================================================================
# TeXLib -- native Sublime Text plugin (build + LaTeXTools delegation).
#
# The "complement, not replace" plugin from Sublime/PLUGIN-DESIGN.md. This file
# is the HOST: it resolves the build target, then drives texlib_build.TexlibBuild
# -- the host-agnostic build brain ported from the LaTeXTools builder -- running
# each yielded engine command itself and streaming output to its own panel. It
# replaces LaTeXTools' PdfBuilder host; nothing here needs LaTeXTools to build.
#
# For the editor smarts we DON'T rebuild (Tier C), we delegate to LaTeXTools via
# run_command: a successful build opens/refreshes + forward-syncs the PDF, and
# TexlibViewPdf / TexlibForwardSync expose those on demand. LaTeXTools stays a
# companion we call by stable command name, not a base class we subclass.
#
# Still coexists with the LaTeXTools "texlib" builder: it binds no default key
# and touches no Packages/User file, so both build paths work until Phase 2.
#
# Deploy: junction to Packages/TeXLib via deploy-plugin.ps1. texlib.py hot-reloads
# on save; editing texlib_build.py (an imported helper) still needs a restart.
# ============================================================================

import concurrent.futures
import hashlib
import importlib
import os
import re
import subprocess
import tempfile
import threading

import sublime
import sublime_plugin

# The brain. Deployed as Packages/TeXLib, so the intra-package import is by that
# name; fall back to a bare import (tests / a differently-named package dir).
try:
    from TeXLib import texlib_build
except ImportError:
    import texlib_build
try:
    from TeXLib import texlib_buildspec as _spec
except ImportError:
    import texlib_buildspec as _spec

# CREATE_NO_WINDOW: we own the engine's Popen, so we suppress the Windows console
# flash directly -- no need for the builder's LaTeXTools-internal monkeypatch.
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# Build modes: (token, caption, blurb). The token rides the options channel as
# --texlib-mode=<token>, which the brain's _extract_mode maps to the TeXLib flag.
# The names are the AUDIENCE, not the mechanism (0.8.0). "Solutions" is the
# copy a student gets after the fact; "Instructor" is the one carrying the
# rubric and common-error notes. The TeX flags underneath are unchanged.
MODES = [
    ("default", "Default (every applicable variant)",
     "Base PDF, then each variant the document actually supports, each with a "
     "tagged twin."),
    ("base", "Base only (one PDF)",
     "The plain build alone, fully settled. What Ctrl+B did before variants."),
    ("student", "Student Copy", "Blank answer space. Injects \\def\\StudentMode{}."),
    ("solutions", "Solutions (student key)",
     "Answers, no grading apparatus. Injects \\def\\ShowKey{}."),
    ("solutions-inline", "Solutions (in the answer space)",
     "Same answers laid into the student's blank, so the page geometry matches. "
     "Needs {partsolution}. Injects \\def\\ShowKeyInline{}."),
    ("instructor", "Instructor (solutions + rubric)",
     "Injects \\def\\ShowSolutions{}\\def\\ShowRubric{}\\def\\InstructorMode{}."),
    ("overview", "Exam overview (what to expect)",
     "The students' handout for an exam: sections, descriptions, points. "
     "Injects \\def\\ShowOverview{}."),
    # No "rubric" mode: a rubric annotates a worked solution, so rubric-without-
    # solutions is never wanted. Use "instructor", which carries both.
    ("draft", "Draft", "Injects \\def\\ShowDraft{}."),
    ("quick", "Quick (single pass)", "One pass, no biber, no reruns."),
    ("full", "Full (every variant, no pruning)",
     "Like Default but skips the content check -- builds the answer variants "
     "even when no solutions were detected."),
    # Paired build, not a flag injection: the brain typesets twice and keeps
    # <base>.pdf AND <base>_accessible.pdf. It is listed last because it is the
    # slowest mode by a wide margin -- two full builds, the second under
    # lualatex regardless of the class's own engine.
    ("accessible", "Accessible (normal + tagged pair)",
     "Two builds: the normal PDF plus a tagged PDF/UA twin, <base>_accessible.pdf."),
]
MODE_TOKENS = {m[0] for m in MODES}

# The build settings the brain reads from builder_settings, by name. The native
# host has no LaTeXTools builder_settings, so the build command copies each of
# these out of TeXLib.sublime-settings. A setting the brain reads and this list
# lacks does nothing in the editor, whatever the settings file says about it:
# accessible_report and accessible_report_full were missing until 2026-10, and
# the report could be switched off only with TEXLIB_A11Y_REPORT=0.
# test_texlib_runner.py holds this list against every key texlib_build.py reads.
BUILD_SETTINGS = (
    "publish_shareable_copies", "copy_published_path_to_clipboard",
    "detect_reruns_by_state", "preview_version", "tagged_twins",
    "default_variants", "build_jobs",
    "accessible_report", "accessible_report_full",
)

# file:line:col: message -- matches -file-line-error output (PLUGIN-DESIGN Risk
# #1), identical to the current TeXLib.sublime-build windows file_regex.
RESULT_FILE_REGEX = r"^((?:.:)?[^:\n\r]*):([0-9]+):?([0-9]+)?:? (.*)$"
RESULT_RE = re.compile(RESULT_FILE_REGEX)
# A build failed if it emits a file:line error OR one of these fatal markers
# (which may lack a line number).
FATAL_RE = re.compile(r"^!\s|! LaTeX Error|Emergency stop|Fatal error")
# LaTeX / package warnings, for the condensed report (over/underfull boxes are
# deliberately excluded -- too noisy to be useful).
WARNING_RE = re.compile(r"\bWarning:")
MAX_WARNINGS = 30

# Syntax that colors the panel (errors red, warnings, headers). Resource path;
# best-effort -- a missing/renamed package just leaves the panel uncolored.
BUILD_SYNTAX = "Packages/TeXLib/TeXLib Build Output.sublime-syntax"


def _aux_log_path(tex_root):
    """Absolute path of the build's .log in the <<temp>> aux dir -- the same
    md5(tex_root)[:12] key texlib_build routes aux files to.

    The name is the ENGINE'S jobname, i.e. the basename with its extension
    stripped (TexlibBuild.base_name), so the file this points at is the one the
    engine actually writes -- "doc.log", never "doc.tex.log". Derived here rather
    than passed in: the caller has the display basename in hand, and handing that
    over is exactly how the report's full-log link came to point at nothing."""
    key = hashlib.md5((tex_root or "").encode("utf-8")).hexdigest()[:12]
    base = os.path.splitext(os.path.basename(tex_root or ""))[0]
    return os.path.join(tempfile.gettempdir(), "texlib-aux", key, base + ".log")


def _build_report(base, errors, warnings, log_path, keyfit=()):
    """The condensed failure report: a header with counts, the clickable file:line
    errors, warnings (capped), and a clickable full-log link. Error and log lines
    are unprefixed `path:line: msg` so result_file_regex makes them jump.

    `keyfit` is the core's keyfit_summary: inline-key pages whose solutions did
    not fit, and keys of another length than the student copy. They get their own block above the warnings. As warnings they were
    one first line among dozens, cut at MAX_WARNINGS, with the solutions named
    only on the continuation lines WARNING_RE does not keep."""
    out = ["", "==== TeXLib: %s -- %d error(s), %d warning(s) ===="
           % (base, len(errors), len(warnings)), ""]
    out.extend(errors)
    if keyfit:
        if errors:
            out.append("")
        out.append("TeXLib: %s:" % texlib_build.KEYFIT_HEADER)
        out.extend("    " + row for row in keyfit)
        out.append("  " + texlib_build.KEYFIT_ADVICE)
    shown = warnings[:MAX_WARNINGS]
    if shown:
        out.append("")
        out.extend(shown)
        if len(warnings) > MAX_WARNINGS:
            out.append("... (%d more)" % (len(warnings) - MAX_WARNINGS))
    if log_path:
        out += ["", "%s:1: [full build log -- double-click to open]" % log_path]
    return "\n".join(out) + "\n"

PROGRAM_RE = re.compile(r"(?im)^%\s*!\s*T[Ee]X\s+program\s*=\s*(\S+)")
ROOT_RE = re.compile(r"(?im)^%\s*!\s*T[Ee]X\s+root\s*=\s*(.+?)\s*$")

# Concurrent builds, one registry entry per tex-root: distinct documents build
# in parallel; a second build of the SAME document is refused. Each entry owns
# its thread/cancel/proc/panel so cancel targeting and the aux env stay per-build
# -- there is NO global TEXLIB_AUX_DIR to race (the runner injects each build's
# own _aux_target into that build's subprocess env instead; see _run_argv).
_builds = {}                    # root_path -> {"thread","cancel","procs","panel"}
_builds_lock = threading.Lock()
# Guards the per-build set of live subprocesses. Separate from _builds_lock: a
# variant fan-out mutates it from several lanes at once, and it must not
# contend with the registry lock the UI thread takes to list active builds.
_procs_lock = threading.Lock()


def _build_active(root):
    """True if a build for `root` is currently running."""
    with _builds_lock:
        e = _builds.get(root)
        return bool(e and e["thread"] and e["thread"].is_alive())


def _panel_name(root):
    """A per-document output-panel name so concurrent builds don't share one."""
    return "texlib_" + hashlib.md5((root or "").encode("utf-8")).hexdigest()[:8]


# --- Target resolution -------------------------------------------------------
def _is_tex(view):
    if view is None:
        return False
    if view.match_selector(0, "text.tex.latex"):
        return True
    name = view.file_name() or ""
    return name.lower().endswith((".tex", ".cls", ".sty"))


def _resolve_root(view):
    """(root_path, source_text). Honors a leading `%!TeX root =`; else the file
    is its own root. Reads the live buffer so an unsaved magic comment resolves."""
    fname = view.file_name()
    if not fname:
        return None, ""
    src = view.substr(sublime.Region(0, view.size()))
    m = ROOT_RE.search(src[:1024])
    if m:
        root = os.path.normpath(os.path.join(os.path.dirname(fname), m.group(1)))
        try:
            with open(root, encoding="utf-8", errors="replace") as fh:
                return root, fh.read()
        except OSError:
            return root, src
    return fname, src


def _raw_engine(src):
    """The %!TeX program engine, or pdflatex. NO lua-class force here -- the brain
    owns that (its _select_engine), so forcing stays a single source of truth."""
    m = PROGRAM_RE.search(src)
    return m.group(1).strip().lower() if m else "pdflatex"


def _resolve_texinputs(raw):
    """Normalize the `texinputs` setting (string or list of segments) into the
    child engine's TEXINPUTS. Guarantees an empty segment: kpathsea only APPENDS
    its default path at one -- without it TEXINPUTS REPLACES the default, so
    texmf-dist drops out and every build fatals at startup (luaotfload can't
    even find its Unicode data files). No working config can want that."""
    if isinstance(raw, list):
        raw = os.pathsep.join(raw)
    if raw and "" not in raw.split(os.pathsep):
        raw += os.pathsep
    return raw


# --- Default TEXINPUTS, derived from where this package actually lives --------
#
# `texinputs` shipped commented out, documented as "leave unset to inherit the
# process environment". Sublime inherits no TEXINPUTS, and the classes live in
# the checkout rather than a TEXMF tree, so unset meant EVERY document failed at
# \documentclass with "File `didactic.cls' not found". Anyone who installed this
# package without the standalone installer got a plugin that could not build
# anything, and nothing said why.
#
# The plugin knows where it is, so it can work this out. It loads from
# <library>/Sublime/texlib -- reached through Packages/TeXLib, which the
# installer makes a junction -- so the library root is two directories up from
# this file. os.path.realpath resolves that junction; without it the answer
# would be inside Sublime's Packages folder.
#
# Deliberately conservative: the derived root is USED only if it actually looks
# like a TeXLib library. A package copied somewhere else entirely resolves to
# something that fails the probe, and the default stays empty rather than
# pointing builds at a wrong tree. An explicit `texinputs` setting always wins.
# Probe for the REAL packages, not the compatibility wrappers. The wrappers
# happen to exist today, so probing for them works -- until someone retires
# them, at which point this silently returns "" and every build fails at
# \documentclass with no explanation (see CHANGELOG 0.7.x, the shipped-
# commented-out-texinputs incident).
_CORE_LIBRARY_FILES = ("texlib-coursemeta.sty", "texlib-build.sty",
                       "texlib-utilities.sty")
_TEX_SOURCE_EXTS = (".sty", ".cls", ".lua")
_derived_texinputs_cache = []


def _looks_like_library_root(path):
    """A directory counts as the library only when the core .sty are in it --
    the same probe the installer and Doctor use, so a coincidental parent
    directory can never pass for a library."""
    try:
        return all(os.path.isfile(os.path.join(path, f)) for f in _CORE_LIBRARY_FILES)
    except Exception:  # noqa: BLE001 - a bad path must not break the build
        return False


def _derive_texinputs():
    """TEXINPUTS for a library that has not been configured by hand: the library
    root plus each immediate subdirectory that actually holds a .cls/.sty/.lua.

    Explicit and non-recursive, for the same reason the installer's is: a
    recursive "<root>//" re-walks the whole tree on every pass and lets a stale
    .aux shadow a same-named build. Generated rather than hardcoded, so a new
    module directory needs no code change. Returns "" when the root cannot be
    identified, which leaves the previous inherit-the-environment behaviour."""
    if _derived_texinputs_cache:
        return _derived_texinputs_cache[0]

    value = ""
    try:
        here = os.path.dirname(os.path.realpath(__file__))
        root = os.path.dirname(os.path.dirname(here))   # <root>/Sublime/texlib -> <root>
        if _looks_like_library_root(root):
            segments = [".", root.replace("\\", "/")]
            for name in sorted(os.listdir(root)):
                sub = os.path.join(root, name)
                if name.startswith(".") or name == "Sublime" or not os.path.isdir(sub):
                    continue
                try:
                    entries = os.listdir(sub)
                except OSError:
                    continue
                if any(e.lower().endswith(_TEX_SOURCE_EXTS) for e in entries):
                    segments.append((root + "/" + name).replace("\\", "/"))
            # _resolve_texinputs appends the load-bearing empty segment.
            value = os.pathsep.join(segments)
    except Exception:  # noqa: BLE001 - never let path probing break a build
        value = ""

    _derived_texinputs_cache.append(value)
    return value


# --- Shadow-install warning (N3) ---------------------------------------------
_shadow_warned = [False]


def _shadow_warning_line(settings):
    """One-time nudge (N3): if `texinputs` points at your checkout but a TeXLib
    copy is installed under TEXMFHOME, the .lua engine (LUAINPUTS) can still
    resolve the stale install. Returns a warning string, or None.

    Gated on there being a checkout path in play at all -- which now includes a
    DERIVED one. Checking only the setting would have silenced this warning for
    exactly the users who never configure anything by hand, i.e. the ones most
    likely to be unaware of a stale TEXMF copy shadowing their builds."""
    if _shadow_warned[0] or not (settings.get("texinputs") or _derive_texinputs()):
        return None
    try:
        from TeXLib import texlib_texmf
    except ImportError:
        try:
            import texlib_texmf
        except ImportError:
            return None
    if texlib_texmf.shadows_checkout():
        _shadow_warned[0] = True
        return ("TeXLib: warning — a TeXLib copy under TEXMFHOME may shadow your "
                "checkout's .lua engine; run 'TeXLib: Uninstall Classes from "
                "TEXMF' if builds seem stale.")
    return None


# --- Output panel ------------------------------------------------------------
def _panel(window, root, base_dir):
    """Create (but do NOT show) this build's own output panel (named per tex-root
    so concurrent builds each stream to their own). Visibility is decided by the
    show_panel_on_build setting: shown during the build only in 'always' mode,
    and at the end only if the build failed."""
    panel = window.create_output_panel(_panel_name(root))
    s = panel.settings()
    s.set("result_file_regex", RESULT_FILE_REGEX)
    # The engine emits relative paths (./exam-01.tex:14:) under -file-line-error;
    # without a base dir Sublime can't resolve them, so clicking wouldn't jump.
    s.set("result_base_dir", base_dir)
    s.set("word_wrap", False)
    s.set("line_numbers", False)
    s.set("scroll_past_end", False)
    try:
        panel.assign_syntax(BUILD_SYNTAX)
    except Exception:  # noqa: BLE001 - coloring is best-effort
        pass
    return panel


def _echo(panel, text):
    panel.run_command(
        "append", {"characters": text, "force": True, "scroll_to_end": True}
    )


def _show_panel(window, root):
    window.run_command("show_panel", {"panel": "output." + _panel_name(root)})


def _hide_panel(window, root):
    """Hide this build's panel, but only if it's the one currently showing."""
    if window.active_panel() == "output." + _panel_name(root):
        window.run_command("hide_panel")


# --- Live status-bar progress (spinner + current step) -----------------------
# One main-thread ticker animates a status-bar spinner for EVERY running build.
# Each build's registry entry carries its own view / base / current step, so
# concurrent builds animate independently on the view that launched them (with a
# "(+N more building)" tail); a finished build is popped from _builds, so the
# ticker stops touching its view. The ticker reschedules only while builds run.
SPIN_FRAMES = "⣾⣽⣻⢿⡿⣟⣯⣷"  # braille spinner
_spin_on = [False]


def _status_line(frame, base, step, n_running):
    """Compose one build's status-bar line: spinner frame, base name, current
    step, and a "(+N more building)" tail when several builds run at once.
    Pure (no Sublime) so it's unit-tested headlessly."""
    ch = SPIN_FRAMES[frame % len(SPIN_FRAMES)]
    extra = "   (+%d more building)" % (n_running - 1) if n_running > 1 else ""
    return "%s  TeXLib: %s — %s%s" % (ch, base, (step or "starting…")[:70], extra)


def _spin_tick():
    with _builds_lock:
        entries = [e for e in _builds.values()
                   if e.get("thread") and e["thread"].is_alive()]
    if not entries:
        _spin_on[0] = False
        return
    n = len(entries)
    for e in entries:
        view = e.get("view")
        if view is None:
            continue
        f = e.get("frame", 0)
        e["frame"] = f + 1
        view.set_status("texlib_build",
                        _status_line(f, e.get("base", ""), e.get("step"), n))
    sublime.set_timeout(_spin_tick, 110)


def _spin_ensure():
    """Start the shared status-bar ticker if it isn't already running."""
    if not _spin_on[0]:
        _spin_on[0] = True
        sublime.set_timeout(_spin_tick, 0)


# --- Engine runner (the new surface: async, streamed, cancellable) -----------
def _run_argv(cmd, cwd, emit, cancel, texinputs, aux_dir, entry):
    """Run one engine/biber command, retrying once past a luaotfload cache abort.

    That abort is a startup race between concurrent engines over one shared
    probe filename (see texlib_buildspec.luaotfload_cache_aborted), not anything
    the document did: the process dies before LaTeX begins, so re-running it
    costs a startup and nothing else. Retried ONCE -- a second failure is either
    very bad luck or a genuinely unusable cache directory, and both deserve to
    reach the log rather than a loop.
    """
    out = _run_argv_once(cmd, cwd, emit, cancel, texinputs, aux_dir, entry)
    if not cancel.is_set() and _spec.luaotfload_cache_aborted(out):
        emit("TeXLib: luaotfload lost its cache-path race with another "
             "engine; running that pass again.\n")
        out = _run_argv_once(cmd, cwd, emit, cancel, texinputs, aux_dir, entry)
    return out


def _run_argv_once(cmd, cwd, emit, cancel, texinputs, aux_dir, entry):
    """Run one engine/biber command; stream combined output via `emit`; return
    the full captured text (fed back to the brain as self.out for rerun/biber
    detection). The aux dir is injected into THIS subprocess's own env (never a
    global os.environ), so concurrent builds of different documents can't race a
    shared TEXLIB_AUX_DIR -- each engine gets its own build's aux dir. proc is
    parked on this build's registry `entry` so cancel reaches the right process."""
    env = dict(os.environ)
    if texinputs:
        env["TEXINPUTS"] = texinputs
    env["TEXLIB_AUX_DIR"] = aux_dir or ""
    try:
        proc = subprocess.Popen(
            cmd, cwd=cwd, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            creationflags=_NO_WINDOW,
        )
    except Exception as exc:  # noqa: BLE001 - surface launch failures to the panel
        emit("TeXLib: failed to launch %s: %s\n" % (cmd[0], exc))
        return ""
    # A variant fan-out runs several of these at once, so the registry holds a
    # SET of live processes rather than one slot -- with one slot, cancelling a
    # parallel build killed whichever process happened to have written to it
    # last and left the rest running.
    with _procs_lock:
        entry.setdefault("procs", set()).add(proc)
    chunks = []
    try:
        for line in proc.stdout:
            chunks.append(line)
            emit(line)
            if cancel.is_set():
                proc.kill()
                break
    finally:
        try:
            if proc.stdout:
                proc.stdout.close()
        except Exception:  # noqa: BLE001
            pass
        proc.wait()
        with _procs_lock:
            entry.get("procs", set()).discard(proc)
    return "".join(chunks)


def _run_lanes(lanes, jobs, tex_dir, collect, cancel, texinputs, aux_dir,
               entry, emit):
    """Run independent variant lanes concurrently; replay their logs in order.

    Each lane is (label, [argv, ...]) -- or (label, [argv, ...], aux_dir) --
    and its commands run in sequence; the lanes themselves run in a pool.

    A lane carrying its own aux_dir gets it as TEXLIB_AUX_DIR in place of the
    build-wide one. That is not a nicety: the Lua engines write their scratch
    (<jobname>_synctex.tex, <jobname>_prob_*.tex, .sco, .srcmap,
    <jobname>_autoexam_body.tex) with raw io.open into TEXLIB_AUX_DIR, and every
    lane shares the document's pinned \\jobname -- so lanes pointed at ONE
    directory overwrite each other's scratch between the write and the
    \\@@input that reads it, and served problem bodies come back spliced from
    two variants. The fan-out passes each lane its own -output-directory here,
    which is what the env var was always meant to mirror.

    Output is buffered per lane and replayed
    through `collect` afterwards in the order the lanes were planned, because
    interleaving several engines' output live produces a log in which no error
    can be attributed to a document -- and `collect` also classifies errors,
    which must stay deterministic regardless of which lane finished first.
    """
    done = [0]
    lock = threading.Lock()
    # Normalize to (label, cmds, lane_aux). A 2-tuple lane keeps the build-wide
    # aux dir, which is what a caller with nothing to isolate wants.
    lanes = [(ln[0], ln[1], ln[2] if len(ln) > 2 else None) for ln in lanes]

    def one(label, cmds, lane_aux):
        buf = []
        for cmd in cmds:
            if cancel.is_set():
                break
            _run_argv(cmd, tex_dir, buf.append, cancel, texinputs,
                      lane_aux or aux_dir, entry)
        with lock:
            done[0] += 1
            emit("TeXLib: %s finished (%d/%d).\n" % (label, done[0], len(lanes)))
        return buf

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(one, label, cmds, lane_aux)
                   for label, cmds, lane_aux in lanes]
        buffers = []
        for (label, _cmds, _lane_aux), fut in zip(lanes, futures):
            try:
                buffers.append((label, fut.result()))
            except Exception as exc:  # noqa: BLE001 - a lane must not kill the build
                emit("TeXLib: %s failed to run: %s\n" % (label, exc))
                buffers.append((label, []))

    for label, buf in buffers:
        emit("\nTeXLib: --- %s ---\n" % label)
        for line in buf:
            collect(line)


# --- Delegation to LaTeXTools (Tier C: complement, don't rebuild) ------------
def _delegate(window, command, args=None):
    """Invoke a LaTeXTools editor command by name. A silent no-op if LaTeXTools
    isn't installed (Sublime ignores an unknown command_name) -- the graceful
    degradation we want: the plugin still builds; only the editor extras rest on
    the companion package."""
    window.run_command(command, args or {})


def _same_path(a, b):
    """Path equality as the filesystem sees it (case-insensitive on Windows)."""
    return (os.path.normcase(os.path.normpath(a))
            == os.path.normcase(os.path.normpath(b)))


# The PDF the last build of each root resolved preferred_pdf to, so the on-demand
# View PDF / Forward Sync commands aim at the same copy the build opened instead
# of snapping back to <base>.pdf. Keyed by normalised root; a root not built this
# session simply isn't here and those commands fall back to plain delegation.
_PREFERRED_PDF = {}


def _remember_preferred(root, pdf):
    _PREFERRED_PDF[os.path.normcase(os.path.normpath(root))] = pdf


def _recall_preferred(root):
    """The preferred copy for `root`, or None -- also None once it is just
    <base>.pdf, which the plain LaTeXTools delegation already handles."""
    pdf = _PREFERRED_PDF.get(os.path.normcase(os.path.normpath(root)))
    if not pdf or _same_path(pdf, os.path.splitext(root)[0] + ".pdf"):
        return None
    return pdf if os.path.exists(pdf) else None


def _viewer_forward_sync(view, pdf):
    """Forward-sync the viewer to `view`'s cursor, inside `pdf`.

    A deliberate exception to Tier C's couple-by-command-name rule, because the
    command channel provably cannot express this: read LaTeXTools' jumpto_pdf and
    its `pdffile` is BUILT from get_tex_root() + get_jobname(), never taken as an
    argument -- so no combination of args aims it at a sliced copy. One layer
    down, the viewer PLUGIN takes the PDF as its first parameter
    (SumatraViewer.forward_sync runs `SumatraPDF -reuse-instance -forward-search
    <tex> <line> <pdf>`), and that IS the documented surface every viewer plugin
    implements -- sioyek, okular, skim and zathura all take the same signature --
    so reaching one level past the command stays viewer-agnostic.

    Works on a slice only because the builder cuts each one its own .synctex;
    without that, the viewer would have nothing to resolve the line against.

    Returns True if the sync was issued. Any failure -- no LaTeXTools, a moved
    module, a viewer without forward_sync -- returns False, and the caller falls
    back to opening the file plainly, i.e. to the behaviour before this existed.
    """
    get_viewer = None
    for modpath in ("LaTeXTools.latextools.jumpto_pdf",   # modern layout
                    "LaTeXTools.jumpToPDF"):              # legacy layout
        try:
            get_viewer = importlib.import_module(modpath).get_viewer
            break
        except Exception:  # noqa: BLE001 - absent/renamed: try the next
            continue
    if get_viewer is None:
        return False
    try:
        row, col = view.rowcol(view.sel()[0].end())
        # +1 mirrors jumpto_pdf's own `row += 1`: SyncTeX lines are 1-based.
        get_viewer().forward_sync(pdf, view.file_name(), row + 1, col,
                                  keep_focus=False)
        return True
    except Exception:  # noqa: BLE001 - best-effort; caller falls back
        return False


def _forward_sync_enabled():
    """LaTeXTools' own forward_sync setting -- honored so a post-build sync into
    a preferred copy is exactly as opt-in as one into <base>.pdf."""
    lt = sublime.load_settings("LaTeXTools.sublime-settings")
    return bool(lt.get("forward_sync", True))


def _same_document(view, root):
    """True if `view` still belongs to the document rooted at `root`.

    Compared by tex ROOT, not by view identity: an `\\input` child carrying a
    matching `%!TeX root` IS the built document (a forward sync from it lands in
    the right PDF), while a sibling .tex in another tab is not."""
    if not _is_tex(view):
        return False
    view_root, _ = _resolve_root(view)
    if not view_root:
        return False
    return _same_path(view_root, root)


def _keep_focus():
    """Re-focus Sublime after the by-path PDF open below.

    latextools_view_pdf always hands the viewer keep_focus=False -- only
    jumpto_pdf honors the setting -- and Sumatra pops to the front regardless, so
    on that path we run LaTeXTools' own focus hack ourselves (a delayed
    bring_to_front on the ST window), reading its keep_focus /
    disable_focus_hack / <platform>.keep_focus_delay settings so both post-build
    paths behave the same."""
    lt = sublime.load_settings("LaTeXTools.sublime-settings")
    if not lt.get("keep_focus", True) or lt.get("disable_focus_hack", False):
        return
    try:
        delay = float((lt.get(sublime.platform()) or {}).get("keep_focus_delay", 1.0))
    except (AttributeError, TypeError, ValueError):
        delay = 1.0

    def _front():
        # Resolved when the timer fires, like LaTeXTools' own focus_st: if the
        # user has moved to another ST window by then, that is the one to raise.
        win = sublime.active_window()
        if win:
            win.bring_to_front()

    sublime.set_timeout(_front, int(delay * 1000))


def _post_build_view(window, root, pdf=None):
    """After a successful build, open/refresh the PDF and forward-sync. Gated by
    the TeXLib open_pdf_on_build setting (default on).

    `root` is the document that was BUILT -- captured when the build started, not
    read back off the window when it ends. Builds are async and this runs at the
    end of one: LaTeXTools' jumpto_pdf resolves its target from
    window.active_view() at call time, so delegating blindly launched the viewer
    on whatever tab the user had switched to meanwhile (another .tex file's PDF),
    or -- if that tab wasn't a .tex file at all -- nothing, silently.

    So we delegate only while the active view still belongs to the built
    document: the case where jumpto_pdf resolves the right PDF and its forward
    sync has a cursor worth syncing from. Otherwise we open the built PDF by
    explicit path (latextools_view_pdf takes a "file" arg) with no forward sync
    -- the cursor that would drive one is in a different document now.

    `pdf` is the copy the preferred_pdf setting resolved to (see
    TexlibBuild.preferred_pdf_path), already checked to exist. When it is a
    SLICED copy rather than <root>.pdf, jumpto_pdf is unusable -- that command
    builds its own target from the tex root and cannot be aimed elsewhere, so
    taking its branch would pull the combined PDF to the front and undo the
    preference. Both of the things it does for us are still done, just directly:
    the copy is opened by path, and the forward sync goes through the viewer
    plugin underneath it (_viewer_forward_sync), gated on the same LaTeXTools
    forward_sync setting jumpto_pdf itself reads. So a preferred slice is not a
    second-class target -- both directions of SyncTeX work in it."""
    settings = sublime.load_settings("TeXLib.sublime-settings")
    if not settings.get("open_pdf_on_build", True):
        return
    built_pdf = os.path.splitext(root)[0] + ".pdf"
    target = pdf or built_pdf
    _remember_preferred(root, target)
    if not _same_path(target, built_pdf):
        view = window.active_view()
        synced = (_same_document(view, root) and _forward_sync_enabled()
                  and _viewer_forward_sync(view, target))
        if not synced:
            # No cursor worth syncing from (another tab), the setting is off, or
            # the viewer plugin was unreachable -- just put the copy up.
            _delegate(window, "latextools_view_pdf", {"file": target})
        _keep_focus()
        return
    if _same_document(window.active_view(), root):
        _delegate(window, "latextools_jumpto_pdf")
        return
    _delegate(window, "latextools_view_pdf", {"file": built_pdf})
    _keep_focus()


class TexlibBuildCommand(sublime_plugin.WindowCommand):
    """Native TeXLib build. Palette: "TeXLib: Build ..."; arg {"mode": "<token>"}."""

    def run(self, mode="default"):
        view = self.window.active_view()
        if not _is_tex(view):
            sublime.status_message("TeXLib: not a LaTeX document.")
            return
        if mode not in MODE_TOKENS:
            sublime.error_message("TeXLib: unknown build mode %r." % mode)
            return
        if view.is_dirty():
            view.run_command("save")  # the engine reads the file from disk
        root, src = _resolve_root(view)
        if not root:
            sublime.error_message("TeXLib: save the document before building.")
            return
        if _build_active(root):
            sublime.status_message(
                "TeXLib: a build for %s is already running." % os.path.basename(root))
            return
        engine = _raw_engine(src)
        tex_dir = os.path.dirname(root)

        panel = _panel(self.window, root, tex_dir)
        window = self.window
        base = os.path.basename(root)   # display name (status bar, report header)
        log_path = _aux_log_path(root)   # the engine's <jobname>.log

        settings = sublime.load_settings("TeXLib.sublime-settings")
        # Quick-preview default: the plain build (mode "default", i.e. Ctrl+B /
        # the Build menu entry) honors default_build_mode. "quick" runs a single
        # fast pass (cross-refs / "page X of Y" may be stale) for tight authoring
        # loops; "full" or unset runs the settling 2-pass build. Only "default"
        # is remapped -- explicit modes (key/solutions/quick/full/...) pass
        # through untouched, so "Build — Full" always forces a settling build.
        if mode == "default":
            _dbm = str(settings.get("default_build_mode") or "default").strip().lower()
            if _dbm in ("quick", "full"):
                mode = _dbm
        # Panel visibility, LaTeXTools-style: 'errors' (default) surfaces the panel
        # only on failure, as a condensed report; 'always' streams the raw log
        # live; 'never' keeps it hidden (status bar only).
        show_mode = (settings.get("show_panel_on_build") or "errors").lower()
        show_raw = show_mode == "always"

        def emit(text):
            # Only stream to the panel in 'always' mode; 'errors'/'never' collect
            # quietly and write a condensed report at the end (see on_finish).
            if show_raw:
                sublime.set_timeout(lambda t=text: _echo(panel, t), 0)

        if show_raw:
            sublime.set_timeout(lambda: _show_panel(window, root), 0)
        view.set_status("texlib_build", "TeXLib: building %s..." % base)

        # TEXINPUTS: cross-package builds need the library root on the path.
        # An explicit setting always wins; otherwise derive it from where this
        # package lives, so a plugin installed without the standalone installer
        # can still resolve the classes instead of failing every build at
        # \documentclass. Resolved on the main thread.
        texinputs = _resolve_texinputs(settings.get("texinputs") or _derive_texinputs())

        host = texlib_build.TexlibBuild(
            tex_root=root, engine=engine,
            options=["--texlib-mode=%s" % mode], display=emit,
        )
        # The format-cache dump is spawned by the core itself, not yielded here,
        # so it never sees the TEXINPUTS _run_argv_once injects per command.
        host.texinputs = texinputs
        # Build toggles: the native host has no LaTeXTools builder_settings, so
        # feed the sublime settings in (the brain's _setting_on reads them first,
        # else falls back to the matching TEXLIB_* env vars).
        # The build knobs TeXLib.sublime-settings documents belong here too:
        # without them the native host read only the TEXLIB_* env vars, so a
        # setting the file presents as working did nothing in the editor.
        toggles = {}
        for _k in BUILD_SETTINGS:
            _v = settings.get(_k)
            if _v is not None:
                toggles[_k] = _v
        if toggles:
            host.builder_settings = toggles
        emit("TeXLib native build [%s] -- %s\n" % (mode, base))
        _sw = _shadow_warning_line(settings)
        if _sw:
            sublime.status_message(_sw)
            emit(_sw + "\n")

        # Which of the build's PDFs to put in front of you afterward. Read here,
        # on the main thread, and resolved against what the build produced once
        # it has (a multi-copy exam's _A_solutions.pdf only exists post-slice).
        preferred = settings.get("preferred_pdf")

        # Early preview: the core offers <base>.pdf the moment the base compile
        # ends, before the tagged twins and the variant lanes it does not affect.
        # Held so on_success can tell "already showing this exact file" from
        # "the preference resolved somewhere else".
        early = {"pdf": None}

        def preview_ready(pdf):
            """Open the base PDF mid-build. Runs in the build worker.

            Declined when the preference is going to resolve to some OTHER copy:
            swapping the viewer from the base PDF to a sliced one halfway through
            is worse than waiting for the right file. With preferred_pdf unset or
            "combined" -- the default, and the only value forward sync can aim at
            -- the early file IS the final one, so there is nothing to swap.
            """
            if not settings.get("open_pdf_early", True):
                return
            if not settings.get("open_pdf_on_build", True):
                return
            want = (preferred or "combined").strip().lower()
            if want not in ("", "combined", "default", "main"):
                return
            early["pdf"] = pdf
            emit("TeXLib: %s is ready -- opening it now; the accessible and "
                 "variant copies keep building.\n" % os.path.basename(pdf))
            sublime.set_timeout(lambda: _post_build_view(window, root, pdf), 0)

        host.preview_ready = preview_ready

        def on_success():
            # Post-build PDF open + forward sync (Tier C). `root` rides along:
            # the active view may be a different document by the time this runs.
            pdf = host.preferred_pdf_path(preferred)
            # Already up from the early preview, and untouched since: opening it
            # again only steals focus a second time. SyncTeX is the one thing
            # that changed underneath it, and the viewer picks that up on its
            # own the next time it is asked to sync.
            if early["pdf"] and _same_path(early["pdf"], pdf):
                _remember_preferred(root, pdf)
                return
            sublime.set_timeout(lambda: _post_build_view(window, root, pdf), 0)

        def on_finish(state, error_lines, warning_lines):
            # Runs in the worker; marshal all UI changes to the main thread.
            keyfit = list(getattr(host, "keyfit_summary", None) or [])

            def apply():
                if state == "cancelled":
                    view.set_status("texlib_build", "TeXLib: build cancelled.")
                elif state == "error":
                    view.set_status(
                        "texlib_build", "TeXLib: build failed -- %d error(s)"
                        % (len(error_lines) or 1))
                    if show_mode != "never":
                        # Condensed, colored report. In 'errors' mode the panel
                        # was otherwise empty; in 'always' this appends after the
                        # streamed raw log.
                        _echo(panel, _build_report(
                            base, error_lines, warning_lines, log_path, keyfit))
                        _show_panel(window, root)
                elif keyfit:
                    # An inline key whose solutions did not fit is the one
                    # warning a successful build shows the panel for: the PDF
                    # looks finished, and only this says that its pages no
                    # longer match the student copy's.
                    view.set_status(
                        "texlib_build",
                        "TeXLib: built %s — the key does not match the student "
                        "copy (%d place(s))" % (base, len(keyfit)))
                    if show_mode != "never":
                        _echo(panel, _build_report(
                            base, [], warning_lines, log_path, keyfit))
                        _show_panel(window, root)
                else:  # ok
                    nwarn = len(warning_lines)
                    if nwarn:
                        # Success-with-warnings: report the count, and DON'T
                        # silently swallow them -- populate this build's panel
                        # with a warnings-only report so "Show Build Output" has
                        # something useful (we don't steal focus by popping it on
                        # a successful build).
                        view.set_status(
                            "texlib_build",
                            "TeXLib: built %s — %d warning(s)" % (base, nwarn))
                        if show_mode == "errors":
                            _echo(panel, _build_report(
                                base, [], warning_lines, log_path))
                    else:
                        view.set_status("texlib_build", "TeXLib: built %s" % base)
                        if show_mode != "always":
                            _hide_panel(window, root)
                sublime.set_timeout(
                    lambda: view.erase_status("texlib_build"),
                    8000 if state == "error" or keyfit else 4000)
            sublime.set_timeout(apply, 0)

        cancel = threading.Event()
        entry = {"thread": None, "cancel": cancel, "procs": set(),
                 "panel": _panel_name(root), "view": view, "base": base,
                 "step": None, "frame": 0}
        th = threading.Thread(
            target=self._drive,
            args=(host, tex_dir, emit, cancel, texinputs, root, entry,
                  on_success, on_finish),
        )
        th.daemon = True
        entry["thread"] = th
        # Register atomically, replacing any finished entry for this root. The
        # _build_active guard above already refused a still-running same-doc build.
        with _builds_lock:
            _builds[root] = entry
        th.start()
        _spin_ensure()  # animate the status bar until this (and any peer) build ends

    def is_enabled(self):
        return _is_tex(self.window.active_view())

    def _drive(self, host, tex_dir, emit, cancel, texinputs, root, entry,
               on_success=None, on_finish=None):
        """Consume the brain's commands() coroutine: run each yielded argv, feed
        its output back via host.out, resume, collecting file:line errors from the
        stream to classify the outcome (ok / error / cancelled). _postprocess runs
        inside commands(), so reaching StopIteration means the build is done."""
        gen = host.commands()
        error_lines = []
        aux_error_lines = []
        warning_lines = []
        fatal = [False]

        def collect(line):
            emit(line)
            s = line.rstrip("\r\n")
            m = RESULT_RE.match(s)
            if m:
                fatal[0] = True
                # Source-file errors are the actionable ones; a generated .aux
                # is noise NEXT to one. Held aside rather than dropped -- when
                # an .aux error is all there is, it is the only account of the
                # failure, and the build otherwise reported none at all.
                if not m.group(1).lower().endswith(".aux"):
                    error_lines.append(s)
                else:
                    aux_error_lines.append(s)
            elif FATAL_RE.search(s):
                fatal[0] = True
            elif WARNING_RE.search(s) and len(warning_lines) < 500:
                warning_lines.append(s)

        # Opt the core into parallel variant lanes. The core calls this only if
        # it is present, so the LaTeXTools adapter -- which is driven by
        # LaTeXTools' own serial runner and never gets one -- keeps building
        # exactly as before.
        host.run_parallel = lambda lanes, jobs: _run_lanes(
            lanes, jobs, tex_dir, collect, cancel, texinputs,
            getattr(host, "_aux_target", None), entry, emit)

        state = "error"
        try:
            item = next(gen)
            while True:
                cmd, msg = item
                entry["step"] = msg.rstrip(". …")  # current step for the spinner
                emit(msg + "\n")
                # Undo point for a pass the brain may declare a probe -- see
                # TexlibBuildCore's _forget_last_pass contract.
                mark = (len(error_lines), len(warning_lines), fatal[0],
                        len(aux_error_lines))
                host.out = _run_argv(cmd, tex_dir, collect, cancel, texinputs,
                                     getattr(host, "_aux_target", None), entry)
                if cancel.is_set():
                    emit("TeXLib: build cancelled.\n")
                    state = "cancelled"
                    break
                item = next(gen)
                if getattr(host, "_forget_last_pass", False):
                    host._forget_last_pass = False
                    del error_lines[mark[0]:]
                    del warning_lines[mark[1]:]
                    fatal[0] = mark[2]
                    del aux_error_lines[mark[3]:]
        except StopIteration:
            # Failures the core found for itself after a compile (a lane whose
            # PDF has no bibliography) never pass through collect(), which only
            # sees engine output. See TexlibBuildCore.build_errors.
            for message in getattr(host, "build_errors", None) or ():
                error_lines.append("TeXLib: " + message)
                fatal[0] = True
            if fatal[0] and not error_lines and aux_error_lines:
                error_lines.append("TeXLib: the failure is in a generated .aux "
                                   "file, not in the source. Delete it and "
                                   "build again; an .aux is regenerated.")
                error_lines.extend(aux_error_lines)
            state = "error" if fatal[0] else "ok"
        except Exception as exc:  # noqa: BLE001 - never let the worker die silently
            emit("TeXLib: build driver error: %s\n" % exc)
            state = "error"
        finally:
            with _builds_lock:
                _builds.pop(root, None)
        if state == "ok" and on_success:
            if os.path.exists(os.path.join(tex_dir, host.base_name + ".pdf")):
                on_success()
        if on_finish:
            on_finish(state, error_lines, warning_lines)


def _kill_entry(entry):
    if entry.get("cancel"):
        entry["cancel"].set()
    # Every live lane, not just the most recent process: a parallel fan-out has
    # several engines running, and killing one left the rest to finish.
    with _procs_lock:
        procs = list(entry.get("procs") or ())
    for proc in procs:
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass


class TexlibCancelBuildCommand(sublime_plugin.WindowCommand):
    """Cancel the build for the ACTIVE document. Different documents build
    concurrently, so this targets only the active view's build; use "Cancel All
    Builds" to stop every running build at once."""

    def _root(self):
        view = self.window.active_view()
        root, _ = _resolve_root(view) if view else (None, "")
        return root

    def run(self):
        root = self._root()
        with _builds_lock:
            entry = _builds.get(root)
        if not entry:
            sublime.status_message("TeXLib: no build running for this document.")
            return
        _kill_entry(entry)
        sublime.status_message("TeXLib: cancelling build...")

    def is_enabled(self):
        return _build_active(self._root())


class TexlibCancelAllBuildsCommand(sublime_plugin.WindowCommand):
    """Cancel every running native build."""

    def run(self):
        with _builds_lock:
            entries = list(_builds.values())
        for entry in entries:
            _kill_entry(entry)
        sublime.status_message("TeXLib: cancelling all builds...")

    def is_enabled(self):
        with _builds_lock:
            return any(e["thread"] and e["thread"].is_alive()
                       for e in _builds.values())


class TexlibBuildPickCommand(sublime_plugin.WindowCommand):
    """Quick-panel mode picker -> dispatches to texlib_build."""

    def run(self):
        items = [[cap, blurb] for (_tok, cap, blurb) in MODES]

        def on_done(i):
            if i >= 0:
                self.window.run_command("texlib_build", {"mode": MODES[i][0]})

        self.window.show_quick_panel(items, on_done)

    def is_enabled(self):
        return _is_tex(self.window.active_view())


class TexlibViewPdfCommand(sublime_plugin.WindowCommand):
    """Open/refresh the built PDF in the configured viewer (delegates to
    LaTeXTools), or the copy preferred_pdf picked if the last build of this
    document resolved one -- otherwise this command would snap you back to the
    combined PDF the build had deliberately not opened."""

    def run(self):
        root, _ = _resolve_root(self.window.active_view())
        preferred = _recall_preferred(root) if root else None
        if preferred:
            _delegate(self.window, "latextools_view_pdf", {"file": preferred})
            return
        _delegate(self.window, "latextools_view_pdf")

    def is_enabled(self):
        return _is_tex(self.window.active_view())


class TexlibForwardSyncCommand(sublime_plugin.WindowCommand):
    """Jump from the cursor to the matching place in the PDF (delegates to
    LaTeXTools' jumpto_pdf; from_keybinding forces the forward sync).

    Aimed at the preferred copy when the last build resolved one -- same reason
    as View PDF above, and it works because that copy has its own .synctex."""

    def run(self):
        view = self.window.active_view()
        root, _ = _resolve_root(view)
        preferred = _recall_preferred(root) if root else None
        if preferred and _viewer_forward_sync(view, preferred):
            return
        _delegate(self.window, "latextools_jumpto_pdf", {"from_keybinding": True})

    def is_enabled(self):
        return _is_tex(self.window.active_view())


class TexlibBuildStatusCommand(sublime_plugin.WindowCommand):
    """List every running native build and its current step (parallel builds)."""

    def run(self):
        with _builds_lock:
            rows = [(e.get("base", os.path.basename(r)), e.get("step") or "starting…")
                    for r, e in _builds.items()
                    if e.get("thread") and e["thread"].is_alive()]
        if not rows:
            sublime.status_message("TeXLib: no builds running.")
            return
        items = [[b, "current step: %s" % s] for (b, s) in rows]
        self.window.show_quick_panel(items, lambda i: None)


class TexlibShowOutputCommand(sublime_plugin.WindowCommand):
    """Show the output panel for the active document's build (running or last).
    Makes the success-with-warnings report reachable without stealing focus."""

    def run(self):
        view = self.window.active_view()
        root, _ = _resolve_root(view) if view else (None, "")
        if not root:
            sublime.status_message("TeXLib: no document.")
            return
        self.window.run_command(
            "show_panel", {"panel": "output." + _panel_name(root)})

    def is_enabled(self):
        return _is_tex(self.window.active_view())


def plugin_loaded():
    print("TeXLib native plugin loaded (build + LaTeXTools delegation).")
