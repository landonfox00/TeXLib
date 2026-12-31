-- schedule.lua
--
-- Top-level Lua engine for the TeXLib `schedule` document class. Reads
-- per-event directives from the .tex source (lectures, quizzes, exams,
-- holidays, recitations), resolves them against the academic calendar
-- built by calendar.lua, and emits the typeset schedule.
--
-- Module relationships:
--   date.lua      -> low-level Date class (timestamp math, parsing).
--   calendar.lua  -> Cell / CalendarMgr: stores per-day state and layers.
--   schedule.lua  -> THIS FILE: directive parser, event dispatcher,
--                    auto-numbering for lectures/quizzes/exams, and the
--                    render loop that talks back to LaTeX via tex.print.
--
-- Loaded from schedule.cls via \directlua{dofile(...)}. Requires LuaLaTeX.
-- Globals declared here (calendar_mgr, cursor_date, day_capacity_map, ...)
-- persist for the lifetime of one compilation; multi-document builds
-- should re-source these files between runs.

-- GLOBAL STATE
calendar_mgr = nil
cursor_date = nil      
start_date = nil
course_end_date = nil  
sched_year = nil       
day_capacity_map = {}
quiz_idx_map = {}
exam_idx_map = {}   -- weekdays \exam places on when exam-days is set (else empty)
cnt_quiz = 0
cnt_lecture = 0
cnt_exam = 0
-- UTILITIES
function sanitize(str)
	if not str then return "" end
	str = str:gsub("&", "\\&"):gsub("%%", "\\%%"):gsub("%$", "\\$")
	str = str:gsub("#", "\\#"):gsub("_", "\\_")
	return str
end

-- ----------------------------------------------------------------------------
-- .schedmeta text helpers
-- ----------------------------------------------------------------------------
-- The grid stores display strings ("\S 2.1 Tangents", "\textbf{Quiz 3}"); the
-- sidecar has to hand a downstream tool the same entry as plain text, and a slug
-- stable enough to use as an identity key across rebuilds.

function schedmeta_plain(str)
	if not str then return "" end
	local s = tostring(str)
	s = s:gsub("\\\\", " ")            -- line breaks first (before cs stripping)
	s = s:gsub("\\[%a@]+%s*", "")      -- \S, \textbf, \hfill, ...
	s = s:gsub("[{}]", "")
	s = s:gsub("~", " ")               -- \winterbreak's default is "Winter~Break"
	s = s:gsub("%s+", " ")
	return (s:gsub("^%s*(.-)%s*$", "%1"))
end

function schedmeta_slug(str)
	local s = schedmeta_plain(str):lower()
	s = s:gsub("[^%w]+", "-")
	s = s:gsub("^%-+", ""):gsub("%-+$", "")
	if s == "" then s = "item" end
	return s
end

function NewEvent(type_str, name_str, length_val, id_val)
	return {
		type   = type_str,
		name   = name_str,
		length = length_val or 0,
		id     = id_val or 0,
		-- source_line: set by each L_* directive to tex.inputlineno at the
		-- time of the directive call so render_grid can attribute the
		-- typeset row back to the user's .tex source via SyncTeX redirect.
		-- 0 means "no source attribution" (auto-generated events use 0).
		source_line = 0,
	}
end

-- Tag a cell with the source line of a directive that touched it.  Keeps the
-- MINIMUM line across multiple directives so render_grid attributes each row
-- to its earliest contributing directive — the same convention as the bank's
-- per-problem SyncTeX redirect (first \begin{problem} line).
function tag_cell_source(cell, line)
	line = line or tex.inputlineno
	if line <= 0 then return end
	if not cell.source_line or line < cell.source_line then
		cell.source_line = line
	end
end

function parse_csv(str)
	local t = {}
	if not str or str == "" then return t end
	for s in string.gmatch(str, "([^,]+)") do
		s = s:gsub("[{}]", ""):gsub("^%s*(.-)%s*$", "%1")
		table.insert(t, s)
	end
	return t
end

-- ============================================================================
-- HELPER: Key-Value Option Parser (The Refactor Engine)
-- ============================================================================
-- Converts string "noquiz, length=2" -> table { noquiz=true, length=2 }
function parse_keyval(str)
	local opts = {}
	if not str or str == "" then return opts end
	
	for item in string.gmatch(str, "([^,]+)") do
		-- Trim whitespace
		item = item:match("^%s*(.-)%s*$")
		
		-- Check for "key=value"
		local k, v = item:match("^(.-)=(.*)$")
		if k then
			-- Try to convert numbers (e.g. "2.0")
			if tonumber(v) then v = tonumber(v) end
			opts[k] = v
		else
			-- Handle Flags (e.g. "noquiz" becomes true)
			if item ~= "" then opts[item] = true end
		end
	end
	return opts
end

-- NEW: Robust Weekday Parser (Greedy Token Strategy)
function parse_weekdays(str)
	local indices = {}
	if not str or str == "" then return indices end
	
	-- Normalize: Lowercase, remove non-alpha
	local s = str:lower():gsub("[^a-z]", "")
	
	-- Map of abbreviations to indexes
	-- Order matters! Check 2-char tokens before 1-char tokens.
	local map_2 = {
		tu=2, th=4, sa=6, su=7
	}
	local map_1 = {
		m=1, t=2, w=3, r=4, f=5, s=6, u=7
	}
	
	local i = 1
	while i <= #s do
		local found = false
		
		-- Try 2-char match first
		if i < #s then
			local sub = s:sub(i, i+1)
			if map_2[sub] then
				table.insert(indices, map_2[sub])
				i = i + 2
				found = true
			end
		end
		
		-- Fallback to 1-char match
		if not found then
			local char = s:sub(i, i)
			if map_1[char] then
				table.insert(indices, map_1[char])
			end
			i = i + 1
		end
	end
	return indices
end

-- ============================================================================
-- HELPER: Smart Date Parser (Strict & Crash-Proof)
-- ============================================================================
function L_parse_smart_date(str)
	if not str or str == "" then return nil end
	local clean = str:match("^%s*(.-)%s*$")
	local d_obj = nil
	
	-- 1. Check for "M-D" format (e.g. "5-7")
	local m, d = clean:match("^(%d+)%-(%d+)$")
	
	if m and d then
		-- STRICT CHECK: If we don't know the year, we cannot parse "5-7"
		if not sched_year then
			L_warn("Cannot parse date '"..clean.."': Course Year is not initialized.")
			return nil 
		end

		-- Try Hyphens
		local fmt = string.format("%d-%02d-%02d", sched_year, tonumber(m), tonumber(d))
		d_obj = Date.new(fmt)
		
		-- Try Slashes (Fallback for picky Date libraries)
		if not d_obj or not d_obj.time then
			local fmt2 = string.format("%d/%02d/%02d", sched_year, tonumber(m), tonumber(d))
			d_obj = Date.new(fmt2)
		end
	else
		-- 2. Standard YYYY-MM-DD parsing
		d_obj = Date.new(clean)
	end
	
	-- 3. ZOMBIE CHECK: Ensure the object is actually valid
	if d_obj and d_obj.time then
		return d_obj
	else
		-- Return nil instead of a broken object to prevent crashes later
		return nil
	end
