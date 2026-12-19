#!/usr/bin/env python3
"""Pre-launch check for your own app's code. Read-only, offline, no installs.

    python3 scan.py path/to/your/app
    python3 scan.py path/to/your/app --json

It looks for patterns that deserve a human look. It cannot prove an app is safe
or unsafe. Check numbers match CHECKLIST.md. Secret values are never printed.

Exit codes: 0 = nothing in the "stop" group, 1 = look before launch, 2 = could not run.
"""
import argparse
import base64
import bisect
import hashlib
import json
import os
import re
import stat
import struct
import sys
from collections import namedtuple
from pathlib import Path

CHECKS = {
    1: ("stop", "Secret keys in the browser or the code"),
    2: ("stop", "Database rows anyone can read"),
    3: ("stop", "Missing ownership checks"),
    4: ("stop", "Admin and write actions without a server check"),
    5: ("stop", "Trusting roles, prices or fields sent by the browser"),
    6: ("stop", "Webhooks that don't check the signature"),
    7: ("stop", "Files anyone can open"),
    8: ("stop", "User text run as SQL or a command"),
    9: ("stop", "User or AI text shown as HTML"),
    10: ("stop", "AI tools that can act without limits"),
    11: ("week", "No limits on login or AI endpoints"),
    12: ("week", "Server fetches any address it is given"),
    13: ("week", "Weak passwords, cookies or tokens"),
    14: ("week", "Debug output and source code in public"),
    15: ("week", "Backups missing or never tested"),
    16: ("week", "Other websites can use your users' login"),
    17: ("week", "Packages not pinned or not checked"),
    18: ("later", "Private data in the logs"),
    19: ("later", "Missing browser protections"),
    20: ("later", "Nobody would notice a problem"),
}
LEVELS = {"stop": "LOOK BEFORE LAUNCH", "week": "FIX THIS WEEK", "later": "FIX LATER"}
NOT_CHECKED = [
    "15 (backups) and 20 (alerts): these aren't in the code",
    "dashboard settings, git history, live behavior and known package flaws",
    "whether a login or ownership check is correct, only whether one seems to be there",
]

SKIP_DIRS = {"node_modules", ".git", "vendor", "venv", ".venv", "__pycache__", ".turbo",
             "coverage", ".cache", "site-packages", "Pods", ".dart_tool"}
BUILD_DIRS = {"dist", "build", "out", ".next", ".output", ".svelte-kit"}
JS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro"}
OTHER = {".py": "py", ".sql": "sql", ".rules": "rules", ".json": "json", ".html": "html",
         ".php": "php", ".rb": "rb", ".go": "go", ".dart": "dart", ".swift": "swift", ".kt": "kt",
         ".yml": "text", ".yaml": "text", ".toml": "text", ".txt": "text", ".md": "text", ".map": "text"}
LOCKFILES = {"package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb"}
MAX_BYTES = 5_000_000

Finding = namedtuple("Finding", "level check file line what")


class Source:
    """One file. `raw` is the text, `code` is the same text with comments blanked out."""

    def __init__(self, path, rel, kind, raw, bundle=False):
        self.path, self.rel, self.kind, self.raw, self.bundle = path, rel, kind, raw, bundle
        self.code = blank_comments(raw, kind)
        self.found = {}
        self.newlines = [m.start() for m in re.finditer("\n", raw)]

    def has(self, pattern):
        """Does the whole file match? Looks once, then remembers."""
        if pattern not in self.found:
            self.found[pattern] = bool(pattern.search(self.code))
        return self.found[pattern]

    def line(self, pos):
        return bisect.bisect_left(self.newlines, pos) + 1

    def finding(self, check, pos, what, level=None):
        return Finding(level or CHECKS[check][0], check, self.rel, self.line(pos), what)


def blank_comments(text, kind):
    """Replace comments with spaces so old, commented-out code isn't reported."""
    if kind in ("js", "rules", "php", "go", "dart", "swift", "kt"):
        single, block = "//", True
    elif kind in ("py", "rb"):
        single, block = "#", False
    elif kind == "sql":
        single, block = "--", True
    else:
        return text
    out, i, quote = list(text), 0, None
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote or (c == "\n" and quote != "`"):
                quote = None
        elif c in "'\"`" and not (c == "`" and kind != "js"):
            quote = c
        elif text.startswith(single, i) and (i == 0 or text[i - 1] != ":"):
            while i < len(text) and text[i] != "\n":
                out[i] = " "
                i += 1
            continue
        elif block and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = len(text) if end < 0 else end + 2
            for j in range(i, end):
                if text[j] != "\n":
                    out[j] = " "
            i = end
            continue
        i += 1
    return "".join(out)


# ---------- Reading the folder ----------

EXAMPLE = re.compile(r"example|sample|template|dist")


def is_env_file(name):
    return name == ".envrc" or name.endswith(".env") or name.startswith((".env.", "env."))


