\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{texlib-autoexam}[2026/09/08 v0.9.0 AutoExam Class (Merged)]

% Per-document metadata may be passed in the class option list, e.g.
%   \documentclass[exam-number=5, exam-date={May 2, 2026}]{autoexam}
% Any option containing "=" is a metadata key=value pair (applied below, once the
% exam-meta keys and coursemeta have loaded, so document options win); every
% other option is forwarded to the base exam class. Metadata is read from
% \@raw@classoptionslist so values keep their spaces. \DeclareOption* only
% forwards the non-metadata options; the key=value ones pass through it (a no-op)
% so the kernel marks them used. Safe because no exam-class option uses key=value.
\DeclareOption*{%
	\@expandtwoargs\in@{=}{\CurrentOption}%
	\ifin@\else
		\PassOptionsToClass{\CurrentOption}{exam}%
	\fi
}
\ProcessOptions\relax

% Load the base class
\LoadClass[11pt]{exam}

% A class-option value containing a comma (e.g. exam-date={May 2, 2026}) is split
% by the kernel's option parser into a stray fragment ("2026") with no "=", which
% would be reported as an "unused global option". The real values are consumed
% from \@raw@classoptionslist below, so discard those spurious leftovers.
\AtEndOfClass{\global\let\@unusedoptionlist\@empty}

% Shared assessment setup (texlib-corepkg, texlib-build, course-metadata, the
% common aux packages, and the unified problem/part labels). Shared with quiz.
\RequirePackage{texlib-assessment}

% A key keeps its student copy's page unless the document says
% \keylayout{compact}. Only the preference is set here; texlib-build resolves it
% at \begin{document}, after the document's own \keylayout.
\TeXLib@keyinlinetrue

% PDF document title (PDF/UA clause 8.11.1) -- see course-metadata.sty.
\TeXLibDeclareDocTitle{\GetCourse\space\GetTerm\space Exam}

% Shared document-instructions mechanism (inline / file / default, file > inline
% > default). \TeXLibDeclareInstructions[autoexam-instructions]{exam} below mints
% \GetExamInstructions, \IfExamInstructions{File,Inline}, and
% \exam@input@userinstructions.
\RequirePackage{texlib-instructions}

% autoexam-only packages. enumitem is intentionally absent: it patches \list and
% breaks exam.cls's questions/parts.
\RequirePackage[export]{adjustbox}
\RequirePackage{subfigure}
\RequirePackage[subfigure]{tocloft}
\RequirePackage{array}
\RequirePackage{multirow}
\RequirePackage{multicol}
\RequirePackage[many]{tcolorbox}    % minimal-style solution box (matches didactic)
\RequirePackage{environ}            % capturing solution bodies

% Extra TikZ libraries (corepkg already loads arrows.meta/positioning/shapes.geometric)
\usetikzlibrary{datavisualization, datavisualization.formats.functions}

% In multi-version documents the exam class defines question@N / part@N@M labels
% once per version.  The LaTeX kernel reads \jobname.aux BEFORE \AtBeginDocument
% hooks fire, so we must redefine \@newl@bel here (at class-load time) — not in
% a hook — to suppress the "multiply defined" warnings during aux reading.
\def\@newl@bel#1#2#3{\global\@namedef{#1@#2}{#3}}
%
% Suppress the "Label(s) may have changed. Rerun." oscillation.  Because each
% version overwrites the same label names (question@N, part@N@M …), \@testdef
% always sees a mismatch between consecutive intermediate overwrites even when
% the aux is fully stable.  Exam documents never use \ref / \pageref, so the
% cross-reference change-detection provided by \@testdef is meaningless here.
\def\@testdef#1#2#3{}

% Hyperref setup is provided by texlib-corepkg.sty.

% SIUnitX Setup (only when package is available)
\ifdefined\sisetup
\sisetup{
	table-number-alignment=center,
	mode=math
}
\fi

% texlib-build (loaded via texlib-assessment) provides \ifsolutions, \ifkey,
% \ifrubric, \ifdraft, \ifstudent, \ifinstructor and the matching command-line
% toggles.

% Backward-compat aliases for autoexam's internal naming. Existing logic
% (and downstream documents) using \if@autoexam@rubric / \@autoexam@rubrictrue
% continues to work; new code should use \ifrubric / \rubrics.
%
% \let copies \ifrubric's meaning at the moment it runs, so this one is a
% snapshot: a \rubrics in the preamble flips \ifrubric and leaves the alias at
% \iffalse. The class itself therefore reads \ifrubric, and the alias is
% re-taken at \begin{document} so downstream code sees the preamble's setting.
\let\if@autoexam@rubric\ifrubric
\AtBeginDocument{\ifrubric\@ax@src@rubrictrue\fi\let\if@autoexam@rubric\ifrubric}
% A copy whose answers the version loop hides is the student's paper, so it
% shows no rubric either: \rubrics in the source asks for rubrics in the KEYS.
% A bare {commonerrors} block, \award marks and the cover's red "Rubrics" all
% read \ifrubric alone, and each one reached every blank copy of a build that
% declared \solutions and \rubrics. The loop calls this after it sets
% \ifsolutions for a copy; a document with no \solutions never reaches it, so a
% rubric raised on its own still shows.
\newif\if@ax@src@rubric
\newcommand{\@ax@copyrubric}{\ifsolutions\if@ax@src@rubric\rubrictrue\fi\else\rubricfalse\fi}
\let\@autoexam@rubrictrue\rubrictrue
\let\@autoexam@rubricfalse\rubricfalse

% Variants the builder may emit for an exam. No `student': autoexam reads no
% \ifstudent -- the blank copy is what the default build already produces, and
% the version loop emits it alongside the instructor copies in a `dual' build.
%
% `solutions-inline' is declared but never planned into a default set (see the
% same note in texlib-quiz.cls): PLANNED_VARIANTS excludes it, so declaring it
% costs no compile and only lets the planner say the mode exists on a document
% that uses {partsolution}. It matters here for the same reason it matters for a
% quiz -- texlib-solutions.sty keys \workbox and \stretch off \ifsolinline, so a
% plain `solutions' build drops the reserved answer space and no longer matches
% the blank copy's geometry.
\TeXLibDeclareVariants{solutions,instructor,solutions-inline,overview}

% Versioning is autoexam-specific (not part of texlib-build).
\newif\if@autoexam@versioned
\@autoexam@versionedfalse

% Handle Versions
% \theExamVersion is defined in EVERY autoexam document.  With no \versions and
% no forced \Version it is A: that label seeds the engine (\AtBeginDocument
% below) and is what \byversion and \vercase select, so changing it would redraw
% every existing exam that declares no versions.  The macro therefore cannot
% tell such a document from version A of a versioned one; \IfExamVersioned can.
\ifdefined\Version
	\newcommand{\theExamVersion}{\Version}
\else
	\newcommand{\theExamVersion}{A} % Default for editing
\fi

