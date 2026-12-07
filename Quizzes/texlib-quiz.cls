% quiz.cls
% UNR In-Class Quiz Class — TeXLib unified style (subclass of exam.cls)
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{texlib-quiz}[2026/09/08 v0.9.0 UNR In-Class Quizzes (TeXLib)]

% Per-document metadata may be passed in the class option list, e.g.
%   \documentclass[quiz-number=3, quiz-title={Pop Quiz}]{quiz}
% Any option containing "=" is a metadata key=value pair; every other option is
% forwarded to exam. Metadata is applied below (after the quiz keys and
% coursemeta load, so document options win) by reading \@raw@classoptionslist
% directly — that list preserves spaces in values, unlike the \CurrentOption
% seen here. \DeclareOption* only forwards the non-metadata options; the
% key=value ones still pass through it (a no-op) so the kernel marks them used.
% Safe because no base-class option uses key=value form.
\DeclareOption*{%
	\@expandtwoargs\in@{=}{\CurrentOption}%
	\ifin@\else
		\PassOptionsToClass{\CurrentOption}{exam}%
	\fi
}
\ProcessOptions\relax
\LoadClass[11pt]{exam}

% A class-option value containing a comma (e.g. a date like {May 2, 2026}) is
% split by the kernel's option parser into a stray fragment with no "=", which
% would be reported as an "unused global option". The real values are consumed
% from \@raw@classoptionslist below, so discard those spurious leftovers.
\AtEndOfClass{\global\let\@unusedoptionlist\@empty}

% Shared assessment setup (texlib-corepkg, texlib-build, course-metadata, the
% common aux packages, and the unified problem/part labels). Shared with autoexam.
\RequirePackage{texlib-assessment}

% A key keeps its student copy's page unless the document says
% \keylayout{compact}. Only the preference is set here; texlib-build resolves it
% at \begin{document}, after the document's own \keylayout.
\TeXLib@keyinlinetrue

% PDF document title (PDF/UA clause 8.11.1) -- see course-metadata.sty.
\TeXLibDeclareDocTitle{\GetCourse\space\GetTerm\space Quiz}

% Shared document-instructions mechanism (inline / file / default, file > inline
% > default). \TeXLibDeclareInstructions{quiz} below mints \GetQuizInstructions,
% \IfQuizInstructions{File,Inline}, and \quiz@input@userinstructions.
\RequirePackage{texlib-instructions}

% quiz-only packages. enumitem is intentionally absent: it conflicts with
% exam.cls's \list redefinition (used by questions/parts).
\RequirePackage{adjustbox}
\RequirePackage{tocloft}

% Provided by texlib-build (loaded via texlib-assessment): \ifsolutions, \ifkey,
% \ifrubric, \ifdraft, \ifstudent, \ifinstructor and the matching CLI toggles.

% \ShowKey / \keys build the quiz answer key. A quiz is a single copy, so (unlike
% the versioned exam, whose per-copy loop toggles \ifsolutions) \ifkey simply
% IMPLIES \ifsolutions: the compile-time \def\ShowKey{} path (texlib-build turned
% it into \keytrue) is caught here, and the source-level \keys is renewed to force
% it too. So an answer key reveals the {solution} boxes + MC key, with the cover
% labelled "Answer Key" (\maketitle). Matches autoexam/pset ShowKey convergence.
\ifkey\solutionstrue\fi
\renewcommand{\keys}{\keytrue\solutionstrue}

% Variants the builder may emit for a quiz. No `student': a quiz reads no
% \ifstudent, so a student build is byte-identical to the default one.
%
% `solutions-inline' is declared but never planned into a default set: it is a
% layout preference, not a content difference, and PLANNED_VARIANTS excludes it,
% so declaring it costs no compile. What declaring it does is let the planner
% SAY the mode exists when the document uses {partsolution} -- which is the only
% way anyone finds out. A quiz reads \ifsolinline (the header mark) and
% texlib-solutions.sty keys \workbox and \stretch off it, so a plain `solutions'
% build collapses the reserved answer space and its page geometry stops matching
% the student copy; `solutions-inline' is what keeps the two aligned.
\TeXLibDeclareVariants{solutions,instructor,solutions-inline}

\ExplSyntaxOn

