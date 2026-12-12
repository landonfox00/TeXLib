% didactic.cls
% UNR Lecture Notes Class -- TeXLib unified style
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{texlib-didactic}[2026/09/08 v0.9.0 UNR Lecture Notes (TeXLib)]

% ==============================================================================
% 0. OPTIONS
% ==============================================================================
% Per-document metadata may be passed in the class option list, e.g.
%   \documentclass[unit-number=3, unit-title={Limits}, instructor=true]{didactic}
% Any option containing "=" is a metadata key=value pair; every other option
% (11pt, twoside, ...) is forwarded to article. Metadata is applied at the end
% of section 3 (after coursemeta.tex loads, so document options win) by reading
% \@raw@classoptionslist directly — that list preserves spaces in values, which
% the \CurrentOption seen here does not. \DeclareOption* therefore only forwards
% the non-metadata options; the key=value ones still pass through it (a no-op)
% so the kernel marks them used. Safe because no base-class option uses key=value.
\DeclareOption*{%
	\@expandtwoargs\in@{=}{\CurrentOption}%
	\ifin@\else
		\PassOptionsToClass{\CurrentOption}{article}%
	\fi
}
\ProcessOptions\relax
\LoadClass[11pt]{article}

% A class-option value containing a comma (e.g. a date like {May 2, 2026}) is
% split by the kernel's option parser into a stray fragment with no "=", which
% would be reported as an "unused global option". The real values are consumed
% from \@raw@classoptionslist below, so discard those spurious leftovers.
\AtEndOfClass{\global\let\@unusedoptionlist\@empty}

% ==============================================================================
% 1. PACKAGES
% ==============================================================================
% basic-utilities transitively loads texlib-corepkg (fontenc/lmodern/geometry,
% expl3/xparse/ifthen/etoolbox, xcolor, amsmath/amssymb/amsthm/mathtools,
% texlib-mathutils, graphicx, tikz/pgfplots + standard libraries,
% hyperref + canonical hypersetup) plus the heavy-class extras (siunitx,
% caption, tasks, extra tikz libraries: datavisualization, fit, calc,
% backgrounds).
\RequirePackage{basic-utilities}
\RequirePackage{xstring}
\RequirePackage{calc, adjustbox, changepage, needspace}
\RequirePackage{fancyhdr, lastpage}
\RequirePackage{tocloft, multirow}
\RequirePackage[many]{tcolorbox}
\RequirePackage{cancel}
% \cref, via cleveref normally and zref-clever in an accessible build --
% cleveref's amsthm patch is fatal under tagging=on. See texlib-crossref.sty.
\RequirePackage{texlib-crossref}
\RequirePackage{course-metadata}

% PDF document title (PDF/UA clause 8.11.1) -- see course-metadata.sty.
\TeXLibDeclareDocTitle{\GetCourse\space\GetTerm\space Lecture Notes}