% \examversions{A, B, C}
%   Declares the exam versions for this document.
%   - Normal compile (no \Version forced): the class loops over every version
%     (and, under \solutions dual/only, every solutions copy) in ONE
%     compilation, producing a single collated PDF -- which the Sublime
%     builder then slices into <base>_A.pdf, <base>_B.pdf, ... afterward (see
%     \AutoExamVmapRecord below).
%   - Forced single version (\def\Version{A} on the command line): the class
%     runs only that one version/copy, producing just its own PDF directly.
\def\@autoexam@versions{}  % empty = edit/single-version mode
\newcommand{\examversions}[1]{%
	\ifdefined\directlua
		\def\@autoexam@versions{#1}%
		\@autoexam@versionedtrue%       % mark that explicit versions were declared
		\directlua{texlib.set_autoexam_versions('\luaescapestring{#1}')}%
		\typeout{AutoExam: Detected Versions: #1}%
	\else
		\ClassError{autoexam}{Multi-version exams require LuaLaTeX}{%
			\string\versions/\string\examversions builds randomized versions
			through a Lua engine (\string\directlua), which only exists under
			LuaLaTeX. Compile this document with lualatex.}%
	\fi
}
\let\versions\examversions              % \versions is the preferred short alias

% Source-level toggles \solutions, \keys, \rubrics, \drafts, \studentmode,
% \instructormode are provided by texlib-build (loaded above).
%
% Exam solution-build modes (override texlib-build's \solutions for exams).
% \AutoExamSolMode is read by the Lua version loop (autoexam_run_versions,
% problem_engine.lua) -- whether it collates every copy into one build, or a
% forced single version/copy (\def\Version{...} on the command line):
%   none -> student copies only (default)
%   dual -> student AND instructor copy of each version
%           (e.g. A, B, C, A-sol, B-sol, C-sol)
%   only -> instructor copies only
% \solutions / \justsolutions set the mode but do NOT force \solutionstrue: the
% version loop toggles \ifsolutions per copy and the builder passes \ShowSolutions
% per instructor job, so a student copy never leaks solutions.
\newif\if@ax@src@dual   % source \solutions seen
\newif\if@ax@src@only   % source \justsolutions seen
\def\AutoExamSolMode{none}
% \solutions always wins over \justsolutions, regardless of the order they are
% given: \justsolutions only sets `only' when \solutions has not been (and
% \solutions, whenever it runs, forces `dual').
\renewcommand{\solutions}{\@ax@src@dualtrue\def\AutoExamSolMode{dual}}
\newcommand{\justsolutions}{%
	\@ax@src@onlytrue
	\if@ax@src@dual\else \def\AutoExamSolMode{only}\fi
}
% \keys — source-level answer-key request. An exam's answer key IS its instructor
% copy, so \keys is exam-synonymous with \justsolutions (build the key copies
% only); it additionally raises \ifkey so the cover label reads "Answer Key". Like
% \justsolutions it does NOT force \solutionstrue here -- the version loop toggles
% \ifsolutions per (instructor-only) copy. The documented compile-time
% \def\ShowKey{} path above additionally sets \solutionstrue, so it also reveals
% the key in a plain no-\versions document.
\renewcommand{\keys}{\keytrue\justsolutions}
% Compile-time flags for the builders. \ShowSolutions already set \solutionstrue
% via texlib-build; record the matching mode. \ShowKey and \ShowJustSolutions are
% the instructor-ONLY compile-time flags: an exam's answer key IS its instructor
% copy, so both request an "only" build (the key copies alone, no blank student
% copy) and force \solutionstrue -- for a plain (no-\versions) document that single
% copy becomes the key; for a versioned one the loop emits one key per version.
% This is what makes \def\ShowKey{} (the documented answer-key build) reveal the
% solutions, MC answer letters, and -- with \ShowRubric -- the grading rubrics.
% \ShowSolutions (dual: blank student AND instructor copies) is the fuller build,
% so it is checked AFTER \ShowKey and wins if the two are ever combined.
\ifdefined\ShowKey           \def\AutoExamSolMode{only}\solutionstrue\fi
\ifdefined\ShowSolutions     \def\AutoExamSolMode{dual}\fi
\ifdefined\ShowJustSolutions \def\AutoExamSolMode{only}\solutionstrue\fi
% \ShowRubric implies \solutionstrue (see texlib-build.sty), so it needs a copy
% mode as well -- left at `none' the rubric would render into the one copy the
% builder then slices as the STUDENT PDF. Same `dual' as \ShowSolutions, and
% checked after it so combining the two is idempotent, not order-dependent.
\ifdefined\ShowRubric        \def\AutoExamSolMode{dual}\fi
% \InstructorMode is the builder's `instructor' variant, and it is checked LAST
% so it wins over the \ShowSolutions/\ShowRubric it always arrives with.
%
% `only', not `dual': in a variant fan-out the blank student copies have already
% been typeset and sliced by the BASE compile, so a dual instructor build would
% emit a second identical set and the slicer would write them straight over
% <base>_A.pdf. Emitting the instructor copies alone also keeps the per-version
% slice names unambiguous -- <base>_A_instructor.pdf beside the key's
% <base>_A_solutions.pdf. A hand-written \def\ShowSolutions{} with no
% \InstructorMode still means `dual', so nothing about the documented
% source-level workflow changes.
\ifdefined\InstructorMode    \def\AutoExamSolMode{only}\solutionstrue\fi
% If BOTH source commands were used, warn and keep dual (\justsolutions ignored).
\AtBeginDocument{%
	\if@ax@src@dual\if@ax@src@only
		\ClassWarning{autoexam}{%
			Both \string\solutions\space and \string\justsolutions\space were
			given.\MessageBreak \string\justsolutions\space is ignored:
			building student AND instructor copies%
		}%
	\fi\fi
}

% Cover-page build-mode word. Keyed on \ifinstructor, not \ifkey: after the
% 0.8.0 rename the STUDENT-facing key is the `solutions' build (\ShowKey), so
% labelling that cover "Answer Key" while the instructor copy said "Solutions"
% had the two exactly backwards against the mode that produced them.
%
% The instructor copy says so and stops there -- it always carries rubrics, so
% appending "and Rubrics" would be noise. A rubric raised on its own still
% announces itself, which is why that suffix survives on the other branch.
\newcommand{\@autoexam@solword}{%
	\ifinstructor
		Instructor Version%
	\else
		Solutions\ifrubric\space and Rubrics\fi
	\fi}

% The cover's name line and postscript (\maketitle). #1 is set on the rule,
% left-aligned in its 4in: empty on a student copy, the copy's label on an
% inline key. \@autoexam@namelabel is \smash'ed, so the line is as tall and as
% deep as an empty rule.
\newcommand{\@autoexam@nameline}[1]{%
	Name: \underline{\makebox[4in][l]{#1}}
	\vfill

}
\newcommand{\@autoexam@postscript}{%
	\ifthenelse{\equal{}{\GetExamPostscript}}%
		{}%
		{\textit{\GetExamPostscript}}}
\newcommand{\@autoexam@namelabel}{%
	\ifdefined\TeXLibGhostInk\else
		\hspace{1em}\smash{\large\textcolor{red}{\textbf{\@autoexam@solword}}}%
	\fi}

% texlib-problembank.sty loads problem_engine.lua and defines the shared
% machinery: \setvar/\setrng/\calcvar/\get, \pick* commands, \getlist/\geti/
% \foreachpick, \begin{problem} environment,
% \getproblem (+ aliases), \ppart, \@problem@item, \importproblem, and
% \providecommand defaults for \workbox and \autoexam@problem@sep.  Quiz.cls
% requires the same package; keeping the LaTeX glue in one place ensures the
% two classes can't drift.  See texlib-problembank.sty for the full API.
\RequirePackage{texlib-problembank}

% Shared solution box, grading-rubric overlay, {commonerrors}, the \workbox
% solution-suppress override, and the side-by-side multiple-choice key frame —
% all shared with quiz.cls so both classes render keys identically.  Loaded AFTER
% texlib-problembank so it can override that package's \@mcframe@* / \workbox
% defaults.
\RequirePackage{texlib-solutions}

% Float the MC "Answer" line to the bottom of its page group with a stretch-1 gap
% after the last option (the MC analogue of a free-response \workbox), so the
% problems spread evenly down the page.  Two macros because the two builds need
% different glue to reach the same place: the blank copy's rule floats on
% \@mc@answergap, while a key must use \@mc@keyanswergap -- texlib-solutions.sty
% collapses \stretch itself to 0pt under \ifsolutions (so a bank problem's bare
% \vspace{\stretch{n}} answer space can't shove the solution to the page bottom),
% which would make any \stretch-based gap a silent no-op in exactly the build it
% is meant for.  \vfill is the same "fill" glue order, reached without the
% neutered macro.  Set either to \relax to pack that build's problems at the top
% of the page instead.
\renewcommand{\@mc@answergap}{\vspace{\stretch{1}}}
\renewcommand{\@mc@keyanswergap}{\vfill}

% \begin{problems} / \begin{mcproblems} ... (repeatable Part sections)
%   The environments are defined once in texlib-problembank.sty (shared with
%   quiz.cls): each is an auto-numbered "Part N" section, used in any order/count,
%   threading the question number continuously.  autoexam supplies its page policy
%   through the two hooks the shared core calls:
%
%   \problems@begin@hook (on entry, after the Part counter is stepped):
%     - \clearpage so every Part starts on a fresh page -- UNLESS the section
%       just closed was an {mcproblems}, in which case the next section (of
%       either type) continues right on from the last MC problem; see
%       \if@texlib@prevmc below.
%     - at the FIRST section only (texlibpartno=1): reset the page counter to 1 so
%       Q1 lands on "page 1", step the per-copy footer id, install header/footer
%       slots; later sections continue the page number
%
%   \problems@end@hook (on exit):
%     - places \label{@lastqpage@<copy>} on the section's last page; the last
%       section's placement wins, giving the true denominator for the "X of N"
%       footer once \blankpage ships that page
%     - records whether THIS section was an {mcproblems} into \if@texlib@prevmc,
%       read by the next section's \problems@begin@hook
%
%   The shared core handles the parts common to both classes: the Part heading,
%   continuous question numbering, the inter-problem separator flag, the \newpage
%   patch, opening {questions}, and swapping \problem <-> \@problem@item.

% Per-copy id for the "X of N" footer.  Every typeset copy (each version, and in
% \solutions builds each student/instructor copy) gets a unique number, stepped
% once per copy (at the FIRST problem-section), so its last-page label
% \label{@lastqpage@<n>} is never overwritten by a different-length copy -- which
% previously made the denominator wrong (e.g. a 9-page copy showing "9 of 10").
\newcounter{autoexamcopyno}

% True once an {mcproblems} section has just closed; read (and implicitly
% cleared, by being overwritten) by the NEXT section's \problems@begin@hook to
% skip its \clearpage -- an MC section flowing straight into the following FR
% (or MC) section, rather than always forcing a fresh page.  Reset per copy
% (\@autoexam@resetsections) so a new version/instructor-student copy always
% starts its first section with a \clearpage regardless of how the previous copy
% ended.
\newif\if@texlib@prevmc
\@texlib@prevmcfalse

% \@autoexam@resetsections -- put the problem-section state back to its start:
% the Part counter, the question number carried from one section to the next,
% and the flag above.  The next section then opens Part I at question 1 and
% always \clearpages.
%   It has two callers.  \AutoExamBeginCopy runs it before every copy the
%   version loop typesets: the loop is what knows where a copy starts.  While
%   only \maketitle ran these resets, a versioned document with no cover page
%   numbered straight through its copies.  Two versions of a one-problem exam
%   with keys read Problem 1 to Problem 4 on their four copies, headed Part I
%   to Part IV, with footers "1 of 4" to "4 of 4".
%   \maketitle runs it as well.  A document may set a second cover inside one
%   copy to open a second exam, and a document the loop does not typeset (no
%   \versions, or the single-copy fast path) has no other reset.
%   Not reset here: the page number, the header and footer slots and the
%   marks.  The two callers want different values.  \maketitle empties them
%   itself, for its cover and the pages before the first section.
%   \AutoExamBeginCopy puts back what the document started with
%   (\@autoexam@restorepagestate).
\newcommand{\@autoexam@resetsections}{%
	\setcounter{texlibpartno}{0}%
	\setcounter{@texlib@qcarry}{0}%
	\global\@texlib@prevmcfalse
}

% \@autoexam@savepagestate, \@autoexam@restorepagestate -- what a copy starts
% with: the page number, the header and footer slots and the marks.
%   The class changes all of them while it sets a copy.  The first
%   problem-section sets the page number to 1 and redefines \@lhead, \@chead,
%   \@rhead, the first-page head rule, \@cfoot, \run@chead and \run@cfoot
%   (\problems@begin@hook).  \blankpage and \scorepage empty the two running
%   slots.  Every section heading and every \blankpage sets a mark.
%   \maketitle sets the page number to 1, empties the same slots and sets an
%   empty mark, and nothing else put any of it back.  In a copy with no cover
%   page, text before the first section printed under whatever the copy before
%   it left: the second copy of a two-page exam read "Exam 1" and "Part II ---
%   Multiple Choice" above that text and "3 of 2" below it.
%   \@autoexam@savepagestate records the page number and those slots when
%   \begin{document} ends, after anything the preamble set.
%   \@autoexam@restorepagestate puts them back and clears the marks, and
%   \AutoExamBeginCopy runs it: a page set before the first section reads on
%   every copy as it does on the first.  A copy that opens on \maketitle is
%   not changed, since the cover sets all of this again, and neither is one
%   that opens on a headed section.  An unheaded section (\begin{problems}*)
%   sets no mark, so its pages were headed by the last mark of the copy
%   before, "Scratch Work" after a \blankpage; they are now headed as on the
%   first copy.
%   Not saved: the slots the class never changes (the left and right footers,
%   the left and right running headers, the other three rules).  A body that
%   redefines one of them hands it to the next copy, as before.
\newcommand{\@autoexam@savepagestate}{%
	\xdef\@autoexam@start@page{\the\c@page}%
	\global\let\@autoexam@start@lhead\@lhead
	\global\let\@autoexam@start@chead\@chead
	\global\let\@autoexam@start@rhead\@rhead
	\global\let\@autoexam@start@cfoot\@cfoot
	\global\let\@autoexam@start@runchead\run@chead
	\global\let\@autoexam@start@runcfoot\run@cfoot
	\if@headrule
		\gdef\@autoexam@start@headrule{\global\@headruletrue}%
	\else
		\gdef\@autoexam@start@headrule{\global\@headrulefalse}%
	\fi
}
\newcommand{\@autoexam@restorepagestate}{%
	\global\c@page\@autoexam@start@page\relax
	\global\let\@lhead\@autoexam@start@lhead
	\global\let\@chead\@autoexam@start@chead
	\global\let\@rhead\@autoexam@start@rhead
	\global\let\@cfoot\@autoexam@start@cfoot
	\global\let\run@chead\@autoexam@start@runchead
	\global\let\run@cfoot\@autoexam@start@runcfoot
	\@autoexam@start@headrule
	\@autoexam@clearmarks
}
% \@autoexam@clearmarks -- forget every mark set so far, without setting one.
%   \markboth{}{} is what \maketitle uses, and it is wrong here.  A mark is a
%   node, and it ships with the next page that has something on it.  When a
%   copy opens on a section nothing ships before that section's first page, so
%   the empty mark lands there ahead of the section heading's mark, and
%   \rightmark reads the FIRST mark on a page.  Built that way, all four copies
%   of vmap-test lose the section label from their header.  \maketitle is safe
%   because its cover is a page of its own.
%   What \rightmark reads depends on the kernel.  From LaTeX 2025-06-01 it is
%   the kernel's record of the page region, which \mark_clear_structure:n
%   empties.  Before that it is TeX's \firstmark, which LuaTeX's \clearmarks
%   empties.  Both run when they exist, and each was checked alone: the first
%   is the one that clears the header on the 2026 kernel, the second with
%   latexrelease rolled back to 2024-11-01.
\ExplSyntaxOn
\cs_new_protected:Npn \@autoexam@clearmarks
	{
		\cs_if_exist:NT \tex_clearmarks:D { \tex_clearmarks:D \c_zero_int }
		\cs_if_exist:NT \mark_clear_structure:n { \mark_clear_structure:n { page } }
	}
\ExplSyntaxOff

% True while the cover's date line is being emitted (see \maketitle): the
% build-mode label under it needs to know whether there is a line to break from.
\newif\if@autoexam@dateline

% Multi-section page policy.  An exam may contain several problem-sections
% ({mcproblems}, {problems}, ...) in document order.  The shared core steps
% \texlibpartno BEFORE calling this hook, so texlibpartno=1 marks the FIRST
% section of the copy.  The first section resets the page counter to 1 and
% installs the per-copy footer; every section \clearpages so each Part starts on
% a fresh page, EXCEPT one immediately following an {mcproblems} (see
% \if@texlib@prevmc); the page NUMBER runs continuously across all sections
% either way.
\renewcommand{\problems@begin@hook}{%
	% Ship any pending page (the title page, a \blankpage scratch leaf, or the
	% previous section's last page) -- unless that previous section was an
	% {mcproblems}, which this section continues right on from.
	\if@texlib@prevmc\else\clearpage\fi
	\ifnum\value{texlibpartno}=\@ne
		% ---- first section of the copy: reset numbering + install header/foot --
		\setcounter{page}{1}%
		% Q1 is "page 1"; restore the first-page header slots to match the running
		% header.  \global throughout: page 1 of the copy may not ship until a
		% LATER section's \clearpage (short first section, or -- since an
		% {mcproblems} no longer forces one -- the next section continuing on
		% the same page), by which point this environment's own group (and any
		% plain \def make here) has already closed.
		\gdef\@lhead{\bfseries\GetExamTitle}%
		% Center: this page's points on a copy that shows solutions, nothing on
		% a student copy (see \@autoexam@pagepoints).  Decided here, not in the
		% slot: the header is set when the page ships, and the last page of a
		% copy can ship after the loop has moved \ifsolutions on to the next.
		\ifsolutions
			\gdef\@chead{\@autoexam@pagepoints}%
		\else
			\gdef\@chead{}%
		\fi
		\gdef\@rhead{\rightmark}%
		\global\@headruletrue%
		% Per-copy "X of N": freeze THIS copy's id into the footer denominator.
		\stepcounter{autoexamcopyno}%
		\xdef\@cfoot{%
			\noexpand\thepage\noexpand\space of\noexpand\space\noexpand\@ifundefined{r@@lastqpage@\theautoexamcopyno}{\noexpand\numpages}{\noexpand\pageref*{@lastqpage@\theautoexamcopyno}}%
		}%
		\global\let\run@chead\@chead
		\global\let\run@cfoot\@cfoot
	\fi
}

% Place the last-page label at EVERY section end.  autoexamcopyno is constant
% within a copy (stepped only at the first section), so the FINAL section's
% placement wins and records the true last problem page for "X of N".  Also
% record whether THIS section was an {mcproblems} (\if@texlib@cursectionmc,
% set by the shared core in texlib-problembank.sty) so the NEXT section's
% \problems@begin@hook knows whether to skip its \clearpage; \global since this
% must survive past this environment's own group closing.
\renewcommand{\problems@end@hook}{%
	\label{@lastqpage@\theautoexamcopyno}%
	\if@texlib@cursectionmc\global\@texlib@prevmctrue\else\global\@texlib@prevmcfalse\fi
}

% The part label appears BOTH in the body (the shared core's "Part N -- Label"
% \section*, unchanged) and in the right header, so a reader who opens to any
% page still knows which part they are in.  The heading is what the shared core
% would emit on its own; the \markboth is what the header slots read back through
% \rightmark (see \runningheader / \problems@begin@hook).
%
% A mark rather than a plain \gdef because the two are NOT equivalent on one
% page: \problems@begin@hook skips its \clearpage after an {mcproblems} (see
% \if@texlib@prevmc), so Part I can end and Part II begin on the SAME page.  A
% global macro is expanded at shipout and would head that shared page with
% Part II; \rightmark expands \firstmark -- the mark in force at the TOP of the
% page -- so the page is headed by the part it opens in.  Pages with no mark of
% their own inherit the previous page's, which is what carries the label across
% a multi-page part.  The mark is placed BEFORE the heading so a part that starts
% a page marks that page, not the previous one.
\renewcommand{\texlib@partheading}[1]{%
	\markboth{#1}{#1}%
	\section*{\hspace*{-\@totalleftmargin}#1}%
}

% \loadbank is provided by texlib-problembank.sty.  Multi-version mode is
% handled by the engine's pbank_suppress_redirect flag, set by
% autoexam_run_versions before the version loop iterates.

% \shuffle (and \shuffle[pages]) is provided by texlib-problembank.sty
% (shared with quiz).  The autoexam version loop reads its flag to reorder
% problems per version; the engine also shuffles each MC problem's options.
% \shuffle[pages] permutes whole PAGES instead of individual problems, which is
% what a page-laid-out exam wants: every version then prints the same pages in a
% different order, so none of them can overflow.

% The multiple-choice key frame (\@mcframe@* side-by-side override) and the
% left-shifted \choiceshook are provided by texlib-solutions.sty (shared with
% quiz).

% \byversion{A content}{B content}{C content}
%   Three-version convenience: typesets the argument matching the current
%   \theExamVersion (A/B/C).  Versioning is NOT limited to three — the version
%   loop, \shuffle, and seeding all handle any number of versions.  This
%   command is just the 3-arg shorthand; for a version beyond C it falls back to
%   the A argument (its question ORDER still varies via \shuffle).  For
%   version-specific content at any number of versions, use \vercase.
\long\def\@byv@A#1#2#3{#1}
\long\def\@byv@B#1#2#3{#2}
\long\def\@byv@C#1#2#3{#3}
% The conditional is closed BEFORE the chosen argument is typeset, so
% \byversion expands to that argument and nothing after it. It used to typeset
% inside the \ifcsname with \else...\fi still ahead: a \foreach in an argument
% took \else as its loop body, and an & in an align* row ended the cell inside
% the conditional ("Incomplete \ifcsname").
\newcommand{\byversion}[3]{%
	\ifcsname @byv@\theExamVersion\endcsname
		\expandafter\@firstoftwo
	\else
		\expandafter\@secondoftwo
	\fi
	{\csname @byv@\theExamVersion\endcsname{#1}{#2}{#3}}%
	{#1}%
}
% \vercase{ver}{content}
%   Typeset content only when the current version equals ver (any version label).
%   Composes for any number of versions:
%     \vercase{A}{...}\vercase{B}{...}\vercase{D}{...}
\newcommand{\vercase}[2]{%
	\edef\@vc@cur{\theExamVersion}%
	\edef\@vc@want{#1}%
	\ifx\@vc@cur\@vc@want #2\fi
}
% \IfExamVersioned{versioned}{unversioned}
%   The first branch when the document called \versions (or \examversions), the
%   second otherwise; expandable.  texlib-problembank.sty documents the query
%   and supplies the second branch for the classes that have no versions.
%   A \Version forced on a document that declares none still takes the second
%   branch: \theExamVersion is then a label the document never declared.
\renewcommand{\IfExamVersioned}{%
	\if@autoexam@versioned
		\expandafter\@firstoftwo
	\else
		\expandafter\@secondoftwo
	\fi
}

% \importproblem is provided by texlib-problembank.sty.

% --- Initialization ---

% Seed the per-version RNG, then auto-load any course-level bank (the bank
% resolution itself is shared — see \pbank@load@coursebank in texlib-problembank).
\AtBeginDocument{%
	\directlua{texlib.set_exam_seed('\theExamVersion')}%
	\pbank@load@coursebank
}

% Version loop hook — fires at the very end of \begin{document} setup,
% just before TeX would start reading the document body from the source file.
% Sprints all version bodies + \enddocument onto the input stack so the
% source body is never processed directly.
\AddToHook{begindocument/end}{%
	% Point-total sanity check: warn when the regular-problem points don't match
	% the declared total (\meta{points}, default 100; extra credit excluded).
	% Runs in every build mode (independent of the version loop below).
	\directlua{texlib.autoexam_check_points("\luaescapestring{\GetExamPoints}")}%
	% What every copy starts with, recorded before the loop sets the first one.
	\@autoexam@savepagestate
	% Unconditional: the Lua function checks #autoexam_versions == 0 and
	% returns immediately when no versions are declared.  Keeping the TeX
	% side conditional-free avoids an open \ifx on the stack when Lua
	% sprints \enddocument, which would otherwise produce a benign but
	% confusing "incomplete \ifx" warning. The overview build takes the other
	% branch, which also ends the document from Lua; \@firstoftwo picks it with
	% the conditional already closed.
	\IfMetaTrueTF{exam-overview}{\TeXLibNoteOverview}{}%
	\ifdefined\ShowOverview
		\expandafter\@firstoftwo
	\else
		\expandafter\@secondoftwo
	\fi
	{\directlua{texlib.autoexam_overview()}}%
	{\directlua{texlib.autoexam_run_versions()}}%
}

% ==============================================================================
% Exam overview: the "what to expect" handout
% ==============================================================================
% With exam-overview = true (a class option, \metasetup or coursemeta.tex) a
% default build also writes <base>_overview.pdf: the exam's title and date, how
% many problems on how many pages for how many points, the sections it covers,
% one row per problem saying what it asks and where to study it, and the exam's
% instructions. It is the `overview' build variant (\ShowOverview), and
% autoexam_overview in problem_engine.lua writes it from the exam's own body,
% so nothing on it can drift from the exam. No problem's statement is set.
%
% \problemoverview{<id>}{summary = ..., study = ..., section = ...}, in the
% preamble, says it for this exam; the bank's own summary/study/section keys
% are the fallback, then the problem's topic. Brace a value that holds a comma.
% In the body it does nothing, so it can also sit beside its \problem.
\NewDocumentCommand{\problemoverview}{ m +m }{%
	\directlua{texlib.set_problem_overview(
		"\luaescapestring{#1}", "\luaescapestring{\detokenize{#2}}")}%
}
\AtBeginDocument{\RenewDocumentCommand{\problemoverview}{ m +m }{}}
% \overviewtopic{<topic key>}{<words>} names a bank topic for the rows that fall
% back to it (`ibp' would otherwise read "Ibp"). Course-wide, in preamble.tex,
% which every class reads: texlib-coursemeta.sty defines it to do nothing.
\RenewDocumentCommand{\overviewtopic}{ m +m }{%
	\directlua{texlib.set_overview_topic(
		"\luaescapestring{#1}", "\luaescapestring{\detokenize{#2}}")}%
}

\newcommand{\AutoExamOverviewHeadCell}[1]{\textbf{#1}}
\newcommand{\AutoExamOverviewPageRule}{\hline}
% #1 problems, #2 pages, #3 the points summed over every problem (empty when
% a problem's points are left to the bank; not printed, since an exam that
% drops a problem is worth less than its sum and its instructions say what it
% is worth), #4 the sections covered.
\newcommand{\AutoExamOverviewBegin}[4]{%
	\pagestyle{empty}%
	\thispagestyle{empty}%
	\begin{center}
		{\huge \GetExamTitle: What to Expect}\par\vspace{0.4em}
		{\Large \GetCourse}\par\vspace{0.1em}
		\sbox\z@{\GetTermSection}%
		\ifdim\wd\z@>\z@ {\large\GetTermSection}\par\fi
		\sbox\z@{\GetExamDate}%
		\ifdim\wd\z@>\z@ {\large\GetExamDate}\par\fi
	\end{center}
	\vspace{0.8em}
	\noindent #1 \ifnum#1=\@ne problem\else problems\fi\ on
	#2 \ifnum#2=\@ne page\else pages\fi.%
	\ifx\relax#4\relax\else\ Sections covered: #4.\fi\par
}
% #1 the block's title (empty for an exam with one untitled block), #2 the
% column spec, #3 the header row. The tabular closes in \AutoExamOverviewBlockEnd.
\newcommand{\AutoExamOverviewBlockBegin}[3]{%
	\par\bigskip
	\ifx\relax#1\relax\else\noindent{\large\bfseries #1}\par\smallskip\fi
	\begingroup
	\renewcommand{\arraystretch}{1.3}%
	\ifdefined\TeXLibAccessibleMode\tagpdfsetup{table/header-rows={1}}\fi
	\noindent\begin{tabular}{#2}#3\hline
}
\newcommand{\AutoExamOverviewBlockEnd}{\end{tabular}\endgroup\par}
% #1 a sentence on the shuffle, or empty.
\newcommand{\AutoExamOverviewEnd}[1]{%
	\par\bigskip
	\ifx\relax#1\relax\else\noindent #1\par\bigskip\fi
	\noindent{\large\bfseries On the day}\par\smallskip
	\TeXLibInstructionsContent{exam}\par
}

% The {solution} / {partsolution} boxes and the grading-rubric overlay machinery
% (\@rubricline, \@emit@rubric@overlay, the \if@in@* flags, \rubricboxwidth) are
% provided by texlib-solutions.sty (shared with quiz).

% PDF Split Signal (For the Builder)
\newwrite\splitfile
\newcommand{\SplitPdfHere}{%
	\immediate\openout\splitfile=\jobname.spl%
	\immediate\write\splitfile{split_page=\thepage}%
	\immediate\closeout\splitfile%
}

% Multi-version PDF split map (for the builder): records the ABSOLUTE (never
% reset) page each copy starts on, so the builder can slice ONE combined
% multi-version/dual-mode PDF into <base>_<ver>.pdf / <base>_<ver>_solutions.pdf
% without a separate recompile per version. \thepage/\value{page} are reset to
% 1 at the start of every copy (see \problems@begin@hook), so they can't tell
% copies apart across the whole document; \value{autoexamabspage} instead
% counts every REAL shipped page exactly once, via \AtBeginShipout (atbegshi),
% and never resets. Written by autoexam_run_versions (problem_engine.lua) --
% see there for why only multi-copy builds bother.
\RequirePackage{atbegshi}
\newcounter{autoexamabspage}
\AtBeginShipout{\stepcounter{autoexamabspage}}

\newwrite\vmapfile
\newcommand{\AutoExamVmapOpen}{\immediate\openout\vmapfile=\jobname.vmap}
% #1 = version label (may be empty), #2 = "sol" or "stu". The record's page is
% the NEXT page to ship (current shipped count + 1), i.e. this copy's first
% page -- \numexpr avoids a separate \calcvar-style temp count register.
\newcommand{\AutoExamVmapRecord}[2]{%
	\immediate\write\vmapfile{#1|#2|\number\numexpr\value{autoexamabspage}+1\relax}%
}
\newcommand{\AutoExamVmapClose}{\immediate\closeout\vmapfile}

% Points on each page -- the center header of a copy that shows solutions reads
% "14 points", the total of the questions and parts that begin on that page.
% A page where no pointed item begins reads nothing, as does every page that is
% not a numbered exam page (the cover, a \blankpage leaf, a \scorepage) and
% every page of a student copy.
%
% Each item counts on the page its own first line is set on: a question whose
% parts carry the points counts part by part, so when a compact key breaks a
% problem across two pages each page totals the parts that start on it, and a
% page holding only the end of a solution has no total.  A \keylayout{inline}
% key keeps the student copy's pages, so there the totals are that copy's.
% Extra credit is left out, as it is from the declared total (\extracredit
% prints its own points; a \bonusquestion is skipped below).
%
% Not exam.cls's \pointsonpage: that table is keyed on \thepage, which every
% copy restarts at 1, so the copies of a versioned exam would add into one
% another's pages.  The key here is autoexamabspage, which never resets, and
% that is also what keeps a \shuffle'd version's totals its own.
%
% \@readpoints[N] is the one path exam.cls takes for an item that has points
% (question, part, subpart alike).  The record is a \write whatsit, so its page
% is read when the page ships; it rides the item's first paragraph (para/begin)
% rather than the vertical list, where a page break could fall between the
% record and the line it describes.  An item set in a box that is thrown away
% (a measuring pass) records nothing.
%
% The totals reach the header through the .aux file, so they print from the
% second pass on, like the "k of n" footer.
\let\@autoexam@orig@readpoints\@readpoints
\def\@readpoints[#1]{%
	\ifsolutions\if@bonus\else\@autoexam@notepoints{#1}\fi\fi
	\@autoexam@orig@readpoints[#1]%
}
\newcommand{\@autoexam@notepoints}[1]{%
	\begingroup
		\def\half{.5}%
		\edef\reserved@a{\endgroup
			\noexpand\AddToHookNext{para/begin}{\noexpand\@autoexam@writepoints{#1}}}%
	\reserved@a
}
\newcommand{\@autoexam@writepoints}[1]{%
	\write\@auxout{\string\@autoexam@addpagepoints{\the\c@autoexamabspage}{#1}}%
}
% #1 = absolute page, #2 = points.  Read back from the .aux file at
% \begin{document}; switched off before \end{document} reads the file again.
\newcommand{\@autoexam@addpagepoints}[2]{%
	\edef\reserved@a{\fpeval{\ifcsname @autoexam@pts@#1\endcsname
		\csname @autoexam@pts@#1\endcsname\else 0\fi + #2}}%
	\expandafter\global\expandafter\let\csname @autoexam@pts@#1\endcsname\reserved@a
}
\AddToHook{enddocument/afterlastpage}{\let\@autoexam@addpagepoints\@gobbletwo}
% The header is set before its page ships and autoexamabspage is stepped as it
% ships, so the page being headed is the next one.
\newcommand{\@autoexam@pagepoints}{%
	\ifdefined\TeXLibGhostInk\else
	\ifcsname @autoexam@pts@\number\numexpr\c@autoexamabspage+1\relax\endcsname
		\edef\reserved@a{%
			\csname @autoexam@pts@\number\numexpr\c@autoexamabspage+1\relax\endcsname}%
		\ifdim\reserved@a\p@>\z@
			\reserved@a\ \ifdim\reserved@a\p@=\p@ point\else points\fi
		\fi
	\fi
	\fi
}

% Smart Nested Columns
\newif\ifinparts
\inpartsfalse
\newcounter{global_partno_storage}
\newcounter{tracker_question_no}
\setcounter{tracker_question_no}{-1}
% Every step of the question counter clears the stored count.
%   {parts} below resumes its lettering when the question number equals the one
%   it last saw, which is how a second list in the same question ({cols},
%   \splitpage) carries on from the first.  A question NUMBER does not identify
%   a question: a second {questions} list starts again at 1, and so does every
%   copy of a versioned exam.  Before this reset, the first {parts} of a second
%   Problem 1 resumed the first Problem 1's list and printed 1c, 1d.
%   Only a step runs the reset.  \question reaches \refstepcounter through the
%   list's \item, and \extracredit steps the counter itself.  \setcounter and
%   \addtocounter clear nothing: \begin{questions} and {problems} set the
%   number that way, and the \question that follows is what clears the count.
\@addtoreset{global_partno_storage}{question}

% \AutoExamBeginCopy -- run by the version loop (autoexam_run_versions in
% problem_engine.lua) before it reads each copy's body.
%   Clears the tracker and the stored count for a list that a copy opens before
%   its first \question.  The question counter has not stepped in that copy yet
%   and still holds the last number of the copy before, so without this such a
%   list resumes that copy's last one.
\newcommand{\AutoExamBeginCopy}{%
	\setcounter{tracker_question_no}{-1}%
	\setcounter{global_partno_storage}{0}%
	% Parts from I and questions from 1: see \@autoexam@resetsections.
	\@autoexam@resetsections
	% The page number, header, footer and marks the document started with: see
	% \@autoexam@restorepagestate.
	\@autoexam@restorepagestate
}

\let\oldparts\parts
\let\endoldparts\endparts

% A {solution} in a problem with no parts starts where a part's solution would
% (\texlib@sol@partlessinset, texlib-solutions.sty). The problem's name carries
% the copy, because every version of a multi-version exam numbers its questions
% from 1 again.
\def\texlib@sol@problemkey{\the\c@autoexamcopyno:\the\c@question}
\let\texlib@sol@setinset\texlib@sol@partlessinset

\RenewDocumentEnvironment{parts}{}{%
	\oldparts\inpartstrue
	\ifnum\value{question}=\value{tracker_question_no}
		\ifnum\value{global_partno_storage}>0
			\setcounter{partno}{\value{global_partno_storage}}%
		\fi
	\else
		\setcounter{global_partno_storage}{0}%
		\setcounter{tracker_question_no}{\value{question}}%
	\fi
}{%
	\setcounter{global_partno_storage}{\value{partno}}%
	\endoldparts\inpartsfalse
}

% {cols} keeps its multicols in EVERY build. An accessible build used to drop
% to a single column ("multicol cannot be tagged"), but multicol now carries
% tagging support: the columns tag as ordinary text-units and veraPDF passes
% PDF/UA-2 with the two-up layout in place, so the tagged exam matches the
% print layout. accessible.yml gates conformance and layout on one fixture,
% in the pinned container: `smoke_test.py --accessible` builds
% examples/fixtures/Exams/cols-test.tex tagged and runs veraPDF on it, and
% test_cols_tagged_layout.py asserts that the tagged copy sets its parts in
% two columns, which veraPDF does not check. CI builds the scenario packs
% untagged; `python a11y_gallery.py exam` builds examples/scenarios/exam/cols
% tagged, locally. If a toolchain bump regresses multicol under tagging, the
% old guard was: \ifdefined\TeXLibAccessibleMode skip the two
% \begin/\end{multicols}. Restoring it turns test_cols_tagged_layout.py red:
% that test asserts two columns in the tagged copy and has to change with it.
\DeclareDocumentEnvironment{cols}{O{2}}{%
	\par
	\setlength{\columnseprule}{0pt}
	\setlength{\columnsep}{3em}
	\ifinparts
		\setcounter{global_partno_storage}{\value{partno}}%
	\fi
	\begin{multicols}{#1}
		\ifinparts
			\renewcommand{\partshook}{%
				\setlength{\leftmargin}{0.0em}%
				\setlength{\labelsep}{0.3em}%
				\setlength{\labelwidth}{1.2em}%
			}
			\begin{parts}
		\else
		\fi
}{%
		\ifinparts
			\end{parts}
		\else
		\fi
	\end{multicols}
}

% \splitpage{col1}{col2}
%   Side-by-side two-column layout.  \part items in each column are sequentially
%   labelled across both columns: parts in col1 are (a), (b), …; parts in col2
%   continue as (c), (d), … because the {parts} counter-tracking mechanism
%   (global_partno_storage) carries state across the two internal {parts} calls.
%
%   Usage (inside a \question or \problem body):
%     \splitpage{
%         \part First problem...
%         \part Second problem...
%     }{
%         \part Third problem...
%         \part Fourth problem...
%     }
%
%   Content without \part items (e.g., side-by-side TikZ grids) also works:
%   the empty {parts} wrapper adds negligible overhead.
%
%   Note: \splitpage is a question-level construct.  Nesting it inside an
%   existing {parts} environment is not supported.
\NewDocumentCommand{\splitpage}{+m +m}{%
	\par\noindent
	\begin{minipage}[t]{0.48\linewidth}%
		\renewcommand{\partshook}{%
			% \leftmargin stays as exam.cls set it for {parts}, so these parts and
			% their solutions start where every other problem's parts do.
			\setlength{\labelsep}{0.5em}%
			\setlength{\labelwidth}{1.5em}%
		}%
		\begin{parts}%
			#1%
		\end{parts}%
	\end{minipage}%
	\hfill
	\begin{minipage}[t]{0.48\linewidth}%
		\renewcommand{\partshook}{%
			% \leftmargin stays as exam.cls set it for {parts}, so these parts and
			% their solutions start where every other problem's parts do.
			\setlength{\labelsep}{0.5em}%
			\setlength{\labelwidth}{1.5em}%
		}%
		\begin{parts}%
			#2%
		\end{parts}%
	\end{minipage}%
	\par
}

% --- Document-specific metadata ---
% Storage lives in expl3 tls set by the meta keys below; read via the
% \GetExamNumber / \GetExamDate / \GetExamPostscript getters (defined with the
% keys).  The legacy \theExamNumber / \theExamDate / \thePS names survive as
% deprecated \let aliases of those getters.

% Course-metadata aliases (\theCourseNumber, \theCourseTitle, \theCourseSection,
% \theSeason, \theYear, \theSchool, ...) are provided by course-metadata.sty
% as \providecommand's, so individual documents may \renewcommand them.
% \questionlabel / \partlabel are set in texlib-assessment (shared with quiz).

% Top-level enumerate: bold lowercase-roman labels (i., ii., iii., ...).
% enumitem is intentionally NOT loaded in this class (see section 1 — it
% patches \list and breaks exam.cls's questions/parts), so we set the kernel
% label and counter macros directly.  \theenumi is switched to roman too, so
% any \ref to an enumerate item matches the printed label.
\renewcommand{\theenumi}{\roman{enumi}}
\renewcommand{\labelenumi}{\textbf{\theenumi.}}

% Custom Macros
% Math macros (\mbb, \mrm, \dd, \todo, plus \abs, \lrp, \deriv, \inte, ...)
% are provided by texlib-mathutils.sty (transitively via texlib-corepkg).
% \encircle (and \extracredit, available if needed) come from texlib-itemfmt.
\RequirePackage{texlib-itemfmt}

% Theorem environments come from texlib-thmenv.sty (shared with quiz.cls):
% the lightweight unboxed `thm* / defn* / cor* / ...` family.
\RequirePackage{texlib-thmenv}
\TeXLibStarredThms

% Instructions: mints the exam-instructions inline key, \GetExamInstructions,
% \IfExamInstructions{File,Inline}, and \exam@input@userinstructions (default
% file autoexam-instructions.tex). exam-instructions-file lives in
% course-metadata.sty (set per exam via \meta or course-wide in coursemeta.tex).
\TeXLibDeclareInstructions[autoexam-instructions]{exam}

% Exam metadata is set via the unified \meta{...} command, sharing the
% same keys family as every other TeXLib class. Use \meta{exam-number=5,
% exam-date=May 2 2026, ...} in the preamble. The legacy \examsetup{...}
% command remains supported as a thin alias that prefixes bare keys with
% "exam-" so old documents continue to work.
\ExplSyntaxOn
\tl_new:N \g__autoexam_number_tl
\tl_new:N \g__autoexam_title_tl
\tl_new:N \g__autoexam_date_tl
\tl_new:N \g__autoexam_postscript_tl
\tl_new:N \g__autoexam_points_tl
% An exam-date the author WROTE is authoritative even when it is empty: a review
% sheet or a take-home has no date, and `exam-date = {}' is how a document says
% so. Only an exam-date never mentioned at all falls through to coursemeta and,
% failing that, to the \todo placeholder -- which exists to catch the exam whose
% date nobody remembered, and says nothing useful on a document that has none.
\bool_new:N \g__autoexam_date_given_bool
\cs_new_protected:Npn \__autoexam_set_date:n #1 {
	\tl_gset:Nn \g__autoexam_date_tl {#1}
	\bool_gset_true:N \g__autoexam_date_given_bool
}
\keys_define:nn { meta } {
	exam-number             .tl_gset:N = \g__autoexam_number_tl,
	exam-title              .tl_gset:N = \g__autoexam_title_tl,
	exam-date               .code:n    = { \__autoexam_set_date:n {#1} },
	exam-postscript         .tl_gset:N = \g__autoexam_postscript_tl,
	points                  .tl_gset:N = \g__autoexam_points_tl,
	% exam-instructions-file lives in course-metadata.sty (so a course can set it
	% course-wide); the bare `instructions-file` alias below writes the same store.
	% Backward-compat aliases (bare names available via \examsetup or \meta)
	number                  .tl_gset:N = \g__autoexam_number_tl,
	title                   .tl_gset:N = \g__autoexam_title_tl,
	date                    .code:n    = { \__autoexam_set_date:n {#1} },
	ps                      .tl_gset:N = \g__autoexam_postscript_tl,
	instructions-file       .tl_gset:c = { g__meta_exam-instructions-file_tl },
}
% Canonical expandable getters (the \Get... convention shared with every other
% TeXLib class).  Number/date keep autoexam's historical \todo default when
% unset; postscript defaults to empty.
\NewExpandableDocumentCommand{\GetExamNumber}{}{
	\tl_if_empty:NTF \g__autoexam_number_tl { \todo } { \tl_use:N \g__autoexam_number_tl }
}
% \GetExamDate resolves in precedence order: an explicit local exam-date (class
% option / \meta) wins; else, when coursemeta defines exam<exam-number>-date,
% that course-wide date is used; else the historical \todo placeholder.
\cs_new:Npn \__autoexam_meta_date:n #1 {
	\tl_if_exist:cTF { g__meta_#1_tl }
		{ \tl_if_empty:cTF { g__meta_#1_tl }
			{ \todo }
			% final-date is stored as M-D for the schedule; render it human-readable
			% so a Final exam's cover date matches the free-form exam<N>-date keys.
			{ \str_if_eq:nnTF {#1} { final-date }
				{ \MetaHumanMonthDay { \tl_use:c { g__meta_#1_tl } } }
				{ \tl_use:c { g__meta_#1_tl } } } }
		{ \todo }
}
% A final exam is one whose exam-number is "final" in any case (Final, final,
% FINAL). It takes coursemeta's final-date and the title "Final Exam".
\prg_new_conditional:Npnn \__autoexam_if_final: { p, T, F, TF } {
	\str_if_eq:eeTF { \str_casefold:V \g__autoexam_number_tl } { final }
		{ \prg_return_true: } { \prg_return_false: }
}
\cs_new:Npn \__autoexam_coursemeta_date: {
	\tl_if_empty:NTF \g__autoexam_number_tl
		{ \todo }
		{
			% A final exam inherits coursemeta's final-date; a numbered exam
			% inherits exam<number>-date.
			\__autoexam_if_final:TF
				{ \__autoexam_meta_date:n { final-date } }
				{ \__autoexam_meta_date:n { exam \tl_use:N \g__autoexam_number_tl -date } }
		}
}
\NewExpandableDocumentCommand{\GetExamDate}{}{
	\tl_if_empty:NTF \g__autoexam_date_tl
		{ \bool_if:NTF \g__autoexam_date_given_bool
			{ }
			{ \__autoexam_coursemeta_date: } }
		{ \tl_use:N \g__autoexam_date_tl }
}
\NewExpandableDocumentCommand{\GetExamPostscript}{}{ \tl_use:N \g__autoexam_postscript_tl }
% Declared point total for the sanity check (autoexam_check_points at
% begindocument/end). Defaults to 100, overridable via \meta{points=...} or a
% class option; the check warns when the summed regular-problem points differ.
\NewExpandableDocumentCommand{\GetExamPoints}{}{
	\tl_if_empty:NTF \g__autoexam_points_tl { 100 } { \tl_use:N \g__autoexam_points_tl }
}
% \GetExamTitle -- the title on the cover, in the running header and on the
% "what to expect" handout. exam-title sets it outright; without one it is
% "Final Exam" for a final and "Exam <n>" otherwise (cf. \GetPsetTitle ->
% "Problem Set <n>", \GetQuizTitle -> "Quiz <n>").
\NewExpandableDocumentCommand{\GetExamTitle}{}{
	\tl_if_empty:NTF \g__autoexam_title_tl
		{ \__autoexam_if_final:TF { Final~Exam } { Exam~\GetExamNumber } }
		{ \tl_use:N \g__autoexam_title_tl }
}

% Apply document metadata from the class option list now that the exam-meta keys
% above and coursemeta.tex are loaded (so document options override coursemeta).
\MetaApplyClassOptions
\ExplSyntaxOff

% Deprecated aliases: \theExamNumber / \theExamDate / \thePS were the storage
% and the public names before the \Get... normalization.  Kept as thin
% expandable aliases so existing exam documents that reference them keep
% rendering.  New code should use \GetExamNumber / \GetExamDate /
% \GetExamPostscript.
\let\theExamNumber\GetExamNumber
\let\theExamDate\GetExamDate
\let\thePS\GetExamPostscript

% \examsetup{...}: backward-compat alias for \meta{...}. Old exam files
% can keep using \examsetup{number=5, date=May 2 2026, ps=...}; these
% bare keys forward to the meta family above.
\NewDocumentCommand{\examsetup}{+m}{\metasetup{#1}}

% \autoexam@problem@sep — full-width rule inserted between consecutive problems
%   within a page group (i.e., problems not separated by \newpage).
%   Emitted automatically by \problem via the Lua engine for all but the first
%   problem on each page.  Redefine to change the separator style.
% Override the default \par\medskip from texlib-problembank.sty with a
% full-width rule between consecutive problems on the same page.
\renewcommand{\autoexam@problem@sep}{%
	\par\vspace{0.25em}%
	\noindent\hspace*{-\@totalleftmargin}\rule{\textwidth}{0.4pt}%
	\par\vspace{0.25em}%
}

% \blankpage — outputs one scratch-work leaf.
%
% Ships the current page (problem page or previous scratch page) via \clearpage,
% then starts a new leaf with "Scratch Work" in the center header and a blank
% center footer.  Use after \maketitle and/or after \end{problems}:
%   \maketitle
%   \blankpage          % pre-problem scratch page
%   \begin{problems}
%     …
%   \end{problems}
%   \blankpage          % post-problem scratch pages
%   \blankpage
%
% \end{problems} places \label{@lastqpage} on the last problem page; the first
% \blankpage that follows ships it (recording the correct page number for the
% "X of N" footer) before starting the scratch leaf.
\newcommand{\blankpage}{%
	\clearpage
	\gdef\run@chead{}%              % label goes right, not center
	\markboth{Scratch Work}{Scratch Work}%   % right header on scratch leaves
	\def\run@cfoot{}%               % no page number on scratch leaves
	\null
}

% \graph[options]{xmin}{xmax}{ymin}{ymax}
%   Draws a coordinate-plane grid: dashed help lines, axis arrows with labels,
%   and tick marks at every integer.  One TikZ unit = 1 cm, so the axis ranges
%   map directly to physical dimensions (e.g. \graph{-3}{3}{-3}{3} produces a
%   6 cm × 6 cm picture).
%
%   Options (key=value, comma-separated in the optional argument):
%     grid = true | false  — toggle dashed grid lines (default: true)
%
%   Examples:
%     \graph{-3}{3}{-3}{3}             % 6×6 blank unit grid (default)
%     \graph[grid=false]{-4}{4}{-2}{2} % axes and ticks only, no grid
%
%   Typical use with \splitpage for side-by-side graph problems:
%     \splitpage{
%         \part $y = 2^x - 1$  \par\centering\graph{-3}{3}{-3}{3}
%     }{
%         \part $y = \log_2(x+2)$  \par\centering\graph{-3}{3}{-3}{3}
%     }
\newif\if@autoexam@graph@grid
\@autoexam@graph@gridtrue   % default: show grid
\def\@autoexam@graph@scale{0.9}  % default scale (fits inside \splitpage minipage)

\pgfkeys{
	/autoexam/graph/grid/.is if       = @autoexam@graph@grid,
	/autoexam/graph/grid/.default     = true,
	/autoexam/graph/scale/.store in   = \@autoexam@graph@scale,
	/autoexam/graph/scale/.default    = 0.9,
}

\NewDocumentCommand{\graph}{O{} m m m m}{%
	% Reset per-call defaults, then parse caller's options.
	\@autoexam@graph@gridtrue
	\def\@autoexam@graph@scale{0.9}%
	\pgfqkeys{/autoexam/graph}{#1}%
	\begin{tikzpicture}[scale=\@autoexam@graph@scale]%
		% Dashed help lines
		\if@autoexam@graph@grid
			\draw[help lines, color=black!40, dashed] (#2,#4) grid (#3,#5);
		\fi
		% x-axis with rightward arrow
		\draw[->,thick] ({#2-0.35},0) -- ({#3+0.35},0) node[right]{$x$};
		% y-axis with upward arrow
		\draw[->,thick] (0,{#4-0.35}) -- (0,{#5+0.35}) node[above]{$y$};
		% Tick marks at each integer on the x-axis
		\foreach \tick in {#2,...,#3} {%
			\draw[thin] (\tick, 2pt) -- (\tick, -2pt);
		}%
		% Tick marks at each integer on the y-axis
		\foreach \tick in {#4,...,#5} {%
			\draw[thin] (2pt, \tick) -- (-2pt, \tick);
		}%
	\end{tikzpicture}%
}

% \workbox{n}  — proportional answer space, equivalent to \vspace{\stretch{n}}.
%   Semantically marks an intentional student answer area.  The stretch factor n
%   is distributed across the page exactly as \vspace{\stretch{n}} would be —
%   there is no visible difference for students.
%
%   The abstraction pays off in rubric/solution builds: \rubric annotations can
%   accompany each \workbox to give graders per-step point guidance without
%   cluttering the blank exam layout.
%
%   Example:
%     \question[10] Solve $3^{x+2} = 81$.
%     \workbox{3}
%     \rubric{5}{convert $81=3^4$}
%     \rubric{5}{solve $x=2$}
% The \workbox solution-suppress override, the \rubric command, and the
% {commonerrors} environment are provided by texlib-solutions.sty (shared with
% quiz).

% \scorepage[max_rows]  — auto-generated instructor score sheet.
%   Place after \maketitle (before \blankpage and \begin{problems}).
%   Point data is read directly from the \problem calls in the document
%   via a Lua prescan that runs at \AtBeginDocument time.
%   The page is generated correctly on the first compilation pass.
%
%   Optional argument max_rows (default 20): maximum number of table rows
%   per page.  When the table exceeds this limit, the current page is closed
%   and a "Score Summary (cont.)" page begins automatically.  Problems are
%   never split mid-entry; breaks happen only between questions.
%   Example: \scorepage[12]  — force a new continuation page after 12 rows.
%
%   Layout: centered "Score Summary" title, "Instructor Use Only" banner,
%   then a 5-column table (Page | Problem | Part | Points | Score) with one
%   row per part for multi-part questions, or a single "---" row for
%   single-part questions.  A grand Total row closes the final page.

%
% \scorepage*[max_rows] — the same table, printed in the instructor copy only
%   (a copy that shows solutions AND rubrics: the `instructor' build variant,
%   or a hand-written \ShowRubric). Student copies and the student-facing key
%   get nothing, so it can sit at the end of the exam as a grading sheet:
%     \end{problems}
%     \scorepage*
%   It notes a rubric for the variant planner, so a default build produces the
%   instructor copy even when no problem carries a \rubric. A \TeXLibGhostInk
%   build skips it: that check compares the instructor copy with the student
%   copy page for page, and this page exists in one of them only. Each such page
%   leaves a line in the log, which the builder takes off this copy's page count
%   before it compares the count with the student copy's.
\newcommand{\@ax@scorepage}[2][false]{%
	\directlua{texlib.autoexam_scorepage(#2, #1)}}
\NewDocumentCommand{\scorepage}{s O{20}}{%
	\IfBooleanTF{#1}{%
		\TeXLibNoteRubric
		\ifdefined\TeXLibGhostInk\else
			\ifsolutions\ifrubric\@ax@scorepage[true]{#2}\fi\fi
		\fi
	}{\@ax@scorepage{#2}}%
}

% texlib-pagestyle.sty bundles \pagestyle{headandfoot} + first-page-footer
% rule + running head/foot rules into one call.  Identical boilerplate is
% used by quiz.cls.
\RequirePackage{texlib-pagestyle}
\SetTeXLibExamRules
% Center footer shows "X of N" where N = last problem page via \label{@lastqpage}
% (placed by \blankpage on first call).  Falls back to \numpages until that label
% exists, and for exams without \blankpage at the end.
% Footer L: full course name via the shared \GetCourse ("Math 181 Calculus I").
\firstpagefooter{\GetCourse}{%
	\thepage\ of\ \@ifundefined{r@@lastqpage}{\numpages}{\pageref*{@lastqpage}}%
}{\GetInstitution}
% Header R is the current part ("Part I --- Multiple Choice") via the mark set in
% \texlib@partheading, or "Scratch Work" on a \blankpage leaf.  The term and
% section it used to carry now live on the title page (see \maketitle).
\runningheader{\bfseries\GetExamTitle}{}{\rightmark}
\runningfooter{\GetCourse}{%
	\thepage\ of\ \@ifundefined{r@@lastqpage}{\numpages}{\pageref*{@lastqpage}}%
}{\GetInstitution}

\renewcommand{\maketitle}{%
	% ---- suppress header/footer on the title page ----------------------------
	% Reset page counter to 1 so the exam class's headandfoot style always uses
	% the first-page header slots on the cover page.  The style checks
	% \value{page}==1 at OUTPUT time; without this reset, versions B/C land on
	% page 7, 15, … and the exam class falls through to the running slots
	% (\run@chead), which may still hold "Scratch Work" from the previous
	% version's \blankpage.  \begin{problems} resets the counter again to 1, so
	% Q1 is always page 1 of the problem section.
	\setcounter{page}{1}%
	% Parts from I and questions from 1 for the exam this cover opens.  Its first
	% problem-section must also always \clearpage (ship the title page typeset
	% below), regardless of how the section before the cover ended.
	\@autoexam@resetsections
	% Clear first-page header slots so nothing appears above the title block.
	\def\@lhead{}\def\@chead{}\def\@rhead{}%
	\@headrulefalse%
	% Clear BOTH center-footer slots to prevent page-number bleed from the previous
	% version's \begin{problems} (which sets \@cfoot/\run@cfoot to the "X of N"
	% formula): \@cfoot for the title page (page 1), and \run@cfoot (global) for any
	% pre-problem pages such as a series-reference sheet (Exam 3 / the Final).
	\def\@cfoot{}%
	\gdef\run@cfoot{}%
	\gdef\run@chead{}%
	% Clear the part / "Scratch Work" mark so a previous copy's trailing
	% \blankpage can't head this copy's pre-problem pages (e.g. a series
	% reference sheet) through \rightmark's carry-over.
	\markboth{}{}%
	\thispagestyle{headandfoot}%
	% ---- title block ---------------------------------------------------------
	\begin{center}
		\huge \GetExamTitle \\
		\LARGE \GetCourse \\
		\vspace{0.1em}
		% Term + section, relocated here from the running header (which now
		% carries the part label).  Emitted only when non-empty: \GetTermSection
		% collapses to nothing when neither `term' nor `course-section' is set,
		% and an unconditional line would leave a blank \large strut on the cover.
		\sbox\z@{\GetTermSection}%
		\ifdim\wd\z@>\z@ \large\GetTermSection \\ \vspace{0.1em} \fi
		% Same non-empty test as the term/section line above, and for the same
		% reason: a document that declares `exam-date = {}' has no date, and an
		% unconditional line would leave a blank \large strut where it would have
		% been.  The flag is then what tells the build-mode label below whether
		% there is a line to break away from.
		\sbox\z@{\GetExamDate}%
		\ifdim\wd\z@>\z@ \@autoexam@datelinetrue \else \@autoexam@datelinefalse \fi
		\if@autoexam@dateline \large\GetExamDate \fi
		% Build-mode label: shown in red when solutions and/or rubrics are on.
		% \@autoexam@solword carries the rubric suffix itself now (the instructor
		% copy implies rubrics and says only "Instructor Version"), so this no
		% longer appends one -- doing both produced "Instructor Version and
		% Rubrics and Rubrics".
		%
		% Not here in an inline key: there the cover is the student's cover, and
		% the label is written on the name line instead (below), where it takes
		% no room. A line here would move everything under it.
		\ifsolutions
			\ifsolinline\else
				\if@autoexam@dateline \\ \fi
				\large\textcolor{red}{\textbf{\@autoexam@solword}}%
			\fi
		\else
			\ifrubric
				\if@autoexam@dateline \\ \fi
				\large\textcolor{red}{\textbf{Rubrics}}%
			\fi
		\fi

		\vspace{1em}

		% Version circle: only shown when \versions/\examversions was declared.
		\if@autoexam@versioned
			{\Large Version \encircle{\theExamVersion}}%
		\fi
		\vfill

		% Instructions: file / inline / default alike are wrapped in the titled
		% box. A doc can call \TeXLibInstructionsUnboxed to reclaim full layout
		% control over its own instructions file (renders bare, no box).
		% This cover renders the box inside the surrounding `center`; tell the
		% instructions package so an accessible build de-centers the bullets (the
		% quiz box is not centered and skips this). No-op in a normal build.
		\TeXLibInstructionsDecenter
		\TeXLibInstructionsTitled{exam}%
		\vfill

		% Blank-copy furniture: the name rule and the postscript both address the
		% student sitting the exam, so a compact key carries neither.
		% \ifsolutions (not \ifkey) is the gate, so \ShowSolutions and
		% \justsolutions builds drop them too.
		%
		% An inline key keeps both, because its pages are the student's pages
		% with ink added, the cover included: the copy's label is written on
		% the name line, in a box of no height or depth, so the rule sits where
		% the student's does.
		\ifsolutions
			\ifsolinline
				\@autoexam@nameline{\@autoexam@namelabel}%
				\@autoexam@postscript
			\fi
		\else
			\@autoexam@nameline{}%
			\@autoexam@postscript
		\fi
	\end{center}
	% Title page is complete.  The user adds \blankpage after \maketitle to produce
	% a pre-problem scratch leaf.  \blankpage ships this page via \clearpage, sets
	% scratch style, and outputs \null.  \begin{problems} then resets the page
	% counter and restores problem headers.
}

% ==============================================================================
% Structural hang: the \section* / \subsection* headings used inside the
% problems environment hang onto the shared TeXLib left edge, matching the
% other classes. The exam-class headandfoot rules are untouched (fancyhdr is
% not loaded, so the package's header/footer offset is a no-op here).
% Loaded LAST so its redefinitions land on top of the article defaults.
% ==============================================================================
\RequirePackage{texlib-sectionhang}