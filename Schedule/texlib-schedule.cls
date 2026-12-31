% schedule.cls
% UNR Course Schedule Class — TeXLib unified style
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{texlib-schedule}[2026/09/08 v0.9.0 UNR Course Schedule (TeXLib)]

% ==============================================================================
% 0. OPTIONS
% ==============================================================================
% Per-document metadata may be passed in the class option list, e.g.
%   \documentclass[landscape=true, lecture-caps={1.0,1.0}, quiz-days=T]{schedule}
% Any option containing "=" is a metadata key=value pair; every other option is
% forwarded to article. Metadata is applied at the end of section 5 (after
% coursemeta.tex loads, so document options win) by reading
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
\LoadClass{article}

% A class-option value containing a comma (e.g. lecture-caps={1.0, 1.0}) is split
% by the kernel's option parser into a stray fragment with no "=", which would be
% reported as an "unused global option". The real values are consumed from
% \@raw@classoptionslist below, so discard those spurious leftovers.
\AtEndOfClass{\global\let\@unusedoptionlist\@empty}

% ==============================================================================
% 1. PACKAGES
% ==============================================================================
\RequirePackage{geometry}
\RequirePackage{fontspec}
\RequirePackage{xcolor}
% The calendar grid is a tabularray longtblr: it page-breaks like longtable but
% colors cells natively (\SetCell{bg=...}), avoiding the longtable+colortbl
% empty-\special{} artifact that made LuaLaTeX log "Non-PDF special ignored!".
\RequirePackage{tabularray}
% Suppress longtblr's cross-page "(Continued)" head and "Continued on next page"
% foot: the grid reads as one continuous calendar (the header row already
% repeats via rowhead), and dropping them reclaims the vertical space they'd
% consume at each break — which keeps a long schedule paginating as tightly as
% the old xltabular did. The contfoot's `empty` template drops the foot outright;
% the conthead's `empty` template is a no-op in this tabularray release, so we
% blank its text macro instead (\AtBeginDocument, after tabularray sets it).
\SetTblrTemplate{contfoot}{empty}
\AtBeginDocument{\def\tblrcontheadname{}}
\RequirePackage{xparse}
\RequirePackage{expl3}
\RequirePackage{etoolbox}
\RequirePackage{xstring}
\RequirePackage{luacode}
\RequirePackage{lastpage}
\RequirePackage{fancyhdr}

\RequirePackage{course-metadata}

% hyperref (hidelinks: no coloured boxes, this is a print-first class) so the PDF
% carries a document title. Without it the central \TeXLibDeclareDocTitle hook in
% course-metadata.sty has no \hypersetup to feed -- a blank viewer tab normally,
% and PDF/UA clause 8.11.1 in an accessible build. (Schedule still fails other
% clauses from its calendar structure, so this does not make it conform on its
% own, but it removes 8.11.1 and titles the normal PDF.)
\RequirePackage[hidelinks]{hyperref}

% PDF document title (PDF/UA clause 8.11.1) -- see course-metadata.sty.
\TeXLibDeclareDocTitle{\GetCourse\space\GetTerm\space Tentative Schedule}

% ==============================================================================
% 2. BUILD FLAGS — UNIFIED TeXLib CLI
% ==============================================================================
\RequirePackage{texlib-build}

% Publishable: the builder clones the built PDF to the coded
% "<SUBJECT> <number>.<section>_<term>_<LastName>_Schedule.pdf" and to
% "Tentative Schedule.pdf", and drops a "<course> <term> Schedule" desktop
% shortcut. See the publish sidecar in course-metadata.sty. The generic name
% matches the document title declared above, and is one of the two names
% package_for_lms.py bundles.
%
% The [Schedule] coded-suffix is required, not decorative: the unsuffixed coded
% name is reserved for the syllabus, which must match the Math & Stat Office
% submission convention verbatim. Without it both classes in a course clone to
% one filename and the later build wins.
\TeXLibDeclarePublishable[Schedule]{schedule}{Tentative Schedule}{Schedule}


