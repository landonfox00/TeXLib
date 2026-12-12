-- problem_engine.lua
--
-- LuaLaTeX engine driving the TeXLib problem-bank workflow.  Loaded by both
-- the `autoexam` and `quiz` document classes (which subclass exam.cls
-- independently but share this engine to avoid re-implementing randomisation
-- and bank lookup).  Handles the bits that LaTeX-level macros can't do
-- cleanly:
--
--   * Problem-bank loading via \loadbank, with a sanitized id space.
--   * Per-version selection, shuffling, and deterministic seeding (set_exam_seed).
--   * Multi-version emission driven by \versions{A,B,C,...} in the document
--     preamble: one engine invocation loops over every version (and, under
--     \solutions dual/only, every solutions copy), \input-ing each in turn;
--     the Sublime builder then slices the resulting combined PDF into one
--     file per version/copy afterward (see autoexam_run_versions).  Used by
--     autoexam only — quizzes have no versioning but still benefit from the
--     randomisation helpers (\setrng, \pick*, \calcvar).
--   * Per-problem temp-file redirection so SyncTeX/inverse-search lands in the
--     originating bank file at the correct line, instead of the raw \directlua
--     call site. See the SOURCE TRACKING block below for the mechanism.
--   * Per-part point and stretch injection (\partpoints, \partstretch).
--   * Question shuffle (\shuffle): {problems}/{mcproblems} collect their items,
--     then emit them permuted per version at typeset time (pbank_emit_section +
--     problem_shuffle.lua), coordinated with first-on-page detection so problem
--     separators don't appear at the top of a new page.
--
-- Loaded by autoexam.cls / quiz.cls via \directlua{dofile(...)}; it is not
-- meant to be required directly from a document. autoexam.cls additionally
-- writes a <jobname>.srcmap after the version loop so the TeXLib Sublime
-- builder can post-process SyncTeX files for line-accurate inverse search.
--
-- Function naming:
--   `pbank_*`     — general problem-bank machinery (pbank_problem_item,
--                   pbank_apply_fix, pbank_set_bankfile, pbank_inject_part,
--                   pbank_first_on_page, pbank_part_*, pbank_stretch_list,
--                   pbank_pending_*, pbank_suppress_redirect, …).  Used by
--                   both autoexam.cls (via texlib-problembank.sty) and
--                   quiz.cls.
--   `autoexam_*`  — autoexam-only features that live in this engine because
--                   the multi-version loop needs intimate knowledge of the
--                   problem bank: autoexam_run_versions, autoexam_versions,
--                   autoexam_shuffle_pages, autoexam_write_srcmap,
--                   autoexam_read_body, autoexam_scorepage.  These would only ever be called
--                   by autoexam.cls; quiz.cls leaves them dormant.
--
-- Requires LuaLaTeX (texconfig, lua callbacks). Will not work under pdflatex
-- or xelatex.
--
-- Namespacing: LuaTeX runs ONE shared Lua state for the whole document, so the
-- ~40 names this engine used to define as bare globals (vars, fixed, match,
-- split_csv, get_var, ...) risked colliding with other packages or user
-- \directlua. The line below routes every "global" defined in this file into a
-- private environment table instead of _G; reads of stdlib/tex globals (math,
-- tex, texconfig, kpse, ...) fall through to _G via the metatable. The whole
-- engine is then exposed under the single global `texlib` (see end of file), and
-- texlib-problembank.sty calls in through it (\pbank@lua prepends `_ENV=texlib`).
local _ENV = setmetatable({}, { __index = _G })

-- Raise LuaTeX's text_input_levels limit early.  The default is 15 (TeX82),
-- which can be exhausted when autoexam repeatedly calls \input{bank_file.tex}
-- for SyncTeX attribution inside nested LaTeX \begin{document} processing.
-- 127 is a common lualatex format ceiling; raising it here is safe.
if texconfig then
	texconfig.max_in_open = 127
end

vars = {}
vars_stack = {}
-- fixed[name] = true marks a variable as user-locked for the current problem.
-- set_var/set_rng/calc_var/pick_* refuse to overwrite a fixed variable so that
-- `\problem{id}[a=1,b=2]` overrides from the document survive the bank body's
-- own randomisation calls.  push_scope/pop_scope save and restore this table
-- alongside vars so each problem starts with a clean fixed set.
fixed = {}
fixed_stack = {}
-- Set by pbank_problem_item before queueing the \directlua that calls
-- pbank_apply_pending_fix.  Using a global stash (rather than embedding the
-- fix string into the queued \directlua source) sidesteps Lua-string quoting
-- inside a TeX-tokenised \directlua argument.
pbank_pending_fix = nil
problem_db = {}
autoexam_versions = {}

-- Part labels for multi-part score rows (a, b, c, ...). Module-level so the
-- score-table renderer has one definition; parts beyond
-- the 8th fall back to a parenthesized index.
local part_letters = {'a','b','c','d','e','f','g','h'}