def is_regular(path):
    """True for an ordinary file. Links, pipes and devices are never opened."""
    try:
        return stat.S_ISREG(path.lstat().st_mode)
    except OSError:
        return False


THIS_FILE = Path(__file__).resolve()


def is_tool_folder(path):
    """Skills are instructions for Claude, not part of the app. This scanner may be installed as one."""
    if path.name == "skills" and path.parent.name == ".claude":
        return True
    return (path / "SKILL.md").is_file() and path.resolve() == THIS_FILE.parent


def read_folder(root):
    sources, skipped, lockfiles, env_files = [], [], set(), []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        rel_folder = Path(folder).relative_to(root)
        skipped += [f"{(rel_folder / d).as_posix()} (not a regular file)" for d in dirs if (Path(folder) / d).is_symlink()]
        tools = [d for d in dirs if is_tool_folder(Path(folder) / d)]
        skipped += [f"{(rel_folder / d).as_posix()} (Claude skills, not your app)" for d in tools]
        dirs[:] = [d for d in dirs if d not in tools]
        parts = rel_folder.parts
        if ".next" in parts:  # only the part that is sent to visitors
            here = parts[parts.index(".next") + 1:]
            if not here:
                dirs[:] = [d for d in dirs if d == "static"]
        bundle_dir = any(p in BUILD_DIRS for p in parts)
        for name in sorted(files):
            path, rel = Path(folder) / name, (rel_folder / name).as_posix()
            if name in LOCKFILES:
                lockfiles.add(rel_folder.as_posix())
                continue
            ext = path.suffix.lower()
            kind = "js" if ext in JS else OTHER.get(ext)
            env_file = is_env_file(name) and not kind
            if not kind and not env_file:
                continue
            if not is_regular(path):
                skipped.append(f"{rel} (not a regular file)")
                continue
            if path.resolve() == THIS_FILE:
                skipped.append(f"{rel} (this scanner)")
                continue
            try:
                if path.stat().st_size > MAX_BYTES:
                    skipped.append(f"{rel} (over 5 MB)")
                    continue
                raw = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                skipped.append(f"{rel} (could not be read)")
                continue
            if env_file and not EXAMPLE.search(name):
                env_files.append((path, rel, raw))
                continue
            sources.append(Source(path, rel, kind or "text", raw, bundle_dir or ".min." in name or ext == ".map"))
    return sources, skipped, lockfiles, env_files


def git_tracked(repo):
    """Names of tracked files, read from git's own index file. Runs no commands.

    Returns None when the index can't be read with certainty.
    """
    index = repo / ".git" / "index"
    if (repo / ".git").is_symlink() or not is_regular(index):
        return None
    try:
        data = index.read_bytes()
        magic, version, count = struct.unpack(">4sII", data[:12])
        if magic != b"DIRC" or version not in (2, 3) or hashlib.sha1(data[:-20]).digest() != data[-20:]:
            return None
        names, pos = set(), 12
        for _ in range(count):
            flags = struct.unpack(">H", data[pos + 60:pos + 62])[0]
            start = pos + 62 + (2 if version == 3 and flags & 0x4000 else 0)
            end = data.index(b"\0", start)
            names.add(data[start:end].decode("utf-8", "replace"))
            pos += (end - pos + 8) // 8 * 8
        return None if data[pos:pos + 4] == b"link" else names  # "link" means part of the list is in another file
    except (OSError, struct.error, ValueError):
        return None


def saved_in_git(path, cache):
    """True, False, or None if we can't tell. Looks for the git folder here and in every parent folder."""
    path = path.resolve()
    for repo in path.parents:
        if (repo / ".git").exists() or (repo / ".git").is_symlink():
            if repo not in cache:
                cache[repo] = git_tracked(repo)
            return None if cache[repo] is None else path.relative_to(repo).as_posix() in cache[repo]
    return False


# ---------- Check 1: secrets ----------