% ==============================================================================
% 3. PAGE LAYOUT
% ==============================================================================
\AtBeginDocument{
	\pagestyle{fancy}
	\fancyhf{}
	\renewcommand{\headrulewidth}{0pt}
	\setlength{\headwidth}{\textwidth}
	\cfoot{\thepage\ of \pageref{LastPage}}
	% Continuation-page day-name band (see section 6a): installed on every
	% build but inert until \SchedContHeaderSetup arms it, so month-pages and
	% tabularray schedules render exactly as before. Installed HERE, not from
	% the setup call, because the setup runs inside the schedule environment's
	% group and a local \fancyhead would revert before the last page ships.
	\fancyhead[L]{\sched@drawconthead}
}

% ==============================================================================
% 4. LUA BRIDGE
% ==============================================================================
% LuaLaTeX only — the calendar grid is built by a Lua engine. Under a non-Lua
% engine, fail with a clear instruction instead of a cryptic \directlua error.
\ifdefined\directlua
\directlua{
	local function load_safe(name)
		local cls_path = kpse.find_file("schedule.cls")
		local sep = string.char(92)
		local base_dir = cls_path and cls_path:match("(.*[/" .. sep .. "])") or ""
		local path = kpse.find_file(name, "lua")
		if not path then
			path = base_dir .. name
			if not lfs.attributes(path) then
				path = base_dir .. "../" .. name
				if not lfs.attributes(path) then path = name end
			end
		end
		dofile(path)
	end
	load_safe("date.lua")
	load_safe("calendar.lua")
	load_safe("schedule.lua")
}
\else
	\ClassError{schedule}{The schedule class requires LuaLaTeX}{%
		schedule builds its calendar through a Lua engine (\string\directlua),
		which only exists under LuaLaTeX. Compile this document with lualatex.}%
\fi

% ==============================================================================
% 5. CLASS-LOCAL METADATA KEYS
% ==============================================================================
\ExplSyntaxOn

\clist_new:N \g__sched_lecture_caps_clist
\clist_new:N \g__sched_quiz_days_clist
\clist_new:N \g__sched_recitation_days_clist
\clist_new:N \g__sched_exam_days_clist
\bool_new:N  \g__sched_landscape_bool
\bool_new:N  \g__sched_monthpages_bool
\bool_new:N  \g__sched_boxgrid_bool