end

-- ============================================================================
-- INITIALIZER
-- ============================================================================
function init_scheduler(start_str, end_str, lec_days, rec_days, q_days, cap_str,
                        year_str, exam_days)
	-- 1. Parse Year (Allow fallback ONLY here, at runtime initialization)
	local y_clean = year_str:gsub("%D", "")
	sched_year = tonumber(y_clean) or tonumber(os.date("%Y"))
	Date.year_default = sched_year 

	-- 2. Parse Dates (Now safe to use sched_year)
	start_date = Date.new(start_str)
	course_end_date = L_parse_smart_date(end_str)
	
	-- 3. Global State
	cursor_date = Date.new(start_str)
	calendar_mgr = Calendar.new()

	-- 4. Capacities & Columns
	local cap_list = parse_csv(cap_str)
	local l_list = parse_weekdays(lec_days)
	if #l_list == 0 then
		L_warn("No 'lecture-days' set; defaulting to MTWRF (all weekdays). "
			.. "Set lecture-days in coursemeta.tex (e.g. MWF, TR) to control "
			.. "which weekday columns the grid draws.")
		l_list = parse_weekdays("MTWRF")
	end

	for i, idx in ipairs(l_list) do
		calendar_mgr:register_column_type_by_idx(idx, "Lecture")
		local cap_val = tonumber(cap_list[i]) or tonumber(cap_list[#cap_list]) or 1.0
		day_capacity_map[idx] = cap_val
	end
	
	local r_list = parse_weekdays(rec_days)
	for _, idx in ipairs(r_list) do
		calendar_mgr:register_column_type_by_idx(idx, "Recitation") 
		day_capacity_map[idx] = 0 
	end

	local q_list = parse_weekdays(q_days)
	for _, idx in ipairs(q_list) do
		quiz_idx_map[idx] = true
		if not day_capacity_map[idx] then
			calendar_mgr:register_column_type_by_idx(idx, "Quiz")
			day_capacity_map[idx] = 0
		end
	end

	-- exam-days: where \exam lands when the exam sits outside lecture (a
	-- recitation or lab section).  Registered as a column like the others so the
	-- day is drawn even if nothing else claims it; capacity stays 0 so topics
	-- never flow onto it.
	exam_idx_map = {}
	for _, idx in ipairs(parse_weekdays(exam_days)) do
		exam_idx_map[idx] = true
		if not day_capacity_map[idx] then
			calendar_mgr:register_column_type_by_idx(idx, "Quiz")
			day_capacity_map[idx] = 0
		end
	end
end

-- Next day at or after the cursor whose weekday is in `idx_map`, skipping
-- holidays.  Unlike L_find_next_class this ignores capacity: an exam day is
-- deliberately a zero-capacity column (no topic flows onto it), so the
-- capacity-driven search would never find it.
function L_find_next_day(idx_map, from)
	local start = from or cursor_date
	if not start then return nil end
	local seek = Date.new(start) + 1
	for _ = 0, 365 do
		if idx_map[seek:weekday()] then
			local cell = calendar_mgr.cells[seek:to_key()]
			if not (cell and (cell.flags.holiday or cell.flags.canceled)) then
				return seek
			end
		end
		seek = seek + 1
	end
	return nil
end

-- ============================================================================
-- FINALS WEEK (Safety Checks Added)
-- ============================================================================
function L_finals_week(start_str, final_date_str, time_str, duration_in)
	local src_line = tex.inputlineno

	-- 1. Determine Start
	local ptr
	if start_str and start_str ~= "" then
		ptr = L_parse_smart_date(start_str)
	else
		if not cursor_date then return end
		ptr = Date.new(cursor_date)
	end

	-- CHECK: If parsing failed (ptr is nil), STOP. Don't crash.
	if not ptr then
		L_warn("Skipping Finals Week: Invalid start date or year not set.")
		return
	end

	local final_day = L_parse_smart_date(final_date_str)
	local duration = tonumber(duration_in) or 5

	-- 2. Loop
	local day_count = 1
	local safety = 0

	while day_count <= duration do
		safety = safety + 1; if safety > 20 then break end

		local wd = ptr:weekday()
		if wd <= 5 then
			local cap = L_get_cap(ptr)
			local cell = calendar_mgr:get_cell(ptr, (cap > 0 and cap or 1.0))

			cell.flags.holiday = true
			cell.flags.lecture = false
			cell.flags.quiz = false
			cell.flags.exam = false
			cell.flags.canceled = true

			-- .schedmeta identity: the final is its own kind (a consumer schedules
			-- real work off it); the rest of the week is a named closure.
			cell.holiday_name = "Finals Week"

			if final_day and ptr:to_key() == final_day:to_key() then
				cell.color = "\\SetCell{bg=red!15}"
				cell.final_exam = true
				cell.final_time = time_str
				cell:append("\\textbf{Final Exam}", "top")
				if time_str and time_str ~= "" then
					cell:append("\\textbf{" .. time_str .. "}", "top")
				end
			else
				cell:append("\\textbf{Finals Week}", "top")
				cell:append("\\textbf{Day " .. day_count .. " of " .. duration .. "}", "top")
			end
			tag_cell_source(cell, src_line)
			day_count = day_count + 1
		end
		ptr = ptr + 1
	end
	cursor_date = ptr
end

-- ============================================================================
-- WINTER BREAK AUTO (Safety Checks Added)
-- ============================================================================
function L_winterbreak_auto(name_in)
	local name = (name_in and name_in ~= "") and name_in or "Winter Break"
	
	-- CHECK: Cursor must be valid
	if not cursor_date or not cursor_date.time then return end

	local ptr = Date.new(cursor_date)
	local target_date

	-- Logic: Only use course_end_date if it is VALID
	if course_end_date and course_end_date.time and course_end_date > ptr then
		target_date = Date.new(course_end_date)
	else
		local wd = ptr:weekday() 
		local days_remaining = 7 - wd
		target_date = ptr:add_days(days_remaining)
	end

	L_holiday(ptr:to_key(), target_date:to_key(), name)
end

-- ============================================================================
-- LOGIC HELPERS (Standard)
-- ============================================================================
function L_get_cap(date_obj)
	local wd = date_obj:weekday()
	return day_capacity_map[wd] or 0
end

function L_find_next_class()
	if not cursor_date then return nil end
	local seek = Date.new(cursor_date)
	
	local cap = L_get_cap(seek)
	if cap > 0 then
		local current_cell = calendar_mgr:get_cell(seek, cap)
		if current_cell.capacity_cur <= 0.001 then seek = seek + 1 end
	else
		seek = seek + 1 
	end

	for i=0, 365 do
		local cap = L_get_cap(seek)
		if cap > 0 then
			local cell = calendar_mgr:get_cell(seek, cap)
			if cell:is_available() then return seek end
		end
		seek = seek + 1
	end
	return nil
end

function L_warn(msg) tex.print("\\PackageWarning{schedule}{" .. msg .. "}") end

-- ============================================================================
-- COMMANDS
-- ============================================================================
function L_topic(date_in, name, length_in)
	local len = tonumber(length_in) or 0
	local evt = NewEvent("Lecture", name, len)
	evt.source_line = tex.inputlineno

	if date_in and date_in ~= "" then
		cursor_date = Date.new(date_in)
	end

	if len > 0.01 then
		local rem = len
		local first = true
		local safety = 0
		while rem > 0.01 do
			safety = safety + 1; if safety > 100 then L_warn("Loop: "..name) break end

			local cap = L_get_cap(cursor_date)
			local cell = nil
			if cap > 0 then cell = calendar_mgr:get_cell(cursor_date, cap) end

			if not cell or cell.capacity_cur <= 0.001 then
				local next_d = L_find_next_class()
				if not next_d then L_warn("No space: "..name) break end
				cursor_date = next_d
				cap = L_get_cap(cursor_date)
				cell = calendar_mgr:get_cell(cursor_date, cap)
			end

			local fit = (rem <= cell.capacity_cur) and rem or cell.capacity_cur
			if fit <= 0.001 then cursor_date = cursor_date + 1 else
				local slice = { event_ref = evt, duration = fit, is_cont = not first }
				cell:append(slice, "middle")
				cell.capacity_cur = cell.capacity_cur - fit
				rem = rem - fit
				first = false
				tag_cell_source(cell, evt.source_line)
			end
		end
	else
		local cap = L_get_cap(cursor_date)
		if cap == 0 then cap = 1.0 end
		local cell = calendar_mgr:get_cell(cursor_date, cap)
		cell:append({ event_ref = evt, duration = 0, is_cont = false }, "middle")
		tag_cell_source(cell, evt.source_line)
	end
end

function L_section(d, n, l) L_topic(d, "\\S " .. n, l) end

function L_exam_review(length_in)
	local next_exam_num = cnt_exam + 1
	local name = "Exam " .. next_exam_num .. " Review"

	-- With exam-days set, the exam is not on a lecture day, so "next free slot"
	-- puts the review wherever the unit's content happened to run out -- often
	-- with an idle lecture day between it and the exam. A review is meant to be
	-- the last meeting BEFORE the exam, so anchor it there and let any slack
	-- fall earlier in the unit instead.
	if next(exam_idx_map) then
		-- Order matters: the exam follows the review, so the exam day cannot be
		-- known until we know where the review could earliest go. Find that slot
		-- first, then the exam day after it, then walk BACK to the last free
		-- lecture day before the exam -- which is the meeting the review means.
		local earliest = L_find_next_class()
		local exam_day = earliest and L_find_next_day(exam_idx_map, earliest)
		if earliest and exam_day then
			local seek = exam_day:add_days(-1)
			while seek >= earliest do
				local cap = L_get_cap(seek)
				if cap > 0 and calendar_mgr:get_cell(seek, cap):is_available() then
					L_topic(seek:to_key(), name, length_in)
					return
				end
				seek = seek:add_days(-1)
			end
		end
	end

	L_topic(nil, name, length_in)
end

function L_holiday(date_in, date_end, name)
	if name == "Finals Week" then
		local d_start = L_find_next_class()
		if d_start then
				local d_end = d_start + 4
				L_holiday(d_start:to_key(), d_end:to_key(), "Finals Week")
		end
		return
	end

	if not date_in or date_in == "" then return end
	local src_line = tex.inputlineno
	local ptr = Date.new(date_in)
	local d_end = (date_end and date_end~="") and Date.new(date_end) or ptr

	while ptr <= d_end do
		local cap = L_get_cap(ptr)
		local cell = calendar_mgr:get_cell(ptr, (cap > 0 and cap or 1.0))
		if #cell.layers.middle > 0 then L_warn("Holiday overwrite: " .. ptr:to_key()) end

		-- Explicitly disable flags so Quizzes/Lectures don't spawn here
		cell.flags.holiday = true
		cell.flags.lecture = false
		cell.flags.exam = false
		cell.flags.quiz = false -- Stop auto-quiz

		-- Keep the raw name: the rendered layer text is LaTeX-wrapped, and the
		-- .schedmeta sidecar needs it back as plain text.
		cell.holiday_name = name

		cell:append("\\textbf{" .. sanitize(name) .. "}", "top")
		cell:append("\\textbf{No Classes}", "top")
		cell.color = "\\SetCell{bg=black!10}"
		tag_cell_source(cell, src_line)
		ptr = ptr + 1
	end
end

-- ============================================================================
-- SKIP QUIZ COMMAND (Blocks Auto-Quiz on a specific date)
-- ============================================================================
function L_skip_quiz(date_str)
	if not date_str then return end
	local d = L_parse_smart_date(date_str)
	if not d then return end

	local cap = L_get_cap(d)
	if cap == 0 then cap = 1.0 end
	local cell = calendar_mgr:get_cell(d, cap)

	-- This flag prevents the auto-scheduler from adding a quiz here
	cell.flags.no_auto_quiz = true
	tag_cell_source(cell, tex.inputlineno)
end

-- ============================================================================
-- MANUAL QUIZ COMMAND (Refactored for Key-Values)
-- ============================================================================
-- The next quiz number, or the one forced with id=. Either way the count goes
-- on from it, so no later quiz repeats the number.
function L_take_quiz_number(forced)
	local id = tonumber(forced) or cnt_quiz + 1
	if id > cnt_quiz then cnt_quiz = id end
	return id
end

function L_quiz(options_in)
	-- Parse options (e.g., "date=1-21, id=5")
	local opts = parse_keyval(options_in)
	local id = L_take_quiz_number(opts.id)

	-- Create Event
	local evt = NewEvent("Quiz", "Quiz " .. id, 0, id)
	evt.source_line = tex.inputlineno

	-- Determine Target Date
	local target = cursor_date
	if opts.date then
			target = L_parse_smart_date(opts.date)
	end

	if not target then return end

	-- Get Cell and Apply
	local cap = L_get_cap(target); if cap==0 then cap=1.0 end
	local cell = calendar_mgr:get_cell(target, cap)

	cell.flags.quiz = true
	cell.quiz_id = id           -- stable identity for the .schedmeta sidecar
	cell.color = "\\SetCell{bg=orange!15}"

	-- Append manually
	cell:append({ event_ref = evt, duration = 0 }, "top")
	tag_cell_source(cell, evt.source_line)
end

-- ============================================================================
-- CANCELED QUIZ COMMAND
-- ============================================================================
-- Same options as \quiz. The title stays on the day, struck through, and the
-- quiz keeps its number. The cell gets no quiz color, no quiz flag and no
-- quiz_id: apart from the title it is an ordinary day, and the .schedmeta
-- sidecar must not read it as a live quiz.
--
-- On a quiz-days weekday the canceled quiz stands in for that week's automatic
-- one, and automatic quizzes are numbered in date order while rendering. Its
-- number has to wait for its turn there: taken here, it would come before every
-- automatic quiz earlier in the term. On any other day it is numbered at once,
-- as \quiz is.
function L_quiz_canceled(options_in)
	local opts = parse_keyval(options_in)
	local evt = NewEvent("CanceledQuiz", "Quiz", 0)
	evt.source_line = tex.inputlineno
	evt.forced_id = opts.id

	local target = cursor_date
	if opts.date then target = L_parse_smart_date(opts.date) end

	if not (target and quiz_idx_map[target:weekday()]) then
		L_number_canceled_quiz(evt)
	end
	if not target then return end

	local cap = L_get_cap(target); if cap==0 then cap=1.0 end
	local cell = calendar_mgr:get_cell(target, cap)
	cell:append({ event_ref = evt, duration = 0 }, "top")
	tag_cell_source(cell, evt.source_line)
end

function L_number_canceled_quiz(evt)
	evt.id = L_take_quiz_number(evt.forced_id)
	evt.name = "Quiz " .. evt.id
end

-- ============================================================================
-- EXAM COMMAND (Refactored)
-- ============================================================================
function L_exam(options_in)
	-- 1. Parse Options
	local opts = parse_keyval(options_in)
	
	-- Default length is 1.0 if not specified
	local len = tonumber(opts.length) or 1.0
	
	cnt_exam = cnt_exam + 1
	local evt = NewEvent("Exam", "Exam " .. cnt_exam, len, cnt_exam)
	evt.source_line = tex.inputlineno

	-- 2. Find Date.  With exam-days set the exam jumps to the next such day
	-- (a recitation/lab section); otherwise it takes the next lecture day.
	local target
	if next(exam_idx_map) then
		target = L_find_next_day(exam_idx_map)
	else
		target = L_find_next_class()
	end
	if not target then return end
	cursor_date = target
	
	-- 3. LOGIC: Skip Quizzes for this week
	if opts.noquiz then
		local wd = target:weekday() -- 1=Mon ... 7=Sun
		-- Calculate Monday of this week
		local week_start = target:add_days(-(wd - 1))
		
		-- Scan the whole week (Mon-Sun)
		for i = 0, 6 do
			local d = week_start:add_days(i)
			local d_wd = d:weekday()
			
			-- If this day is marked as a Quiz Day in your metadata
			if quiz_idx_map[d_wd] then
				-- Retrieve/Create the cell to flag it
				local cap = day_capacity_map[d_wd] or 1.0
				if cap == 0 then cap = 1.0 end
				
				local q_cell = calendar_mgr:get_cell(d, cap)
				
				-- Set the "No Auto Quiz" flag
				q_cell.flags.no_auto_quiz = true
			end
		end
	end

	-- 4. Render the Exam
	local cell = calendar_mgr:get_cell(target, day_capacity_map[target:weekday()] or 1.0)
	if #cell.layers.middle > 0 then L_warn("Exam overwrite: " .. target:to_key()) end
	
	cell.flags.exam = true
	cell.capacity_cur = cell.capacity_cur - len
	cell.color = "\\SetCell{bg=red!15}"
	cell:append({ event_ref = evt, duration = len }, "top")
	tag_cell_source(cell, evt.source_line)
end

function L_meta(text, date_in, layer_in, color_in)
	local evt = NewEvent("Meta", text, 0)
	evt.source_line = tex.inputlineno
	local target = cursor_date
	if date_in and date_in ~= "" then target = Date.new(date_in) end
	local cap = L_get_cap(target); if cap==0 then cap=1.0 end
	local cell = calendar_mgr:get_cell(target, cap)
	if color_in and color_in ~= "" then cell.color = "\\SetCell{bg=" .. sanitize(color_in) .. "}" end
	local layer = (layer_in and layer_in~="") and layer_in or "bottom"
	cell:append({ event_ref = evt, duration = 0 }, layer)
	tag_cell_source(cell, evt.source_line)
end

function L_debug_cursor()
	if cursor_date then
		local msg = "DEBUG CURSOR: " .. cursor_date:fmt_display()
		tex.print("\\par\\noindent\\fbox{\\textbf{\\color{red}" .. msg .. "}}")
		print("!!! " .. msg .. " !!!") -- Prints to the console/log
	else
		tex.print("\\textbf{DEBUG: Cursor is nil}")
	end
end

-- ============================================================================
-- RENDER GRID (Crash Proof)
-- ============================================================================
--
-- SyncTeX inverse-search strategy
-- -------------------------------
-- Every L_* directive tags the cells it touches with its tex.inputlineno via
-- tag_cell_source().  Here we build each week's row and take the minimum
-- tagged line across the row's cells as that row's "primary directive" line.
-- We then write the rows, in week order, to <jobname>_schedule_grid.tex and
-- \input that file (one row per line, so grid-file line N == week N), and we
-- emit a sidecar <jobname>.schedmap recording grid_line -> user_source_line.
--
-- Out of the box, SyncTeX therefore attributes the typeset rows to the GRID
-- file (which is what \input'ing it produces).  The Sublime builder closes the
-- loop: texlib_builder.py's _rewrite_synctex_for_schedmap reads the .schedmap
-- after compilation and rewrites <jobname>.synctex.gz, repointing the grid-file
-- records at the user's .tex and remapping each cell's line from grid_line to
-- the recorded source line.  Click a calendar cell in the PDF -> jump to the
-- directive line in the source.  On command-line builds (no rewrite step) the
-- fallback is still usable: clicks land in the grid file at the matching line.
--
-- CRITICAL — this only actually works under the BOX-GRID renderer (box_grid
-- true).  The default xltabular renderer (via longtable) defers real box
-- shipout to its output routine; by then every cell's raw SyncTeX line has
-- collapsed to the grid file's LAST line, which is never a schedmap key, so the
-- rewrite finds nothing to remap and the builder honestly leaves clicks landing
-- in the grid scratch file (see _rewrite_synctex_for_schedmap's writeup).  The
-- box grid instead draws each row as stacked \hbox/\schedcell boxes that ship
-- during ordinary box construction, so SyncTeX records each cell against its
-- OWN grid_line and the schedmap remap takes effect — real per-cell inverse
-- search.  The .schedmap is emitted the same way in both modes; what differs is
-- whether the engine records per-cell lines for the rewrite to consume.
--
-- NB: this path does NOT use texlib_synctex.lua / texlib_synctex_stage; that
-- helper drives the problem-bank classes' \@@input redirect, but the schedule
-- grid is large and static, so the simpler write-file + sidecar-rewrite route
-- is used here instead.
--
-- V1 limitation: assumes all directives live in the main .tex file.  If the
-- user splits the schedule body into a separate \input'd file, source lines
-- still get recorded but they index into the main file, not the included
-- one.  A follow-up could record status.filename per directive and emit a
-- per-file schedmap.
--
-- month_pages: when true, each calendar month is typeset as its own table on
-- its own page (\newpage between months); a week straddling a month boundary
-- is repeated in both months so every month shows complete weeks.  When false
-- (the default) the whole term is one continuous table that breaks across
-- pages wherever it runs out of room.  Toggled from the document via the
-- `month-pages` meta key (see schedule.cls).
--
-- box_grid: when true, render with the box-grid renderer (stacked \hbox rows of
-- \schedcell boxes) instead of xltabular.  Same visual grid, but each cell
-- ships eagerly so SyncTeX inverse search works per-cell (see the SyncTeX
-- writeup above).  Toggled via the `box-grid` meta key.  nil/false -> xltabular.
-- Pull the xcolor spec out of a cell.color string ("\\SetCell{bg=orange!15}" ->
-- "orange!15").  The box-grid renderer needs the bare color name for
-- \schedcell's first argument; empty / unrecognised -> "white" (no fill).
-- NB: cells carry their fill as tabularray's \SetCell{bg=<color>} (see the
-- cell.color assignments above). Matching the pre-tabularray \cellcolor{...}
-- here silently returned "white" for every cell, dropping all box-grid fills.
local function cell_color_name(color_str)
	if not color_str or color_str == "" then return "white" end
	local name = color_str:match("bg=([^,}%s]+)")
	return name or "white"
end

-- ============================================================================
-- .schedmeta SIDECAR
-- ============================================================================
-- <jobname>.schedmeta is this schedule's resolved date math as plain data, for
-- tools that must not re-derive it (sync_calendar.py turns it into Google
-- Calendar events and Tasks).  Written beside the .schedmap, same aux routing.
--
-- Format -- one record per line, TAB-separated key=value pairs:
--     entry<TAB>id=exam-1<TAB>kind=exam<TAB>date=2026-09-25<TAB>title=Exam 1
--
-- Ids are deliberately date-FREE: a topic is keyed by its own slug, an exam or
-- quiz by its number.  Shift the term by a day and every id is unchanged, which
-- is what lets a consumer MOVE an existing event instead of orphaning it and
-- creating a duplicate.  Continuation days of a multi-day topic take a "~N"
-- suffix and carry cont=1.  A \quizcanceled quiz is kind=canceled-quiz, with
-- "(canceled)" in its title: never kind=quiz, which a consumer schedules.

function schedmeta_records()
	if not calendar_mgr or not calendar_mgr.cells then return {} end

	local dated = {}
	for _, cell in pairs(calendar_mgr.cells) do
		if cell.date and cell.date.time then dated[#dated + 1] = cell end
	end
	-- cells is keyed MM-DD and pairs() order is undefined; sort so the sidecar
	-- is chronological (a consumer's diff output reads in term order).
	table.sort(dated, function(a, b) return a.date.time < b.date.time end)

	local recs, used = {}, {}
	local function add(id, kind, cell, title, cont)
		local unique, n = id, 1
		while used[unique] do n = n + 1; unique = id .. "~" .. n end
		used[unique] = true
		local rec = {
			id    = unique,
			kind  = kind,
			date  = os.date("%Y-%m-%d", cell.date.time),
			title = schedmeta_plain(title),
			line  = cell.source_line or 0,
			cont  = cont and true or nil,
		}
		recs[#recs + 1] = rec
		return rec
	end

	local LAYER_ORDER = { "top", "middle", "bottom" }

	for _, cell in ipairs(dated) do
		if cell.final_exam then
			-- Flagged holiday+canceled by L_finals_week (no class that day), but
			-- for a consumer it is the single most schedulable entry of the term.
			local r = add("final", "final", cell, "Final Exam")
			r.time = cell.final_time
		elseif cell.flags.holiday then
			local name = cell.holiday_name or "No Classes"
			add("holiday-" .. schedmeta_slug(name), "holiday", cell, name)
		else
			-- Exams first: they are the anchor most consumer tasks count back
			-- from, so they lead the day's records.
			for _, lname in ipairs(LAYER_ORDER) do
				for _, item in ipairs(cell.layers[lname] or {}) do
					local evt = (type(item) == "table") and item.event_ref or nil
					if evt and evt.type == "Exam" then
						add("exam-" .. (evt.id or 0), "exam", cell, evt.name)
					end
				end
			end

			-- Auto-quizzes are appended during render as bare strings, so the
			-- number comes off the cell (set by both quiz paths), not an event.
			if cell.flags.quiz and cell.quiz_id then
				add("quiz-" .. cell.quiz_id, "quiz", cell, "Quiz " .. cell.quiz_id)
			end

			-- A canceled quiz has a kind of its own, so a consumer that acts on
			-- kind=quiz leaves it alone, and the title says it is canceled for
			-- one that ignores kinds. (id 0: past the last rendered week, so it
			-- was never numbered.)
			for _, item in ipairs(cell.layers.top or {}) do
				local evt = (type(item) == "table") and item.event_ref or nil
				if evt and evt.type == "CanceledQuiz" and evt.id ~= 0 then
					add("canceled-quiz-" .. evt.id, "canceled-quiz", cell,
					    evt.name .. " (canceled)")
				end
			end

			for _, item in ipairs(cell.layers.middle or {}) do
				local evt = (type(item) == "table") and item.event_ref or nil
				if evt and evt.type == "Lecture" then
					local plain  = schedmeta_plain(evt.name)
					local exam_n = plain:match("^Exam%s+(%d+)%s+Review$")
					if exam_n then
						add("review-" .. exam_n, "review", cell, plain, item.is_cont)
					else
						add("topic-" .. schedmeta_slug(plain), "lecture", cell,
						    plain, item.is_cont)
					end
				end
			end
		end
	end
	return recs
end

function write_schedmeta(path)
	local out = io.open(path, "w")
	if not out then return false end
	out:write("# texlib schedule metadata v1\n")
	out:write("# TAB-separated key=value; ids are stable across date shifts\n")
	if sched_year then out:write("year\t" .. sched_year .. "\n") end
	if start_date and start_date.time then
		out:write("term-start\t" .. os.date("%Y-%m-%d", start_date.time) .. "\n")
	end
	if course_end_date and course_end_date.time then
		out:write("term-end\t" .. os.date("%Y-%m-%d", course_end_date.time) .. "\n")
	end
	for _, r in ipairs(schedmeta_records()) do
		local parts = { "entry", "id=" .. r.id, "kind=" .. r.kind,
		                "date=" .. r.date, "title=" .. r.title, "line=" .. r.line }
		if r.time and r.time ~= "" then
			parts[#parts + 1] = "time=" .. schedmeta_plain(r.time)
		end
		if r.cont then parts[#parts + 1] = "cont=1" end
		out:write(table.concat(parts, "\t") .. "\n")
	end
	out:close()
	return true
end

function render_grid(month_pages, box_grid)
	if not start_date or not start_date.time then
		tex.print("\\textbf{ERROR: 'start-date' is missing.}")
		return
	end

	local col_def = "|c||"
	local active_indices = calendar_mgr.active_col_indices
	local day_names = {"MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"}

	-- Header cells carry no \textbf/\centering: row{1} in the table spec below
	-- bolds and centers the whole header row. The \rule strut fixes its height.
	local header = "WEEK \\rule[-0.65em]{0pt}{2em} "
	for _, idx in ipairs(active_indices) do
		header = header .. "& " .. day_names[idx] .. " "
		col_def = col_def .. "X|"
	end

	-- Reusable table boilerplate. One longtblr per page-group (see the group
	-- loop below); rowhead=1 repeats the header row atop each page — the
	-- longtable \endhead equivalent — so month-pages mode and any table that
	-- overflows a page both keep their header. [entry=none, label=none]
	-- suppresses longtblr's default "Table N" caption/counter (and, as a side
	-- effect, lets rowhead build its repeating-head box without a spurious
	-- dim-eval error). hlines draws every horizontal rule; rows valign=t tops
	-- every cell (matching the old p-column body); row{1} bolds and centers the
	-- header.
	local tbl_open = "\\begin{longtblr}[entry=none, label=none]{"
		.. "colspec={" .. col_def .. "}, rowhead=1, "
		.. "hlines={0.4pt,solid}, rowsep=0pt, "
		.. "rows={valign=t}, row{1}={valign=m, halign=c, font=\\bfseries}}"
	-- The header is emitted as the first table row (rowhead=1 marks it as the
	-- repeating head); it ends with the \\ row terminator. The trailing \hline
	-- adds a SECOND rule under the header — so hlines' own rule plus this one
	-- render as a double rule (vertical rules break across the gap), reproducing
	-- the old \hline\noalign{\vskip2pt}\hline header separator.
	local tbl_head = header .. "\\\\ \\hline"
	local tbl_close = "\\end{longtblr}"

	-- Build rows in week order.  Each row is a list of per-cell records
	-- carrying the cell's typeset content and the source line of the
	-- directive that filled it (cell.source_line — set by tag_cell_source).
	-- We then emit one cell PER LINE in the grid file so SyncTeX records each
	-- cell's typeset nodes against its own grid_line; the sidecar .schedmap
	-- maps those grid_lines to the user's directive lines, giving inverse
	-- search per-cell precision rather than the old per-row minimum.
	local rows         = {}   -- ordered array of { week_label, cells = {...}, row_attr }
	local fallback_src = 0    -- last explicit directive line (auto-only weeks inherit)
	local last_src     = 0    -- max directive line seen anywhere — boilerplate fallback target
	local week_num = 1
	local row_ptr = Date.new(start_date)
	local start_wd = row_ptr:weekday()
	row_ptr = row_ptr:add_days(-(start_wd - 1))

	local safety = 0
	local last_seen_month = nil

	while row_ptr and row_ptr.time and row_ptr <= cursor_date do
		safety = safety + 1; if safety > 100 then break end

		local week_label = "\\centering \\raisebox{0.95em}{\\parbox[t][4.75em][c]{1.5em}{\\centering\\textbf{" .. week_num .. "}}}"
		local cells_out  = {}
		local row_source = nil
		-- Months this week touches, in first-seen (calendar) order.  Drives the
		-- month-pages grouping below: a week whose active days span two months
		-- is listed under both, so it appears at the end of one month's page and
		-- repeated at the top of the next.
		local row_month_set = {}
		local row_months     = {}

		for _, day_idx in ipairs(active_indices) do
			local cell_date = row_ptr:add_days(day_idx - 1)
			local cell_month = cell_date:month()
			if not row_month_set[cell_month] then
				row_month_set[cell_month] = true
				row_months[#row_months + 1] = cell_month
			end
			local cap = day_capacity_map[day_idx] or 1.0
			if cap == 0 then cap = 1.0 end

			local cell = calendar_mgr:get_cell(cell_date, cap)

			if quiz_idx_map[day_idx] then
				-- \quizcanceled on this date takes the week's quiz number and its
				-- place, whatever else would have suppressed the automatic quiz.
				local canceled_exists = false
				for _, item in ipairs(cell.layers.top) do
					local evt = type(item) == "table" and item.event_ref
					if evt and evt.type == "CanceledQuiz" then
						canceled_exists = true
						if evt.id == 0 then L_number_canceled_quiz(evt) end
					end
				end

				local is_after_end = false
				if course_end_date and course_end_date.time then
					if cell_date:to_key() > course_end_date:to_key() then is_after_end = true end
				end

				-- Weekly quiz-day auto-quizzes are suppressed on exam days: an exam
				-- and a quiz on the same day is virtually never intended. Only the
				-- automatic quiz is skipped -- a manual \quiz on that date still
				-- renders (L_quiz appends it directly, independent of this pass).
				-- \noquiz and the exam's own noquiz option stay as the explicit
				-- opt-outs for a single day / a whole exam week.
				if not is_after_end and not cell.flags.holiday and not cell.flags.canceled
					and not cell.flags.no_auto_quiz and not cell.flags.exam then
					local manual_exists = canceled_exists
					for _, layer in pairs(cell.layers) do
						for _, item in ipairs(layer) do
							if type(item)=="table" and item.event_ref and item.event_ref.type == "Quiz" then manual_exists = true end
						end
					end
					if not manual_exists then
						cnt_quiz = cnt_quiz + 1
						cell.flags.quiz = true
						cell.quiz_id = cnt_quiz   -- see L_quiz: .schedmeta identity
						cell.color = "\\SetCell{bg=orange!15}"
						cell:append("\\textbf{Quiz " .. cnt_quiz .. "}", "top")
					end
				end
			end

			if cell_date:month() ~= last_seen_month then
				cell.flags.month_start = true
				last_seen_month = cell_date:month()
			end

			local date_display = cell_date:fmt_display()
			if cell.flags.month_start then date_display = "\\fbox{" .. date_display .. "}" end
			local cell_content = "\\textbf{\\scriptsize " .. date_display .. "}"

			if cell.flags.lecture and not cell.flags.holiday then
					cnt_lecture = cnt_lecture + 1
					cell_content = cell_content .. " \\hfill \\textbf{\\scriptsize Lect. " .. cnt_lecture .. "}"
			end

			local body = cell:get_render_text(sanitize)
			if body ~= "" then cell_content = cell_content .. "\\par\\vspace{0.3em}\\centering " .. body end

			local src = (cell.source_line and cell.source_line > 0) and cell.source_line or nil
			table.insert(cells_out, {
				-- xltabular form (default renderer): `& <cellcolor> <content>`.
				text       = "& " .. cell.color .. " " .. cell_content,
				-- box-grid form ingredients: content + bare color name, wrapped
				-- into \schedcell{color}{content} at emit time.
				content    = cell_content,
				color_name = cell_color_name(cell.color),
				source_line = src,
			})

			if src and (not row_source or src < row_source) then row_source = src end
			if src and src > last_src then last_src = src end
		end

		if row_source then fallback_src = row_source end
		local row_attr = row_source or (fallback_src > 0 and fallback_src or nil)

		table.insert(rows, {
			week_label = week_label,   -- xltabular week cell (\raisebox parbox)
			week_num   = week_num,     -- plain number for the box-grid \schedlabel
			cells      = cells_out,
			row_attr   = row_attr,
			month_set  = row_month_set,
			months     = row_months,
		})

		row_ptr = row_ptr + 7
		week_num = week_num + 1
		if week_num > 52 then break end
	end

	-- Emit the grid file: one cell per line, so SyncTeX records each cell's
	-- typeset nodes against its own grid_line.  Per row:
	--   <week_label>
	--   & <cell 1>
	--   & <cell 2>
	--   ...
	--   <row terminator>
	-- longtblr treats inter-cell whitespace (including newlines) as a single
	-- space, so splitting across lines is layout-neutral.
	--
	-- Row terminator: EVERY row ends with a bare `\\`.  longtblr's `hlines`
	-- draws the rule beneath every row (including the table's bottom edge), so
	-- unlike the old xltabular grid the terminator carries no per-row `\hline`.
	-- Resolve the output (aux) directory if `-output-directory=X` was passed
	-- to lualatex (the TeXLib Sublime builder routes EVERYTHING via that flag
	-- with aux_directory="<<temp>>").  Both files we generate below — the
	-- grid file and the .schedmap sidecar — are build artifacts the user
	-- never edits, so writing them to the aux dir instead of CWD keeps the
	-- source directory clean (typically just .tex + .pdf).  Falls back to
	-- CWD for command-line builds with no -output-directory.
	--
	-- For the grid file, `\input{<basename>}` still finds it because
	-- lualatex's input search includes the output dir when -output-directory
	-- is set.  For .schedmap, the Sublime builder's _find_in_dirs probes
	-- both the source and the aux dir.
	-- kpse.var_value raises ("call kpse.set_program_name() first") when kpse is
	-- not initialised — e.g. a standalone `texlua` harness that calls
	-- render_grid directly (test_schedule_synctex.lua). Checking that the
	-- function *exists* isn't enough; pcall it and fall back to the environment.
	local aux_dir
	do
		local ok, val = pcall(function()
			return kpse.var_value("TEXMF_OUTPUT_DIRECTORY")
		end)
		aux_dir = (ok and val)
			or os.getenv("TEXMF_OUTPUT_DIRECTORY")
			or os.getenv("TEXMFOUTPUT")
	end
	if aux_dir == "" then aux_dir = nil end
	local function aux_path(name)
		if aux_dir then return aux_dir .. "/" .. name end
		return name
	end

	local target_file = tex.jobname .. '_schedule_grid.tex'
	local fout = io.open(aux_path(target_file), 'w')
	local map_entries = {}   -- { { grid_line = N, src_line = N }, ... }
	local line_counter = 0
	local function emit(text, src)
		if fout then fout:write(text .. '\n') else tex.print(text) end
		line_counter = line_counter + 1
		if src and src > 0 then
			table.insert(map_entries, { grid_line = line_counter, src_line = src })
		end
	end

	-- Partition the weeks into page-groups.  Default: one group (the whole
	-- term, one continuous table).  month-pages: one group per calendar month
	-- in chronological order, with boundary weeks repeated across the two
	-- months they touch.
	local groups
	if month_pages then
		local order, seen = {}, {}
		for _, row in ipairs(rows) do
			for _, m in ipairs(row.months) do
				if not seen[m] then seen[m] = true; order[#order + 1] = m end
			end
		end
		groups = {}
		for _, m in ipairs(order) do
			local g = {}
			for _, row in ipairs(rows) do
				if row.month_set[m] then g[#g + 1] = row end
			end
			groups[#groups + 1] = g
		end
	else
		groups = { rows }
	end

	if box_grid then
		-- BOX-GRID RENDERER.  Each week is one \hbox of framed \schedcell boxes
		-- placed in the vertical list under \offinterlineskip, so cells ship
		-- eagerly (per-cell SyncTeX) and rows are atomic across page breaks.
		-- Structure per row, one cell PER LINE so SyncTeX records each cell on
		-- its own grid_line (the whole point):
		--     \kern-\fboxrule\hbox{\schedlabel{N}\scheddivider
		--     \schedcell{color}{<cell 1>}\kern-\fboxrule
		--     \schedcell{color}{<cell 2>}\kern-\fboxrule
		--     ...
		--     \schedcell{color}{<cell k>}}
		-- The \kern-\fboxrule between cells overlaps shared vertical borders.
		-- Header/boilerplate carry no source line (nobody inverse-searches them).
		local ncols = #active_indices
		-- The header row mirrors a body row: WEEK cell, \scheddivider, day cells.
		-- `band` is the bare cell sequence: it doubles as the in-flow page-1
		-- header (wrapped in the \hbox below) and, for a continuous grid, as
		-- the material \SchedContHeaderSetup freezes for continuation pages.
		-- The trailing vertical kern reproduces the xltabular header separator
		-- (\hline\noalign{\vskip2pt}\hline): 2pt of white between the header's
		-- bottom border and the first row's top border, with \fboxrule added to
		-- cancel the border-overlap kern every row line leads with.
		local band = "\\schedheadcell{\\schedlabelw}{WEEK}\\scheddivider\\kern-\\fboxrule"
		for ci, idx in ipairs(active_indices) do
			band = band .. "\\schedheadcell{\\schedcellw}{" .. day_names[idx] .. "}"
			if ci < ncols then band = band .. "\\kern-\\fboxrule" end
		end
		local box_header = "\\hbox{" .. band .. "}\\kern\\dimexpr2pt+\\fboxrule\\relax"

		-- Trailing `%` on every line that continues the row \hbox: inside an
		-- \hbox a bare newline is a space, and a space after \kern-\fboxrule (or
		-- after \scheddivider) would reintroduce the inter-cell gap the negative
		-- kern exists to remove.  The `%` swallows the newline so cells abut.
		--
		-- Each page-group is its OWN \begingroup...\endgroup, and \SchedSetCols
		-- (which sets \schedcellw with a local \setlength) is re-emitted inside
		-- every group: the column width must be re-established after each
		-- \endgroup restores it, or later month-pages groups collapse to a stale
		-- width.  \offinterlineskip is likewise group-local.
		-- The \kern18pt reproduces longtblr's above-table skip, so the grid's
		-- first rule lands at the same height as the tabularray renderer's
		-- (measured: 18.1pt on a 100dpi overlay; see the calibration note by
		-- the length definitions in schedule.cls).
		local group_open = "\\begingroup\\offinterlineskip\\SchedSetCols{" .. ncols .. "}\\kern18pt"
		-- Continuous grid (one group): arm the continuation-page header. The
		-- setup line runs OUTSIDE the \begingroup — its \fancyhead hook and
		-- \topskip must survive to the LAST page's shipout, which happens after
		-- \endgroup — so it re-establishes the column widths itself. Rows then
		-- lead with \SchedRowBreak (the reserve sandwich; see schedule.cls)
		-- instead of the bare border-overlap kern, which is what makes the
		-- page capacity match the tabularray renderer's head-reserving splits.
		-- Month-pages groups keep the plain kern: they re-emit a real header
		-- per month page, so neither the reserve nor the artifact band applies.
		local continuous = (#groups == 1)
		if continuous then
			emit("\\SchedSetCols{" .. ncols .. "}\\SchedContHeaderSetup{" .. band .. "}")
		end
		local row_lead = continuous and "\\SchedRowBreak" or "\\kern-\\fboxrule"
		for gi, group in ipairs(groups) do
			if gi > 1 then emit("\\endgroup\\newpage") end
			emit(group_open)
			emit(box_header)
			for _, row in ipairs(group) do
				-- Open the row \hbox with the week label + doubled divider.  The
				-- row lead overlaps this row's top border with the previous
				-- row's bottom border (single shared rule — the vertical twin
				-- of the inter-cell \kern-\fboxrule); in a continuous grid it
				-- also carries the page-break reserve (\SchedRowBreak).
				-- Discardables after the break vanish, so a row opening a page
				-- keeps its full border.  Same line as the \hbox so grid-line
				-- numbering, and with it the .schedmap contract, is unchanged.
				emit(row_lead .. "\\hbox{\\schedlabel{" .. row.week_num .. "}\\scheddivider\\kern-\\fboxrule%",
					row.row_attr)
				local k = #row.cells
				for ci, c in ipairs(row.cells) do
					local sep = (ci < k) and "\\kern-\\fboxrule%" or "}"
					emit("\\schedcell{" .. c.color_name .. "}{" .. c.content .. "}" .. sep,
						c.source_line or row.row_attr)
				end
			end
		end
		emit("\\endgroup")
	else
		-- One table per group; \newpage between groups.  The header row is re-emitted
		-- per group so each month's table carries (and, via rowhead, repeats) it.
		for gi, group in ipairs(groups) do
			if gi > 1 then emit("\\newpage") end
			emit(tbl_open)
			emit(tbl_head)
			for _, row in ipairs(group) do
				emit(row.week_label, row.row_attr)
				for _, c in ipairs(row.cells) do
					emit(c.text, c.source_line or row.row_attr)
				end
				emit("\\\\", row.row_attr)
			end
			emit(tbl_close)
		end
	end

	if fout then
		fout:close()
		tex.print('\\input{' .. target_file .. '}')
	end
	-- If fout was nil, content was already pushed via tex.print above; map
	-- entries are still produced but the rewriter has no grid file to find,
	-- so inverse search falls back to attributing typeset nodes to the
	-- \directlua call site (the old pre-redirect behaviour).

	-- Write the sidecar source-line map.  Format (one entry per cell line):
	--     grid_line|user_source_line
	-- The Sublime builder reads this after compilation and rewrites
	-- synctex.gz so inverse search from the PDF lands in <base>.tex at the
	-- recorded source line.  Without that rewrite step (e.g. command-line
	-- builds), inverse search still works — it just lands in the
	-- _schedule_grid.tex file at the corresponding line, where the user can
	-- see the cell content and identify the directive manually.
	--
	-- Boilerplate fallback: typeset nodes for the page footer (\cfoot from
	-- fancyhdr) and other shipout-time content get attributed by LaTeX to
	-- <base>.tex on the \end{document} line — clicking the table's bottom edge
	-- or the page footer would otherwise land at \end{document}.  Record the
	-- \end{schedule} line so the rewriter can redirect any source-file
	-- record on a later line to the last directive instead.
	local end_sched_line  = tex.inputlineno
	local boilerplate_dst = (last_src > 0) and last_src or end_sched_line
	local map_file = tex.jobname .. '.schedmap'
	local mout = io.open(aux_path(map_file), 'w')
	if mout then
		mout:write('# schedule source map v1\n')
		mout:write('# grid_line|user_source_line\n')
		mout:write('# grid file: ' .. target_file .. '\n')
		mout:write('# job file:  ' .. tex.jobname .. '.tex\n')
		mout:write('# boilerplate-after-line: ' .. end_sched_line .. '\n')
		mout:write('# boilerplate-target-line: ' .. boilerplate_dst .. '\n')
		for _, e in ipairs(map_entries) do
			mout:write(e.grid_line .. '|' .. e.src_line .. '\n')
		end
		mout:close()
	end

	-- Resolved-entry sidecar for downstream schedulers.  Emitted here, after the
	-- render pass, because auto-quizzes are only materialised during rendering.
	write_schedmeta(aux_path(tex.jobname .. '.schedmeta'))
end
