-- test_part_points.lua -- a \problem call's points list against the problem's
-- parts. \problem[4,4,6]{id} hands the list to \ppart; a bank written with the
-- exam class's own \part[n] never sees it. The check counts both kinds of part
-- (it used to count \ppart alone, so every \part bank logged "has 0 part(s)"),
-- and says so when the list cannot be what prints.
--
-- Pure texlua (no TeX build). Run from the repo root:
--   texlua test_part_points.lua        (exit code = number of failures)

kpse.set_program_name("texlua")
dofile("problem_engine.lua")
local T = _G.texlib

local fails = 0
local function check(label, cond, detail)
	if cond then print("  PASS  " .. label)
	else fails = fails + 1; print("  FAIL  " .. label .. (detail and ("  -- " .. tostring(detail)) or "")) end
end

local logs = {}
T.texio = { write_nl = function(s) logs[#logs + 1] = s end }
T.tex = { jobname = "t", print = function() end, sprint = function() end }
T.io = { open = function() return { write = function() end, close = function() end, read = function() return "" end } end }

local function warnings(id, pts)
	logs = {}
	T.get_problem(id, pts)
	return table.concat(logs, "\n")
end

T.define_problem_from_env("p_own", "topic=t",
	"Do it. \\begin{parts}\\part[4] a \\part [4] b\n\\part[6]\nc\\end{parts}")
T.define_problem_from_env("p_bare", "topic=t", "\\begin{parts}\\part a \\part b\\end{parts}")
T.define_problem_from_env("p_ppart", "topic=t", "\\begin{parts}\\ppart a\\ppart b\\end{parts}")
T.define_problem_from_env("p_sol", "topic=t",
	"\\begin{parts}\\part[2] a \\begin{partsolution}x\\end{partsolution}\\end{parts}")

check("\\part[n]: a matching list gives no warning", warnings("p_own", { "4", "4", "6" }) == "",
	warnings("p_own", { "4", "4", "6" }))
check("\\part[n]: the parts are counted", warnings("p_own", { "4", "4" }):find("has 3 part(s) but 2", 1, true),
	warnings("p_own", { "4", "4" }))
local d = warnings("p_own", { "5", "4", "6" })
check("\\part[n]: a list that differs says which points print",
	d:find("prints its parts' own points (4,4,6), not the list given (5,4,6)", 1, true), d)
local b = warnings("p_bare", { "3", "3" })
check("bare \\part: the list cannot reach it", b:find("does not reach it", 1, true), b)
check("\\ppart: counted as before, no warning", warnings("p_ppart", { "2", "3" }) == "")
check("\\ppart: a short list still warns", warnings("p_ppart", { "2" }):find("has 2 part(s) but 1", 1, true))
check("{partsolution} is not a part", warnings("p_sol", { "2" }) == "", warnings("p_sol", { "2" }))
check("\\ppart drives stretch alone: part_count unchanged for \\part banks",
	T.problem_db.p_own.part_count == 0 and T.problem_db.p_ppart.part_count == 2)

print(fails == 0 and "ALL PASS" or (fails .. " FAILED"))
os.exit(fails)