SECRET_TYPES = [
    ("Stripe secret key", r"\b[sr]k_(?:live|test)_\w{10,}"),
    ("Stripe webhook secret", r"\bwhsec_\w{16,}"),
    ("Supabase secret key", r"\bsb_secret_\w{10,}"),
    ("Anthropic API key", r"\bsk-ant-[\w-]{16,}"),
    ("OpenAI-style API key", r"\bsk-(?!ant-)(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}"),
    ("AWS access key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("GitHub token", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,})"),
    ("Slack token", r"\bxox[abpr]-[\w-]{20,}"),
    ("Private key", r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    ("Database address with a password", r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?)://[^\s:/@'\"]{1,200}:[^\s@'\"]{6,300}@(?!localhost|127\.0\.0\.1)[\w.-]+"),
]
PLACEHOLDER = re.compile(r"your[_-]?|x{4,}|\.\.\.|<|\$\{|example|changeme|replace|placeholder|password@", re.I)
PUBLIC_SECRET_NAME = re.compile(
    r"\b(?:NEXT_PUBLIC|VITE|EXPO_PUBLIC|REACT_APP|NUXT_PUBLIC|GATSBY|PUBLIC)_"
    r"(?:\w{0,60}(?:SECRET|SERVICE_ROLE|PRIVATE_KEY|DATABASE_URL)\w{0,60}|(?:\w{1,60}_)?PASSWORD"
    r"|(?:\w{1,60}_)?(?:OPENAI|ANTHROPIC|GEMINI|MISTRAL|GROQ|OPENROUTER|RESEND|SENDGRID|TWILIO)_\w{0,60}(?:KEY|TOKEN))\b")


def find_secrets(src):
    where = " in files sent to visitors" if src.bundle else " in the code"
    for label, pattern in SECRET_TYPES:
        on_line = {}  # line number: (position, the different keys there)
        for m in re.finditer(pattern, src.raw):
            if not PLACEHOLDER.search(m.group()):
                on_line.setdefault(src.line(m.start()), (m.start(), set()))[1].add(m.group())
        for pos, keys in on_line.values():
            several = f" ({len(keys)} different keys on this line)" if len(keys) > 1 else ""
            yield src.finding(1, pos, f"{label}{where}{several}. Move it to the server and replace the key")
    for m in re.finditer(r"\beyJ[\w-]{10,300}\.(eyJ[\w-]{10,})\.[\w-]{10,}", src.raw):
        try:
            body = base64.urlsafe_b64decode(m.group(1) + "=" * (-len(m.group(1)) % 4))
            role = json.loads(body).get("role")
        except (ValueError, AttributeError):
            continue
        if role == "service_role":
            yield src.finding(1, m.start(), "Supabase service_role key. It skips every database rule. Replace it")
    for m in re.finditer(r"['\"]AIza[\w-]{30,}['\"]", src.raw):
        if not re.search(r"authDomain|firebase", src.raw[max(0, m.start() - 300):m.end() + 300]):
            yield src.finding(1, m.start(), "Google API key. Fine for Firebase only. Check it can't call paid APIs", "week")
    for m in re.finditer(r"(?i)\b\w*(?:api_?key|secret|password|auth_?token)['\"]?\s*[:=]\s*['\"]([^'\"\s]{16,})['\"]", src.raw):
        value = m.group(1)
        known = any(re.search(p, value) for _, p in SECRET_TYPES) or re.match(r"AIza|eyJ|pk_|sb_publishable_", value)
        if not src.bundle and not known and not PLACEHOLDER.search(value) and re.search(r"\d", value) and re.search(r"[A-Za-z]", value):
            yield src.finding(1, m.start(), "Looks like a password or key written in the code", "week")
    for m in PUBLIC_SECRET_NAME.finditer(src.code):
        yield src.finding(1, m.start(), f"{m.group()} is copied into the browser. Rename it and use it on the server only")
    for m in re.finditer(r"dangerouslyAllowBrowser\s*:\s*true", src.code):
        yield src.finding(1, m.start(), "AI client runs in the browser, so visitors can see its key")


def find_env_problems(env_files, notes):
    cache = {}
    for path, rel, raw in env_files:
        tracked = saved_in_git(path, cache)
        if tracked:
            yield Finding("stop", 1, rel, 1, "This settings file is saved in git. Remove it and replace every key in it")
        elif tracked is None:
            notes.append(f"couldn't check if {rel} is saved in git. Run: git ls-files")
        for number, line in enumerate(raw.splitlines(), 1):
            name, equals, _ = line.partition("=")  # the value is thrown away here
            name = name.strip().removeprefix("export ").strip()
            if equals and PUBLIC_SECRET_NAME.fullmatch(name):
                yield Finding("stop", 1, rel, number, f"{name} is copied into the browser. Rename it and replace the key")


# ---------- Checks 2, 5 and 7: database and storage rules ----------

def table_name(text):
    return text.replace('"', "").lower().removeprefix("public.")


def find_sql(sources, uses_supabase):
    files = [s for s in sources if s.kind == "sql"]
    protected = {table_name(m.group(1)) for s in files for m in
                 re.finditer(r"(?i)alter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?([\w.\"]+)\s+enable\s+row\s+level\s+security", s.code)}
    for s in files:
        if uses_supabase:
            for m in re.finditer(r"(?i)create\s+table\s+(?:if\s+not\s+exists\s+)?([\w.\"]+)", s.code):
                name = table_name(m.group(1))
                if "." not in name and name not in protected:
                    yield s.finding(2, m.start(), f"Table '{name}' never turns on row level security in these files")
            for m in re.finditer(r"(?i)create\s+(?:or\s+replace\s+)?view\s+([\w.\"]+)([^;]{0,200})", s.code):
                name = table_name(m.group(1))
                if "." not in name and not re.search(r"(?i)security_invoker\s*=\s*(?:true|on)", m.group(2)):
                    yield s.finding(2, m.start(), f"View '{name}' may skip the rules on its tables. Set security_invoker", "week")
        for m in re.finditer(r"(?i)create\s+policy\b[^;]{1,5000};", s.code):
            if re.search(r"(?i)(?:using|with\s+check)\s*\(\s*\(?\s*true\s*\)?\s*\)", m.group()) and not re.search(r"(?i)\bto\s+service_role\b", m.group()):
                yield s.finding(2, m.start(), "Policy allows every row. Fine only if this data is meant to be public")
            if re.search(r"user_metadata|raw_user_meta_data", m.group()):
                yield s.finding(5, m.start(), "Policy trusts user_metadata, which users can edit. Use app_metadata or a table")
        for m in re.finditer(r"(?i)insert\s+into\s+storage\.buckets\s*\(([^)]{0,500})\)\s*values([^;]{1,5000})", s.code):
            columns = [c.strip().lower() for c in m.group(1).split(",")]
            for row in re.finditer(r"\(([^()]*)\)", m.group(2)):
                values = [v.strip().lower() for v in row.group(1).split(",")]
                if dict(zip(columns, values)).get("public") == "true":
                    yield s.finding(7, m.start(2) + row.start(), "Public file bucket. Fine for logos, not for customer files")


OPEN_RULE = "Rule is open to everyone, now or until a date. Fine only if this is meant to be public"


def is_open(rule):
    """True if any 'or' part of a Firebase rule lets everyone in, always or until a date (test mode)."""
    parts = (part.strip(" ()") for part in rule.split("||"))
    return any(re.fullmatch(r"true|(?:request\.time|now)\s*<=?[^&]*", part) for part in parts)


def find_firebase(src):
    if src.kind == "rules":
        for m in re.finditer(r"allow\s+[\w,\s]{1,1000}(?::\s*if\s+([^;]{1,2000}))?;", src.code):
            rule = re.sub(r"\s+", " ", m.group(1) or "true").strip()
            check = 7 if "firebase.storage" in src.code else 2
            if is_open(rule):
                yield src.finding(check, m.start(), OPEN_RULE)
            elif re.fullmatch(r"request\.auth(?:\.uid)? != null", rule):
                yield src.finding(check, m.start(), "Any signed-in user passes this rule. Add an owner check", "week")
    if src.kind == "json" and src.rel.endswith("rules.json"):
        for m in re.finditer(r"\"\.(?:read|write)\"\s*:\s*(?:\"([^\"\n]*)\"|(true\b))", src.code):
            if is_open(m.group(1) or m.group(2) or ""):
                yield src.finding(2, m.start(), OPEN_RULE)


# ---------- Checks 3, 4, 6, 10 and 11: one server endpoint at a time ----------

LOGIN = re.compile(r"(?i)getUser\b|getClaims|getSession|getServerSession|\bauth\(|currentUser|current_user|verifySession"
                   r"|require_?(?:user|auth|login|admin|session)|verifyIdToken|jwt\.verify|login_required|authenticate"
                   r"|with_?(?:auth|user|session|admin|role)|isAuthenticated|Depends\(|session\.user|req\.user|request\.user")
ADMIN = re.compile(r"(?i)\brole|is_?admin|require_?admin|admin_required|permission|hasRole|\.can\(|authorize|is_staff")
OWNER = re.compile(r"(?i)user_?id|owner|author_?id|org_?id|organization|tenant|team_?id|account_?id|workspace|user\.id|\.uid\b|current_user|authorize|\.can\(")
WRITES = re.compile(r"\.(?:insert|upsert|update|delete|create|deleteMany|updateMany|insertOne|updateOne|deleteOne|remove|save)\(|(?i:insert\s+into|delete\s+from|update\s+\w+\s+set)")
BY_ID = re.compile(r"\.eq\(\s*['\"]id['\"]|where:\s*\{\s*id\b|findById|findByPk|(?i:where\s+id\s*=)|\.query\.get\(|get_object_or_404|\.doc\(\s*\w*[iI]d\b")
FROM_REQUEST = re.compile(r"\bparams\b|searchParams|\breq\.(?:query|body)|\bbody\b|request\.(?:args|json|form)|_id\b|\bid\s*:\s*string")
SIGNATURE = re.compile(r"(?i)constructEvent|construct_event|parseEventNotification|parse_event_notification|createHmac|timingSafeEqual|compare_digest|hmac\.new|\bverify\w*\(|\.verify\(|validateRequest|new Webhook\(|validate\w*signature")
LIMIT = re.compile(r"(?i)rate_?-?limit|limiter|throttle|slowapi|quota|too many|\b429\b|arcjet")
AI_CALL = re.compile(r"(?:completions|responses|messages)\.(?:create|stream|parse)\(|\b(?:generateText|streamText|generateObject|streamObject|generateContent)\(")
# Addresses that work without a login on purpose. The last part of the address must match in full.
OPEN_NAMES = (r"(?:log-?(?:in|out)|sign-?(?:in|up|out)|register|contact(?:-us|-form)?|newsletter|(?:un)?subscribe"
              r"|health(?:z|-?check)?|forgot-password|reset-password|password-reset|callback)")
OPEN_ADDRESS = re.compile(rf"(?i)/(?:{OPEN_NAMES}|auth/\[\.\.\.\w+\]|auth/callback/[^/]+)/?$")
OPEN_ACTION = re.compile(r"(?i)(?:log_?(?:in|out)|sign_?(?:in|up|out)|register|(?:send|submit)_?contact|subscribe"
                         r"|(?:forgot|reset)_?password)(?:_?(?:user|form|action|with_?\w+))?$")

ENDPOINTS = {
    "route": re.compile(r"export\s+(?:async\s+)?(?:function|const)\s+(?:GET|POST|PUT|PATCH|DELETE)\b"),
    "page": re.compile(r"export\s+default\b"),
    "action": re.compile(r"export\s+(?:async\s+function|const)\s+\w+"),
    "express": re.compile(r"\b(?:app|router|server|fastify|api)\.(?:get|post|put|patch|delete)\(\s*['\"`][^'\"`]*"),
    "edge": re.compile(r"\b(?:Deno\.)?serve\("),
    "python": re.compile(r"@\w+\.(?:route|get|post|put|patch|delete)\([^\n]*"),
}


def endpoints(src):
    """Yield (position, address, body, open by design) for each server endpoint we recognize."""
    path = "/" + src.rel
    if src.kind == "py":
        style = "python"
    elif src.kind != "js":
        return
    elif re.search(r"/route\.[cm]?[jt]s$", path):
        style = "route"
    elif "/pages/api/" in path:
        style = "page"
    elif re.match(r"\s*['\"]use server['\"]", src.code):
        style = "action"
    elif "/supabase/functions/" in path:
        style = "edge"
    else:
        style = "express"
    found = list(ENDPOINTS[style].finditer(src.code))
    shared = re.search(r"\b(?:app|router)\.use\([^\n]{0,300}?(?i:auth|requireUser|session)", src.code)
    # An endpoint's code runs until the next endpoint or the next app.use(...)
    stops = sorted([m.start() for m in found] + [m.start() for m in re.finditer(r"\b(?:app|router)\.use\(", src.code)])
    for m in found:
        after = bisect.bisect_right(stops, m.start())
        end = stops[after] if after < len(stops) else len(src.code)
        address = m.group() if style in ("express", "python", "action") else path
        body = src.code[m.start():end]
        login_for_all = shared and shared.end() <= m.start()
        yield m.start(), address, ("requireUser\n" if login_for_all else "") + body, open_by_design(style, m.group(), path, body)


def open_by_design(style, header, path, body):
    """Is this a login, contact form or similar? Never for an endpoint that can delete or replace."""
    methods = body if style in ("page", "edge") else header
    if re.search(r"(?i)\b(?:delete|put|patch)\b", methods):
        return False
    if style == "action":
        return bool(OPEN_ACTION.match(header.split()[-1]))
    if style in ("express", "python"):
        quoted = re.search(r"['\"`]([^'\"`]*)", header)
        path = quoted.group(1) if quoted else ""
    path = re.sub(r"(?:/(?:route|index))?\.[cm]?[jt]sx?$", "", path)
    return bool(OPEN_ADDRESS.search(path))


def find_endpoint_problems(src):
    for pos, address, body, is_open_address in endpoints(src):
        changes = re.search(r"(?i)\b(?:delete|put|patch)\b", src.code[pos:pos + 60].split("(")[0])
        is_webhook = re.search(r"(?i)webhook", address) and not changes
        is_admin = re.search(r"(?i)\badmin", address)
        signed_in = LOGIN.search(body)
        open_ai = AI_CALL.search(body) and not LIMIT.search(body)  # reported below as check 11
        if is_webhook:
            if not SIGNATURE.search(body) and not src.has(SIGNATURE):
                yield src.finding(6, pos, "Webhook with no signature check that we can see")
            continue
        if is_admin:
            if not signed_in and not ADMIN.search(body):
                yield src.finding(4, pos, "Admin endpoint with no login or role check that we can see")
            elif not ADMIN.search(body):
                yield src.finding(4, pos, "Admin endpoint checks for a login, but not for an admin role")
        elif WRITES.search(body) and not signed_in and not open_ai and not is_open_address:
            yield src.finding(4, pos, "Endpoint changes data with no login check that we can see")
        if not is_admin and BY_ID.search(body) and FROM_REQUEST.search(body) and not OWNER.search(body):
            yield src.finding(3, pos, "Record opened by id with no owner check that we can see")
        if open_ai:
            if signed_in:
                yield src.finding(11, pos, "AI endpoint with no usage limit that we can see")
            else:
                yield src.finding(11, pos, "AI endpoint with no login or usage limit. Strangers could run up your bill", "stop")
        elif re.search(r"(?i)log-?in|sign-?in|forgot|reset-?password|\botp\b", address) and not src.has(LIMIT):
            yield src.finding(11, pos, "Login endpoint with no limit on attempts that we can see")


RISKY_TOOL = re.compile(r"(?:\b(\w*)\s*:\s*tool\(|\bname\s*:\s*['\"](\w+)['\"](?=[^}]{0,400}(?:input_?[sS]chema|parameters)))")
RISKY_WORD = re.compile(r"(?i)delete|remove|refund|transfer|send|pay|charge|run_?sql|exec|shell|grant|publish")


def find_ai_tools(src):
    if src.kind != "js" or not re.search(r"(?i)openai|anthropic|from ['\"]ai['\"]|@ai-sdk|langchain", src.code):
        return
    tools = list(RISKY_TOOL.finditer(src.code))
    for i, m in enumerate(tools):
        end = tools[i + 1].start() if i + 1 < len(tools) else m.end() + 900
        if RISKY_WORD.search(m.group(1) or m.group(2) or "") and not re.search(r"(?i)approv|confirm", src.code[m.start():end]):
            yield src.finding(10, m.start(), "AI can run this action with no approval step that we can see")


# ---------- Line patterns ----------
# (check, file kinds, pattern, skip if this is in the same statement, message, level)

DB_WRITE = r"\.(?:insert|upsert|update|create|insertOne|save)\("
PATTERNS = [
    (5, "js", DB_WRITE + r"\s*\{?\s*(?:await\s+)?(?:\.\.\.)?(?:req\.body|(?:req|request)\.json\(\)|body)\s*[,)}]", None, "Whole request saved to the database. Pick the allowed fields by name", None),
    (5, "js", r"\bdata\s*:\s*(?:\{\s*\.\.\.)?(?:req\.body|await\s+(?:req|request)\.json\(\)|body)\s*[,})]", None, "Whole request saved to the database. Pick the allowed fields by name", None),
    (5, "js", r"\b(?:unit_amount|amount|price|total)\s*:\s*(?:Number\(|parseInt\()?(?:req\.body|body|input)\.\w+", None, "Price comes from the browser. Look it up on the server", None),
    (5, "js", r"user_metadata\??\.(?:role|is_?admin)\b", None, "Role read from user_metadata, which users can edit", None),
    (7, "js", r"createBucket\([^)]{0,200}public\s*:\s*true", None, "Public file bucket. Fine for logos, not for customer files", None),
    (7, "js", r"ACL\s*:\s*['\"]public-read", None, "File uploaded as public. Fine for logos, not for customer files", None),
    (8, "js", r"(?<![.\w])(?:exec|execSync)\(\s*(?:`[^`]*\$\{|['\"][^'\"\n]*['\"]\s*\+)", None, "Value pasted into a shell command. Use execFile with a list", None),
    (8, "js", r"(?<![.\w])eval\(\s*(?!['\"])|new\s+Function\(", None, "Text run as code", None),
    (8, "py", r"\bf['\"]{1,3}\s*(?i:select\s|insert\s+into|update\s+\w+\s+set|delete\s+from)[^\n]{0,2000}\{", None, "Value pasted into SQL. Send it as a separate parameter", None),
    (8, "py", r"execute\(\s*['\"][^\n]{0,2000}['\"]\s*(?:%|\+|\.format\()", None, "Value pasted into SQL. Send it as a separate parameter", None),
    (8, "py", r"(?:subprocess\.\w+|os\.system|os\.popen)\(\s*f['\"]", None, "Value pasted into a shell command. Pass a list instead", None),
    (8, "py", r"(?<![.\w])(?:eval|exec)\(\s*(?!['\"])", None, "Text run as code", None),
    (9, "js", r"dangerouslySetInnerHTML\s*=\s*\{\{\s*__html\s*:(?!\s*['\"])", r"(?i)sanitiz|purify|JSON\.stringify", "Text shown as raw HTML with no cleaning that we can see", None),
    (9, "js", r"JSON\.stringify\([^;]{0,200}\.replace\(\s*/</g\s*,\s*['\"]\\u003[cC]['\"]", None, "This replaces '<' with '<'. Write '\\\\u003c', with two backslashes", None),
    (9, "js html", r"\.innerHTML\s*\+?=(?!=)(?!\s*['\"][^'\"\n]*['\"]\s*;)", r"(?i)sanitiz|purify|JSON\.stringify", "Text shown as raw HTML with no cleaning that we can see", None),
    (9, "js", r"\bv-html\s*=|\{@html\s|\bset:html\s*=", r"(?i)sanitiz|purify|JSON\.stringify", "Text shown as raw HTML with no cleaning that we can see", None),
    (9, "html", r"\{\{[^}\n]*\|\s*safe\b", None, "Text shown as raw HTML with no cleaning that we can see", None),
    (13, "js", r"localStorage\.setItem\(\s*['\"`][^'\"`]*(?i:token|jwt|session)", None, "Login token in localStorage, where any script on the page can read it", None),
    (13, "js", r"(?:createHash\(\s*['\"](?:md5|sha1|sha256)['\"]\s*\)\.update\([^)\n]*(?i:passw))", None, "Fast hash used for a password. Use Argon2id, scrypt or bcrypt", "stop"),
    (13, "py", r"hashlib\.(?:md5|sha1|sha256)\([^)\n]*(?i:passw)", None, "Fast hash used for a password. Use Argon2id, scrypt or bcrypt", "stop"),
    (13, "js", r"(?:\.cookie|cookies?(?:\(\))?\)?\.set|cookieStore\.set)\(\s*['\"][^'\"]*(?i:session|token|auth)", r"(?i)httpOnly\s*:\s*true", "Login cookie without httpOnly: true", None),
    (14, "py", r"\bDEBUG\s*=\s*True\b|\brun\([^)\n]{0,300}debug\s*=\s*True", None, "Debug mode is on", None),
    (14, "js", r"productionBrowserSourceMaps\s*:\s*true", None, "Your original source code is published to visitors", None),
    (14, "js", r"(?:\.json|\.send|Response\.json|new Response)\([^;\n]{0,120}\.stack\b", None, "Error details are sent to visitors", None),
    (16, "js", r"\bcors\(\s*\{[^}]{0,900}?origin\s*:\s*(?:true|['\"]\*['\"])[^}]{0,900}?credentials\s*:\s*true", None, "Any website can make requests as your signed-in users", None),
    (16, "js", r"(?i:access-control-allow-origin)['\"]\s*[,:]\s*(?:req|request)\.headers|(?i:access-control-allow-origin)['\"]\s*[,:]\s*origin\b", r"(?i)allowed|allowlist", "Any website's address is accepted. Use a fixed list", None),
    (16, "py", r"allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\][^)]{0,500}allow_credentials\s*=\s*True", None, "Any website can make requests as your signed-in users", None),
]


SQL_START = re.compile(r"(?i)(?<![\w$])([`'\"])\s{0,200}(select|insert|update|delete)\s")
SQL_SECOND = {"select": "from", "insert": "into", "update": "set", "delete": "from"}


def find_js_sql(src):
    """Check 8: SQL text with a value pasted in, by ${...} or +. Reads each string once."""
    for m in SQL_START.finditer(src.code):
        quote = m.group(1)
        end = src.code.find(quote, m.end())
        text = src.code[m.end() - 1:end if end >= 0 else len(src.code)]
        second = re.search(rf"(?i)\b{SQL_SECOND[m.group(2).lower()]}\b", text)
        if not second or end < 0 or (quote != "`" and "\n" in text):
            continue
        # Step over more plain strings: 'select ...' + ' where id = ' + id
        after = re.compile(r"(?:\s{0,50}\+\s{0,50}(?:'[^'\n]*'|\"[^\"\n]*\"))*\s{0,50}\+\s{0,50}[\w$(]")
        if (quote == "`" and "${" in text[second.end():]) or after.match(src.code, end + 1):
            yield src.finding(8, m.start(), "Value pasted into SQL. Send it as a separate parameter")


def same_statement(code, m):
    return code[m.start():m.end()] + code[m.end():m.end() + 300].split(";")[0]


def find_patterns(src):
    for check, kinds, pattern, unless, message, level in PATTERNS:
        if src.kind in kinds.split():
            for m in re.finditer(pattern, src.code):
                if not (unless and re.search(unless, same_statement(src.code, m))):
                    yield src.finding(check, m.start(), message, level)
    if src.kind == "js":
        yield from find_js_sql(src)
    if src.kind in ("js", "py"):
        for m in re.finditer(r"\b(?:console\.\w+|logger\.\w+|logging\.\w+|print)\(([^\n]*)", src.code):
            values = re.sub(r"'[^'\n]*'|\"[^\"\n]*\"", "", m.group(1))
            if re.search(r"(?i)\b\w*password\b|\baccess_?token\b|\bsecret\b|\breq\.(?:body|headers)\b|authorization", values):
                yield src.finding(18, m.start(), "Password, token or whole request may be written to the logs")


def find_open_fetch(src):
    """Check 12: an address from the request is fetched by the server."""
    for pos, _, body, _ in endpoints(src):
        if re.search(r"(?i)allowed|allowlist", body):
            continue
        source = r"(?:searchParams\.get\(|req\.(?:query|body)\.|body\.|request\.(?:args|form|json))"
        names = set(re.findall(r"\b(\w+)\s*=\s*[^\n;]{0,300}?" + source, body))
        for m in re.finditer(r"\b(?:fetch|axios(?:\.get)?|requests\.(?:get|post)|urlopen)\(\s*(?:new URL\()?([\w.]+)", body):
            if m.group(1) in names or re.match(r"(?:req\.(?:query|body)|body)\.", m.group(1)):
                offset = m.start() - (len("requireUser\n") if body.startswith("requireUser\n") else 0)
                yield src.finding(12, pos + offset, "Server fetches an address sent by the visitor. Allow only known sites")


# ---------- Checks 17 and 19: the whole project ----------

def find_project_problems(sources, lockfiles):
    for s in sources:
        name = s.rel.rsplit("/", 1)[-1]
        folder = s.rel.rsplit("/", 1)[0] if "/" in s.rel else "."
        if name == "package.json" and not s.bundle:
            try:
                package = json.loads(s.raw)
                deps = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
            except (ValueError, AttributeError, TypeError):
                continue
            parents = {".", folder} | {folder.rsplit("/", i)[0] for i in range(1, folder.count("/") + 1)}
            if deps and not parents & lockfiles:
                yield s.finding(17, 0, "No lockfile, so each install can bring different code")
            for dep, version in deps.items():
                if isinstance(version, str) and re.match(r"(?:latest|\*|x)?$|https?://|git|github:", version):
                    at = re.search(r'"' + re.escape(dep) + r'"\s*:\s*"' + re.escape(version), s.raw)
                    yield s.finding(17, at.start() if at else 0, f"'{dep}' has no fixed version")
        if name == "requirements.txt":
            for m in re.finditer(r"(?m)^([A-Za-z][\w.-]*)(?:\[[^\]]*\])?[ \t]*(?:[><~!][^\n]*)?$", s.raw):
                yield s.finding(17, m.start(), f"'{m.group(1)}' has no fixed version")
    if not any(re.search(r"(?i)content-security-policy(?!-report-only)|helmet\(", s.code)
               for s in sources if not s.rel.endswith((".md", ".txt"))):
        for s in sources:
            if re.search(r"(?:^|/)next\.config\.[cm]?[jt]s$", s.rel):
                yield s.finding(19, 0, "No active Content Security Policy found in the code")


# ---------- Run and report ----------

def drop_accepted(findings, sources):
    """A finding is accepted when its line, or the line above, has 'audit-ok: reason'."""
    lines = {s.rel: s.raw.split("\n") for s in sources}
    kept, accepted = [], 0
    for f in findings:
        near = "\n".join(lines.get(f.file, [])[max(0, f.line - 2):f.line])
        if re.search(r"audit-ok:\s*\w", near):
            accepted += 1
        else:
            kept.append(f)
    return kept, accepted


def scan(root):
    root = Path(root)
    sources, skipped, lockfiles, env_files = read_folder(root)
    uses_supabase = any("/supabase/" in "/" + s.rel or "@supabase/" in s.raw for s in sources if not s.bundle)
    notes = []
    findings = list(find_env_problems(env_files, notes))
    for s in sources:
        findings += find_secrets(s)
        if not s.bundle:
            for rule in (find_firebase, find_endpoint_problems, find_ai_tools, find_patterns, find_open_fetch):
                findings += rule(s)
    own = [s for s in sources if not s.bundle]
    findings += find_sql(own, uses_supabase)
    findings += find_project_problems(own, lockfiles)
    unique = {(f.check, f.file, f.line, f.what): f for f in reversed(findings)}.values()
    kept, accepted = drop_accepted(unique, sources)
    order = list(LEVELS)
    kept.sort(key=lambda f: (order.index(f.level), f.check, f.file, f.line))
    return {"files": len(sources) + len(env_files), "skipped": sorted(skipped), "notes": notes, "accepted": accepted, "findings": kept}


def printable(text):
    return "".join(c if c.isprintable() else "?" for c in text)


def report(result):
    findings = result["findings"]
    print(f"Read {result['files']} files. Nothing was changed or sent anywhere.")
    for level, title in LEVELS.items():
        group = [f for f in findings if f.level == level]
        if group:
            print(f"\n{title} ({len(group)})")
            for f in group:
                print(f"  [{f.check}] {printable(f.file)}:{f.line}\n      Look at this: {printable(f.what)}")
    counts = ", ".join(f"{sum(f.level == k for f in findings)} {v.lower()}" for k, v in LEVELS.items())
    print(f"\nTotal: {len(findings)} to look at ({counts})")
    if result["accepted"]:
        print(f"Accepted with 'audit-ok' notes and not shown: {result['accepted']}")
    if result["skipped"]:
        print(f"Not read: {', '.join(printable(s) for s in result['skipped'])}")
    print("\nA match means look at this, not that anything has gone wrong. No match is not proof of safety.")
    print("Not checked:")
    for item in [printable(n) for n in result["notes"]] + NOT_CHECKED:
        print(f"  - {item}")
    print("The numbers match CHECKLIST.md, which has the fixes: github.com/slashdevhq/ai-built-app-security-audit")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only pre-launch check for your own app's code.")
    parser.add_argument("folder", help="the folder that holds your app")
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    args = parser.parse_args(argv)
    if not Path(args.folder).is_dir():
        print("That folder doesn't exist.", file=sys.stderr)
        return 2
    result = scan(args.folder)
    if not result["files"]:
        print("No code files found in that folder.", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({**result, "findings": [f._asdict() for f in result["findings"]]}, indent=2))
    else:
        report(result)
    return 1 if any(f.level == "stop" for f in result["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