\keys_define:nn { meta } {
	lecture-caps     .clist_gset:N = \g__sched_lecture_caps_clist,
	quiz-days        .clist_gset:N = \g__sched_quiz_days_clist,
	recitation-days  .clist_gset:N = \g__sched_recitation_days_clist,

	% exam-days = F  ->  \exam places on the next day in this set instead of the
	% next lecture day. For a course whose exams sit in a recitation or lab
	% section rather than in lecture: topics still flow across the lecture
	% columns, but an exam jumps to the next matching day. Unset (the default)
	% keeps the historic behaviour of placing exams on lecture days.
	exam-days        .clist_gset:N = \g__sched_exam_days_clist,

	% month-pages = true  ->  one table per calendar month, each on its own
	% page, with month-boundary weeks repeated so every month shows full weeks.
	% Default (false / key omitted) keeps the term as one continuous table.
	month-pages   .bool_gset:N = \g__sched_monthpages_bool,

	% box-grid = true  ->  render the calendar as stacked box rows (\schedrow /
	% \schedcell) instead of an xltabular.  Both look the same, but the box grid
	% ships each cell's content eagerly during normal box construction, so
	% SyncTeX attributes every cell to its own grid-file line — which is what
	% makes double-click inverse search land on the directive that produced the
	% cell (see the SyncTeX writeup in schedule.lua's render_grid).  xltabular
	% defers shipout to its output routine, collapsing every cell's attribution
	% to one line, so inverse search cannot work per-cell under it.  Default
	% (false) keeps the historical xltabular rendering.
	box-grid      .bool_gset:N = \g__sched_boxgrid_bool,

	landscape     .code:n = {
		\str_if_eq:nnTF { #1 } { true }
			{
				\bool_gset_true:N \g__sched_landscape_bool
				\geometry{ landscape, margin=0.5in, includefoot }
			}
			{
				\bool_gset_false:N \g__sched_landscape_bool
				\geometry{ portrait,  margin=0.5in, includefoot }
			}
	},

	portrait      .code:n = {
		\str_if_eq:nnT { #1 } { true } {
			\bool_gset_false:N \g__sched_landscape_bool
			\geometry{ portrait,  margin=0.5in, includefoot }
		}
	},
}

\NewExpandableDocumentCommand{\GetLectureCaps}{}{
	\clist_use:Nn \g__sched_lecture_caps_clist {,}
}
\NewExpandableDocumentCommand{\GetQuizDays}{}{
	\clist_use:Nn \g__sched_quiz_days_clist {,}
}
\NewExpandableDocumentCommand{\GetRecitationDays}{}{
	\clist_use:Nn \g__sched_recitation_days_clist {,}
}
\NewExpandableDocumentCommand{\GetExamDays}{}{
	\clist_use:Nn \g__sched_exam_days_clist {,}
}

% Expands to the Lua literal `true`/`false` for the month-pages flag, so the
% \end{schedule} hook can pass it straight into render_grid(...).
\NewExpandableDocumentCommand{\GetMonthPagesFlag}{}{
	\bool_if:NTF \g__sched_monthpages_bool { true } { false }
}

% Same, for the box-grid flag — second argument to render_grid(...).
\NewExpandableDocumentCommand{\GetBoxGridFlag}{}{
	\bool_if:NTF \g__sched_boxgrid_bool { true } { false }
}

% Apply document metadata from the class option list now that the keys above and
% coursemeta.tex are loaded (so document options override coursemeta defaults).
\MetaApplyClassOptions

% ACCESSIBLE: force the box-grid renderer on. The default xltabular (tabularray)
% calendar cannot be tagged -- tabularray rebuilds the galley below the structure
% layer, so its cells produce a deeply mis-nested tree (hundreds of P-P/P-Part/
% StructTreeRoot-* violations). The box grid draws the same calendar from stacked
% \hbox rows that tag cleanly (paired with the \tagstructbegin{Sect} wrapper in
% the schedule environment). This overrides box-grid=false; a normal build keeps
% whatever the user chose. Tradeoff: the box grid shows the day-name header only
% on the first page of a continuous grid (month-pages repeats it per month).
\cs_if_exist:NT \TeXLibAccessibleMode
	{ \bool_gset_true:N \g__sched_boxgrid_bool }

\ExplSyntaxOff

% ==============================================================================
% 6. BOX-GRID RENDERER (opt-in: box-grid = true)
% ==============================================================================
% An alternative to the xltabular calendar that draws the SAME grid out of
% stacked box "rows" instead of a table.  Motivation is SyncTeX inverse search:
% xltabular (via longtable) defers real box shipout to its output routine, by
% which point every cell's raw SyncTeX line has collapsed to the grid file's
% last line, so double-clicking any calendar cell in the PDF cannot resolve to
% the directive that produced it.  A box grid ships each cell during ordinary
% box construction, so SyncTeX records each cell against its own grid-file line
% and the .schedmap rewrite (see schedule.lua) can repoint clicks at the user's
% source.  Trade-off: this hand-rolls what xltabular gives for free; the Lua
% engine drives it (schedule.lua's render_grid box-grid branch), so the class
% only supplies the drawing macros.  Page-break placement works (rows are atomic
% \hboxes, so TeX breaks cleanly between them and never splits a row), but the
% day-name header is emitted once at the top of each page-GROUP, not once per
% physical page: a single continuous grid (month-pages off) that overflows onto
% a second page shows no header on the continuation.  In month-pages mode each
% month is its own group with its own header, so a multi-page schedule in that
% mode gets a header on every page — the recommended pairing.
%
% Layout model: each row is ONE \hbox placed in the main vertical list with
% \offinterlineskip active, so framed cells of one height butt with no gap and a
% row is atomic across page breaks (TeX never breaks inside an \hbox).  The
% components must NOT meet that \hbox on their raw minipage baselines: a
% [t][h][*] minipage's baseline sits at its first line, so a cell whose date is
% \fbox'd (month starts) rode ~\fboxsep higher than its neighbours, the
% [c]-centred week label rode lower than both, and every row's bounding box
% absorbed the spread as dead space between rows.  \sched@topalign therefore
% re-baselines every framed component to one uniform profile — height = the
% standard frame, depth = whatever its row has grown past that (0 for most
% rows) — so content differences cannot move a frame: tops align, bottoms
% align, and a row's bounding box is exactly its frames.
% Adjacent cells kern back by \fboxrule so shared vertical borders draw once;
% the Lua emitter kerns the same amount vertically between rows.
%
% Row height: \schedrowh is a MINIMUM.  A cell's height is known only once it is
% typeset, and every frame in the row needs the tallest one, so a row is built
% in two steps.  \schedrow and \schedcell typeset the week label and the days
% into boxes, each on its own grid-file line; \schedrowend then frames them all
% at the row's height.  Each cell is typeset once (no measuring copy, which
% would step counters and write tags twice).
\newlength{\schedcellw}
\newlength{\schedlabelw}
\newlength{\schedrowh}
\newlength{\schedpad}
\newlength{\schedheadh}
\newlength{\scheddividergap}
% The five dimensions below are CALIBRATED against the tabularray renderer, by
% overlaying 100dpi renders of the same scenario and matching rule positions
% (WEEK column outer width 52pt, row pitch 4.75em+0.4pt, header band 21pt).
% The goal is that the two renderers are pixel-interchangeable: an accessible
% build (which forces box-grid) then paginates and aligns like the normal
% tabularray PDF.  Each value states the tabularray quantity it reproduces;
% re-measure against a tabularray render before changing any of them.
\setlength{\schedlabelw}{4.5em}   % WEEK column: outer = 4.5em+2(fboxsep+rule)
                                  % = 51.8pt, matching the `c` column's 52pt
\setlength{\schedrowh}{\dimexpr4.75em-6pt\relax}
                                  % least cell height: row PITCH (frame +
                                  % 2fboxsep+2rules - overlap) = 4.75em+0.4pt,
                                  % the xltabular 4.75em week-parbox + hline
\setlength{\schedpad}{3pt}        % inner horizontal cell padding: with fboxsep
                                  % (3pt) totals tabularray's 6pt colsep
\setlength{\schedheadh}{1.4em}    % header-row inner height: framed total 20.8pt
                                  % tracks the xltabular header band's 21pt
\setlength{\scheddividergap}{2.5pt}% white gap inside the WEEK||days double rule
                                  % (rule centres 2.9pt apart, as tabularray's)

% \sched@topalign{inner-height}{framed material}: the re-baseliner described
% above.  Raising the box by (total - \ht), total = #1 + fboxsep/rule padding,
% pins its TOP at that total above the baseline, regardless of what the first
% line inside happens to be.  A frame of inner height #1 then ends exactly on
% the baseline (dp = 0); a taller one hangs below it by the difference.
\newsavebox{\sched@box}
\newcommand{\sched@topalign}[2]{%
	\sbox{\sched@box}{#2}%
	\raisebox{\dimexpr#1+2\fboxsep+2\fboxrule-\ht\sched@box\relax}{\usebox{\sched@box}}}

% \SchedSetCols{n}: compute \schedcellw for n equal day columns.  Each framed
% component is 2(\fboxsep+\fboxrule) wider than its minipage, the divider gap
% adds \scheddividergap, and the n-1 inter-cell kerns give back \fboxrule each;
% collecting terms leaves the constants below.  Called by render_grid before
% emitting rows (the active-column count is only known to the Lua engine).
\newcommand{\SchedSetCols}[1]{%
	\setlength{\schedcellw}{\dimexpr(\textwidth-\schedlabelw-\scheddividergap
		-2\fboxsep-3\fboxrule
		-#1\dimexpr2\fboxsep+\fboxrule\relax)/#1\relax}%
}

% \sched@hold{color}{material}: set the row's next component aside, with its
% fill and its grid-file line, for \schedrowend to frame.  Component 1 is the
% week label, the days follow; the registers are allocated on first use.
\newcount\sched@held
\newcount\sched@drawn
\newlength{\sched@rowinner}
\newcommand{\sched@hold}[2]{%
	\advance\sched@held\@ne
	\ifcsname sched@held@\the\sched@held\endcsname\else
		\expandafter\newsavebox\csname sched@held@\the\sched@held\endcsname
	\fi
	\expandafter\sbox\csname sched@held@\the\sched@held\endcsname{#2}%
	\expandafter\def\csname sched@fill@\the\sched@held\endcsname{#1}%
	\expandafter\edef\csname sched@line@\the\sched@held\endcsname{\the\inputlineno}}

% \schedrow{n}: open a row with its WEEK-column cell.  The week number is
% centered in the standard height, not in a grown row: that is where the
% tabularray renderer's fixed-height week box puts it.
\newcommand{\schedrow}[1]{%
	\sched@held=\z@
	\setlength{\sched@rowinner}{\schedrowh}%
	\sched@hold{white}{%
		\begin{minipage}[t][\schedrowh][c]{\schedlabelw}\centering\textbf{#1}\end{minipage}}}

% \schedcell{color}{content}: a full-bleed-colored day cell.  content is set in
% a top-aligned padded minipage at its natural height, and the row grows if it
% has to.  The \schedcellinset drop matches where the tabularray cells' first
% ink starts (4.3pt below the row rule; fboxsep+fboxrule alone leave it at
% 2.8pt) — same calibration method as the length block above.
%
% The closing kern gives a shallow last line the depth of a \strut, as
% tabularray does (a \kern, because \endminipage does an \unskip).  That strut
% may use up the bottom \fboxsep, so the last line sits as far above the rule
% below it as in the tabularray renderer, and a row grows only when it has to.
\newlength{\schedcellinset}
\setlength{\schedcellinset}{1.6pt}
\newcommand{\schedcell}[2]{%
	\sched@hold{#1}{\hspace{\schedpad}%
		\begin{minipage}[t]{\dimexpr\schedcellw-2\schedpad\relax}%
			\vspace*{\schedcellinset}%
			#2\par
			\ifdim\prevdepth>-\@m\p@ \ifdim\prevdepth<\dp\strutbox
				\kern\dimexpr\dp\strutbox-\prevdepth\relax
			\fi\fi
		\end{minipage}%
		\hspace{\schedpad}}%
	\sched@fitrow{\csname sched@held@\the\sched@held\endcsname}}
\newcommand{\sched@fitrow}[1]{%
	\ifdim\dimexpr\ht#1+\dp#1-\fboxsep\relax>\sched@rowinner
		\setlength{\sched@rowinner}{\dimexpr\ht#1+\dp#1-\fboxsep\relax}%
	\fi}

% \schedrowend: frame the held components at the row's height and place the row.
% Setting a box's depth changes the frame around it, not its content.  Each
% frame is drawn under its component's own SyncTeX line, so a click in a cell's
% blank part finds the same directive as a click on its text (mode 1 is what
% makes LuaTeX stamp boxes and rules with the forced line).  A grown row's
% extra height is depth (see \sched@topalign); \prevdepth is reset so that text
% after the grid keeps the distance it has after a standard row.
\newcommand{\schedrowend}{%
	\directlua{tex.set_synctex_mode(1)}%
	\hbox{%
		\sched@drawheld{1}\scheddivider
		\sched@drawn=\@ne
		\@whilenum\sched@drawn<\sched@held\do{%
			\advance\sched@drawn\@ne
			\kern-\fboxrule
			\sched@drawheld{\the\sched@drawn}}}%
	\directlua{tex.force_synctex_line(0) tex.set_synctex_mode(0)}%
	\ifvmode\prevdepth=\z@\fi}
\newcommand{\sched@drawheld}[1]{%
	\expandafter\sched@frameheld\csname sched@held@#1\expandafter\endcsname
		\csname sched@fill@#1\expandafter\endcsname
		\csname sched@line@#1\endcsname}
\newcommand{\sched@frameheld}[3]{%
	\directlua{tex.force_synctex_line(#3)}%
	\dp#1=\dimexpr\sched@rowinner-\ht#1\relax
	\sched@topalign{\schedrowh}{\fcolorbox{black}{#2}{\usebox{#1}}}}

% \scheddivider: the doubled vertical rule between the WEEK column and the days
% (mirrors xltabular's `c ||`).  The two rules are the label's right border and
% the first day cell's left border with \scheddividergap of white between — no
% box of its own (the old framed-strut divider carried \fboxsep of padding and
% read as a fat white channel).  The emitter follows it with \kern-\fboxrule
% (the standard border-overlap kern), compensated here.
\newcommand{\scheddivider}{\kern\dimexpr\scheddividergap+\fboxrule\relax}

% \schedheadcell{width}{text}: a short (single-line) header cell.
\newcommand{\schedheadcell}[2]{%
	\sched@topalign{\schedheadh}{\fcolorbox{black}{white}{%
		\begin{minipage}[t][\schedheadh][c]{#1}\centering\textbf{#2}\end{minipage}}}}

% ------------------------------------------------------------------------------
% Continuation-page header (continuous box grid only)
% ------------------------------------------------------------------------------
% A continuous box grid used to show the day-name header only on its first page
% — the documented tradeoff against the tabularray renderer, whose rowhead
% repeats atop every page. Repeating a header from plain stacked \hboxes needs
% no output-routine surgery once the problem is split in two:
%
%   1. RESERVE. tabularray withholds its repeated-head height from every
%      page-capacity decision (\l__tblr_row_head_foot_dim in its splitter), so
%      it breaks one row "early" whenever the head wouldn't also fit. The Lua
%      emitter reproduces that with a \nobreak\vskip\sched@ctreserve\penalty0
%      \vskip-\sched@ctreserve sandwich at every inter-row breakpoint: mid-page
%      the two glues cancel; at a page break TeX keeps the +reserve above the
%      break (the same bottom margin tabularray leaves) and discards the rest.
%      The \nobreak plus glue-after-discardable rules make the \penalty0 the
%      ONLY legal breakpoint between rows, so the reserve cannot be sidestepped.
%   2. DRAW. \topskip is raised to reserve + row height, so every continuation
%      page's first row starts exactly one header band below the text top —
%      where tabularray's repeated head ends (every row has the standard
%      height; what a grown row adds is depth, which \topskip does not see) —
%      and the band itself is painted
%      into that gap by the page style (\sched@drawconthead below). A repeated
%      running header is PAGINATION DECORATION, so drawing it from the page
%      style is also the semantically right tagging: page-style material is
%      artifact under an accessible build, exactly how PDF/UA wants repeated
%      headers marked, while the page-1 header stays real, tagged content.
%
% \SchedContHeaderSetup{<band material>} is emitted by render_grid ahead of a
% continuous grid's rows (never in month-pages mode, whose groups re-emit real
% headers per page). It freezes the band into a box (column widths are known
% at that point), records the page the grid starts on, raises \topskip, and
% arms the always-installed page-style hook for LATER pages. EVERY assignment
% here is \global (or \xdef): the grid file is \input inside \end{schedule},
% i.e. inside the environment's group, and the last page ships long after that
% group closes — a local assignment would silently revert before shipout,
% which is exactly how the first cut of this lost its band.
\newsavebox{\sched@contheadbox}
\newlength{\sched@ctreserve}
\newcommand{\sched@gridstartpage}{0}
\newif\ifsched@ctarmed
\newcommand{\SchedContHeaderSetup}[1]{%
	\global\setbox\sched@contheadbox\hbox{#1}%
	\global\sched@ctreserve=\dimexpr\ht\sched@contheadbox+2pt+\fboxrule\relax
	\xdef\sched@gridstartpage{\the\value{page}}%
	% +0.6pt: measured residual against longtblr's continuation-page rowhead
	% (its first row rule sits at 59.9pt from the paper top; the reserve+row
	% sum alone lands ours at 59.3pt).
	\global\topskip=\dimexpr\sched@ctreserve
		+\schedrowh+2\fboxsep+2\fboxrule+0.6pt\relax
	\global\sched@ctarmedtrue
}
% Painted from fancyhdr's left head slot (installed unconditionally in the
% \AtBeginDocument block below; inert until armed): drop from the head
% baseline into the text block so the band's top edge lands on the text top
% (\headsep spans the head-to-body gap). Zero-sized so the head keeps its
% metrics.
% \sched@ctbanddrop: extra drop past the \headsep+band-height anchor,
% calibrated (100/600dpi overlays again) so the band's top edge lands 1.1pt
% below the text top — where longtblr's repeated rowhead puts its own.
\newlength{\sched@ctbanddrop}
\setlength{\sched@ctbanddrop}{4.6pt}
\newcommand{\sched@drawconthead}{%
	\ifsched@ctarmed
		\ifnum\value{page}>\sched@gridstartpage\relax
			\raisebox{\dimexpr-\headsep-\ht\sched@contheadbox
					-\sched@ctbanddrop\relax}[0pt][0pt]{%
				\usebox{\sched@contheadbox}}%
		\fi
	\fi}

% \SchedRowBreak: the inter-row breakpoint of a continuous grid — the reserve
% sandwich plus the standard border-overlap kern (grid-file-facing name: the
% grid is \input with @ at its ordinary catcode, so rows cannot reference the
% @-named reserve directly). Legality bookkeeping: after the \nobreak, the +R
% glue is preceded by a discardable and cannot break; \penalty0 can; the -R
% glue, the kern and the \offinterlineskip \lineskip glue that follows are all
% glue-after-discardable, so the \penalty0 is the ONLY breakpoint between rows.
% A break there keeps +R above it (tabularray's reserved bottom margin) and
% discards everything after up to the next row's box.
\newcommand{\SchedRowBreak}{%
	\nobreak
	\vskip\sched@ctreserve
	\penalty0
	\vskip-\sched@ctreserve
	\kern-\fboxrule}

% ==============================================================================
% 7. SCHEDULE ENVIRONMENT
% ==============================================================================
% \maketitle / \scheduletitle render the standard banner. Call \maketitle
% (or \scheduletitle) explicitly in the document body when you want the
% banner; the schedule environment no longer emits it on its own, so a
% document can run the grid title-less (e.g. when the title lives elsewhere).
\newcommand{\scheduletitle}{%
	\noindent
	{\LARGE \GetCourseSubject\ \GetCourseNumber\ \GetCourseTitle\ Tentative\ Schedule
		\hfill \GetSeason \space \GetYear}\par
	% Section line is rendered only if course-section is set to a non-empty value
	% in coursemeta.tex. To omit it for a course without a section number, either
	% leave the key out of coursemeta.tex entirely or set it to empty
	% (course-section = ,).
	\IfMetaSet{course-section}{%
		\vspace{0.5em}%
		\noindent{\Large Section\ \GetCourseSection}\par
	}{}%
	\vspace{1em}
}
\renewcommand{\maketitle}{\scheduletitle}

\NewDocumentEnvironment{schedule}{ }
{
	\directlua{
		init_scheduler(
			"\GetStartDate",
			"\GetEndDate",
			"\GetLectureDays",
			"\GetRecitationDays",
			"\GetQuizDays",
			"\GetLectureCaps",
			"\GetYear",
			"\GetExamDays"
		)
	}

	% ----- Schedule directives -----
	\RenewDocumentCommand{\section}{ O{1.0} m }{
		\directlua{ L_section(nil, "\luaescapestring{##2}", "\luaescapestring{##1}") }
	}
	\NewDocumentCommand{\topic}{ O{1.0} m }{
		\directlua{ L_topic(nil, "\luaescapestring{##2}", "\luaescapestring{##1}") }
	}
	\NewDocumentCommand{\holiday}{ m o m }{
		\directlua{ L_holiday("\luaescapestring{##1}",
								"\IfValueT{##2}{##2}",
								"\luaescapestring{##3}") }
	}
	\NewDocumentCommand{\noquiz}{ m }{
		\directlua{ L_skip_quiz("\luaescapestring{##1}") }
	}
	\NewDocumentCommand{\quiz}{ O{} }{
		\directlua{ L_quiz("\luaescapestring{##1}") }
	}
	\NewDocumentCommand{\note}{ o m }{
		\directlua{ L_meta("\luaescapestring{##2}",
							"\IfValueT{##1}{##1}",
							"bottom", "") }
	}

	% Convenience aliases
	\NewDocumentCommand{\syllabus}{ }{
		\directlua{ L_topic(nil, "Syllabus", 1.0) }
	}
	\NewDocumentCommand{\examreview}{ O{1.0} }{
		\directlua{ L_exam_review("\luaescapestring{##1}") }
	}
	% \exam  | \exam[noquiz]  | \exam[length=1.5, noquiz]
	\NewDocumentCommand{\exam}{ O{} }{
		\directlua{ L_exam("\luaescapestring{##1}") }
	}
	\NewDocumentCommand{\finalreview}{ O{1.0} }{
		\directlua{ L_topic(nil, "Final~Review", "\luaescapestring{##1}") }
	}
	% \finalsweek[Start-Date][Duration]
	\NewDocumentCommand{\finalsweek}{ O{} O{5} }{
		\directlua{
			L_finals_week(
				"\luaescapestring{##1}",
				"\luaescapestring{\GetFinalDate}",
				"\luaescapestring{\GetFinalTime}",
				"\luaescapestring{##2}"
			)
		}
	}
	\NewDocumentCommand{\winterbreak}{ O{Winter~Break} }{
		\directlua{ L_winterbreak_auto("\luaescapestring{##1}") }
	}
	\NewDocumentCommand{\debugdate}{ }{ \directlua{ L_debug_cursor() } }
}
{
	% ACCESSIBLE: wrap the grid in an explicit structure element. The box-grid
	% renderer (forced on earlier) draws each week as a bare \hbox in the vertical
	% list; bare boxes don't engage LaTeX's block/paragraph tagging, so their
	% cell structure (Div/text) orphans as a direct child of StructTreeRoot
	% instead of nesting under the document's single <Document> element -- failing
	% PDF/UA 8.2.5.2 (one Document) and the Table 5 StructTreeRoot-* rules. An
	% explicit <Sect> opened here (a proper child of <Document>) re-parents every
	% row under it. Gated: \tagstructbegin exists only under \DocumentMetadata.
	\ifdefined\TeXLibAccessibleMode\tagstructbegin{tag=Sect}\fi
	\directlua{ render_grid(\GetMonthPagesFlag, \GetBoxGridFlag) }
	\ifdefined\TeXLibAccessibleMode\tagstructend\fi
}

\endinput
