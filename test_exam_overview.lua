-- test_exam_overview.lua -- contract for problem_engine.lua's autoexam_overview():
-- THE "WHAT TO EXPECT" HANDOUT IS WRITTEN FROM THE EXAM'S OWN BODY.
--
-- The handout lists each \problem call with its section, a description, its
-- points and where to study, and labels the rows by the exam's shuffle: pages
-- i., ii. and a number on each page under \shuffle[pages]; no number under
-- \shuffle; the printed number and page when nothing is shuffled. A
-- description comes from \problemoverview, then the bank's summary key, then
-- its topic. A braced bank value keeps its commas (parse_meta). Nothing of a
-- problem's statement may reach the handout.
--
-- Pure texlua (no TeX build): loads the real engine, stubs io.open to hand it
-- the source and tex.sprint to collect what it writes. Run from the repo root:
--   texlua test_exam_overview.lua        (exit code = number of failures)

kpse.set_program_name("texlua")
dofile("problem_engine.lua")
local T = _G.texlib

local fails = 0
local function check(label, cond, detail)
	if cond then
		print("  PASS  " .. label)
	else
		fails = fails + 1
		print("  FAIL  " .. label .. (detail and ("  -- " .. tostring(detail)) or ""))
	end
end

-- Run the overview over `body` (the text between \begin{document} and
-- \end{document}) and return everything it sprinted, joined by newlines.
local function overview_of(body, opts)
	opts = opts or {}
	local out = {}
	local source = "\\documentclass{autoexam}\n\\begin{document}\n" .. body .. "\n\\end{document}\n"
	T.tex = {
		jobname = "exam",
		sprint = function(s) out[#out + 1] = s end,
		error = function(s) out[#out + 1] = "ERROR " .. s end,
	}
	T.io = { open = function()
		return { read = function() return source end, close = function() end }
	end }
	T.texio = { write_nl = function(s) out[#out + 1] = "LOG " .. s end }
	T.autoexam_versions = opts.versions or {}
	T.autoexam_shuffle_pages = opts.grain ~= nil
	T.autoexam_shuffle_grain = opts.grain or "problems"
	T.autoexam_overview()
	return table.concat(out, "\n")
end

-- Bank: through define_problem_from_env, the way \begin{problem} reaches it.
T.define_problem_from_env("p_quad", "topic=quadratic-models, section=3.4",
	"A ball is thrown STATEMENTMARK. \\begin{parts}\\ppart a\\ppart b\\end{parts}")
T.define_problem_from_env("p_circle",
	"topic=circles, section=1.4, summary={Graph a circle, given its equation}",
	"Graph STATEMENTMARK.")
T.define_problem_from_env("p_cplx",
	"topic=complex, section=A.7, study={Quiz 4, Example A.7.2}", "Simplify STATEMENTMARK.")

check("parse_meta: a braced value keeps its comma",
	T.problem_db.p_circle.meta.summary == "Graph a circle, given its equation",
	T.problem_db.p_circle.meta.summary)
check("parse_meta: unbraced keys still split on commas",
	T.problem_db.p_circle.meta.section == "1.4", T.problem_db.p_circle.meta.section)

T.set_problem_overview("p_quad", "study = {Similar to Quiz 3}")

local body = [[
\maketitle
\begin{problems}
	\problem[4,2]{p_quad}   % a comment naming \problem{p_cplx} is not a call
	\problem[3]{p_circle}
	\newpage
	\problem[2.5]{p_cplx}
	\problem[5]{section=2.5, topic=power-functions}
\end{problems}
]]

local pages = overview_of(body, { versions = { "A", "B" }, grain = "pages" })
check("pages: the first page is labelled i.", pages:find("i. & 1. & 3.4", 1, true), pages)
check("pages: the second page is labelled ii. and numbers from 1",
	pages:find("ii. & 1. & A.7", 1, true), pages)
check("pages: a page rule separates the pages", pages:find("\\AutoExamOverviewPageRule", 1, true))
check("pages: the shuffle sentence names the pages",
	pages:find("these pages in a different order", 1, true))
check("description: a topic reads as words", pages:find("Quadratic models", 1, true))
check("description: a bank summary wins over the topic",
	pages:find("Graph a circle, given its equation", 1, true))
check("description: a filter is described by its own keys",
	pages:find("2.5 & Power functions", 1, true), pages)
check("study: \\problemoverview gives it", pages:find("Similar to Quiz 3", 1, true))
check("study: a bank key with a braced comma gives it whole",
	pages:find("Quiz 4, Example A.7.2", 1, true))
check("points: a CSV sums and a decimal stays", pages:find("& 6 &", 1, true)
	and pages:find("& 2.5 &", 1, true), pages)
-- Rows end " \\" (space, two backslashes); the header row's end has no space.
check("a commented \\problem is not a row", select(2, pages:gsub(" \\\\\n", "")) == 4, pages)
check("sections: sorted, numbers before letters",
	pages:find("{1.4, 2.5, 3.4, A.7}", 1, true), pages)
check("no statement text reaches the handout", not pages:find("STATEMENTMARK", 1, true))
check("the run ends the document", pages:find("\\enddocument", 1, true))

local shuffled = overview_of(body, { versions = { "A", "B" }, grain = "problems" })
check("problems: no number or page column", not shuffled:find("Page", 1, true)
	and not shuffled:find("Problem}", 1, true), shuffled)
check("problems: the sentence says the problems move",
	shuffled:find("these problems in a different order", 1, true))

local plain = overview_of(body, {})
check("unshuffled: numbered as printed, with the page",
	plain:find("3 & 2 & A.7", 1, true), plain)
check("unshuffled: no shuffle sentence", plain:find("\\AutoExamOverviewEnd{}", 1, true), plain)

local single = overview_of(body, { versions = { "A" }, grain = "pages" })
check("one version: no shuffle sentence", single:find("\\AutoExamOverviewEnd{}", 1, true))

T.set_overview_topic("complex", "Arithmetic with complex numbers")
local named = overview_of(body, {})
check("\\overviewtopic names a topic", named:find("Arithmetic with complex numbers", 1, true), named)

T.define_problem_from_env("p_span", "topic=rational-functions, section=2.1--2.2", "Find STATEMENTMARK.")
T.define_problem_from_env("p_two", "topic=equations, section={R.12, 5.6}", "Solve STATEMENTMARK.")
local spans = overview_of([[
\begin{problems}
	\problem[2]{p_span}
	\problem[2]{p_two}
	\problem[2]{p_circle}
\end{problems}
]], {})
check("a range keeps its dash in the row", spans:find("2.1--2.2 & Rational functions", 1, true), spans)
check("a list keeps its comma in the row", spans:find("R.12, 5.6 & Equations", 1, true), spans)
check("sections covered: a range and a list count each section once",
	spans:find("{1.4, 2.1--2.2, 5.6, R.12}", 1, true), spans)

T.define_problem_from_env("p_long", "topic=review, section=R.9--R.11", "Do STATEMENTMARK.")
T.define_problem_from_env("p_r12", "topic=review, section=R.12", "Do STATEMENTMARK.")
T.define_problem_from_env("p_cross", "topic=graphs, section=3.1--5.3", "Do STATEMENTMARK.")
T.define_problem_from_env("p_33", "topic=graphs, section=3.3", "Do STATEMENTMARK.")
local runs = overview_of([[
\begin{problems}
	\problem[2]{p_long}
	\problem[2]{p_r12}
	\problem[2]{p_cross}
	\problem[2]{p_33}
	\problem[2]{p_two}
\end{problems}
]], {})
check("sections covered: consecutive sections join with a dash, a gap does not",
	runs:find("{3.1, 3.3, 5.3, 5.6, R.9--R.12}", 1, true), runs)

local missing = overview_of("\\begin{problems}\\problem{nope}\\end{problems}", {})
check("an unknown id is reported, not fatal",
	missing:find("no problem 'nope'", 1, true) and missing:find("\\enddocument", 1, true), missing)

print(fails == 0 and "ALL PASS" or (fails .. " FAILED"))
os.exit(fails)