% Bibliography: biblatex with the biber backend. Loaded last so it can hook
% into hyperref/cleveref/amsmath. The \printreferences command below is a
% \maketitle-style wrapper that prints the cited references with a clean
% section heading; place it near the bottom of the document.
%
% Documents supply their bib file via \addbibresource{...} (typically in
% the course's preamble.tex). Citations use the normal biblatex \cite.
%
% biblatex is the most expensive load in the whole bundle (+1.21s on every
% engine pass) and a large share of this class's documents -- worksheets, review
% sheets, board notes -- never cite anything. \TeXLibNoBib skips it; see
% \TeXLibDefer in texlib-corepkg.sty. The build tooling sets the flag on its own
% when a document's source tree contains no bibliography command at all, so this
% is normally invisible to the author.
%
% The ## is required, not a typo. The loader body becomes the replacement text
% of a \def, so a single # would be read as a parameter of THAT definition
% ("Illegal parameter number"); ## survives as the single # that
% \DeclareFieldFormat needs when the loader actually runs.
\TeXLibDefer{Bib}{%
	\RequirePackage[backend=biber, style=alphabetic, maxbibnames=10, giveninits=true]{biblatex}%
	% Postnotes in this library are exercise / section numbers, not pages, so
	% suppress the default "p." / "pp." prefix that biblatex prepends.
	\DeclareFieldFormat{postnote}{##1}%
	\DeclareFieldFormat{multipostnote}{##1}%
}

% \printreferences stays defined either way. Under \TeXLibNoBib it prints
% nothing and says so in the log rather than failing on an undefined
% \printbibliography: the flag is only ever set for a document with no
% bibliography commands, so reaching this branch means the scanner was wrong,
% and a warning naming the cause beats an error naming \printbibliography.
\@ifundefined{TeXLibNoBib}{%
	\NewDocumentCommand{\printreferences}{}{%
		\bigskip
		\printbibliography[title={References}]%
	}%
}{%
	\NewDocumentCommand{\printreferences}{}{%
		\ClassWarning{texlib-didactic}{%
			\string\printreferences\space ignored: this document was built with
			\string\TeXLibNoBib, so biblatex was never loaded%
		}%
	}%
}

% ==============================================================================
% 2. BUILD FLAGS -- UNIFIED TeXLib CLI
% ==============================================================================
\RequirePackage{texlib-build}
\RequirePackage{texlib-footer}

% ==============================================================================
% 3. CLASS-LOCAL METADATA KEYS  (incl. TOC switch)
% ==============================================================================
\newif\ifshowtoc \showtoctrue        % default: include TOC in \maketitle

\ExplSyntaxOn
	\tl_new:N \g__didactic_unit_type_tl
	\tl_new:N \g__didactic_unit_number_tl
	\tl_new:N \g__didactic_unit_title_tl
	\tl_new:N \g__didactic_overview_tl

	\keys_define:nn { meta } {
		unit            .tl_gset:N = \g__didactic_unit_type_tl,
		unit-number     .tl_gset:N = \g__didactic_unit_number_tl,
		unit-title      .tl_gset:N = \g__didactic_unit_title_tl,
		unit-overview   .tl_gset:N = \g__didactic_overview_tl,
		% Backward-compat aliases (old names continue to work)
		number          .tl_gset:N = \g__didactic_unit_number_tl,
		title           .tl_gset:N = \g__didactic_unit_title_tl,
		overview        .tl_gset:N = \g__didactic_overview_tl,
		% Build flags addressable from \meta{...}
		solutions  .code:n    = { \str_if_eq:nnT { #1 } { true } { \solutionstrue } },
		student    .code:n    = { \str_if_eq:nnT { #1 } { true } { \studenttrue \instructorfalse } },
		instructor .code:n    = { \str_if_eq:nnT { #1 } { true } { \instructortrue \studentfalse \solutionstrue } },
		draft      .code:n    = { \str_if_eq:nnT { #1 } { true } { \drafttrue } },
		toc        .code:n    = {
			\str_if_eq:nnT { #1 } { false } { \showtocfalse }
			\str_if_eq:nnT { #1 } { true  } { \showtoctrue  }
		},
	}

	\NewExpandableDocumentCommand{\GetUnitType}  {}{ \tl_use:N \g__didactic_unit_type_tl }
	\NewExpandableDocumentCommand{\GetUnitNumber}{}{ \tl_use:N \g__didactic_unit_number_tl }
	\NewExpandableDocumentCommand{\GetUnitTitle} {}{
		\tl_if_empty:NTF \g__didactic_unit_number_tl
			{ \tl_use:N \g__didactic_unit_title_tl }
			{
				\tl_use:N \g__didactic_unit_type_tl   \space
				\tl_use:N \g__didactic_unit_number_tl :~
				\tl_use:N \g__didactic_unit_title_tl
			}
	}
	\NewExpandableDocumentCommand{\GetOverview}{}{ \tl_use:N \g__didactic_overview_tl }
\ExplSyntaxOff

% \overview{...} -- content-setter for the lecture's abstract prose. The overview
% is long-form text, so it cannot live in the class option list; this lets a
% document set it without a raw \metasetup call. Routes through the unit-overview
% key (overview is its backward-compat alias).
\NewDocumentCommand{\overview}{ +m }{ \metasetup{ unit-overview = {#1} } }

% Apply document metadata from the class option list now that the keys above and
% coursemeta.tex are loaded (so document options override coursemeta defaults).
\MetaApplyClassOptions

% ==============================================================================
% 4. PAGE LAYOUT -- METADATA-DRIVEN HEADERS
% ==============================================================================
\setlength{\headheight}{14pt}
\pagestyle{fancy}
\fancyhf{}
% Header: L = unit title  C = build badge  R = current (sub)section. Shared
% mechanism; the badge wording is class-specific (lecture notes -> "Instructor
% Version").
% A student-facing solutions build reveals the same worked bodies an instructor
% build does -- lecture notes have no rubric machinery, so the two differ only
% in what the badge says they are. \ifkey therefore implies \ifsolutions here,
% exactly as it does in quiz.cls and for the same reason: every gating site
% below already tests \ifsolutions, and one implication is better than a second
% condition on each of them.
\ifkey\solutionstrue\fi
\renewcommand{\keys}{\keytrue\solutionstrue}
\TeXLibDeclareVariants{student,solutions,instructor}
% Badge wording is the ONLY thing separating the two answer-bearing builds, so
% \ifinstructor -- raised by the instructor variant and nothing else -- has to
% be tested before \ifsolutions, which both of them raise.
\SetTeXLibBuildBadge{%
	\ifinstructor Instructor Version\else\ifsolutions Solutions\fi\fi}
\SetTeXLibHeader{\bfseries\GetUnitTitle}{\TeXLibBuildBadge}{\rightmark}
% Right header tracks the current (sub)section: number + full title, e.g.
% "2.1 Differentiation Rules". Every level routes its number+title into
% \rightmark, so the header reflects whichever (sub)section is in effect at the
% top of the page. Subsubsections are unnumbered at the class default
% (secnumdepth=2 below), so only a numbered one updates the mark -- otherwise an
% unnumbered subsubsection would show a bogus "2.1.0" instead of leaving its
% parent subsection showing. Raise secnumdepth to 3 to get "2.1.4 <title>" in
% both the header and the document body.
%
% header-depth (texlib-coursemeta.sty) stops the header at a shallower level:
%   header-depth = section        the header names the section only
%   header-depth = subsection     sections and subsections
%   header-depth = subsubsection  every numbered level (the default when unset)
% Set it as a class option for one set of notes or in coursemeta.tex for a
% course. It is read when each mark is made, so either place works.
\ExplSyntaxOn
\int_new:N \l__didactic_hdepth_int
\cs_new_protected:Npn \__didactic_if_header_depth:nn #1 #2 {
	\str_case_e:nnF { \str_lowercase:f { \GetHeaderDepth } }
		{
			{ section }       { \int_set:Nn \l__didactic_hdepth_int { 1 } }
			{ subsection }    { \int_set:Nn \l__didactic_hdepth_int { 2 } }
			{ subsubsection } { \int_set:Nn \l__didactic_hdepth_int { 3 } }
			{ }               { \int_set:Nn \l__didactic_hdepth_int { 3 } }
		}
		{
			\int_set:Nn \l__didactic_hdepth_int { 3 }
			\ClassWarningNoLine { didactic }
				{ header-depth~=~`\GetHeaderDepth'~is~not~section,~subsection~
				  or~subsubsection;~using~subsubsection }
		}
	\int_compare:nNnF { \l__didactic_hdepth_int } < { #1 } { #2 }
}
\cs_new_eq:NN \texlib@ifheaderdepth \__didactic_if_header_depth:nn
\ExplSyntaxOff
\renewcommand{\sectionmark}[1]{\markright{\thesection\ #1}}
\renewcommand{\subsectionmark}[1]{%
	\texlib@ifheaderdepth{2}{\markright{\thesubsection\ #1}}}
\renewcommand{\subsubsectionmark}[1]{%
	\texlib@ifheaderdepth{3}{%
		\ifnum\c@secnumdepth>\tw@ \markright{\thesubsubsection\ #1}\fi}}
% tocloft marks the TOC pages \MakeUppercase{\contentsname} ("CONTENTS");
% every other mark in this header is title-case, so drop the uppercasing.
\renewcommand{\cftmarktoc}{\@mkboth{\contentsname}{\contentsname}}
% Footer is the shared TeXLib layout (course | page | institution)
\SetTeXLibFooter

% Title page (first page of lecture notes): no header, no header rule.
% Shared footer remains in place.
\TeXLibFooterOnlyPagestyle{titlepage}
% tocloft stamps the first TOC page \thispagestyle{plain} (bare centered page
% number, no shared footer). Inside \maketitle the titlepage stamp fires later
% and wins, but a \tableofcontents called after \maketitle re-stamps page 1
% plain and silently drops the footer -- route tocloft to titlepage instead.
\tocloftpagestyle{titlepage}

% ==============================================================================
% 5. TITLE BLOCK (metadata-driven, optional TOC)
% ==============================================================================
\ExplSyntaxOn
\RenewDocumentCommand{\maketitle}{}{
	\begin{center}
		{\LARGE \bfseries \GetUnitTitle} \\[0.5em]
		{\Large \GetCourse \space\textendash\space \GetTerm} \\[0.2em]
		\ifstudent {\small Name:~\underline{\hspace{5cm}}} \fi
	\end{center}
	% \tl_if_blank:V (not \tl_if_empty:N) so an overview that's literally
	% just whitespace -- e.g. overview = { } -- is treated the same as
	% omitting the key entirely. Otherwise that lone space would render an
	% empty Abstract heading with a blank body. The :V expansion variant
	% V-expands the variable to its contents before the blank test, which
	% is what we want; \tl_if_blank itself is an :n-type function so :NF
	% would not be a recognised signature.
	\tl_if_blank:VF \g__didactic_overview_tl {
		\begin{abstract} \GetOverview \end{abstract}
	}
	\ifshowtoc
		\tableofcontents
		\vspace{1em}
	\fi
	\thispagestyle{titlepage}
	% Section number = unit number, so the lecture's \subsection headings render
	% as N.1, N.2, ... and the [section]-numbered theorems as N.1, N.2, ...
	% (lecture notes use \subsection throughout and never call \section). This
	% replaces the per-file "\setcounter{section}{\GetUnitNumber}" that used to
	% sit just after \maketitle. Guarded so a note with no unit-number key (an
	% empty \GetUnitNumber) does not trip "missing number" in \setcounter.
	\tl_if_empty:NF \g__didactic_unit_number_tl {
		\setcounter{section}{\GetUnitNumber}
	}
}
\ExplSyntaxOff

% ==============================================================================
% 6. THEOREM-LIKE ENVIRONMENTS  (colored thin left rule + 2% bg tint)
% ==============================================================================
% The tcolorbox styles (texlibbase + the texlib* family overlays) live in
% texlib-theorems.sty; the \TeXLibTheorems enabler that binds environments to
% them lives in texlib-thmenv.sty. This class opts into the full taxonomy with
% section-based numbering and the four-letter aliases.
\RequirePackage{texlib-theorems}
\RequirePackage{texlib-thmenv}
\RequirePackage{texlib-callouts}   % shared {hint} + {readings} callout envs
\RequirePackage{texlib-pedagogy}   % slogans, glance/why-care/rush boxes, (why?) links
\RequirePackage{texlib-examaids}   % \checkanswer, \recallblank, \essaylines

% Problem-bank engine -- so didactic-class documents (e.g. exam-review
% handouts) can \getproblem{id} from the course's bank without each file
% needing its own \usepackage{texlib-problembank} + \loadbank boilerplate.
\RequirePackage{texlib-problembank}

% One declaration per environment (and its unnumbered `*` twin), each with the
% canonical TeXLib styling, section-based shared numbering (master counter:
% theorem), and the four-letter aliases (defn, conv, ques, exer, exam, notn,
% chal + their `*` forms). The catalog mapping each name to its amsthm style
% (plain/definition/remark) and tcolorbox style lives in texlib-thmenv.sty.
% `remark`/`remark*` stay plain inline (no box); `recall`/`notation` use the
% gray note rule.
% C1: the whole boxed taxonomy in one call, unified across the classes (adds
% `note` to didactic's set; the full list now lives once in texlib-thmenv.sty).
\TeXLibAllTheorems[numbering=section, aliases=true]

% ==============================================================================
% 6b. CONTEXT-SENSITIVE ENUMERATE LABELS
% ==============================================================================
% Top-level enumerate uses bold roman numerals (i., ii., ...) inside the
% bold-titled theorem environments, and emphasised (italic) roman numerals
% everywhere else -- ordinary body text plus the remark-style environments
% (remark / question / recall), whose titles are not bold.
%
% A boolean is raised at the start of each bold-titled environment via
% etoolbox's \AtBeginEnvironment.  Because a LaTeX environment forms a group,
% the flag reverts automatically at \end{...}, so a list sitting outside the
% box falls back to the \emph branch.  The flag is read when each label is
% typeset, so one bare \begin{enumerate} adapts to its surrounding context.
%
% The four-letter aliases (defn, conv, exer, exam, notn, chal, ...) call the
% real environments internally, so hooking the real names below is sufficient.
\newif\if@didactic@thmenum
\@didactic@thmenumfalse
% ref is not a key the block-based lists know, so under tagging every \item
% raises "Some keys specified on the enumerate environment are unknown" and the
% value is dropped anyway. Block already numbers these items in lowercase roman
% on its own, so \ref output is identical with the key absent -- guarding it
% costs nothing and removes four errors per list from every accessible build.
\ifdefined\TeXLibAccessibleMode
	\setlist[enumerate,1]{%
		label = {\if@didactic@thmenum\textbf{\roman*.}\else\emph{\roman*.}\fi},
	}
\else
	\setlist[enumerate,1]{%
		label = {\if@didactic@thmenum\textbf{\roman*.}\else\emph{\roman*.}\fi},
		ref   = \roman*,
	}
\fi
\newcommand{\@didactic@enumbold}[1]{\AtBeginEnvironment{#1}{\@didactic@thmenumtrue}}
% amsthm plain style (theorem family):
\@didactic@enumbold{theorem}
\@didactic@enumbold{corollary}
\@didactic@enumbold{lemma}
\@didactic@enumbold{conjecture}
\@didactic@enumbold{proposition}
\@didactic@enumbold{slogan}
% amsthm definition style (definition family):
\@didactic@enumbold{definition}
\@didactic@enumbold{convention}
\@didactic@enumbold{procedure}
\@didactic@enumbold{challenge}
\@didactic@enumbold{exercise}
\@didactic@enumbold{example}
\@didactic@enumbold{notation}
% remark, question, recall intentionally excluded -- they keep \emph labels.

% ==============================================================================
% 7. SOLUTION / ANSWER REGION ENVIRONMENTS  (label + gate + write-space)
% ==============================================================================
% Design paradigm (why an ENVIRONMENT, not a command):
%   A region that must be SHOWN or HIDDEN, and that reserves student write-space
%   equal to its own body, has to know where its content ends -- so it is a
%   delimited environment (\begin..\end), never a bare lead-in command. The
%   always-visible inline lead-ins (\solution \answer \pf, section 7b) are the
%   command half of the pair: one-shot typographic labels with no gated region.
%
% Behaviour of the box:
%   - shown  (instructor build, or gating disabled, or starred \begin{solution}*):
%       thin green left rule + 2% tint + bold "\@sol@label" header, real body.
%   - gated  (default student build):
%       real body is captured and DISCARDED (never ships), replaced by a dashed
%       thin grey left rule around a blank write-box of height [#1].
% Both boxes are breakable, so a tall box splits to fill a page bottom and
% continues on the next page rather than jumping whole and leaving a gap. The
% blank box gets its height from breakable filler lines (\@sol@blankfill), not
% a fixed tcolorbox height, precisely so it CAN split. Shares the canonical
% TeXLib geometry (texlibbase: same rule width via \texlibrulewidth, same
% margin bleed/position as the theorem boxes).
%
% Customisation knobs (document-level, letter-only so they are usable in .tex):
%   \gatesolutionfalse  -- make {solution}/{answer} ALWAYS show the real body
%                          (ungated), regardless of build mode. \gatesolutiontrue
%                          restores the default (blank space for students).
%   \begin{solution}* / \begin{answer}*  -- force-show this one instance.
% The header text is swapped per role via \@sol@label ({answer} sets "Answer.").
\newif\ifgatesolution  \gatesolutiontrue   % gated (blank for students) by default
\newif\if@sol@show                         % scratch: does THIS instance show its body?
% Header text; {answer} overrides it to "Answer.". \texlibsolnumber is empty
% unless the problem holds several boxes of this kind (\@sol@kind); then it is
% " 1", " 2", ... (texlib-build, \texlib@solbox@step).
\newcommand{\@sol@label}{Solution\texlibsolnumber.}
\newcommand{\@sol@kind}{sol}

% Two inner boxes: the shown (green) solution and the blank (dashed) answer
% space. Both inherit texlibbase, so both are breakable.
\NewTColorBox{@sol@shown}{}{
	texlibbase,
	colback=green!3!white,
	borderline west={\texlibrulewidth}{0pt}{green!50!black},
	before upper={\textbf{\@sol@label}\par\smallskip},
}
\NewTColorBox{@sol@blank}{}{
	texlibbase,
	colback=white,
	borderline west={\texlibrulewidth}{0pt}{black!40, dash pattern=on 3pt off 2pt},
}
% Reserve #1 of blank writing space as one zero-width strut per line with a
% \par (a legal page-break point) between each. Two properties matter together:
% the \par breakpoints let the enclosing breakable box SPLIT to fill a page
% bottom and continue on the next (a fixed tcolorbox `height`, or one tall
% \rule, is a single rigid block with no interior breakpoint and just jumps);
% and the height comes from STRUTS (real boxes), not interline glue -- glue is
% discarded at a page break, so a glue-based filler's carried-over portion
% collapses to nothing on the next page. \raggedright suppresses the underfull
% warning each zero-width line would otherwise raise.
\newcommand{\@sol@blankfill}[1]{%
	\par\raggedright
	\setlength{\@tempdima}{#1}%
	\@whiledim\@tempdima>\baselineskip\do{%
		\rule{\z@}{\baselineskip}\par
		\addtolength{\@tempdima}{-\baselineskip}%
	}%
	\rule{\z@}{\@tempdima}\par
}
% Show the real body when ANY of: this instance is starred (#1), gating is
% disabled (\ifgatesolution false), or this is an instructor build
% (\ifsolutions). Otherwise capture and DISCARD the real body (so a student
% build never ships the answer, even invisibly) and emit a dashed breakable
% blank box of height #2 to write in.
% {soln}, {answer} and {ans} all route through this environment, so the one note
% here covers the whole family.
\NewDocumentEnvironment{solution}{ s O{3cm} }
{%
	\TeXLibNoteSolution
	% Numbered within the worked environment it follows. Steps in every copy,
	% shown or not, so the count is the same in all of them.
	\texlib@solbox@step{\@sol@kind}%
	\IfBooleanTF{#1}{\@sol@showtrue}{%
		\ifgatesolution
			\ifsolutions \@sol@showtrue \else \@sol@showfalse \fi
		\else
			\@sol@showtrue
		\fi}%
	\if@sol@show
		\begin{@sol@shown}%
	\else
		% ACCESSIBLE: suspend tagging over the discarded body, or its phantom
		% structure nests inside the live surrounding paragraph (Table 5 P-Part /
		% P-P). Resumed below BEFORE the blank write-space box, which is real
		% output and must still be tagged -- see the \tagpdfparaOff there.
		% The \par first closes any OPEN surrounding paragraph while the para
		% hooks are still live: its auto text-unit end must fire NOW, because
		% the paragraph would otherwise end inside the \tagpdfparaOff group
		% below and leave the hook count off by one -- "The number of automatic
		% begin (N) and end (N-1) text-unit para hooks differ" at \end{document}.
		% Same guard texlib-solutions.sty puts before ITS discard box.
		\ifdefined\TeXLibAccessibleMode\par\fi
		\texlib@acc@tagsuspend\setbox\z@\vbox\bgroup
	\fi
}{%
	\if@sol@show
		\end{@sol@shown}%
	\else
		\egroup\texlib@acc@tagresume
		% ACCESSIBLE: the write-in space is \@sol@blankfill's stack of zero-width
		% rules, one \par each -- 38 of them for a 7in box. Tagged, they enter the
		% structure tree as that many empty <text-unit>s, and the count does not
		% come out even: a gated body containing a {center} leaves one text-unit
		% end here without a matching begin, and \end{document} dies with "The
		% number of automatic begin (N) and end (N+1) text-unit para hooks differ"
		% -- one per such solution (Math 126 Unit 1: ten, across all six sections).
		% Suspending tagging over the discarded body is not enough; the leak lands
		% in the blank box, not in the box that was dropped.
		%
		% Untagging the blank space is the right answer independently of the bug:
		% it is decorative write-in room with no content, so empty paragraphs in
		% the structure tree are noise a screen reader has to walk past. Scoped to
		% \begingroup so nothing after the solution is affected.
		\begingroup\ifdefined\TeXLibAccessibleMode\tagpdfparaOff\fi
		\begin{@sol@blank}\@sol@blankfill{#2}\end{@sol@blank}%
		\endgroup
	\fi
}

% ==============================================================================
% 7.5. REGION ALIASES  ({soln}, {answer}, {ans})
% ==============================================================================
% Thin wrappers over {solution}: each forwards the star and the optional
% [<height>]. {answer}/{ans} relabel the header to "Answer." (a shorter default
% height, since a short-answer key needs less write-space than a full solution)
% and are otherwise identical -- they gate and reserve space exactly like
% {solution}. The relabel is scoped by the environment group, so it reverts at
% \end. Naming: the region-answer form is the ENVIRONMENT \begin{answer}; the
% always-visible inline label is the COMMAND \answer (section 7b). The two never
% collide because \answer-the-command only exists (via \let) inside a worked
% environment, where it locally shadows the environment name; in open text
% \begin{answer} is the box. (No `*'-twin theorem semantics here -- the `s' is
% the force-show star, matching {solution}*.)
\NewDocumentEnvironment{soln}{ s O{3cm} }
  {\IfBooleanTF{#1}{\begin{solution}*[#2]}{\begin{solution}[#2]}}
  {\end{solution}}
\NewDocumentEnvironment{answer}{ s O{1.5cm} }
  {\renewcommand{\@sol@label}{Answer\texlibsolnumber.}%
   \renewcommand{\@sol@kind}{ans}%
   \IfBooleanTF{#1}{\begin{solution}*[#2]}{\begin{solution}[#2]}}
  {\end{solution}}
\NewDocumentEnvironment{ans}{ s O{1.5cm} }
  {\IfBooleanTF{#1}{\begin{answer}*[#2]}{\begin{answer}[#2]}}
  {\end{answer}}

% ==============================================================================
% 7b. INLINE WORKED LEAD-INS  (\solution \answer \ans \pf)  + challenge gating
% ==============================================================================
% The COMMAND half of the pair. texlib-thmenv.sty binds these four lead-ins
% (\let to italic "Solution." / "Answer." / "Proof." labels) inside every
% worked-shaped env -- example, exercise, question, challenge -- via
% \AtBeginEnvironment{<env>}{\texlib@bind@worked}. A worked solution is
% exposition, so the DEFAULT is always-visible; thmenv makes `challenge' alone
% the exception, on its own \@texlib@gatechallenge flag.
%
% didactic then makes the two ASSESSMENT-shaped members gate -- `exercise' as
% well as `challenge', which thmenv does not cover. In `challenge'
% and `exercise' a lead-in is a spoiler: it should reach the instructor build
% but not the student handout. So here we re-bind the four lead-ins in just
% those two envs to a gated form -- shown under \ifsolutions, otherwise opening
% a \vbox that swallows the rest of the environment body (the \AtEndEnvironment
% hook closes it), so no worked text ships. `example' and `question' are left
% at the always-visible binding (a worked example is exposition; a question's
% short \answer is a visible prompt).
%
% These \AtBeginEnvironment hooks are registered AFTER \TeXLibAllTheorems (sec.
% 6) has registered \texlib@bind@worked, so at \begin they fire second and win.
%
% Knob: \gateworkedfalse turns the gating off (lead-ins stay always-visible in
% challenge/exercise too); \gateworkedtrue (default) restores it.
\newif\ifgateworked  \gateworkedtrue
\newif\if@wrk@gateopen

% thmenv exposes \TeXLibShowChallengeSolutions for the gating it does itself,
% but didactic's hooks are registered later and win, so that name would silently
% no-op in a didactic document -- a knob that does nothing is worse than no
% knob. Point it at BOTH flags so one public name behaves the same in every
% class (here it also covers `exercise', which thmenv never gates).
\renewcommand{\TeXLibShowChallengeSolutions}{%
	\gateworkedfalse \@texlib@gatechallengefalse}
\renewcommand{\TeXLibHideChallengeSolutions}{%
	\gateworkedtrue \@texlib@gatechallengetrue}

% A gated lead-in. #1 is the visible label macro (from texlib-thmenv.sty). In an
% instructor build it prints the label inline; otherwise it opens ONE discard
% vbox (guarded by the flag so a second lead-in in the same env does not nest a
% second box) that captures everything up to \end.
% ACCESSIBLE: the discard box is dropped, so no glyphs ship -- but tagpdf still
% walks the material inside it, and because the box opens while the surrounding
% environment paragraph is still active, that phantom structure nests INSIDE it:
% a <text-unit> within a <text>, i.e. PDF/UA "P-Part" + "P-P" Table-5 violations
% for content that never reaches the page. (This is what kept didactic-template
% non-conformant while the theorem scenarios passed -- only the template exercises
% a gated \pf.) \texlib@acc@tagsuspend/@tagresume come from texlib-build.sty and
% are no-ops in a normal build.
\newcommand{\texlib@wrk@lead}[1]{%
	\TeXLibNoteSolution
	\ifsolutions
		#1%
	\else
		\if@wrk@gateopen\else
			\@wrk@gateopentrue \texlib@wrk@saveendpe
			\texlib@acc@tagsuspend\setbox\z@\vbox\bgroup
		\fi
	\fi}
% Closes the discard vbox if a gated lead-in opened one. Runs as the last tokens
% of the environment body, i.e. still inside that vbox, so \egroup balances it.
% It first puts back the kernel's \if@endpe as it was when the box opened. The
% flag is GLOBAL, and a display that ends the discarded body sets it (the
% kernel's "a paragraph continues after this display"), so it leaks out of the
% dropped box. In a tagged build that leak broke the structure: with tagging
% resumed, \end{challenge} met @endpe in vertical mode and closed a <text> that
% was never opened (it was opened, if at all, under suspension) -- "The number of
% automatic begin (N) and end (N+1) text para hooks differ" and "there is no open
% structure on the stack" at \end{document}, once per challenge or exercise
% whose gated \solution ends on an align* or \[...\]. {example} binds the same
% lead-in without a box, so its display closes a <text> that is really open.
% The save/restore pair are macros, not inline \let's, so that the \if@endpe
% token is never seen by a skipped conditional branch.
\def\texlib@wrk@saveendpe{\global\let\texlib@wrk@endpe\if@endpe}
\def\texlib@wrk@restoreendpe{\global\let\if@endpe\texlib@wrk@endpe}
\newcommand{\texlib@wrk@close}{%
	\if@wrk@gateopen
		\texlib@wrk@restoreendpe
		\egroup\texlib@acc@tagresume \@wrk@gateopenfalse
	\fi}
% Re-bind the four lead-ins to their gated form (only when gating is enabled).
\newcommand{\texlib@wrk@gatebind}{%
	\ifgateworked
		\def\solution{\texlib@wrk@lead{\texlib@inline@solution}}%
		\def\answer  {\texlib@wrk@lead{\texlib@inline@answer}}%
		\def\ans     {\texlib@wrk@lead{\texlib@inline@answer}}%
		\def\pf      {\texlib@wrk@lead{\texlib@inline@proof}}%
	\fi}
\AtBeginEnvironment{challenge} {\texlib@wrk@gatebind}
\AtBeginEnvironment{challenge*}{\texlib@wrk@gatebind}
\AtBeginEnvironment{exercise}  {\texlib@wrk@gatebind}
\AtBeginEnvironment{exercise*} {\texlib@wrk@gatebind}
\AtEndEnvironment{challenge}   {\texlib@wrk@close}
\AtEndEnvironment{challenge*}  {\texlib@wrk@close}
\AtEndEnvironment{exercise}    {\texlib@wrk@close}
\AtEndEnvironment{exercise*}   {\texlib@wrk@close}

% ==============================================================================
% 8. MATH UTILITIES
% ==============================================================================
% Math macros (\mbb, \abs, \lrp, \dd, \deriv, \inte, \todo, ...) are provided
% by texlib-mathutils.sty, loaded transitively via basic-utilities.sty above.

% Section/subsection numbering is enabled. Each section file overrides
% \thesection to be its textbook label (e.g., \renewcommand{\thesection}{A.7}),
% so subsections then auto-number A.7.1, A.7.2, ... and theorems become A.7.1, A.7.2.
\setcounter{secnumdepth}{2}

% \labeledsection{label}{title} -- one-line wrapper for the
% "set \thesection, then start the section" pattern used by section files
% whose number does not follow the chapter's auto-numbering scheme
% (e.g. textbook labels like R.1, A.7, 3.5/4.5).
%
% Example:
%   \labeledsection{R.1}{Real Numbers and Order of Operations}
% is equivalent to:
%   \section{Real Numbers and Order of Operations}
\NewDocumentCommand{\labeledsection}{m m}{%
	\renewcommand{\thesection}{#1}%
	\section{#2}%
}

% TOC spacing & font: bold entries; 3em column for the (label-shaped) section number
\setlength{\cftsecnumwidth}{3em}
\setlength{\cftsubsecnumwidth}{4em}
\setlength{\cftsecindent}{0pt}
\setlength{\cftsubsecindent}{3em}
\renewcommand{\cftsecfont}{\bfseries}
\renewcommand{\cftsecpagefont}{\bfseries}
\renewcommand{\cftsubsecfont}{\bfseries}
\renewcommand{\cftsubsecpagefont}{\bfseries}

% ==============================================================================
% 9. PROBLEM-BANK AUTO-LOAD
% ==============================================================================
% didactic-class documents -- exam-review handouts, reference packets, the
% comprehensive course document -- can \getproblem{id} from the course's bank
% without per-document boilerplate.
%
% \pbank@load@coursebank (texlib-problembank.sty) is the shared resolver that
% autoexam.cls and quiz.cls call. This class used to inline its own copy built on
% \IfFileExists, which searches all of TEXINPUTS: with a recursive entry on the
% path (the C:/_texlibjunc// junction, or a course building against TeXLib//) a
% bare "Bank/bank.tex" matched the LIBRARY's own sample bank before the course's,
% and every \getproblem came back "not found". The shared resolver probes with
% lfs instead -- see \pbank@iffilelocal, whose comment names this exact bug -- so
% it only ever sees the CWD-relative or absolute path it was handed.
\AtBeginDocument{\pbank@load@coursebank}

% ==============================================================================
% Structural hang: section/subsection headings, the TOC title, the bibliography
% heading, and the running header/footer all hang onto one outer left edge.
% Loaded LAST so its redefinitions land on top of the article defaults.
% ==============================================================================
\RequirePackage{texlib-sectionhang}

\endinput