\tl_new:N \g__quiz_number_tl
\tl_new:N \g__quiz_title_tl

\keys_define:nn { meta } {
	quiz-number             .tl_gset:N = \g__quiz_number_tl,
	quiz-title              .tl_gset:N = \g__quiz_title_tl,
}

\NewExpandableDocumentCommand{\GetQuizNumber}{}{ \tl_use:N \g__quiz_number_tl }
\NewExpandableDocumentCommand{\GetQuizTitle}{}{
	\tl_if_empty:NTF \g__quiz_title_tl
		{ Quiz~\GetQuizNumber }
		{ \tl_use:N \g__quiz_title_tl }
}

\ExplSyntaxOff

% Instructions: mints the quiz-instructions inline key, \GetQuizInstructions,
% \IfQuizInstructions{File,Inline}, and \quiz@input@userinstructions (default
% file quiz-instructions.tex). quiz-instructions-file lives in course-metadata.sty
% (set per quiz via \meta or course-wide in coursemeta.tex).
\TeXLibDeclareInstructions{quiz}

% Apply document metadata from the class option list now that the quiz keys
% above and coursemeta.tex are loaded (so document options override coursemeta).
\MetaApplyClassOptions

% texlib-problembank.sty loads problem_engine.lua and defines the shared
% problem-bank LaTeX glue (\setvar, \setrng, \pick*, \getproblem,
% \begin{problem}, \ppart, \@problem@item, \importproblem, ...).  Quizzes
% have no versioning, so the engine's set_exam_seed() is never called and
% math.random falls back to its default seed — fine for in-class quizzes
% that don't need reproducible per-version values.  See
% texlib-problembank.sty for the full API.
\RequirePackage{texlib-problembank}

% Shared solution box, grading-rubric overlay, {commonerrors}, the \workbox
% solution-suppress override, and the side-by-side multiple-choice key frame —
% identical to autoexam, so quiz keys render the same.  Loaded AFTER
% texlib-problembank so it can override that package's \@mcframe@* / \workbox
% defaults.
\RequirePackage{texlib-solutions}
% A {solution} in a problem with no parts starts where a part's solution would,
% under the problem's text, as on an autoexam key. Its question number names the
% problem: a quiz has one copy, and its numbers run on across {problems}.
\let\texlib@sol@setinset\texlib@sol@partlessinset

% \loadbank is provided by texlib-problembank.sty. A coursemeta bank-path and a
% sibling bank.tex are auto-loaded below (shared resolution, see
% \pbank@load@coursebank), so per-quiz \loadbank is usually unnecessary. Quizzes
% set no RNG seed (single-version by design), so the hook is just the bank load.
\AtBeginDocument{\pbank@load@coursebank}

