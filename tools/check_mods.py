"""Static check for DBM: python tools/check_mods.py   (needs: pip install lupa)

Reports files that do not compile, undefined lowercase globals (typos), .toc entries without a file,
and events or spell IDs a boss mod handles but never registers. Exit code 1 if anything is found.
"""
import collections, glob, os, re, struct, sys
import lupa.lua51 as lupa

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
WOW = set("""bit strsplit strjoin strtrim strconcat strupper strlower strlen strsub strfind strmatch strbyte strchar
strrep strrev gsub gmatch format tinsert tremove tconcat wipe sort foreach foreachi getn max min floor ceil abs mod random
sqrt sin cos tan asin acos atan atan2 deg rad exp log frexp ldexp date time difftime debugstack debuglocals debugprofilestop
geterrorhandler seterrorhandler hooksecurefunc issecurevariable issecure securecall forceinsecure scrub fastrandom
message this getglobal tostringall tContains tDeleteItem""".split())
KNOWN = {  # handled but deliberately not registered
	("Putricide.lua", "70352"), ("Putricide.lua", "70353"), ("Putricide.lua", "74118"), ("Putricide.lua", "74119"),  # debug only
	("Anub'Rekhan.lua", "56090"),  # covered by SPELL_CAST_SUCCESS
	("Thekal.lua", "SPELL_SUMMON"),  # alias of SPELL_CAST_SUCCESS
}
lua = lupa.LuaRuntime(encoding=None)
dump = lua.eval(b"function(s, n) local f, e = loadstring(s, n) if not f then return nil, e end return string.dump(f) end")
builtin = {k.decode() for k in lua.globals()}


def global_access(b):
	"""Yield (is_read, name, line) from Lua 5.1 bytecode."""
	pos, size_t = 12, b[8]

	def u(fmt, n):
		nonlocal pos
		pos += n
		return struct.unpack_from("<" + fmt, b, pos - n)[0]

	def string():
		nonlocal pos
		n = u("Q", 8) if size_t == 8 else u("I", 4)
		pos += n
		return b[pos - n:pos - 1].decode("utf8", "replace")

	def function():
		nonlocal pos
		string()
		pos += 12
		code = [u("I", 4) for _ in range(u("i", 4))]
		consts = []
		for _ in range(u("i", 4)):
			t = u("B", 1)
			consts.append(None if t == 0 else u("B", 1) if t == 1 else u("d", 8) if t == 3 else string())
		for _ in range(u("i", 4)):
			yield from function()
		lines = [u("i", 4) for _ in range(u("i", 4))]
		for _ in range(u("i", 4)):
			string()
			pos += 8
		for _ in range(u("i", 4)):
			string()
		for i, c in enumerate(code):
			if c & 63 in (5, 7):  # GETGLOBAL, SETGLOBAL
				yield c & 63 == 5, consts[c >> 14], lines[i]
	return function()


def strip_comments(s):
	s = re.sub(r"--\[\[.*?\]\]", lambda m: "\n" * m[0].count("\n"), s, flags=re.S)
	return re.sub(r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|--[^\n]*""", lambda m: m[1] or "", s)


def check_registration(path, s):
	reg = collections.defaultdict(set)
	for m in re.finditer(r":Register(?:Events|EventsInCombat|ShortTermEvents)\((.*?)\)\s*\n", s, re.S):
		for e in re.findall(r'"([^"]+)"', m[1]):
			name, *ids = e.split()
			reg[name] |= set(ids) or {"*"}
	funcs = {}
	for m in re.finditer(r"^([ \t]*)function mod:([A-Z_]+)\(.*?^\1end\b", s, re.M | re.S):
		funcs[m[2]] = (m[0], s.count("\n", 0, m.start()) + 1)
	names = {f: {f} for f in funcs}
	for alias, target in re.findall(r"^\s*mod\.([A-Z_]+)\s*=\s*mod\.([A-Z_]+)", s, re.M):
		names.get(target, set()).add(alias)
	for f, (body, line) in funcs.items():
		if not re.match(r"(SPELL|SWING|RANGE|UNIT|CHAT_MSG)_", f) or f == "UNIT_DIED":
			continue
		for n in names[f]:
			if n not in reg and n.replace("_UNFILTERED", "") not in reg:
				yield line, n, "handled but not registered"
		have = set().union(*(reg.get(n, set()) for n in names[f]))
		if f.startswith("SPELL_") and have and "*" not in have:
			ids = set()
			for a, b in re.findall(r"IsSpellID\(([\d,\s]+)\)|spellId\s*==\s*(\d+)", body):
				ids |= set(re.findall(r"\d{4,}", a or b))
			for i in sorted(ids - have):
				yield line, i, "checked in %s but not registered" % f


found = 0
def report(path, line, what, why):
	global found
	if (os.path.basename(path), what) not in KNOWN:
		found += 1
		print("%s:%s: %s %s" % (path.replace("\\", "/"), line, what, why))


reads, sets = [], set()
for path in sorted(glob.glob("DBM-*/**/*.lua", recursive=True)):
	if "Libs" in path.split(os.sep):
		continue
	raw = open(path, "rb").read()
	code = raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw
	chunk = dump(code, b"@" + path.encode())
	if isinstance(chunk, tuple):
		report(path, 0, "syntax error:", chunk[1].decode("utf8", "replace"))
		continue
	for is_read, name, line in global_access(chunk):
		if is_read:
			reads.append((path, line, name))
		else:
			sets.add(name)
	text = strip_comments(code.decode("utf8").replace("\r\n", "\n"))
	if "NewMod(" in text and not path.startswith(("DBM-Core", "DBM-GUI")):
		for line, what, why in check_registration(path, text):
			report(path, line, what, why)
for path, line, name in reads:
	if name[0].islower() and name not in builtin | WOW | sets:
		report(path, line, name, "is an undefined global")
for toc in glob.glob("DBM-*/*.toc"):
	for n, entry in enumerate(open(toc, encoding="utf-8-sig"), 1):
		entry = entry.strip()
		if entry and not entry.startswith("#") and not os.path.exists(os.path.join(os.path.dirname(toc), entry.replace("\\", "/"))):
			report(toc, n, entry, "does not exist")
print("%d problem(s)" % found)
sys.exit(found > 0)