-- ============================================================
-- SOURCE TRACKING (for SyncTeX / inverse search)
-- ============================================================
-- current_bank_file: set by pbank_set_bankfile() (called from \loadbank)
--   before each \input of a bank file.  Captures the filename as given to
--   \loadbank so that source-map entries know which bank each problem came from.
--
-- source_map: table of { id -> {file, line, tmpfile} } accumulated as problems
--   are defined, and written to <jobname>.srcmap.  (No builder currently
--   consumes the .srcmap; inverse search is handled live by the redirect, not
--   by post-processing.  The map is kept as a diagnostic / future hook.)
--
-- Primary path — SyncTeX redirect (typeset_problem):
--   For every problem with a known source — a \loadbank'd bank file, OR the
--   exam/quiz itself for a \begin{problem} written directly in the document —
--   the typeset content is served via texlib_synctex.lua and attributed
--   directly to that file at the \begin{problem} line, so clicking the problem
--   in the PDF jumps into the real source.  This is the path for both single-
--   and multi-version builds.  The helper backs the served content with ONE
--   reused scratch file per job (<jobname>_synctex.tex), not one per problem.
--   The {solution} block (if any) gets its OWN separate redirect to the same
--   file at its own line, staged by pbank_stage_solution once the stem's
--   \@@input has actually finished (texlib_synctex_stage only holds one
--   pending redirect at a time — see that function's comment).  Choices are
--   different: they're engine-selected/shuffled per version, so there is no
--   fixed source line to redirect to; they're plain engine-generated tokens.
--
-- Fallback path — per-problem temp files (<jobname>_prob_<id>.tex):
--   Used only when a problem has no usable source: a \begin{problem} in a
--   transient multi-version body-replay file, or the helper being inactive.
--   typeset_problem() then writes p.content to a named temp file and \inputs
--   it; SyncTeX points at that temp file (human-readable, one problem per file)
--   rather than the raw \directlua call.

local current_bank_file = nil
local bank_file_stack   = {}    -- saved current_bank_file across nested \loadbank
local source_map = {}           -- id -> {file=, line=, tmpfile=}
pbank_problem_start_line = 0  -- set by \begin{problem} before \Collect@Body
-- pbank_suppress_redirect: when true, typeset_problem skips the bank-file
-- SyncTeX redirect even if it would otherwise apply, forcing the per-problem
-- _prob_ temp-file fallback.  Left false everywhere now: both single- and
-- multi-version builds use the redirect so inverse search lands in the bank
-- file.  (autoexam_run_versions formerly set it true to dodge an input-stack
-- overflow; the texlib_synctex.lua helper pops each \@@input at EOF, so that
-- no longer happens — see the note in autoexam_run_versions.)  The flag stays
-- as an explicit override hook for any future caller that needs the fallback.
pbank_suppress_redirect = false

-- Called from \loadbank before \input{bankfile}.
--
-- Records the bank-file path AND lazily activates the generic SyncTeX
-- redirect helper (texlib_synctex_setup is idempotent — the first call
-- registers the LuaTeX `open_read_file` callback, later ones are no-ops).
-- typeset_problem() stages the per-problem redirect via texlib_synctex_stage
-- immediately before \@@input-ing the bank file.
function pbank_set_bankfile(name)
	bank_file_stack[#bank_file_stack + 1] = current_bank_file or false
	current_bank_file = name
	texlib_synctex_setup()
end

-- Called from \loadbank AFTER \input{bankfile} completes.  Restores the
-- previous bank context (nil at top level) so that any \begin{problem} written
-- in the exam/quiz *after* a \loadbank is attributed to the document itself,
-- not to the bank that happened to be loaded earlier.  Stack-based so nested
-- \loadbank calls (a bank that \loadbanks another) restore correctly.
function pbank_clear_bankfile()
	local n = #bank_file_stack
	if n > 0 then
		local prev = bank_file_stack[n]
		bank_file_stack[n] = nil
		current_bank_file = prev or nil
	else
		current_bank_file = nil
	end
end

-- Sanitise a problem id for use as a filename component.
-- Keeps alphanumerics and hyphens; replaces everything else with '_'.
local function sanitize_id(id)
	return id:gsub('[^%w%-]', '_')
end

-- Quotes a Lua string literal for embedding inside a printed \directlua call:
-- escapes backslash and single-quote so it round-trips once TeX re-invokes
-- \directlua on the printed text.
local function pbank_lua_quote(s)
	return "'" .. tostring(s):gsub("[\\']", "\\%0") .. "'"
end

-- Resolve the write/read path for build-time scratch this engine creates
-- itself (per-version body files, .sco, .srcmap, per-problem SyncTeX-fallback
-- files) -- NOT the document source, which io.open's tex.jobname..".tex"
-- directly and always stays in the working directory.
--
-- io.open (and every Lua file call in this engine) is a raw OS call, blind to
-- LaTeX's own -output-directory routing -- unlike \openout, which kpathsea
-- redirects automatically, hence .aux/.log landing in the aux dir while this
-- engine's own scratch always landed next to the source. Two env vars can
-- redirect it: TEXLIB_AUX_DIR (the Sublime builder / build_versions.py export
-- it to match whatever aux dir they resolved, typically %TEMP%\texlib-aux\
-- <hash>) and, failing that, TEXMF_OUTPUT_DIRECTORY (TeX Live sets this itself
-- whenever the engine runs with -output-directory, so a plain command-line or
-- agent build that routes .aux away is covered too, without exporting anything
-- extra). Failing BOTH, tier 3 routes to a per-document subdir of the system
-- temp dir, so even a bare `lualatex doc.tex` with no routing flags keeps its
-- scratch out of the (often OneDrive-synced) course folder -- the user never
-- sees these files. Only if that temp dir can't be created does it fall back to
-- writing next to the source.
local texlib_fallback_dir   -- nil = not resolved; "" = tried and failed; else a path
local function texlib_scratch_path(name)
	local dir = os.getenv("TEXLIB_AUX_DIR")
	if not dir or dir == "" then
		dir = os.getenv("TEXMF_OUTPUT_DIRECTORY")
	end
	if not dir or dir == "" then
		-- Tier 3: a hashed per-document subdir of the system temp. Hash cwd +
		-- jobname so two documents that share a jobname (e.g. two `exam1.tex`
		-- in different folders) don't collide on one scratch dir.
		if texlib_fallback_dir == nil then
			local tmp = (os.getenv("TEMP") or os.getenv("TMP")
				or os.getenv("TMPDIR") or "/tmp"):gsub('\\', '/')
			local key = (lfs.currentdir() or "") .. "\0" .. (tex.jobname or "job")
			local h = 5381
			for i = 1, #key do h = (h * 33 + string.byte(key, i)) % 0x7FFFFFFF end
			local base = tmp .. "/texlib-scratch"
			local d = base .. "/" .. string.format("%08x", h)
			lfs.mkdir(base)   -- best-effort (ignores "already exists")
			lfs.mkdir(d)
			texlib_fallback_dir =
				(lfs.attributes(d, "mode") == "directory") and d or ""
		end
		dir = texlib_fallback_dir
	end
	if dir and dir ~= "" then
		-- Some of these paths get \input/\@@input'd by TeX (the per-version
		-- body file, the per-problem SyncTeX-fallback file), where backslash
		-- is the escape character: a raw Windows path (these dirs are
		-- os.path.join'd, so \Users\..\Temp\... on Windows) would tokenise as
		-- a run of (mostly undefined) control sequences instead of a
		-- filename. io.open accepts forward slashes on Windows too, so
		-- normalizing once here is safe for every caller, TeX-facing or not.
		return (dir:gsub('\\', '/')) .. "/" .. name
	end
	return name
end

-- Pure problem-order permutation (Fisher-Yates + extra-credit-last, driven by a
-- private MINSTD stream), factored into problem_shuffle.lua so it unit-tests
-- under plain texlua. Resolved the same way texlib-problembank.sty resolves this
-- engine: kpse, then next to the .sty, then the cwd.
local problem_shuffle = (function()
	local function find(name)
		local p = kpse.find_file(name, "lua")
		if p and lfs.attributes(p) then return p end
		local sty = kpse.find_file("texlib-problembank.sty")
		local dir = sty and sty:match("(.*[/\\])") or ""
		p = dir .. name
		if lfs.attributes(p) then return p end
		return name
	end
	return dofile(find("problem_shuffle.lua"))
end)()

-- Escape the handful of catcode-active characters that show up in bank ids
-- and meta values (identifiers commonly use underscores) before printing them
-- as literal document text -- used wherever an id/query string that did NOT
-- come from the author's own TeX source (so was never subject to the usual
-- \problem{...} argument escaping conventions) gets typeset directly, e.g. a
-- not-found placeholder or the \printbankcatalog listing.
local function pbank_texify(s)
	return (tostring(s):gsub('[_%%#&%$]', '\\%0'))
end

autoexam_shuffle_pages = false  -- set true by \shuffle in the preamble
-- Granularity of that shuffle: 'problems' (the default -- every problem is
-- movable, the authored per-page COUNTS are refilled in the new order) or
-- 'pages' (\shuffle[pages] -- each authored page keeps its own problems, in
-- their authored order, and the PAGE BLOCKS are permuted) or 'choices'
-- (\shuffle[choices] -- problems stay in authored order and only each
-- multiple-choice problem's options are shuffled).  Page mode is what
-- an exam wants when a page was laid out to fit: problem-level shuffling can
-- land two full-page problems in one page's two slots and overflow it, while
-- permuting whole pages cannot change any page's contents.
autoexam_shuffle_grain = 'problems'
pbank_first_on_page = true   -- reset by \begin{problems} and patched \newpage;
								-- read by pbank_problem_item to decide separator
-- Render mode of the active problem-section: 'mc' inside {mcproblems}, 'fr'
-- inside {problems} (and by default).  Set by the section environment.  Only an
-- MC problem (one with a \begin{choices} block) inside an {mcproblems} section
-- gets the multiple-choice frame (selection, per-version option ordering, answer
-- line, side-by-side key); the same problem in a {problems} section renders its
-- choices as a plain authored-order list.
pbank_section_mode = 'fr'

-- Per-part point/stretch injection state
-- pbank_stretch_list: set by pbank_problem_item before calling get_problem.
--   get_problem reads it, then resets it to {} so stale values never bleed across calls.
-- pbank_part_stretch: nil  → no inter-part vspace
--                        table → per-part stretch values; inject_part indexes into it
pbank_part_points  = nil  -- list of point strings, or nil
pbank_part_idx     = 0    -- current index into the above lists
pbank_part_stretch = nil  -- nil or table of stretch values (one per part gap)
pbank_stretch_list = {}   -- full stretch list passed in from pbank_problem_item

-- ============================================================
-- SEEDING
-- ============================================================
-- Optional pinned seed set via \setexamseed{n}. When set, it makes builds
-- reproducible: the no-version case uses it directly instead of os.time(), and
-- versioned exams salt their per-version hash with it (so the whole set is
-- reproducible yet versions stay decorrelated). nil => previous behavior.
exam_seed_override = nil

-- Optional per-version salt set via \setversionseed{ver}{n}. Keyed by version
-- label; when a version appears here its seed is folded with n, changing ONLY
-- that version's randomization (selection + \setrng/\calcvar values) while every
-- other version stays byte-identical. Use it to re-roll one version (e.g. a bad
-- draw on A) without disturbing the rest. Empty table => previous behavior.
version_seed_override = {}

function set_exam_seed(ver)
	local seed_val
	local pin = tonumber(exam_seed_override)
	if ver == nil or ver == "" then
		-- No version context (quizzes, single-version exams): pin if given, else
		-- a time-based seed (fresh randomization each build).
		seed_val = pin or os.time()
	else
		-- djb2-style string hash: adjacent version letters (A/B/C) must map to
		-- well-separated seeds, or their shuffles come out correlated (e.g. two
		-- versions sharing question order).  Deterministic per version.  When a
		-- seed is pinned, fold it in first so the set is reproducible.
		seed_val = 5381
		if pin then
			seed_val = (seed_val * 33 + (pin % 2147483647)) % 2147483647
		end
		-- Per-version salt: folded in for just this version, so setting it on one
		-- version re-rolls that version alone and leaves the others untouched.
		local vpin = tonumber(version_seed_override[ver])
		if vpin then
			seed_val = (seed_val * 33 + (vpin % 2147483647)) % 2147483647
		end
		for i = 1, #ver do
			seed_val = (seed_val * 33 + string.byte(ver, i)) % 2147483647
		end
	end
	-- Final multiplicative mix (Knuth's constant): single-letter versions hash to
	-- near-consecutive integers, which seed correlated sequences; this scatters
	-- consecutive seeds far apart so A/B/C shuffles are independent.
	seed_val = (seed_val * 2654435761) % 2147483647
	-- Publish the resolved seed so the typeset-time problem shuffle
	-- (pbank_emit_section) can drive its own independent MINSTD stream from it.
	current_exam_seed = seed_val
	math.randomseed(seed_val)
	-- Warm up by a seed-dependent count so different versions advance to
	-- different stream positions before any shuffle draw — desynchronises the
	-- sequences so versions don't share their first picks.
	for _ = 1, 16 + (seed_val % 17) do math.random() end
end

-- ============================================================
-- VARIABLE MANAGEMENT
-- ============================================================
function set_var(name, val)
	if fixed[name] then return end
	vars[name] = val
end

function get_var(name)
	local val = vars[name]
	if val == nil then
		-- Surface the typo in the log -- otherwise a misspelled \get{} ships a
		-- silent "??" into the PDF with no diagnostic.
		texio.write_nl("TeXLib warning: \\get{" .. tostring(name) ..
			"} references an undefined variable; printing '??'.")
		tex.print("\\textbf{??}")
	else
		tex.print(tostring(val))
	end
end

function set_rng(name, min, max)
	if fixed[name] then return end
	vars[name] = math.random(min, max)
end

-- Evaluate `expr` as a Lua expression in a sandbox whose only globals are the
-- `math` library and the current vars, and store the result in `name`. Despite
-- the "math expression" framing in the docs, this is a real Lua eval -- so e.g.
-- `(a^2 + b^2)^0.5` works, but so does any Lua expression over {math, vars}. The
-- sandbox env deliberately excludes os/io/etc.; the only practical hazard is an
-- expression that loops forever, which would hang the compile.
function calc_var(name, expr)
	if fixed[name] then return end
	local env = {math = math}
	for k, v in pairs(vars) do env[k] = v end
	local chunk, err = load("return " .. expr, "calc", "t", env)
	if chunk then vars[name] = chunk()
	else tex.error("AutoExam Math Error: " .. (err or "Unknown")) end
end

-- Evaluate `expr` as a boolean over the current vars (same sandbox as calc_var)
-- and hand the verdict back to TeX as \@pbank@condtrue / \@pbank@condfalse.
-- Backs \ifvar and the conditional-correctness \cchoiceif; a broken expression
-- reports the error and falls through to FALSE rather than aborting the build,
-- so one bad condition costs one wrong branch instead of the whole PDF.
function eval_cond(expr)
	local ok, verdict = pcall(function()
		local env = {math = math}
		for k, v in pairs(vars) do env[k] = v end
		local chunk, err = load("return " .. expr, "cond", "t", env)
		if not chunk then error(err or "unknown", 0) end
		return chunk()
	end)
	if not ok then
		texio.write_nl("TeXLib warning: condition '" .. tostring(expr) ..
			"' failed to evaluate (" .. tostring(verdict) .. "); treating as false.")
		verdict = false
	end
	-- \csname...\endcsname, not a literal \@pbank@cond..., because @ is catcode-12
	-- in the document body: the literal form tokenises as \@ (end-of-sentence)
	-- plus the stray text "pbank@condtrue", which typesets into the PDF and
	-- leaves \if@pbank@cond holding whatever it held last.  Same guard the
	-- engine uses for \@@input and the \@mcframe@* hooks.
	tex.print(verdict and "\\csname @pbank@condtrue\\endcsname"
	                  or  "\\csname @pbank@condfalse\\endcsname")
	return verdict and true or false
end

-- Same evaluation without the TeX round-trip, for engine-internal callers
-- (\cchoiceif's correctness test, resolved at emit time).
local function eval_cond_value(expr)
	local ok, verdict = pcall(function()
		local env = {math = math}
		for k, v in pairs(vars) do env[k] = v end
		local chunk, err = load("return " .. expr, "cond", "t", env)
		if not chunk then error(err or "unknown", 0) end
		return chunk()
	end)
	if not ok then
		texio.write_nl("TeXLib warning: choice condition '" .. tostring(expr) ..
			"' failed to evaluate (" .. tostring(verdict) .. "); treating as false.")
		return false
	end
	return verdict and true or false
end

function push_scope()
	local saved = {}
	for k, v in pairs(vars) do saved[k] = v end
	table.insert(vars_stack, saved)
	local saved_fixed = {}
	for k, v in pairs(fixed) do saved_fixed[k] = v end
	table.insert(fixed_stack, saved_fixed)
end

function pop_scope()
	local restored = table.remove(vars_stack)
	if restored then vars = restored end
	local restored_fixed = table.remove(fixed_stack)
	if restored_fixed then fixed = restored_fixed end
end

-- Parse "a=1, b=2, name=value" and store each pair as a fixed variable.
-- Numeric values go through tonumber; everything else is stored as the
-- trimmed string.  Unparseable fragments (no '=') are silently skipped.
function pbank_apply_fix(fix_str)
	for pair in fix_str:gmatch("[^,]+") do
		local key, val = pair:match("([^=]+)=(.+)")
		if key and val then
			key = key:gsub("^%s*(.-)%s*$", "%1")
			val = val:gsub("^%s*(.-)%s*$", "%1")
			local num = tonumber(val)
			vars[key]  = num or val
			fixed[key] = true
		end
	end
end

-- Bridge for tokens queued by pbank_problem_item: reads the global
-- pbank_pending_fix, applies it, and clears the stash.  Lets us avoid
-- embedding the fix string into a queued \directlua source (which would
-- require fragile re-quoting).
function pbank_apply_pending_fix()
	if pbank_pending_fix then
		pbank_apply_fix(pbank_pending_fix)
		pbank_pending_fix = nil
	end
end

-- ============================================================
-- RANDOMIZATION
-- ============================================================
function split_csv(str)
	local items = {}
	for item in str:gmatch("[^,]+") do
		item = item:match("^%s*(.-)%s*$")
		if item ~= "" then table.insert(items, item) end
	end
	return items
end

function store_picks(name, picked)
	vars[name .. "_count"] = #picked
	for i, v in ipairs(picked) do vars[name .. "_" .. i] = v end
end

-- Sample n items from pool WITHOUT replacement (n capped at #pool), then
-- store. Shared by pick_from_list / pick_from_range; the _r variants sample
-- WITH replacement and stay separate.
local function sample_no_replace(name, pool, n)
	n = math.min(n, #pool)
	local picked = {}
	for i = 1, n do
		local idx = math.random(1, #pool)
		table.insert(picked, pool[idx])
		table.remove(pool, idx)
	end
	store_picks(name, picked)
end

function pick_from_list(name, n, str)
	if fixed[name] then return end
	sample_no_replace(name, split_csv(str), n)
end

function pick_from_list_r(name, n, str)
	if fixed[name] then return end
	local items = split_csv(str)
	local picked = {}
	for i = 1, n do table.insert(picked, items[math.random(1, #items)]) end
	store_picks(name, picked)
end

function pick_from_range(name, n, lo, hi)
	if fixed[name] then return end
	local pool = {}
	for i = lo, hi do table.insert(pool, i) end
	sample_no_replace(name, pool, n)
end

function pick_from_range_r(name, n, lo, hi)
	if fixed[name] then return end
	local picked = {}
	for i = 1, n do table.insert(picked, math.random(lo, hi)) end
	store_picks(name, picked)
end

function get_list(name, sep)
	sep = sep or ", "
	local count = tonumber(tostring(vars[name .. "_count"])) or 0
	if count == 0 then
		texio.write_nl("TeXLib warning: \\getlist{" .. tostring(name) ..
			"} references an undefined or empty list; nothing printed.")
	end
	local parts = {}
	for i = 1, count do
		local v = vars[name .. "_" .. i]
		if v == nil then
			texio.write_nl("TeXLib warning: \\getlist{" .. tostring(name) ..
				"} slot " .. i .. " is missing; printing '??'.")
		end
		table.insert(parts, tostring(v ~= nil and v or "??"))
	end
	tex.sprint(table.concat(parts, sep))
end

-- ============================================================
-- PROBLEM DATABASE
-- ============================================================

-- Parse a "key=val, key=val" string into a table.
-- Whitespace around keys and values is ignored.
-- key = value pairs, split at the commas outside braces, so a value may hold a
-- comma when it is braced: summary = {graph $y = x^3$, $x^4$ and $x^5$}. One
-- pair of braces around a whole value is removed.
local function parse_meta(meta_str)
	local meta, pieces = {}, {}
	local depth, start, i, n = 0, 1, 1, #meta_str
	while i <= n do
		local c = meta_str:sub(i, i)
		if c == "\\" then
			i = i + 1
		elseif c == "{" then
			depth = depth + 1
		elseif c == "}" then
			depth = depth - 1
		elseif c == "," and depth == 0 then
			pieces[#pieces + 1] = meta_str:sub(start, i - 1)
			start = i + 1
		end
		i = i + 1
	end
	pieces[#pieces + 1] = meta_str:sub(start)
	for _, pair in ipairs(pieces) do
		local key, val = pair:match("^%s*([^=]-)%s*=%s*(.-)%s*$")
		if key and key ~= "" and val and val ~= "" then
			local inner = val:match("^{(.*)}$")
			if inner then
				-- Only when the first brace closes at the end: "{a}{b}" keeps both.
				local d, ok = 0, true
				for j = 1, #inner do
					local ch = inner:sub(j, j)
					if ch == "{" then d = d + 1 elseif ch == "}" then d = d - 1 end
					if d < 0 then ok = false; break end
				end
				if ok and d == 0 then val = inner end
			end
			meta[key] = val
		end
	end
	return meta
end

-- Read the lines of a problem body directly from the bank file on disk.
-- Returns an array of strings (without trailing newlines), spanning from
-- the line after \begin{problem} up to (but not including) \solution or
-- \end{problem}.  Returns nil if the file cannot be opened.
-- Reading from the real file preserves the original line endings and
-- indentation that \Collect@Body discards, giving the callback reader
-- the correct per-line content for SyncTeX line-number attribution.
-- Returns (lines, content_start) where content_start is the bank-file line of
-- lines[1] so the caller maps SyncTeX to the true source line.  The header
-- \begin{problem}{id}[meta] may wrap onto several physical lines; since meta
-- carries no ']' of its own, the first ']' at/after the meta-opening '[' closes
-- it, and the body starts on the next line.  Without skipping those
-- continuation lines a wrapped header would typeset its trailing meta line
-- (e.g. "section=R.1, source=...]") as the stem's first line.
local function read_problem_lines_from_bank(bank_file, start_line)
	local path = bank_file
	if not path:match('%.%a+$') then path = path .. '.tex' end
	local f = io.open(path, 'r')
	if not f then return nil end
	local lineno = 0
	local lines  = {}
	local active = false
	local in_header = false      -- still inside a wrapped [meta] header
	local content_start = nil    -- bank-file line of lines[1]
	for raw_line in f:lines() do
		lineno = lineno + 1
		if lineno == start_line then
			local bopen = raw_line:find('%[')
			if (not bopen) or raw_line:find('%]', bopen) then
				active = true       -- header closes on this line (or no [meta])
			else
				in_header = true     -- header wraps; skip until ']'
			end
		elseif in_header then
			if raw_line:find('%]') then in_header = false active = true end
		elseif active then
			-- Stop at the first region boundary: \begin{choices}, \begin{solution},
			-- or \end{problem}.  This yields the LEADING region (the stem, plus any
			-- \begin{parts} for free-response problems) that we attribute to the bank
			-- file via \@@input.  Choices are engine-generated (selected/shuffled per
			-- version) and never file-served; the solution IS still bank-attributed,
			-- but via its own separate redirect -- see read_solution_lines_from_bank
			-- and pbank_stage_solution, staged only after this region's \@@input
			-- actually completes (texlib_synctex_stage has one pending slot).
			if raw_line:match('^%s*\\begin%s*{choices}') or
				raw_line:match('^%s*\\begin%s*{oneparchoices}') or
				raw_line:match('^%s*\\begin%s*{solution}') or
				raw_line:match('^%s*\\end%s*{problem}') then
				break
			end
			if not content_start then content_start = lineno end
			table.insert(lines, raw_line)
		end
	end
	f:close()
	return lines, (content_start or (start_line + 1))
end

-- Read the lines of a problem's SOLUTION block directly from the bank file on
-- disk, mirroring read_problem_lines_from_bank above but for the region
-- between \begin{solution} and \end{solution} instead of the stem.  Returns
-- (lines, content_start) -- content_start is the bank-file line of lines[1],
-- i.e. the line right after \begin{solution}.  Returns nil if the file can't
-- be opened, or if the \begin{problem}...\end{problem} block starting at
-- start_line has no \begin{solution} (\end{problem} reached first).
local function read_solution_lines_from_bank(bank_file, start_line)
	local path = bank_file
	if not path:match('%.%a+$') then path = path .. '.tex' end
	local f = io.open(path, 'r')
	if not f then return nil end
	local lineno = 0
	local lines  = {}
	local in_solution = false
	local found = false
	local content_start = nil
	for raw_line in f:lines() do
		lineno = lineno + 1
		if lineno >= start_line then
			if in_solution then
				if raw_line:match('^%s*\\end%s*{solution}') then
					found = true
					break
				end
				if not content_start then content_start = lineno end
				table.insert(lines, raw_line)
			elseif raw_line:match('^%s*\\begin%s*{solution}') then
				in_solution = true
			elseif raw_line:match('^%s*\\end%s*{problem}') then
				break   -- this problem has no solution
			end
		end
	end
	f:close()
	if not found then return nil end
	return lines, (content_start or (start_line + 1))
end

-- ============================================================
-- PROBLEM REGIONS + MULTIPLE-CHOICE PLAN
-- ============================================================
-- The bank authoring model is region-delimited:
--
--   \begin{problem}{id}[meta]
--       <stem>                       -- prose (and \begin{parts} for free response)
--       \begin{choices}[opts] ... \end{choices}   -- OPTIONAL; presence => MC
--       \begin{solution} ... \end{solution}        -- OPTIONAL
--   \end{problem}
--
-- define_problem_from_env isolates the three regions from the collected body
-- string (\Collect@Body has already stripped % comments and collapsed newlines
-- to spaces, so a brace-depth scan over the string is sufficient — no comment
-- handling needed here, unlike the source-level shuffler scanners below).

-- Emit a one-line diagnostic for a bank problem, tagged with id and source.
local function pbank_warn(id, src_file, src_line, msg)
	local loc = (src_file and src_file ~= '')
		and (' @ ' .. src_file .. ':' .. tostring(src_line)) or ''
	texio.write_nl('TeXLib bank warning [' .. tostring(id) .. loc .. ']: ' .. msg)
end

-- Locate the first \begin{env}[opts]...\end{env} at brace depth 0 in s.
-- Returns: begin_start, inner_start, inner_end, end_finish, opts (or nil).
-- inner = s:sub(inner_start, inner_end).  Returns nil when not found.
local function find_env_block(s, env)
	local bpat = '^\\begin%s*{' .. env .. '}'
	local epat = '^\\end%s*{' .. env .. '}'
	local depth, pos, len = 0, 1, #s
	local bs, inner_start, opts
	while pos <= len do
		local c = s:sub(pos, pos)
		if c == '{' then depth = depth + 1; pos = pos + 1
		elseif c == '}' then depth = depth - 1; pos = pos + 1
		elseif c == '\\' then
			local _, be = s:find(bpat, pos)
			if be and depth == 0 then
				bs = pos
				-- optional [opts] immediately after \begin{env}
				local _, oe, cap = s:find('^%s*%[([^%]]*)%]', be + 1)
				if oe then opts = cap; inner_start = oe + 1
				else opts = nil; inner_start = be + 1 end
				pos = inner_start
				break
			end
			local nm = s:match('^\\(%a+)', pos)
			pos = pos + 1 + (nm and #nm or 0)
		else pos = pos + 1 end
	end
	if not bs then return nil end
	depth = 0
	while pos <= len do
		local c = s:sub(pos, pos)
		if c == '{' then depth = depth + 1; pos = pos + 1
		elseif c == '}' then depth = depth - 1; pos = pos + 1
		elseif c == '\\' then
			local es, ef = s:find(epat, pos)
			if es and depth == 0 then
				return bs, inner_start, es - 1, ef, opts
			end
			local nm = s:match('^\\(%a+)', pos)
			pos = pos + 1 + (nm and #nm or 0)
		else pos = pos + 1 end
	end
	return nil   -- \begin without matching \end
end

-- Peel a leading {...} group off `seg`, honouring nesting.  Returns the group's
-- contents and the remainder; (nil, seg) when seg does not start with a group.
-- Used for \cchoiceif's condition, which is a BRACED argument rather than a
-- bracketed one precisely so it can't be confused with option text that opens
-- with a bracket (an interval such as [0,1] -- the ambiguity \fchoice[i] has to
-- work around by accepting only a clean integer).
local function split_braced_arg(seg)
	local i = seg:find('%S')
	if not i or seg:sub(i, i) ~= '{' then return nil, seg end
	local depth, pos, len = 0, i, #seg
	while pos <= len do
		local c = seg:sub(pos, pos)
		if c == '\\' then pos = pos + 1            -- skip an escaped brace
		elseif c == '{' then depth = depth + 1
		elseif c == '}' then
			depth = depth - 1
			if depth == 0 then
				return seg:sub(i + 1, pos - 1), seg:sub(pos + 1)
			end
		end
		pos = pos + 1
	end
	return nil, seg   -- unbalanced: leave the text alone, caller warns
end

-- Split a choices inner string into option items at depth-0 \choice / \cchoice /
-- \cchoiceif / \fchoice.  Returns a list of
-- { kind = 'pool'|'correct'|'forced', index, cond, text }.
-- \fchoice may carry a leading [i] (forced placement index); only a clean
-- [integer] is consumed as the index, so option text beginning with a bracketed
-- non-integer (e.g. an interval) is left intact.  \cchoiceif carries a leading
-- {lua-expr} whose truth at typeset time decides whether the option is correct.
local function parse_choice_items(inner)
	local marks = {}
	local depth, pos, len = 0, 1, #inner
	while pos <= len do
		local c = inner:sub(pos, pos)
		if c == '{' then depth = depth + 1; pos = pos + 1
		elseif c == '}' then depth = depth - 1; pos = pos + 1
		elseif c == '\\' then
			local nm = inner:match('^\\(%a+)', pos)
			if nm and depth == 0
					and (nm == 'choice' or nm == 'cchoice' or nm == 'cchoiceif'
						or nm == 'fchoice') then
				marks[#marks + 1] = { kind = nm, cmd = pos, after = pos + 1 + #nm }
				pos = pos + 1 + #nm
			else
				pos = pos + 1 + (nm and #nm or 0)
			end
		else pos = pos + 1 end
	end
	local items = {}
	for i, m in ipairs(marks) do
		local stop = (i < #marks) and (marks[i + 1].cmd - 1) or len
		local seg  = inner:sub(m.after, stop)
		local kind = (m.kind == 'choice') and 'pool'
				or (m.kind == 'cchoice' or m.kind == 'cchoiceif') and 'correct'
				or 'forced'
		local index, cond
		if m.kind == 'fchoice' then
			local num, rest = seg:match('^%s*%[%s*(%-?%d+)%s*%](.*)$')
			if num then index = tonumber(num); seg = rest end
		elseif m.kind == 'cchoiceif' then
			cond, seg = split_braced_arg(seg)
			cond = cond or ''   -- missing/unbalanced group: flagged in build_choice_plan
		end
		items[#items + 1] = {
			kind  = kind,
			index = index,
			cond  = cond,
			text  = (seg:gsub('^%s+', ''):gsub('%s+$', '')),
		}
	end
	return items
end

-- Validate a parsed choices block and normalise it into a render plan.  All
-- structural warnings fire here, ONCE, at bank-load time (with id + file:line);
-- only the random selection/shuffle is deferred to typeset time.
--   plan.fixed_block : present all options in authored order (no select/shuffle)
--   plan.m           : number of options to present
--   plan.pinned      : forced items with a resolved slot  { slot, text, is_correct }
--   plan.floating    : always-present items without a fixed slot (the \cchoice and
--                      bare \fchoice) — selected, then shuffled into free slots
--   plan.pool        : ordinary \choice items — sampled to fill remaining slots
local function build_choice_plan(items, opts, has_solution, id, sf, sl)
	local plan = { items = items, fixed_block = false }
	if opts then
		if opts:find('fixed') then plan.fixed_block = true end
		local mm = opts:match('choose%s*=%s*(%d+)')
		if mm then plan.m_opt = tonumber(mm) end
	end
	local n = #items
	local nc = 0
	local pinned, floating, pool = {}, {}, {}
	for _, it in ipairs(items) do
		if it.kind == 'correct' then
			nc = nc + 1
			if it.cond and it.cond ~= '' then
				-- \cchoiceif: correctness is decided at typeset time, once this
				-- problem's \setrng has drawn (see emit_mc_tail).  Still always
				-- present, so the option is on the page whichever way it falls.
				plan.has_cond = true
			else
				if it.cond then
					-- Malformed \cchoiceif (no braced condition, or unbalanced).
					-- Degrade to an unconditional answer rather than silently
					-- leaving the problem with nothing marked correct.
					pbank_warn(id, sf, sl,
						'\\cchoiceif has no {condition}; treating it as \\cchoice.')
				end
				-- EVERY \cchoice is correct: a problem may legitimately have more
				-- than one right option (equivalent antiderivative forms, "select
				-- all that apply").  All are always-present (floating), so a
				-- shuffled selection can never drop one and strand the key.
				it.is_correct = true
			end
			table.insert(floating, it)
		elseif it.kind == 'forced' then
			if it.index ~= nil then table.insert(pinned, it)
			else table.insert(floating, it) end
		else
			table.insert(pool, it)
		end
	end
	local m = plan.m_opt or n
	if plan.m_opt and plan.m_opt > n then
		pbank_warn(id, sf, sl, 'choose=' .. plan.m_opt .. ' exceeds ' .. n
			.. ' available choices; using ' .. n .. '.')
		m = n
	end
	if has_solution and n > 0 and nc == 0 then
		pbank_warn(id, sf, sl, 'choices and a solution are present but no \\cchoice marks the answer.')
	end
	if n > m and nc == 0 then
		pbank_warn(id, sf, sl, 'presenting ' .. m .. ' of ' .. n
			.. ' choices but no \\cchoice is marked; the answer may be dropped.')
	end
	local nf = #pinned + #floating
	if nf > m then
		pbank_warn(id, sf, sl, nf .. ' always-present choices exceed choose=' .. m
			.. '; presenting all ' .. nf .. '.')
		m = nf
	end
	-- Resolve forced-placement indices against the final m.
	local used = {}
	for _, it in ipairs(pinned) do
		local i = it.index
		if i == 0 then
			pbank_warn(id, sf, sl, '\\fchoice[0]: choices are 1-indexed; using 1.'); i = 1
		end
		if math.abs(i) > m then
			pbank_warn(id, sf, sl, '\\fchoice[' .. i .. '] out of range for ' .. m
				.. ' shown; clamping.')
			i = (i < 0) and -m or m
		end
		local slot = (i < 0) and (m + 1 + i) or i
		if used[slot] then
			pbank_warn(id, sf, sl, '\\fchoice slot ' .. slot
				.. ' already taken; moving to the next free slot.')
			local s = 1
			while used[s] and s <= m do s = s + 1 end
			slot = s
		end
		if slot >= 1 and slot <= m then used[slot] = true; it.slot = slot
		else table.insert(floating, it) end   -- no room: demote to floating
	end
	plan.m, plan.n, plan.nc = m, n, nc
	plan.pinned = {}
	for _, it in ipairs(pinned) do if it.slot then table.insert(plan.pinned, it) end end
	plan.floating, plan.pool = floating, pool
	return plan
end

-- Produce the ordered list of presented options.  Options stay in AUTHORED
-- ORDER (all of them, no selection) UNLESS \shuffle is active and the block is
-- not [fixed] -- so the default is deterministic, authored output and \shuffle
-- is what reorders/selects.  Under \shuffle: pinned options occupy their slots,
-- the \cchoice and bare \fchoice are always included, the remaining free slots
-- are filled by a random sample of the \choice pool, and all non-pinned selected
-- options are shuffled across the free slots.  Uses math.random (the version
-- loop seeds it per version before each copy).
local function resolve_mc_order(plan)
	if plan.fixed_block or not autoexam_shuffle_pages then
		local out = {}
		for _, it in ipairs(plan.items) do table.insert(out, it) end
		return out
	end
	local m = plan.m
	local slots = {}
	for _, it in ipairs(plan.pinned) do slots[it.slot] = it end
	local free = {}
	for s = 1, m do if not slots[s] then table.insert(free, s) end end
	local selected = {}
	for _, it in ipairs(plan.floating) do table.insert(selected, it) end
	local poolcopy = {}
	for _, it in ipairs(plan.pool) do table.insert(poolcopy, it) end
	local need = #free - #selected
	for _ = 1, need do
		if #poolcopy == 0 then break end
		local j = math.random(1, #poolcopy)
		table.insert(selected, poolcopy[j]); table.remove(poolcopy, j)
	end
	for i = #selected, 2, -1 do
		local j = math.random(1, i)
		selected[i], selected[j] = selected[j], selected[i]
	end
	local si = 1
	for _, s in ipairs(free) do slots[s] = selected[si]; si = si + 1 end
	local out = {}
	for s = 1, m do if slots[s] then table.insert(out, slots[s]) end end
	return out
end

-- Deferred: stage + \@@input the bank/document file's SOLUTION region for
-- problem `pid`, mirroring typeset_problem's own stem redirect.  Must run as
-- its OWN \directlua invocation, triggered by TeX reaching the printed
-- \csname pbank@lua\endcsname{...} token below -- NOT called inline alongside
-- the stem's stage call.  texlib_synctex_stage has a single pending slot,
-- consumed by the next matching \@@input; staging the solution redirect
-- inline (in the same Lua call that also stages the stem) would overwrite
-- that slot before TeX ever processes the stem's \@@input, since tex.print
-- output is only consumed after this whole callback returns.  Printing a
-- follow-up \directlua call instead defers the second stage call until TeX's
-- own sequential reading has carried it past the stem's \@@input to real EOF
-- (same reasoning as pbank_print_catalog's per-id deferred calls above).
-- Falls back to a plain tex.print of the collapsed solution text (the OLD,
-- unattributed behaviour) when there is no usable bank/document source, or
-- the live file no longer contains a \begin{solution} at the expected spot.
function pbank_stage_solution(pid)
	local p  = problem_db[pid]
	local sm = p and source_map[pid]
	if not (p and sm and sm.file and sm.file ~= '' and sm.line and sm.line > 0) then
		tex.print(p and p.solution or '')
		return
	end
	local bank_path = sm.file
	if not bank_path:match('%.%a+$') then bank_path = bank_path .. '.tex' end

	local sol_lines, sol_start = read_solution_lines_from_bank(sm.file, sm.line)
	if not sol_lines then
		texio.write_nl("TeXLib warning: could not locate \\begin{solution} in '" ..
			tostring(sm.file) .. "' for SyncTeX line mapping of problem '" ..
			tostring(pid) .. "'; its solution will not be independently " ..
			"clickable in inverse search.")
		tex.print(p.solution or '')
		return
	end

	-- Same sparse-table + blank-line-padding-suppression scheme as the stem
	-- redirect (see typeset_problem): content_start-indexed lines, with
	-- \endlinechar toggled off then back on around the padding so the many
	-- leading blank lines a deep-in-the-file solution requires don't each
	-- tokenise to a \par (see typeset_problem's own comment for the exam.cls
	-- \trivlist "missing \item" failure mode this avoids).
	local sparse = {}
	for i, ln in ipairs(sol_lines) do
		sparse[sol_start + i - 1] = ln
	end
	if sol_start >= 3 then
		sparse[1]             = "\\endlinechar=-1\\relax"
		sparse[sol_start - 1] = "\\endlinechar=13\\relax"
	end
	texlib_synctex_stage{
		target_file = bank_path,
		lines       = sparse,
		id          = pid .. '-sol',
	}
	-- \begingroup/\endgroup scope the \endlinechar toggling above the same way
	-- typeset_problem's own stem \@@input does (belt-and-suspenders: the
	-- explicit restore line already un-toggles it, but this guarantees no
	-- leak even if content_start/sol_lines ever disagree).
	tex.print("\\begingroup")
	tex.print("\\csname @@input\\endcsname " .. bank_path)
	tex.print("\\endgroup")
end

-- Shared by typeset_problem (FR path) and emit_mc_tail (MC path): emit a
-- problem's {solution} block, bank-attributed via pbank_stage_solution when a
-- source is known and the redirect helper is active, else the old plain
-- tex.print of the collapsed (newline-free) solution text.
local function emit_solution_block(p)
	if not (p.solution and p.solution:match('%S')) then return end
	local pid = p.meta and p.meta.id or ''
	local sm  = source_map[pid]
	tex.print('\\begin{solution}')
	if sm and sm.file and sm.file ~= '' and sm.line and sm.line > 0
			and texlib_synctex_is_active() and not pbank_suppress_redirect then
		tex.print('\\csname pbank@lua\\endcsname{pbank_stage_solution(' ..
			pbank_lua_quote(pid) .. ')}')
	else
		tex.print(p.solution)
	end
	tex.print('\\end{solution}')
end

-- Emit the multiple-choice tail: the selected/shuffled choices, the answer line,
-- and (instructor builds) the solution, all bracketed by the \@mcframe@* layout
-- hooks (default layout in texlib-problembank.sty; autoexam overrides them for
-- the side-by-side instructor key).  The stem has already been emitted (via the
-- bank \@@input) before this is called.
local function emit_mc_tail(p)
	local plan = p.choices_plan
	-- \cchoiceif: settle each conditional option against the variables THIS
	-- problem drew, before the order (and therefore the letters) is resolved.
	-- typeset_problem defers this whole call until TeX has executed the stem, so
	-- vars[] here holds the current draw rather than the previous problem's.
	if plan.has_cond then
		for _, it in ipairs(plan.items) do
			if it.cond and it.cond ~= '' then
				it.is_correct = eval_cond_value(it.cond)
			end
		end
	end
	local out = resolve_mc_order(plan)
	-- Answer label: every correct option's letter, in presented order, joined as
	-- "B, D" for a multi-answer problem.  A single \cchoice still yields the bare
	-- letter it always did, so existing keys are byte-identical.
	local letters = {}
	for i, it in ipairs(out) do
		if it.is_correct then letters[#letters + 1] = string.char(64 + i) end
	end
	local letter = (#letters == 0) and '?' or table.concat(letters, ', ')
	local env = p.choices_env or 'choices'
	-- oneparchoices is inline: the inline flag tells the frame to render it stacked
	-- (answer line + solution below) rather than side-by-side.  @ is catcode-12 in
	-- the document body, so a literal \@mcframe@begin would tokenise as \@
	-- (end-of-sentence) + stray text; build the @-named control sequences by name
	-- via \csname...\endcsname (same guard the engine uses for \@@input).
	tex.print(env == 'oneparchoices'
		and '\\csname @mc@inlinetrue\\endcsname'
		or  '\\csname @mc@inlinefalse\\endcsname')
	tex.print('\\csname @mcframe@begin\\endcsname{' .. letter .. '}')
	tex.print('\\begin{' .. env .. '}')
	for _, it in ipairs(out) do
		if it.is_correct then tex.print('\\CorrectChoice ' .. it.text)
		else tex.print('\\choice ' .. it.text) end
	end
	tex.print('\\end{' .. env .. '}')
	tex.print('\\csname @mcframe@answer\\endcsname')
	tex.print('\\csname @mcframe@mid\\endcsname')
	emit_solution_block(p)
	tex.print('\\csname @mcframe@end\\endcsname')
end

-- Emit an MC problem's choices as a plain authored-order list — no selection,
-- no shuffle, no answer line, no side-by-side.  Used when an MC problem lands in
-- a free-response {problems} section (the choices become ordinary content; the
-- separate solution box still shows the answer).
local function emit_choices_plain(p)
	local env = p.choices_env or 'choices'
	tex.print('\\begin{' .. env .. '}')
	for _, it in ipairs(p.choices_plan.items) do
		if it.is_correct then tex.print('\\CorrectChoice ' .. it.text)
		else tex.print('\\choice ' .. it.text) end
	end
	tex.print('\\end{' .. env .. '}')
end

-- Deferred entry point for the MC tail, used only by \cchoiceif problems (see
-- typeset_problem).  Global so the printed \pbank@lua{...} can reach it.
function pbank_emit_mc_tail(pid)
	local p = problem_db[pid]
	if p then emit_mc_tail(p) end
end

local function typeset_problem(p, stretch)
	local pid = p.meta and p.meta.id or ''
	local sm  = source_map[pid]

	-- Bank-file SyncTeX strategy
	-- ─────────────────────────
	-- Goal: clicking a typeset problem in the PDF should navigate to the
	-- matching \begin{problem} block in the bank file, not to a per-problem
	-- temp file or to the body-version temp file.
	--
	-- Approach: stage the bank-file content via texlib_synctex_stage, then
	-- \@@input the bank file's name.  texlib_synctex.lua intercepts that
	-- \@@input via the open_read_file callback and serves the staged content
	-- through a real io.open handle (which LuaTeX requires for SyncTeX file
	-- tracking to emit { / } markers — a pure Lua-string reader is
	-- transparent to SyncTeX).  Because the \@@input argument IS the bank
	-- file name, LuaTeX naturally attributes typeset nodes to that file.
	--
	-- Fallback (no source info, helper inactive, or suppress flag set):
	-- write a plain per-problem temp file and \input it; SyncTeX will point to
	-- the temp file instead of the bank.  Reached now only for problems with no
	-- usable source map (a \begin{problem} in a transient multi-version body
	-- replay file) or under a non-redirect engine — both single- and
	-- multi-version exams otherwise keep the redirect, so the normal path is the
	-- bank \@@input above.  (The {solution} block below, if any, repeats this
	-- same stage-then-@@input strategy independently once this \@@input has
	-- closed — see emit_solution_block / pbank_stage_solution.)
	if sm and sm.file and sm.file ~= '' and sm.line and sm.line > 0
			and texlib_synctex_is_active() and not pbank_suppress_redirect then
		local bank_path = sm.file
		if not bank_path:match('%.%a+$') then bank_path = bank_path .. '.tex' end

		-- Read content from the real bank file so we have proper line breaks.
		-- \Collect@Body collapses all newlines to spaces, so p.content is a
		-- single long line; reading the file directly restores the structure.
		local content_lines, content_start = read_problem_lines_from_bank(sm.file, sm.line)
		if not content_lines then
			-- File unreadable: fall back to p.content (single-line, no newlines).
			-- SyncTeX line attribution then collapses to the \begin{problem} line
			-- for the whole body; warn so the degraded inverse search isn't a
			-- silent mystery.
			texio.write_nl("TeXLib warning: could not read bank file '" ..
				tostring(sm.file) .. "' for SyncTeX line mapping of problem '" ..
				tostring(pid) .. "'; inverse search will land on its " ..
				"\\begin{problem} line.")
			content_lines = {}
			content_start = sm.line + 1
			-- For MC, the served region is the stem only (choices/solution are
			-- emitted separately); for FR it is the full content (stem + parts).
			local raw = ((p.is_mc and p.stem or p.content) or '') .. '\n'
			for ln in raw:gmatch('([^\n]*)\n') do
				table.insert(content_lines, ln)
			end
		end

		-- Build a sparse line-indexed table: content_lines[1] sits on bank-file
		-- line content_start (the line AFTER the \begin{problem}{id}[meta] header,
		-- which read_problem_lines_from_bank skips even when it wraps lines).
		local sparse = {}
		for i, ln in ipairs(content_lines) do
			sparse[content_start + i - 1] = ln
		end
		-- Suppress \par firing during the blank-line padding that precedes
		-- the real content.  Each blank line in the served temp file would
		-- otherwise tokenise (under the default \endlinechar=13) to a \par
		-- token; exam.cls's \trivlist starts emitting "missing \item" once
		-- roughly 1000 \pars have piled up inside a \question item — which
		-- happens routinely whenever a bank problem lives past line ~1000.
		--
		-- Fix: bracket the blank padding with \endlinechar=-1 (no end-of-line
		-- char appended → blank line emits zero tokens → no \par) and restore
		-- \endlinechar=13 on the line just before content begins.  The single
		-- \par that fires on the restore boundary is harmless — it just ends
		-- the \question item's (empty) initial paragraph and leaves TeX in
		-- vertical mode right before the content's first paragraph starts.
		-- The explicit \relax terminates the integer scan unambiguously so
		-- TeX doesn't have to peek into the next line (which would tokenise
		-- that line under the wrong \endlinechar setting).
		--
		-- Skipped when sm.line < 3 (no padding to worry about, and we'd
		-- need lines 1 and sm.line-1 to be distinct).
		if sm.line >= 3 then
			sparse[1]           = "\\endlinechar=-1\\relax"
			sparse[sm.line - 1] = "\\endlinechar=13\\relax"
		end
		texlib_synctex_stage{
			target_file = bank_path,
			lines       = sparse,
			id          = pid,
		}
		tex.print("\\begingroup")
		-- \csname @@input\endcsname is the primitive \input renamed by LaTeX.
		-- Using \csname avoids catcode issues: in the document body @ has
		-- catcode 12, so tex.print("\\@@input ...") would parse \@@ as the
		-- two-token sequence \@ \@ rather than the single control word \@@input.
		-- \csname constructs the control sequence by name regardless of catcodes.
		-- Using the primitive (not LaTeX's \input) avoids LaTeX's file-hook
		-- machinery calling open_read_file a second time (for the file/before
		-- SyncTeX hook), which would consume the pending redirect before the
		-- real file-read open fires.
		tex.print("\\csname @@input\\endcsname " .. bank_path)
		tex.print("\\endgroup")
	else
		-- Fallback: write a named per-problem temp file and \input it.  MC serves
		-- the stem only (choices/solution come from emit_mc_tail); FR serves the
		-- full content (stem + parts).
		local tmpfile = texlib_scratch_path(tex.jobname .. '_prob_' .. sanitize_id(pid) .. '.tex')
		local leading = (p.is_mc and p.stem or p.content) or ''
		local fout    = io.open(tmpfile, 'w')
		if fout then
			fout:write(leading)
			if not leading:match('\n$') then fout:write('\n') end
			fout:close()
			if sm then sm.tmpfile = tmpfile end
		end
		tex.print("\\begingroup")
		tex.print("\\input{" .. tmpfile .. "}")
		tex.print("\\endgroup")
	end
	if p.is_mc and pbank_section_mode == 'mc' then
		-- Full MC frame: choices + answer line + solution are emitted as
		-- engine-generated tokens (selected/shuffled per version).  The stem above
		-- came from the bank \@@input; the choices are engine-selected and never
		-- file-served, but emit_mc_tail's solution gets its own bank redirect.
		if p.choices_plan and p.choices_plan.has_cond then
			-- \cchoiceif conditions read variables the STEM sets, and the stem is
			-- so far only \@@input TOKENS -- tex.print output is not consumed until
			-- this callback returns, so calling emit_mc_tail inline would evaluate
			-- them against the PREVIOUS problem's draw.  Print a follow-up
			-- \pbank@lua instead: TeX reaches it only after it has read past the
			-- stem, so the conditions see this problem's own values.  (Same
			-- deferral, and the same reason, as pbank_stage_solution.)
			--
			-- Deferring moves this problem's math.random draws (the option
			-- shuffle) later in the stream, so only \cchoiceif problems take that
			-- path -- every existing exam keeps its byte-identical option order.
			tex.print('\\csname pbank@lua\\endcsname{pbank_emit_mc_tail(' ..
				pbank_lua_quote(pid) .. ')}')
		else
			emit_mc_tail(p)
		end
	else
		if p.is_mc then emit_choices_plain(p) end   -- MC problem in an FR section
		emit_solution_block(p)
		if stretch and stretch ~= 0 then
			tex.print("\\workbox{" .. tostring(stretch) .. "}")
		end
	end
end

-- Emit a not-found warning and visible placeholder.
local function problem_not_found(query_str)
	local msg = "Problem with query {" .. query_str .. "} not found."
	texio.write_nl("AutoExam WARNING: " .. msg)
	-- query_str is typeset as document text here, not read back through the
	-- usual \problem{...} argument path, so it needs its own escaping -- a
	-- query containing '_' (the overwhelmingly common case: bank ids are
	-- conventionally snake_case) would otherwise fatal with "Missing $
	-- inserted" instead of showing this placeholder, turning one missing bank
	-- entry into a build that produces no PDF at all.
	tex.print("\\textbf{[AutoExam: Problem with query {" ..
		pbank_texify(query_str) .. "} not found.]}")
end

-- ---- Environment interface (\begin{problem}{id}[meta] ... \end{problem}) ----
-- body_str is the full captured body from \luaescapestring{\unexpanded\BODY}.
-- The body is region-delimited: an optional \begin{choices}..\end{choices}
-- (its presence marks the problem multiple-choice) and an optional
-- \begin{solution}..\end{solution}; everything else is the stem.
function define_problem_from_env(id, meta_str, body_str)
	local meta = parse_meta(meta_str)
	meta.id = id

	if problem_db[id] ~= nil then
		texio.write_nl("AutoExam WARNING: problem '" .. id .. "' redefined.")
	end

	-- Capture source location FIRST so choice-plan warnings can cite file:line.
	-- pbank_problem_start_line is set by \begin{problem} BEFORE \Collect@Body
	-- reads ahead to \end{problem}, so it is the true \begin{problem} line;
	-- tex.inputlineno here would be the \end{problem} line.  A \loadbank'd problem
	-- is attributed to its bank file; a problem written directly in the doc is
	-- attributed to status.filename (excluding transient body-replay files, which
	-- vanish after the build and would break inverse search).
	local src_line = pbank_problem_start_line or tex.inputlineno or 0
	local src_file = current_bank_file
	if not src_file or src_file == '' then
		local cf = (status and status.filename or ''):gsub('^%./', '')
		if cf ~= '' and not cf:find('_autoexam_body_', 1, true) then
			src_file = cf
			texlib_synctex_setup()
		else
			src_file = ''
		end
	end

	-- Region isolation.  `content` is the leading region served to SyncTeX via
	-- the bank \@@input: stem + any \begin{parts} for FR, stem alone for MC.
	local solution, content = '', body_str
	local sb, sis, sie, sef = find_env_block(body_str, 'solution')
	if sb then
		solution = body_str:sub(sis, sie)
		content  = body_str:sub(1, sb - 1) .. body_str:sub(sef + 1)
	end

	-- Either \begin{choices} (vertical) or \begin{oneparchoices} (inline) marks an
	-- MC problem; remember which so the typeset path emits the right environment.
	local is_mc, stem, choices_plan, choices_env = false, content, nil, nil
	local cenv = 'choices'
	local cb, cis, cie, cef, copts = find_env_block(content, 'choices')
	if not cb then
		cenv = 'oneparchoices'
		cb, cis, cie, cef, copts = find_env_block(content, 'oneparchoices')
	end
	if cb then
		is_mc = true
		choices_env = cenv
		stem  = content:sub(1, cb - 1) .. content:sub(cef + 1)
		local items = parse_choice_items(content:sub(cis, cie))
		choices_plan = build_choice_plan(items, copts,
			solution:match('%S') ~= nil, id, src_file, src_line)
	end

	-- Count \ppart occurrences: they take their points and stretch from the
	-- \problem call's lists.  Append a space so a trailing \ppart still matches
	-- the [^%a] guard.
	local _, part_count = (content .. " "):gsub("\\ppart[^%a]", "")
	-- The exam class's own \part, which a bank may use instead.  It never sees
	-- the \problem call's lists: its points are its own [n], if it has one.
	-- Recorded only to check a points list against; part_count alone drives
	-- point injection and stretch.
	local exam_part_points = {}
	local at = 1
	while true do
		local _, e = content:find("\\part%f[^%a]", at)
		if not e then break end
		local opt = content:match("^%s*(%b[])", e + 1)
		exam_part_points[#exam_part_points + 1] = opt and opt:sub(2, -2):match("^%s*(.-)%s*$") or false
		at = e + 1
	end

	problem_db[id] = {
		meta = meta, content = content, stem = stem, solution = solution,
		is_mc = is_mc, choices_plan = choices_plan, choices_env = choices_env,
		part_count = part_count, exam_part_points = exam_part_points,
		source_file = src_file, source_line = src_line,
	}
	source_map[id] = { file = src_file, line = src_line }
end

-- ---- Unified query: get_problem(query_str [, pts_list]) ----
-- query_str: plain id OR comma-separated key=value filters (AND logic).
-- pts_list:  nil = no per-part annotation; list of strings = per-part points.
--
-- Stretch is NOT a direct parameter.  pbank_problem_item stores the full
-- parsed stretch list in pbank_stretch_list before calling this function.
-- get_problem reads it (and immediately clears it), then uses part_count from
-- the resolved record to determine trailing vs per-part stretch behaviour.
-- Callers that bypass pbank_problem_item (\getproblem, etc.)
-- see pbank_stretch_list={} and therefore get no stretch — correct.
function get_problem(query_str, pts_list)
	query_str = query_str:match("^%s*(.-)%s*$")

	-- Read and immediately reset the stretch list.
	local sl = pbank_stretch_list or {}
	pbank_stretch_list = {}

	-- Resolve the problem record.
	local match
	if query_str:find("=") then
		local filters = parse_meta(query_str)
		local candidates = {}
		for id, p in pairs(problem_db) do
			local ok = true
			for k, v in pairs(filters) do
				if p.meta[k] ~= v then ok = false; break end
			end
			if ok then table.insert(candidates, id) end
		end
		if #candidates > 0 then
			-- pairs() order over problem_db is unspecified, so sort the
			-- candidate ids before the random pick -- otherwise a fixed exam
			-- seed could select a different matching problem run-to-run.
			table.sort(candidates)
			match = problem_db[candidates[math.random(1, #candidates)]]
		end
	else
		match = problem_db[query_str]
	end

	if not match then problem_not_found(query_str); return end

	-- Validate a per-part points list (|p|>1) against the problem's parts.
	if pts_list then
		local warn = function(msg)
			texio.write_nl("AutoExam WARNING: problem '" .. (match.meta.id or query_str) .. "' " .. msg)
		end
		local own = match.exam_part_points or {}
		local pc = (match.part_count or 0) + #own
		if #pts_list ~= pc then
			warn("has " .. pc .. " part(s) but " .. #pts_list .. " point value(s) given.")
		elseif #own > 0 then
			-- \part takes nothing from the list: a part with no [n] of its own
			-- prints no points, and one with [n] prints that.
			local missing, differ = false, false
			for i, v in ipairs(own) do
				if not v then missing = true
				elseif v ~= pts_list[(match.part_count or 0) + i] then differ = true end
			end
			if missing then
				warn("uses \\part with no [points] of its own; the points list " ..
					"does not reach it. Write \\part[n] in the bank, or use \\ppart.")
			elseif differ then
				local o = {}
				for i, v in ipairs(own) do o[i] = v end
				warn("prints its parts' own points (" .. table.concat(o, ",") ..
					"), not the list given (" .. table.concat(pts_list, ",") .. ").")
			end
		end
	end

	-- Resolve stretch from |s| and part_count k:
	--   |s| = 0  → no stretch anywhere
	--   |s| = 1  → single trailing stretch after whole problem; no inter-part space
	--   |s| > 1  → per-part stretch: s[i] below part i, s[k] trailing after last part
	--              (parts with i > |s| get no stretch; extra s values are ignored)
	-- Not an off-by-one: inject_part emits s[i] as the gap BELOW part i when the
	-- NEXT part begins (so s[1..k-1] land between parts), and s[k] is the trailing
	-- space after part k -- i.e. s[k] *is* "below part k". Every s[i] is used once.
	local k = match.part_count or 0
	local trailing = 0
	if #sl == 0 then
		pbank_part_stretch = nil
	elseif #sl == 1 then
		pbank_part_stretch = nil
		trailing = tonumber(sl[1]) or 0
	else
		pbank_part_stretch = sl          -- inject_part indexes into this table
		trailing = tonumber(sl[k]) or 0    -- stretch after the last part
	end

	pbank_part_points = pts_list
	pbank_part_idx    = 0

	typeset_problem(match, trailing)
end

-- ---- \printbankcatalog: render every loaded problem for instructor perusal ----
-- Walks problem_db in bank source order (file, then \begin{problem} line) and
-- typesets each problem for instructor perusal. \printbankcatalog
-- (texlib-problembank.sty) wraps the call in \solutionstrue so answers/
-- solutions always show here, independent of the document's own build mode.
--
-- Each problem's actual retrieval is deferred to its OWN printed
-- \csname pbank@lua\endcsname{... get_problem(id) ...} call rather than
-- calling get_problem() directly in this loop. Reason: typeset_problem's
-- SyncTeX bank-file redirect (texlib_synctex.lua) supports only ONE pending
-- stage at a time, consumed by the next matching \@@input. tex.print output
-- is only consumed by TeX after THIS \directlua call returns, so looping
-- get_problem() calls here would stage id 2 before TeX ever processes id 1's
-- \@@input -- the mismatch falls through to a real io.open of id 1's own
-- filename, which (for a problem defined directly in the current document)
-- re-reads the whole document from the top, recursing until LuaTeX's
-- text-input-level limit aborts the run. Printing one deferred call per id
-- instead lets TeX fully resolve each problem's redirect, in order, before
-- advancing to the next -- the same guarantee that makes ordinary sequential
-- \getproblem{a}\getproblem{b} calls safe.
-- Sort ids by bank source order (file, then \begin{problem} line).
local function pbank_catalog_source_sort(group)
	table.sort(group, function(a, b)
		local pa, pb = problem_db[a], problem_db[b]
		if pa.source_file ~= pb.source_file then return pa.source_file < pb.source_file end
		if pa.source_line ~= pb.source_line then return pa.source_line < pb.source_line end
		return a < b
	end)
end

-- Emit one cataloged problem (rule + running number + id + [meta] + the problem
-- itself). The retrieval is a SEPARATE deferred \csname pbank@lua\endcsname{...}
-- call per id -- see the note atop this function -- so the SyncTeX redirect for
-- each problem is fully consumed before the next is staged.
local function pbank_catalog_emit(n, id)
	local p = problem_db[id]
	local metaparts = {}
	for k, v in pairs(p.meta) do
		if k ~= 'id' then table.insert(metaparts, k .. '=' .. tostring(v)) end
	end
	table.sort(metaparts)
	-- \@totalleftmargin: @ is catcode-12 in the body, so \csname keeps the real name.
	tex.print("\\par\\medskip\\noindent\\hspace*{-\\csname @totalleftmargin\\endcsname}" ..
		"\\rule{\\linewidth}{0.4pt}\\par\\smallskip")
	tex.print("\\noindent\\textbf{" .. n .. ". " .. pbank_texify(id) .. "}")
	if #metaparts > 0 then
		tex.print("\\hfill{\\normalfont\\itshape\\footnotesize " ..
			pbank_texify(table.concat(metaparts, ", ")) .. "}")
	end
	tex.print("\\par\\smallskip\\noindent")
	-- Every cataloged problem is question 0, so the question cannot tell one
	-- problem's {solution} boxes from the next one's; open a fresh numbering
	-- scope per entry (texlib-build, \texlibnewproblemscope).
	tex.print("\\csname texlibnewproblemscope\\endcsname")
	tex.print("\\csname pbank@lua\\endcsname{pbank_section_mode=" ..
		pbank_lua_quote(p.is_mc and 'mc' or 'fr') ..
		" get_problem(" .. pbank_lua_quote(id) .. ")}")
end

-- filter_str: nil/empty = every loaded problem; otherwise comma-separated
-- key=value meta filters with AND logic, exactly the syntax and semantics
-- \problem{topic=quad} already uses (parse_meta + the same match loop as
-- get_problem). A production bank runs to hundreds of problems, so cataloging
-- one topic at a time is the difference between a browsing tool and a dump.
function pbank_print_catalog(filter_str)
	local filtering = filter_str ~= nil and filter_str:find("=") ~= nil
	local ids = {}
	if filtering then
		local filters = parse_meta(filter_str)
		for id, p in pairs(problem_db) do
			local ok = true
			for k, v in pairs(filters) do
				if p.meta[k] ~= v then ok = false; break end
			end
			if ok then table.insert(ids, id) end
		end
	else
		for id in pairs(problem_db) do table.insert(ids, id) end
	end
	if #ids == 0 then
		-- Distinguish "nothing loaded" from "filter matched nothing": they have
		-- completely different fixes, and reporting the first for the second
		-- sends you hunting a \loadbank that is working fine.
		if filtering then
			-- \string\begin{problem} would render as "\beginproblem": TeX eats
			-- the braces as grouping, so they have to be escaped literals.
			tex.print("\\textbf{[TeXLib: no problem matches " ..
				filter_str:gsub("([%%#&_$])", "\\%1") ..
				" --- check the meta keys on your \\string\\begin\\{problem\\}]}")
		else
			tex.print("\\textbf{[TeXLib: no problems loaded --- call " ..
				"\\string\\loadbank\\space before \\string\\printbankcatalog]}")
		end
		return
	end

	-- Group by topic; tally topic + difficulty for the coverage summary.
	local by_topic, topic_order, topic_count, diff_count = {}, {}, {}, {}
	for _, id in ipairs(ids) do
		local topic = problem_db[id].meta.topic or '(untagged)'
		if not by_topic[topic] then by_topic[topic] = {}; table.insert(topic_order, topic) end
		table.insert(by_topic[topic], id)
		topic_count[topic] = (topic_count[topic] or 0) + 1
		local d = problem_db[id].meta.difficulty or '(none)'
		diff_count[d] = (diff_count[d] or 0) + 1
	end
	table.sort(topic_order)

	-- Coverage summary (plain text; no deferred retrievals here).
	tex.print("\\noindent\\textbf{Bank coverage.}~" .. #ids .. " problem" ..
		(#ids == 1 and '' or 's') .. " across " .. #topic_order .. " topic" ..
		(#topic_order == 1 and '' or 's') .. ".\\par\\smallskip")
	local tparts = {}
	for _, t in ipairs(topic_order) do
		table.insert(tparts, pbank_texify(t) .. "~(" .. topic_count[t] .. ")")
	end
	tex.print("\\noindent\\textit{By topic:}~" .. table.concat(tparts, ",\\quad ") .. "\\par")
	local dkeys = {}
	for d in pairs(diff_count) do table.insert(dkeys, d) end
	table.sort(dkeys)
	local dparts = {}
	for _, d in ipairs(dkeys) do
		table.insert(dparts, pbank_texify(d) .. "~(" .. diff_count[d] .. ")")
	end
	tex.print("\\noindent\\textit{By difficulty:}~" .. table.concat(dparts, ",\\quad ") .. "\\par")

	-- Emit each topic group under a heading, numbering continuously.
	local n = 0
	for _, topic in ipairs(topic_order) do
		local group = by_topic[topic]
		pbank_catalog_source_sort(group)
		tex.print("\\par\\bigskip\\noindent{\\large\\bfseries " .. pbank_texify(topic) ..
			"}\\quad{\\normalfont\\itshape\\footnotesize " .. #group .. " problem" ..
			(#group == 1 and '' or 's') .. "}\\par")
		for _, id in ipairs(group) do
			n = n + 1
			pbank_catalog_emit(n, id)
		end
	end
end

-- ---- \ppart callback ----
-- Sprints the appropriate \part command (with optional point annotation).
-- When pbank_part_stretch is a table (|s|>1 mode), emits
-- \vspace{\stretch{s[n-1]}} before each non-first part so the preceding
-- part has blank answer space below it.
function pbank_inject_part()
	pbank_part_idx = pbank_part_idx + 1
	-- Emit trailing space for the PREVIOUS part (between parts, not before first).
	if pbank_part_idx > 1 and type(pbank_part_stretch) == "table" then
		local s = tonumber(pbank_part_stretch[pbank_part_idx - 1])
		if s and s ~= 0 then
			tex.print("\\workbox{" .. tostring(s) .. "}")
		end
	end
	local pts = pbank_part_points and pbank_part_points[pbank_part_idx]
	if pts then
		tex.print("\\part[" .. tostring(pts) .. "]")
	else
		tex.print("\\part")
	end
end

-- ---- \@problem@item callback ----
-- Called by \problem inside \begin{problems}.
--
-- Points (p):
--   |p| = 0          → no points anywhere
--   |p| = 1          → single total on \question; no per-part annotation
--   |p| = k          → per-part annotation; no total on \question
--   |p| ≠ k, |p|>1  → warning; annotate available parts, rest unannotated
--
-- Stretch (s):
--   |s| = 0  → no stretch
--   |s| = 1  → single trailing stretch after entire problem
--   |s| > 1  → per-part: s[i] below part i, s[k] after last part
--
-- Fix string (fix_str):
--   Empty string → randomised problem (legacy behaviour).
--   "a=1, b=2"   → before the body is typeset, push_scope() runs and the
--                  listed variables are stashed in vars[] AND marked fixed[],
--                  so the body's own \setrng/\setvar/\calcvar/\pick* calls on
--                  those names become no-ops.  pop_scope() runs after the body
--                  (and any \begin{solution}…\end{solution} block) so the next
--                  problem starts with a clean state.
-- Emit the inter-problem separator rule for all but the first problem on a page,
-- then clear the first-on-page flag.  Shared by pbank_problem_item and the
-- deferred extra-credit replay (\pbank@xc@sep in texlib-problembank.sty), so a
-- bonus is divided from the graded problems by the same rule as every problem.
-- Use \csname...\endcsname to avoid catcode issues with @ in the name when
-- sprinting from Lua (@ is catcode 12 in the document body).
function pbank_emit_sep()
	if not pbank_first_on_page then
		tex.print("\\csname autoexam@problem@sep\\endcsname")
	end
	pbank_first_on_page = false
end

function pbank_problem_item(pts_str, stretch_str, query, fix_str)
	pbank_emit_sep()

	local pts_list = split_csv(pts_str)
	local stretch_list = split_csv(stretch_str)

	-- Emit \question header based on |p|.
	local is_multi = #pts_list > 1
	if is_multi then
		tex.print("\\question")          -- exam class sums per-part pts automatically
	elseif #pts_list == 1 then
		tex.print("\\question[" .. pts_list[1] .. "]")
	else
		tex.print("\\question")
	end

	-- Pass stretch list to get_problem via global channel (get_problem needs
	-- part_count from the resolved record to finalize stretch behaviour).
	pbank_stretch_list = stretch_list

	-- If the caller supplied [a=1, …] overrides, bracket the body with
	-- push_scope+apply_fix and pop_scope.  Stash fix_str in a global so the
	-- queued \directlua does not have to re-escape user content.
	local has_fix = fix_str and fix_str ~= ""
	if has_fix then
		pbank_pending_fix = fix_str
		-- This \directlua is re-tokenized by TeX and runs in _G, so route it
		-- through the engine namespace explicitly (the engine is no longer global).
		tex.print("\\directlua{local _ENV=texlib;push_scope() pbank_apply_pending_fix()}")
	end

	get_problem(query:match("^%s*(.-)%s*$"), is_multi and pts_list or nil)

	if has_fix then
		tex.print("\\directlua{local _ENV=texlib;pop_scope()}")
	end
end

-- ============================================================
-- TYPESET-TIME SHUFFLE: collect a {problems} section, emit it permuted
-- ============================================================
-- Replaces the old source-text pre-pass. The {problems}/{mcproblems} envs
-- (texlib-problembank.sty) put \problem into "collect" mode: each item records
-- its (pts, stretch, query, fix) here instead of typesetting now, and each
-- \newpage marks a page boundary. At \end the section is permuted (per version,
-- when \shuffle is on) and emitted through pbank_problem_item in the new order,
-- with page breaks reinserted to preserve the authored per-page counts.
-- \extracredit items are deferred by TeX to after the section (pinned last), so
-- every item collected here is a movable bank problem. See problem_shuffle.lua.

-- The collected section is an ordered EVENT stream, not a flat item list, so a
-- \section inside {problems} can act as a hard shuffle boundary: items before
-- and after it permute independently, with the heading emitted between the runs.
--   event = { t = "item", pts, stretch, query, fix, brk }   -- brk: \newpage before
--         | { t = "sec",  n, brk }                           -- heading in \pbank@sec@<n>
pbank_collected = nil       -- nil = not collecting; else { events = {...} }
pbank_pending_break = false

function pbank_begin_collect()
	pbank_collected = { events = {} }
	pbank_pending_break = false
end

function pbank_collect_item(pts, stretch, query, fix)
	if not pbank_collected then          -- defensive: no active section
		return pbank_problem_item(pts, stretch, query, fix)
	end
	pbank_collected.events[#pbank_collected.events + 1] = {
		t = "item", pts = pts, stretch = stretch, query = query, fix = fix,
		brk = pbank_pending_break,        -- a \newpage preceded this item
	}
	pbank_pending_break = false
end

function pbank_collect_break()
	pbank_pending_break = true            -- the next item starts a new page
end

-- A \section inside {problems}: a hard boundary. Its heading is captured
-- TeX-side as \pbank@sec@<n>; here we just record the boundary in order, and
-- whether a \newpage stood before it, which is the heading's to take: the run
-- after it starts afresh.  With nothing collected yet there is no page to end,
-- as for an item (the section's first item never takes a break either).
function pbank_collect_section(n)
	if not pbank_collected then return end
	local events = pbank_collected.events
	events[#events + 1] = { t = "sec", n = n,
		brk = pbank_pending_break and #events > 0 }
	pbank_pending_break = false
end

-- Emit the collected section: permute each run of items between \section
-- boundaries independently (under \shuffle; authored order otherwise, so a
-- non-shuffled exam matches the old inline path), reinserting the authored
-- per-page breaks. The seed folds in the part number and the sub-run index so
-- equal-sized runs don't share a permutation.
pbank_emit_partno = 0   -- section index within the CURRENT copy; the version
                        -- loop resets it to 0 before each copy's body \input

function pbank_emit_section(partno)   -- `partno` arg unused; see pbank_emit_partno
	local c = pbank_collected
	pbank_collected = nil
	if not c then return end

	-- Section index WITHIN THIS COPY, counted here and NOT read from
	-- \arabic{texlibpartno}. The seed below has to be the same for a version's
	-- student and solutions copies -- the answer key MUST match the student
	-- exam -- and different for the sections of one copy (MC vs FR). This Lua
	-- counter moves in two places only: here, and in autoexam_run_versions,
	-- which resets it to 0 per copy. texlibpartno restarts per copy as well
	-- (\AutoExamBeginCopy), but also at every \maketitle: read from it, the
	-- sections after a second cover in one copy would repeat the seeds of the
	-- sections before it.
	pbank_emit_partno = (pbank_emit_partno or 0) + 1
	local sect = pbank_emit_partno
	local run, subno = {}, 0
	local function flush()
		if #run == 0 then return end
		subno = subno + 1
		-- The authored pages, as lists of item indices (item.brk marks a new
		-- page; the first item never does).  Problem-grain shuffling needs only
		-- their SIZES -- it refills those counts from a permutation of all the
		-- items -- while page-grain shuffling permutes these lists themselves.
		local pages = {}
		for i, it in ipairs(run) do
			if i == 1 or it.brk then pages[#pages + 1] = {} end
			local pg = pages[#pages]
			pg[#pg + 1] = i
		end

		local seed = ((current_exam_seed or 0) * 33 + sect * 97 + subno)
			% 2147483647
		local order, page_sizes = {}, {}
		if autoexam_shuffle_pages and autoexam_shuffle_grain == 'pages' then
			-- Permute the page BLOCKS. Each page emits its own problems in
			-- authored order, so no page's contents (and so no page's fit)
			-- changes -- only which page of the paper it becomes.  `pages` has
			-- no .xc entries (extra credit is deferred TeX-side and never
			-- reaches the collect stream), so permute just Fisher-Yates it.
			for _, pi in ipairs(problem_shuffle.permute(pages, seed)) do
				page_sizes[#page_sizes + 1] = #pages[pi]
				for _, idx in ipairs(pages[pi]) do order[#order + 1] = idx end
			end
		else
			for _, pg in ipairs(pages) do page_sizes[#page_sizes + 1] = #pg end
			-- 'choices' grain: options shuffle (resolve_mc_order), problems
			-- keep their authored order.
			if autoexam_shuffle_pages and autoexam_shuffle_grain ~= 'choices' then
				order = problem_shuffle.permute(run, seed)
			else
				for i = 1, #run do order[i] = i end
			end
		end

		-- Emit each item as a \@problem@item macro call (via the @-free
		-- \PbankEmitItem wrapper), NOT by calling pbank_problem_item directly:
		-- each problem's get_problem stages a SyncTeX redirect + \input that TeX
		-- must fully process before the next is set up, so they must be handed
		-- back one token-list at a time. \PbankPageBreak reinserts the grouping.
		local pageidx, on_page = 1, 0
		for _, idx in ipairs(order) do
			if on_page == page_sizes[pageidx] then
				tex.sprint("\\PbankPageBreak")
				pageidx = pageidx + 1
				on_page = 0
			end
			local it = run[idx]
			tex.sprint("\\PbankEmitItem{" .. it.pts .. "}{" .. it.stretch ..
				"}{" .. it.query .. "}{" .. it.fix .. "}")
			on_page = on_page + 1
		end
		run = {}
	end

	for _, ev in ipairs(c.events) do
		if ev.t == "item" then
			run[#run + 1] = ev
		else   -- section boundary: flush the run so far, then emit its heading
			flush()
			if ev.brk then tex.sprint("\\PbankPageBreak") end
			tex.sprint("\\csname pbank@sec@" .. ev.n .. "\\endcsname")
		end
	end
	flush()
end


-- ============================================================
-- MULTI-VERSION BODY READER
-- ============================================================

-- The \begin{document} pattern takes the rest of its line, so the body starts
-- on the line below it.
local BEGIN_DOCUMENT = "\\begin%s*{document}[^\n]*\n?"
local END_DOCUMENT   = "\\end%s*{document}"

-- First match of `pattern` at or after `init` that is not commented out: no
-- unescaped % precedes it on its line.  Returns the match's start and end, or
-- nil when every match is in a comment.  The test looks one character behind
-- each % on the line, so it is wrong in two ways: the % of \\% reads as escaped
-- (a mention after it counts as live), and a % in \verb or under another
-- catcode reads as a comment sign (a marker after it counts as commented out).
-- When the second leaves no match at all, autoexam_read_body falls back to the
-- scan it had before.
local function find_uncommented(text, pattern, init)
	local pos = init or 1
	while true do
		local s, e = text:find(pattern, pos)
		if not s then return nil end
		local line_start = text:sub(1, s):match("()[^\n]*$") or 1
		local prefix = text:sub(line_start, s - 1)
		if not (prefix:find("^%%") or prefix:find("[^\\]%%")) then
			return s, e
		end
		pos = e + 1
	end
end

function autoexam_read_body()
	local filename = tex.jobname .. ".tex"
	local f = io.open(filename, "r")
	if not f then return nil end
	local content = f:read("*all")
	f:close()
	-- The body opens at the first \begin{document} that is not in a comment. A
	-- comment above it that names the marker (a file header saying where the
	-- body starts) was once taken for it, and the version loop then input the
	-- preamble as part of every copy.
	local _, begin_end = find_uncommented(content, BEGIN_DOCUMENT)
	if not begin_end then
		-- Defensive fallback: original first-occurrence scan.
		_, begin_end = content:find(BEGIN_DOCUMENT)
	end
	if not begin_end then return nil end
	-- The body closes at the first \end{document} that is not in a comment. A
	-- live \end{document} in a problem body would itself end the document, so
	-- the first live one is the true end. The older last-occurrence scan took a
	-- mention in a trailing comment for it and pulled the real \end{document}
	-- into the body.
	local end_start = find_uncommented(content, END_DOCUMENT, begin_end + 1)
	if not end_start then
		-- Defensive fallback: original last-occurrence heuristic.
		local pos = begin_end + 1
		while true do
			local s = content:find(END_DOCUMENT, pos)
			if s then end_start = s; pos = s + 1 else break end
		end
	end
	if not end_start then return nil end
	return content:sub(begin_end + 1, end_start - 1)
end

-- Safe version-setter: call from \directlua{set_autoexam_versions('A,B,C')}
-- (avoids % and # catcode issues when defining versions inside .tex files)
function set_autoexam_versions(str)
	autoexam_versions = split_csv(str)
end

-- A problem-section environment is either {problems} (free response) or
-- {mcproblems} (multiple choice). The score-sheet prescan (prescan_problems)
-- locates these blocks in the body text to tally points per question; the
-- shuffle itself is no longer a body-text pass (see the {problems} collect/emit
-- path -- pbank_emit_section).
local PROBLEM_SECTION_ENVS = { problems = true, mcproblems = true }

-- Find the next \begin / \end of a problem-section environment at or after init,
-- ignoring matches inside a % comment (author comments often quote the markers
-- as prose, which a naive find() would latch onto).  `which` is "begin"/"end".
-- Returns start, end_of_marker, env (the matched environment name), or nil.
local function find_problems_marker(body, which, init)
	local pos, len = init or 1, #body
	while pos <= len do
		local c = body:sub(pos, pos)
		if c == '%' then
			local nl = body:find("\n", pos, true)
			pos = nl and (nl + 1) or (len + 1)
		elseif c == '\\' then
			local s, e, env = body:find("^\\" .. which .. "%s*{(%a+)}", pos)
			if s == pos and env and PROBLEM_SECTION_ENVS[env] then
				-- Consume a following optional `*` (starred form) and [label] so they
				-- stay attached to the \begin marker (not swept into — and dropped
				-- from — the shuffled section body).  Only \begin takes them.
				if which == 'begin' then
					local _, se = body:find('^%s*%*', e + 1)
					if se then e = se end
					local _, oe = body:find('^%s*%[[^%]]*%]', e + 1)
					if oe then e = oe end
				end
				return s, e, env
			end
			pos = pos + 1
		else
			pos = pos + 1
		end
	end
	return nil
end

-- Find the \end of a SPECIFIC problem-section environment, so an {mcproblems}
-- block always closes on \end{mcproblems} and never on a later \end{problems}.
local function find_section_end(body, env, init)
	local pat = "^\\end%s*{" .. env .. "}"
	local pos, len = init or 1, #body
	while pos <= len do
		local c = body:sub(pos, pos)
		if c == '%' then
			local nl = body:find("\n", pos, true)
			pos = nl and (nl + 1) or (len + 1)
		elseif c == '\\' then
			local s, e = body:find(pat, pos)
			if s == pos then return s, e end
			pos = pos + 1
		else
			pos = pos + 1
		end
	end
	return nil
end

-- Multiple-choice option ordering is no longer a source-text pre-pass.  Bank
-- problems live in their own files (the exam body only references them via
-- \problem{id}), so a body-level choices shuffle never saw them.  Selection
-- (choose=) and per-version option ordering are now done at typeset time in the
-- engine (resolve_mc_order / emit_mc_tail), where the bank content is available.

-- set_autoexam_shuffle_pages()
--   Called by \shuffle in the preamble.
function set_autoexam_shuffle_pages()
	autoexam_shuffle_pages = true
end

-- set_autoexam_shuffle_grain(grain)
--   Called by \shuffle[<grain>].  'pages' and 'choices' select those grains;
--   anything else keeps the default problem-level grain, so a typo degrades to
--   the documented behaviour rather than to no shuffle at all.
function set_autoexam_shuffle_grain(grain)
	autoexam_shuffle_pages = true
	if grain == 'pages' or grain == 'choices' then
		autoexam_shuffle_grain = grain
	else
		autoexam_shuffle_grain = 'problems'
	end
end

-- ============================================================
-- SCORE-PAGE PRESCAN
-- ============================================================

-- Find every \problem call in a chunk and return its raw pts string in order.
-- Tolerates all documented spellings: \problem{q}, \problem[pts]{q},
-- \problem[pts][stretch]{q}, and any of those with a trailing [fix].  The
-- FIRST optional [..] after \problem is always the pts CSV (per the
-- \problem[pts][stretch]{filter}[fix] signature); a bracketless \problem{q}
-- yields pts = '' because its points are resolved from the bank at typeset
-- time and cannot be known from the source.  Rejects \problemfoo and the
-- definition macro names that merely start with "problem".
local function scan_problem_pts(chunk)
	local out = {}
	local i, n = 1, #chunk
	while true do
		local s, e = chunk:find('\\problem', i, true)
		if not s then break end
		i = e + 1
		-- Must be the \problem retrieval macro: next char is [ , { or space.
		local nextc = chunk:sub(e + 1, e + 1)
		if nextc == '[' or nextc == '{' or nextc == '' or nextc:match('%s') then
			local j = e + 1
			while j <= n and chunk:sub(j, j):match('%s') do j = j + 1 end
			local pts = ''
			if chunk:sub(j, j) == '[' then
				local close = chunk:find(']', j + 1, true)
				if close then pts = chunk:sub(j + 1, close - 1) end
			end
			out[#out + 1] = pts:match('^%s*(.-)%s*$')
		end
	end
	return out
end

-- Scan a body string for all \problem calls in order.  Returns a list of
-- {qno, pts, pageno} tables where pts is the raw pts CSV string and pageno is
-- the 1-based PRINTED page number.  Question numbers and page numbers run
-- CONTINUOUSLY across every problem-section block ({problems} and {mcproblems})
-- in document order: within a section pages advance on \newpage, and one more
-- page is consumed at each section boundary (the \clearpage that starts the next
-- Part).  Runs on the (possibly shuffled) ver_body so the order matches what the
-- student sees.
local function prescan_problems(body)
	-- Collect every problem-section block in document order.
	local sections, cursor = {}, 1
	while true do
		local bs, be, env = find_problems_marker(body, "begin", cursor)
		if not bs then break end
		local es, ee = find_section_end(body, env, be + 1)
		if not es then break end
		table.insert(sections, body:sub(be + 1, es - 1))
		cursor = ee + 1
	end

	if #sections == 0 then
		-- Fallback: scan the whole body without page tracking.
		local rows, qno = {}, 0
		for _, pts in ipairs(scan_problem_pts(body)) do
			qno = qno + 1
			table.insert(rows, { qno = tostring(qno), pts = pts, pageno = '?' })
		end
		return rows
	end

	local rows, qno, page = {}, 0, 1
	for si, inner in ipairs(sections) do
		-- Split this section on top-level \newpage into one chunk per page.
		local pages = {}
		for chunk in (inner .. '\n\\newpage\n'):gmatch('(.-)\n?\\newpage') do
			table.insert(pages, chunk)
		end
		for gi, chunk in ipairs(pages) do
			for _, pts in ipairs(scan_problem_pts(chunk)) do
				qno = qno + 1
				table.insert(rows, { qno = tostring(qno), pts = pts, pageno = tostring(page) })
			end
			if gi < #pages then page = page + 1 end   -- \newpage within a section
		end
		if si < #sections then page = page + 1 end    -- \clearpage to the next Part
	end
	return rows
end

-- Write prescan results to jobname_VER.sco (one line per question: "qno|pts|pageno").
-- Called before each version body is input, so \scorepage can read it immediately.
local function write_score_file(ver, rows)
	local suffix = (ver and ver ~= '') and ('_' .. ver) or ''
	local fname  = texlib_scratch_path(tex.jobname .. suffix .. '.sco')
	local f = io.open(fname, 'w')
	if not f then return end
	for _, row in ipairs(rows) do
		f:write(row.qno .. '|' .. row.pts .. '|' .. (row.pageno or '?') .. '\n')
	end
	f:close()
end

-- autoexam_write_srcmap()
--   Writes <jobname>.srcmap — a plain-text file mapping every problem id to
--   its originating bank file and start line.  Format (one entry per line):
--     problem_id|bank_file|start_line|content_tmpfile
--   The content_tmpfile column is the per-problem temp file written by
--   typeset_problem(); it may be empty if the problem was never typeset
--   (e.g. unused problems in the bank).
--
--   The custom builder reads this file after compilation to post-process the
--   .synctex.gz, replacing content_tmpfile references with bank_file:start_line
--   references so that inverse search navigates directly to the bank file.
function autoexam_write_srcmap()
	local fname = texlib_scratch_path(tex.jobname .. '.srcmap')
	local f = io.open(fname, 'w')
	if not f then
		texio.write_nl("AutoExam WARNING: could not write source map " .. fname)
		return
	end
	f:write('# autoexam source map v1\n')
	f:write('# problem_id|bank_file|start_line|content_tmpfile\n')
	-- Sort by id for reproducible output.
	local ids = {}
	for id in pairs(source_map) do table.insert(ids, id) end
	table.sort(ids)
	for _, id in ipairs(ids) do
		local e = source_map[id]
		f:write(table.concat({
			id,
			e.file    or '',
			tostring(e.line    or 0),
			e.tmpfile or '',
		}, '|') .. '\n')
	end
	f:close()
end

-- The bank-file SyncTeX redirect mechanism formerly defined here as
-- setup_synctex_redirect() lives in texlib_synctex.lua (loaded by
-- texlib-problembank.sty before this engine).  pbank_set_bankfile() above
-- calls texlib_synctex_setup() lazily; typeset_problem() stages each
-- problem's redirect via texlib_synctex_stage().

function autoexam_run_versions()
	if #autoexam_versions == 0 then return end

	-- Write the source map now that all \loadbank calls have completed and
	-- problem_db is fully populated.  tmpfile entries are filled in later as
	-- typeset_problem() runs, so the builder should read .srcmap after the
	-- full compilation finishes (the file is overwritten with complete data
	-- at the END of the run via a second write — see below).
	autoexam_write_srcmap()

	-- Keep the bank-file SyncTeX redirect ACTIVE during the version loop so
	-- multi-version exams get the same inverse-search-into-the-bank behaviour
	-- (and the same single reused scratch file) as single-version builds,
	-- instead of one per-problem _prob_ temp file each.
	--
	-- History: this used to be set true.  The redirect \@@inputs the bank file
	-- once per problem, and the original (pre-helper) redirect did not pop those
	-- inputs, so a version loop that re-inputs every problem overflowed LuaTeX's
	-- input stack after ~15 problems.  The generic texlib_synctex.lua helper
	-- fixed that: its open_read_file reader closes the fd at EOF, so each
	-- \@@input pops before the next problem and the input-stack depth stays ~2
	-- regardless of problem/version count.  Verified empirically — a 3-version
	-- exam (36 bank \@@inputs) builds cleanly even with max_in_open forced down
	-- to 20, well below the input count, confirming the inputs do not
	-- accumulate.  The max_in_open=127 bump above is now belt-and-suspenders.
	--
	-- The flag is left in place (typeset_problem still honours it) for any
	-- caller that needs to force the per-problem fallback, but the version loop
	-- no longer engages it.
	pbank_suppress_redirect = false

	-- Solution-build mode (set by \solutions / \justsolutions / \Show*; see
	-- autoexam.cls).  none = student copies only; only = instructor copies only;
	-- dual = student copies of every version FOLLOWED BY instructor copies.
	local solmode     = token.get_macro("AutoExamSolMode") or "none"
	local builder_ver = token.get_macro("Version")
	local builder     = (builder_ver ~= nil and builder_ver ~= "")

	-- Base version list: the declared versions, or the builder's single version.
	local versions = autoexam_versions
	if builder then versions = { builder_ver } end
	if #versions == 0 then
		-- No declared versions.  With no solution mode this is a plain document:
		-- let TeX read the body normally (original behaviour).  Under dual/only
		-- we still need the loop, so use one implicit (empty-label) version.
		if solmode == "none" then return end
		versions = { "" }
	end

	-- Expand versions into the copies to typeset.  In builder mode each invocation
	-- is ONE copy (the builder sets \ShowSolutions per job, so it controls
	-- \ifsolutions), hence solmode does not expand here.  copy.sol = true/false
	-- forces \ifsolutions for that copy; nil leaves the current state untouched.
	local copies = {}
	if builder or solmode == "none" then
		for _, v in ipairs(versions) do copies[#copies+1] = { ver = v, sol = nil } end
	elseif solmode == "only" then
		for _, v in ipairs(versions) do copies[#copies+1] = { ver = v, sol = true } end
	else  -- dual: all student copies first, then all instructor copies
		for _, v in ipairs(versions) do copies[#copies+1] = { ver = v, sol = false } end
		for _, v in ipairs(versions) do copies[#copies+1] = { ver = v, sol = true } end
	end

	-- \@ax@copyrubric (texlib-autoexam.cls) then matches \ifrubric to the copy:
	-- off on a blank copy, the source's request on a key. Through \csname, so a
	-- class without it gets \relax.
	local function set_sol(c)
		if c.sol == true then tex.sprint("\\solutionstrue\\csname @ax@copyrubric\\endcsname")
		elseif c.sol == false then tex.sprint("\\solutionsfalse\\csname @ax@copyrubric\\endcsname")
		elseif solmode ~= "none" then
			-- a builder's one-copy compile: \ifsolutions is the builder's
			tex.sprint("\\csname @ax@copyrubric\\endcsname")
		end
	end

	-- Fast path: a single copy with no page shuffle needs no temp file. It does
	-- not run \AutoExamBeginCopy either: no copy precedes this one, so the
	-- class's per-copy state is still as the class loaded it.
	if #copies == 1 and not autoexam_shuffle_pages then
		local c = copies[1]
		local body = autoexam_read_body()
		if body then write_score_file(c.ver, prescan_problems(body)) end
		tex.sprint("\\gdef\\theExamVersion{" .. c.ver .. "}")
		tex.sprint("\\directlua{local _ENV=texlib;set_exam_seed('" .. c.ver .. "')}")
		set_sol(c)
		return
	end

	-- General path (multi-copy, or single-copy with shuffle): read the source
	-- body once, then write one (possibly shuffled) temp file per DISTINCT
	-- version.  A version's student and instructor copies reuse the SAME temp
	-- file and seed, so their question order and answer key match exactly.
	-- Using \input (file reading) rather than tex.sprint (token injection)
	-- avoids issues with exam-class list environments in the sprint buffer.
	local body = autoexam_read_body()
	if not body then
		tex.error("AutoExam: Cannot read document body from '" .. tex.jobname .. ".tex'.")
		return
	end
	-- One shared body temp file: the body is emitted VERBATIM for every copy
	-- (question order is shuffled at typeset time by the {problems} collect/emit
	-- path, not by rewriting the source), so there is nothing per-version to
	-- stage -- just this single file, \input once per copy.
	local body_tmp = texlib_scratch_path(tex.jobname .. "_autoexam_body.tex")
	do
		local f = io.open(body_tmp, "w")
		if not f then
			tex.error("AutoExam: Cannot write temp body file '" .. body_tmp .. "'.")
			return
		end
		f:write(body)
		f:close()
	end

	-- Per-version score sheet (.sco), seeded per version and written before the
	-- copy is \input so \scorepage finds it on pass 1. The prescan reads the
	-- UNSHUFFLED body, so a \shuffle exam that also uses \scorepage shows
	-- authored order -- harmless when a section's points are uniform (the common
	-- case); the shuffled-order reconciliation is still pending (see header).
	local sco_done = {}
	local function ensure_sco(ver)
		if sco_done[ver] then return end
		if autoexam_shuffle_pages then set_exam_seed(ver) end
		write_score_file(ver, prescan_problems(body))
		sco_done[ver] = true
	end

	-- Multi-copy PDF split map (see \AutoExamVmapRecord in autoexam.cls): lets
	-- the builder slice this ONE combined PDF into a <base>_<ver>.pdf /
	-- <base>_<ver>_solutions.pdf per copy instead of recompiling once per
	-- version. Only worth writing when there is more than one copy to slice
	-- apart -- a single-copy build already IS its own "per-version" PDF -- and
	-- never in builder mode, which already forced exactly the one copy it
	-- wanted via \Version and produces its own single-file output directly.
	local want_vmap = (#copies > 1) and not builder
	if want_vmap then tex.sprint("\\AutoExamVmapOpen") end

	for i, c in ipairs(copies) do
		ensure_sco(c.ver)
		tex.sprint("\\gdef\\theExamVersion{" .. c.ver .. "}")
		tex.sprint("\\directlua{local _ENV=texlib;set_exam_seed('" .. c.ver .. "')}")  -- re-seed for TeX
		set_sol(c)
		if want_vmap then
			tex.sprint("\\AutoExamVmapRecord{" .. c.ver .. "}{" ..
				(c.sol == true and "sol" or "stu") .. "}")
		end
		-- Reset the per-copy section counter so this copy's sections shuffle the
		-- same as any other copy of the same version (e.g. student vs solutions).
		tex.sprint("\\directlua{local _ENV=texlib;pbank_emit_partno=0}")
		-- The class resets its own per-copy state (Part and question numbers,
		-- the {parts} resume tracker, the page number, the header and footer,
		-- the marks): see \AutoExamBeginCopy in texlib-autoexam.cls.
		tex.sprint("\\AutoExamBeginCopy")
		tex.sprint("\\input{" .. body_tmp .. "}")
		if i < #copies then
			tex.sprint("\\clearpage")
		end
	end
	if want_vmap then tex.sprint("\\AutoExamVmapClose") end
	-- Re-write the source map now that typeset_problem() has populated the
	-- tmpfile field for every problem that was actually typeset this run.
	tex.sprint("\\directlua{local _ENV=texlib;autoexam_write_srcmap()}")
	tex.sprint("\\enddocument")
end

-- ============================================================
-- POINT-TOTAL SANITY CHECK
-- ============================================================

-- autoexam_check_points(declared)
--   Sum the regular-problem points and warn (via \PackageWarning) when they do
--   not match the document's declared total.  Extra credit is excluded for free:
--   scan_problem_pts (used by prescan_problems) matches \problem only, never
--   \extracredit.  Best-effort and silent when nothing is comparable: a
--   non-numeric/absent declared value, an unreadable body, a source with no
--   annotated points (sum 0 -- e.g. an all-bank exam whose points resolve at
--   typeset time and are invisible to the source prescan), or a source where
--   only SOME problems are annotated all skip quietly.
function autoexam_check_points(declared)
	declared = tonumber(declared)
	if not declared then return end
	local body = autoexam_read_body()
	if not body then return end
	local total = 0
	for _, row in ipairs(prescan_problems(body)) do
		-- A \problem with no [pts] bracket carries its points in the BANK, as
		-- \part[n] values this source prescan cannot see. Summing the annotated
		-- ones alone would compare a fragment against the whole exam and warn on
		-- a document that is perfectly correct, so a single unannotated problem
		-- makes the comparison meaningless and the check stands down. Mixing the
		-- two is what a partly-migrated document looks like mid-move.
		if row.pts == '' then return end
		for p in row.pts:gmatch("[^,]+") do
			total = total + (tonumber(p) or 0)
		end
	end
	if total == 0 then return end
	if total ~= declared then
		tex.print("\\PackageWarning{autoexam}{Regular-problem points sum to " ..
			total .. " but the declared total is " .. declared ..
			" (extra credit excluded).\\MessageBreak Fix the problems or set " ..
			"\\string\\meta{points=" .. total .. "}}")
	end
end

-- ============================================================
-- SCORE PAGE
-- ============================================================

-- Render one question's rows inside the score table.
-- pageno: page number string shown in the leftmost column (plain, not bold).
-- For multi-part questions both the Page and Problem cells use \multirow so
-- they span the full height of the question block, matching each other.
-- No subtotal row is emitted — individual part point values are shown directly.
-- Returns the question's total point value.
local function render_score_row(qno, pts_str, pageno)
	local parts = {}
	for p in pts_str:gmatch('[^,]+') do
		p = p:match('^%s*(.-)%s*$')
		if p ~= '' then table.insert(parts, tonumber(p) or 0) end
	end
	local total   = 0
	for _, v in ipairs(parts) do total = total + v end
	local pg      = pageno or '?'   -- page number cell (plain, not bold)

	if #parts <= 1 then
		-- 5 columns: Page | Problem | Part | Points | Score
		tex.print(pg .. ' & \\textbf{' .. qno .. '} & {---} & ' .. total .. ' & \\\\')
		tex.print('\\hline')
	else
		local k = #parts
		for i, pts in ipairs(parts) do
			-- Page and Problem cells are populated only on the first part row;
			-- subsequent rows leave them empty.  \cline{3-5} draws a rule only
			-- through columns 3–5 (Part, Points, Score), so columns 1–2 (Page,
			-- Problem) have no horizontal rule between part rows — producing the
			-- same visual span as the Problem column had previously.
			-- Note: \multirow was tried here but conflicts with the
			-- >{\centering\arraybackslash} column preamble, causing inconsistent
			-- horizontal positioning.  The \cline approach is simpler and equally
			-- effective for a score table.
			local pg_cell = (i == 1) and pg or ''
			local q_cell  = (i == 1) and ('\\textbf{' .. qno .. '}') or ''
			local lbl = '\\textbf{' .. (part_letters[i] or ('(' .. i .. ')')) .. '}'
			tex.print(pg_cell .. ' & ' .. q_cell .. ' & ' .. lbl .. ' & ' .. pts .. ' & \\\\')
			if i < k then tex.print('\\cline{3-5}') end
		end
		tex.print('\\hline')
	end
	return total
end

-- autoexam_scorepage(max_rows, instructor_only)
--   Generates a complete score-summary page.  Called by \scorepage[N] in the doc.
--   Reads from jobname_VER.sco (written by autoexam_run_versions above).
--   max_rows: maximum table rows per page before starting a continuation page.
--             Defaults to 20.  Pass via \scorepage[N] in the document.
--   When the table exceeds max_rows, the current page is closed (no Total row)
--   and a fresh "Score Summary (cont.)" page is opened.  The Total row only
--   appears on the final continuation page.
--   instructor_only (\scorepage*): each page is named in the log, because no
--   other copy has it. The wording is read by log_own_pages in
--   Sublime/texlib/texlib_buildspec.py.
function autoexam_scorepage(max_rows, instructor_only)
	max_rows = max_rows or 20
	local ver    = token.get_macro('theExamVersion') or ''
	local suffix = (ver ~= '') and ('_' .. ver) or ''
	local fname  = texlib_scratch_path(tex.jobname .. suffix .. '.sco')
	local f      = io.open(fname, 'r')

	-- ---- helpers -------------------------------------------------------

	-- Shared column spec string to avoid repetition.
	local col_spec = '|>{\\centering\\arraybackslash}m{1.2cm}'
					.. '|>{\\centering\\arraybackslash}m{2.5cm}'
					.. '|>{\\centering\\arraybackslash}p{1.8cm}'
					.. '|>{\\centering\\arraybackslash}p{2.2cm}'
					.. '|>{\\centering\\arraybackslash}p{3.5cm}|'

	-- Open the tabular environment with the standard column header row.
	local function open_table()
		tex.print('{\\renewcommand{\\arraystretch}{2}%')
		tex.print('\\begin{tabular}{' .. col_spec .. '}')
		tex.print('\\hline')
		tex.print('\\textbf{Page} & \\textbf{Problem} & \\textbf{Part}'
				.. ' & \\textbf{Points} & \\textbf{Score} \\\\')
		tex.print('\\hline\\hline')
	end

	-- Close the tabular.  Pass with_total=true on the final page only.
	local function close_table(grand_total, with_total)
		if with_total then
			tex.print('\\multicolumn{3}{|c|}{\\textbf{Total}} & \\textbf{'
					.. grand_total .. '} & \\\\')
			tex.print('\\hline')
		end
		tex.print('\\end{tabular}}')
		tex.print('\\end{center}')
	end

	-- Start a score-summary page (first or continuation).
	-- Emits \clearpage, page style, header suppression, title, and opens \begin{center}.
	-- No vertical fill: score pages are top-aligned.
	local function start_score_page(title_str)
		if instructor_only then
			texio.write_nl('log', 'TeXLib: instructor-only page'
					.. (ver ~= '' and (' (version ' .. ver .. ')') or ''))
			texio.write('log', '\n')
		end
		tex.print('\\clearpage')
		tex.print('\\thispagestyle{headandfoot}')
		tex.print('\\makeatletter')
		tex.print('\\gdef\\run@chead{}')
		tex.print('\\gdef\\run@cfoot{}')
		tex.print('\\makeatother')
		tex.print('\\begin{center}')
		tex.print('{\\LARGE\\textbf{' .. title_str .. '}}\\\\[0.4em]')
		tex.print('{\\large\\textbf{--- Instructor Use Only ---}}')
		tex.print('\\par\\vspace{1.8em}')
	end

	-- ---- first page header ---------------------------------------------
	-- @ is catcode 12 (other) in the document body; \makeatletter grants access.
	start_score_page('Score Summary')

	if not f then
		-- First-pass fallback: data not yet available.
		tex.print('\\textit{[Score table will appear after re-compilation.]}')
		tex.print('\\end{center}')
		return
	end

	-- ---- parse .sco data (format: qno|pts|pageno) ----------------------
	local rows = {}
	for line in f:lines() do
		local qno, pts, pageno = line:match('^([^|]+)|([^|]+)|(.+)$')
		if qno and pts then
			table.insert(rows, {qno=qno, pts=pts, pageno=pageno})
		end
	end
	f:close()

	-- ---- compute grand total -------------------------------------------
	local grand_total = 0
	for _, row in ipairs(rows) do
		for p in row.pts:gmatch('[^,]+') do
			grand_total = grand_total + (tonumber(p:match('^%s*(.-)%s*$')) or 0)
		end
	end

	-- ---- render table with pagination ----------------------------------
	open_table()
	local row_count = 0   -- rows consumed on the current page

	for _, row in ipairs(rows) do
		-- How many tabular rows does this problem need?
		local nparts = 0
		for _ in row.pts:gmatch('[^,]+') do nparts = nparts + 1 end
		local row_size = math.max(1, nparts)

		-- If adding this problem would exceed the limit, start a new page.
		-- Never split mid-problem: always break between problems.
		if row_count > 0 and row_count + row_size > max_rows then
			close_table(grand_total, false)   -- no Total yet
			start_score_page('Score Summary (cont.)')
			open_table()
			row_count = 0
		end

		render_score_row(row.qno, row.pts, row.pageno)
		row_count = row_count + row_size
	end

	-- Close the final page with the Total row.
	-- No trailing \clearpage here: the \blankpage (or \end{document}) that
	-- follows in the document will ship this page naturally, avoiding a
	-- spurious empty page between the last score page and scratch work.
	close_table(grand_total, true)
end

-- ============================================================
-- EXAM OVERVIEW: the "what to expect" handout
-- ============================================================
-- An `overview' build (\ShowOverview, planned when exam-overview = true) does
-- not typeset the exam. It reads the body as text, the way the score-sheet
-- prescan does, finds every \problem call in its {problems} / {mcproblems}
-- block and page, and sets a one-page list of what each problem asks: its
-- section, a short description, its points and where to study for it. Nothing
-- of a problem's statement is set, so the handout can go to students before
-- the exam. Labels follow the exam's shuffle: with \shuffle[pages] the pages
-- are i, ii, ... and the problems on each 1, 2, ...; with \shuffle the
-- problems carry no number at all; unshuffled, they are numbered as printed.
--
-- A problem's description is, first found: the summary given by
-- \problemoverview{id}{summary = ...} in the exam's preamble, the bank's own
-- `summary' key, then its `topic' key made readable. `study' is found the same
-- way (\problemoverview, then the bank). \overviewtopic{key}{words} names a
-- topic for the fallback. A \problem written as a filter
-- (\problem{section=3.4, topic=...}) is described by the filter's keys, since
-- the problem it draws differs from version to version.

overview_notes = {}
overview_topics = {}

-- \overviewtopic{ibp}{Integration by parts}: the words for a topic key, set
-- once for a course (its preamble.tex) and used wherever a row falls back to
-- the topic.
function set_overview_topic(key, name)
	overview_topics[key:match("^%s*(.-)%s*$")] = name
end

function set_problem_overview(id, kv)
	overview_notes[id:match("^%s*(.-)%s*$")] = parse_meta(kv)
end

local ROMAN = { "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x",
	"xi", "xii", "xiii", "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx" }

-- Every \problem call in a chunk, in order: { pts = <first [..] or ''>,
-- query = <the {..} argument> }. Comment-aware, and \problems (the
-- environment's name) is not a call.
local function scan_problem_calls(chunk)
	local out, i, n = {}, 1, #chunk
	while true do
		local s, e = find_uncommented(chunk, "\\problem", i)
		if not s then break end
		i = e + 1
		local nextc = chunk:sub(e + 1, e + 1)
		if nextc == "[" or nextc == "{" or nextc:match("%s") then
			local j, opts = e + 1, {}
			while true do
				while j <= n and chunk:sub(j, j):match("%s") do j = j + 1 end
				if chunk:sub(j, j) ~= "[" then break end
				local close = chunk:find("]", j + 1, true)
				if not close then break end
				opts[#opts + 1] = chunk:sub(j + 1, close - 1)
				j = close + 1
			end
			if chunk:sub(j, j) == "{" then
				local depth, k = 0, j
				while k <= n do
					local c = chunk:sub(k, k)
					if c == "\\" then k = k + 1
					elseif c == "{" then depth = depth + 1
					elseif c == "}" then
						depth = depth - 1
						if depth == 0 then break end
					end
					k = k + 1
				end
				out[#out + 1] = {
					pts = (opts[1] or ""):match("^%s*(.-)%s*$"),
					query = chunk:sub(j + 1, k - 1):match("^%s*(.-)%s*$"),
				}
				i = k + 1
			end
		end
	end
	return out
end

-- The sum of a points CSV ("4,2" -> 6), or nil when a value is not a number.
local function sum_points(csv)
	if csv == "" then return nil end
	local total = 0
	for v in csv:gmatch("[^,]+") do
		local x = tonumber((v:gsub("%s", "")))
		if not x then return nil end
		total = total + x
	end
	return total
end

local function fmt_points(x)
	if x == math.floor(x) then return string.format("%d", x) end
	return (string.format("%.2f", x):gsub("0+$", ""):gsub("%.$", ""))
end

-- "quadratic-models" -> "Quadratic models", unless \overviewtopic named it.
local function readable_topic(t)
	if overview_topics[t] then return overview_topics[t] end
	t = (t or ""):gsub("[-_]", " ")
	return (t:gsub("^%l", string.upper))
end

-- Sections in reading order: 1.4 < 2.5 < 3.10 < A.7, numbers before letters.
local function section_less(a, b)
	local function key(s)
		local parts = {}
		for p in s:gmatch("[^%.]+") do
			local n = tonumber(p)
			parts[#parts + 1] = n and { 0, n } or { 1, p }
		end
		return parts
	end
	local ka, kb = key(a), key(b)
	for i = 1, math.max(#ka, #kb) do
		local x, y = ka[i], kb[i]
		if not x then return true end
		if not y then return false end
		if x[1] ~= y[1] then return x[1] < y[1] end
		if x[2] ~= y[2] then
			if x[1] == 0 then return x[2] < y[2] end
			return tostring(x[2]) < tostring(y[2])
		end
	end
	return false
end

-- "R.12" -> "R", 12; nil for a section that does not end in a number.
local function section_parts(s)
	local prefix, n = s:match("^(.-)%.(%d+)$")
	if prefix and prefix ~= "" then return prefix, tonumber(n) end
end

-- The sections a problem's section field names, for the "Sections covered"
-- line: "R.12, 5.6" is two, and a range "2.1--2.4" is every section from 2.1
-- to 2.4. A range across chapters ("3.1--5.3") counts its two ends, since the
-- sections between them are not known here. The table row keeps the field as
-- written.
local function covered_sections(field)
	local out = {}
	for item in (field or ""):gmatch("[^,]+") do
		item = item:match("^%s*(.-)%s*$")
		local a, b = item:match("^(.-)%s*%-%-+%s*(.-)$")
		if a and a ~= "" and b ~= "" then
			local pa, na = section_parts(a)
			local pb, nb = section_parts(b)
			if pa and pa == pb and na <= nb then
				for n = na, nb do out[#out + 1] = pa .. "." .. n end
			else
				out[#out + 1] = a
				out[#out + 1] = b
			end
		elseif item ~= "" then
			out[#out + 1] = item
		end
	end
	return out
end

-- Sorted sections as the handout prints them: a run of consecutive sections
-- in one chapter is a range, "R.9--R.12".
local function join_sections(sorted)
	local out, i = {}, 1
	while i <= #sorted do
		local p, n = section_parts(sorted[i])
		local j = i
		if p then
			while j < #sorted do
				local q, m = section_parts(sorted[j + 1])
				if q ~= p or m ~= n + (j + 1 - i) then break end
				j = j + 1
			end
		end
		out[#out + 1] = j > i and (sorted[i] .. "--" .. sorted[j]) or sorted[i]
		i = j + 1
	end
	return table.concat(out, ", ")
end

-- What the handout says about one \problem call.
local function describe_call(call)
	local meta, note = {}, {}
	if call.query:find("=") then
		meta = parse_meta(call.query)
	else
		local p = problem_db[call.query]
		if p then
			meta = p.meta
		else
			texio.write_nl("AutoExam WARNING: overview: no problem '" ..
				call.query .. "' in the loaded banks.")
		end
		note = overview_notes[call.query] or {}
	end
	local summary = note.summary or meta.summary
	if not summary or summary == "" then
		summary = (meta.topic and meta.topic ~= "") and readable_topic(meta.topic)
			or "\\textit{(no description)}"
	end
	return {
		section = note.section or meta.section or "",
		summary = summary,
		study   = note.study or meta.study or "",
		points  = sum_points(call.pts),
	}
end

function autoexam_overview()
	local body = autoexam_read_body()
	if not body then
		tex.error("AutoExam: overview: cannot read the document body.")
		return
	end

	-- Problem-section blocks in document order, each split into pages on
	-- \newpage, exactly as prescan_problems counts them.
	local blocks, cursor = {}, 1
	while true do
		local bs, be, env = find_problems_marker(body, "begin", cursor)
		if not bs then break end
		local es, ee = find_section_end(body, env, be + 1)
		if not es then break end
		local title = body:sub(bs, be):match("%[(.*)%]$")
		blocks[#blocks + 1] = { env = env, title = title, text = body:sub(be + 1, es - 1) }
		cursor = ee + 1
	end

	local grain = autoexam_shuffle_pages and autoexam_shuffle_grain or "none"
	local by_page = (grain == "pages")
	local numbered = (grain == "none" or grain == "choices")

	local sections_seen, sections = {}, {}
	local total, all_points = 0, true
	local nproblems, page, qno = 0, 1, 0
	local out = {}
	local function emit(s) out[#out + 1] = s end

	-- First pass: describe every call, so the column set is known.
	for _, b in ipairs(blocks) do
		b.pages = {}
		for chunk in (b.text .. "\n\\newpage\n"):gmatch("(.-)\n?\\newpage") do
			local calls = {}
			for _, c in ipairs(scan_problem_calls(chunk)) do
				calls[#calls + 1] = describe_call(c)
			end
			b.pages[#b.pages + 1] = calls
		end
	end
	local any_study, any_points = false, false
	for _, b in ipairs(blocks) do
		for _, calls in ipairs(b.pages) do
			for _, d in ipairs(calls) do
				if d.study ~= "" then any_study = true end
				if d.points then any_points = true else all_points = false end
			end
		end
	end

	-- Column spec and header.
	local cols, head = {}, {}
	if by_page then
		cols[#cols + 1] = "l"; head[#head + 1] = "Page"
		cols[#cols + 1] = "l"; head[#head + 1] = ""
	elseif numbered then
		cols[#cols + 1] = "l"; head[#head + 1] = "Problem"
		cols[#cols + 1] = "l"; head[#head + 1] = "Page"
	end
	cols[#cols + 1] = "l"; head[#head + 1] = "Section"
	local width = any_study and 0.42 or 0.62
	if not any_points then width = width + 0.08 end
	cols[#cols + 1] = ">{\\raggedright\\arraybackslash}p{" .. width .. "\\linewidth}"
	head[#head + 1] = "What you will do"
	if any_points then cols[#cols + 1] = "r"; head[#head + 1] = "Points" end
	if any_study then
		cols[#cols + 1] = ">{\\raggedright\\arraybackslash}p{0.2\\linewidth}"; head[#head + 1] = "Where to study"
	end
	local colspec = "@{}" .. table.concat(cols, " ") .. "@{}"
	local header = "\\AutoExamOverviewHeadCell{" ..
		table.concat(head, "}&\\AutoExamOverviewHeadCell{") .. "}\\\\"

	local npages_labelled = 0
	for bi, b in ipairs(blocks) do
		local title = b.title
		if (not title or title == "") and #blocks > 1 then
			title = (b.env == "mcproblems") and "Multiple Choice" or "Free Response"
		end
		emit("\\AutoExamOverviewBlockBegin{" .. (title or "") .. "}{" .. colspec .. "}{" .. header .. "}")
		for gi, calls in ipairs(b.pages) do
			if #calls > 0 then
				npages_labelled = npages_labelled + 1
				if by_page and gi > 1 then emit("\\AutoExamOverviewPageRule") end
			end
			for ci, d in ipairs(calls) do
				nproblems = nproblems + 1
				qno = qno + 1
				for _, sec in ipairs(covered_sections(d.section)) do
					if not sections_seen[sec] then
						sections_seen[sec] = true
						sections[#sections + 1] = sec
					end
				end
				if d.points then total = total + d.points end
				local cells = {}
				if by_page then
					cells[#cells + 1] = (ci == 1) and (ROMAN[npages_labelled] or tostring(npages_labelled)) .. "." or ""
					cells[#cells + 1] = ci .. "."
				elseif numbered then
					cells[#cells + 1] = tostring(qno)
					cells[#cells + 1] = tostring(page)
				end
				cells[#cells + 1] = (d.section ~= "") and d.section or "---"
				cells[#cells + 1] = d.summary
				if any_points then cells[#cells + 1] = d.points and fmt_points(d.points) or "" end
				if any_study then cells[#cells + 1] = d.study end
				emit(table.concat(cells, " & ") .. " \\\\")
			end
			if gi < #b.pages then page = page + 1 end
		end
		if bi < #blocks then page = page + 1 end
		emit("\\AutoExamOverviewBlockEnd")
	end

	table.sort(sections, section_less)
	local note = ""
	if #autoexam_versions > 1 then
		if grain == "pages" then
			note = "Each version of the exam has these pages in a different order; " ..
				"the problems on a page stay together."
		elseif grain == "problems" then
			note = "Each version of the exam has these problems in a different order."
		end
	end
	local points = (any_points and all_points) and fmt_points(total) or ""
	tex.sprint("\\AutoExamOverviewBegin{" .. nproblems .. "}{" .. page ..
		"}{" .. points .. "}{" .. join_sections(sections) .. "}")
	for _, s in ipairs(out) do tex.sprint(s) end
	tex.sprint("\\AutoExamOverviewEnd{" .. note .. "}")
	tex.sprint("\\enddocument")
end

-- Publish the engine's private namespace as the single global `texlib`. Every
-- function and state field defined above lives in this table (not _G), so the
-- bank macros reach them via `texlib.<name>` -- which \pbank@lua arranges by
-- prepending `local _ENV = texlib` to each \directlua chunk.
_G.texlib = _ENV