% \begin{problems} / \begin{mcproblems} are provided by texlib-problembank.sty
% (shared with autoexam.cls).  Quizzes need no page-section policy, so the shared
% \problems@begin@hook / \problems@end@hook are left at their no-op defaults: each
% environment just emits its "Part N" heading, wraps {questions}, and enables the
% \problem item command.  (autoexam fills those hooks with \clearpage, a first-
% section page-counter reset, and the "X of N" footer — none of which quizzes
% want.)  The multiple-choice frame defaults (texlib-problembank's \@mcframe@*)
% render MC stacked here; autoexam's side-by-side key override is exam-only.

% Math macros (\mbb, \abs, \lrp, \dd, \deriv, \inte, \todo, ...) are provided
% by texlib-mathutils.sty, loaded in section 1 above.

% Theorem environments come from texlib-thmenv.sty (shared with autoexam.cls):
% the lightweight unboxed `thm* / defn* / cor* / ...` family.
\RequirePackage{texlib-thmenv}
\TeXLibStarredThms

% \questionlabel / \partlabel are set in texlib-assessment (shared with autoexam).

% \encircle and \extracredit come from texlib-itemfmt.sty.
\RequirePackage{texlib-itemfmt}

\NewDocumentCommand{\fig}{ O{} m }{%
	\begin{figure}[!h]
		\centering
		\includegraphics[width=0.5\textwidth, height=0.35\textwidth,
							keepaspectratio, alt={#2}, #1]{Figures/#2}
	\end{figure}%
}

% texlib-pagestyle.sty bundles \pagestyle{headandfoot} + first-page-footer
% rule + running head/foot rules into \SetTeXLibExamRules.  Quiz adds the
% first-page header rule on top (its title page carries a name field).
\RequirePackage{texlib-pagestyle}
% \title is auto-derived from metadata.
\newcommand{\@quiz@keymark}{%
	\ifsolinline\ifdefined\TeXLibGhostInk\else
		\ \textmd{--- \textit{Solutions}}%
	\fi\fi}
\AtBeginDocument{%
	\title{\LARGE \GetQuizTitle}%
	\SetTeXLibExamRules
	\firstpageheadrule
	% First page carries the course section number on the left (the large
	% "Quiz <n>" heading sits just below it, so repeating the quiz title here
	% would be redundant). Running pages carry \GetQuizTitle on the left instead.
	% \ifsolinline moves the "Solutions" mark up here from the title block, where
	% it is a line of body copy and so pushes every problem down ~1 line. That
	% defeats the whole point of the inline layout, which is a key page whose
	% geometry matches the student copy exactly. The header costs no body space
	% and shows on both leaves. Same word as the title block uses, deliberately.
	% \@quiz@keymark is empty under \TeXLibGhostInk (texlib-solutions.sty), the
	% parity check that draws none of a key's ink.
	% The section is printed only when one is set and show-section allows it
	% (texlib-coursemeta.sty); before that toggle an unset section printed a
	% bare "Section".
	\firstpageheader{\bfseries\IfShowSectionTF{Section~\GetCourseSection}{}\@quiz@keymark}{}{Name:\ \underline{\hspace{2.5in}}}%
	% Footer L: full course name via the shared \GetCourse ("Math 181 Calculus I").
	\firstpagefooter{\GetCourse}{\thepage\ of \pageref{LastPage}}{\GetInstitution}%
	\runningheader{\bfseries\GetQuizTitle\@quiz@keymark}{}{Name:\ \underline{\hspace{2.5in}}}%
	\runningfooter{\GetCourse}{\thepage\ of \pageref{LastPage}}{\GetInstitution}%
}

% \blankpage — ships the current page and starts a blank scratch leaf, keeping
% the normal running header/footer (so the Name field and running "Quiz <n>"
% left header still land on it). Call after \end{problems}, right before
% \end{document}:
%   \end{problems}
%   \blankpage
\newcommand{\blankpage}{%
	\clearpage
	\null
}

\renewcommand{\maketitle}{%
	\begin{center}
		% An answer-bearing build titles itself "<Quiz title> Solutions" -- one
		% heading, not a title plus a separate "Answer Key" line under it. The
		% quiz title carries the number ("Quiz 1"), so this reads "Quiz 1
		% Solutions" by default and "<custom title> Solutions" when quiz-title is
		% set.
		% \ifsolinline carries the mark in the running header instead; see the
		% \firstpageheader note above.
		{\LARGE \GetQuizTitle\ifkey\ifsolinline\else\ Solutions\fi\fi}%
	\end{center}
	\par\medskip
	% Instructions: file / inline / default alike are wrapped in the titled box
	% (matching the exam cover page). The default wording is \input from
	% quiz-instructions.tex so double-clicking it in the PDF lands on that source
	% (inverse search). A doc can call \TeXLibInstructionsUnboxed to reclaim full
	% layout control over its own instructions file (renders bare, no box).
	\TeXLibInstructionsTitled{quiz}%
}

% Course-metadata aliases (\theCourse, \theCourseNumber, \theCourseTitle,
% \theCourseSection, \theSeason, \theYear, \theTerm, \theSchool, ...) are
% provided by course-metadata.sty.  Quiz-specific aliases stay here.
\providecommand{\theQuizNumber}{\GetQuizNumber}
\providecommand{\theTitle}{\GetQuizTitle}

% ==============================================================================
% Structural hang: any \section-family headings hang onto the shared TeXLib
% left edge, matching the other classes (quizzes rarely use them, but the
% geometry stays in lock-step with autoexam). The exam-class headandfoot rules
% are untouched (fancyhdr is not loaded, so the package's header/footer offset
% is a no-op here). Loaded LAST so its redefinitions land on top of the
% article defaults.
% ==============================================================================
\RequirePackage{texlib-sectionhang}

\endinput
