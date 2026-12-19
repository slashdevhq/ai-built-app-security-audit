#!/usr/bin/env python3
"""Tests for scan.py. Run: python3 -m unittest discover tests

Realistic-looking keys are built here at run time, so no key-shaped text is saved in the repo.
"""
import ast
import base64
import contextlib
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import scan  # noqa: E402
from score import score, score_skill_run  # noqa: E402

BODY = "a1B2c3D4e5F6g7H8i9J0k1L2m3N4"
KEYS = {
    "Stripe secret key": "sk_" + "live_" + BODY,
    "Stripe webhook secret": "wh" + "sec_" + BODY,
    "Supabase secret key": "sb_" + "secret_" + BODY,
    "Anthropic API key": "sk-" + "ant-api03-" + BODY,
    "OpenAI-style API key": "sk-" + "proj-" + BODY,
    "AWS access key": "AK" + "IA" + "ABCDEFGH12345678",
    "GitHub token": "gh" + "p_" + BODY + "abcdefgh",
    "Slack token": "xo" + "xb-" + BODY,
    "Database address with a password": "postgres" + "://admin:" + BODY + "@db.demo.test/app",
}


def jwt(role):
    def part(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return ".".join([part({"alg": "HS256", "typ": "JWT"}), part({"role": role, "iss": "demo"}), BODY])


@contextlib.contextmanager
def project(files):
    """A temporary folder with the made-up files given."""
    with tempfile.TemporaryDirectory() as temp:
        for name, content in files.items():
            path = Path(temp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content if isinstance(content, bytes) else content.encode())
        yield Path(temp)


def run(files, *options):
    """Run the command line on some files. Returns (exit code, everything printed)."""
    with project(files) as root:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = scan.main([str(root), *options])
        return code, out.getvalue()


def checks(files):
    with project(files) as root:
        return {f.check for f in scan.scan(root)["findings"]}


def git_index(names):
    """A minimal git index (version 2) listing these files."""
    data = b"DIRC" + struct.pack(">II", 2, len(names))
    for name in names:
        entry = bytes(60) + struct.pack(">H", len(name)) + name.encode()
        data += entry + bytes(8 - len(entry) % 8)
    return data + hashlib.sha1(data).digest()


class Scores(unittest.TestCase):
    """The numbers in the README. If the scanner changes, update both."""

    def check(self, name, caught, planted, safe, false_alarms):
        s = score(name)
        self.assertEqual((len(s["caught"]), len(s["planted"])), (caught, planted))
        self.assertEqual((len(s["safe"]), len(s["false_alarms"])), (safe, false_alarms))

    def test_sample_app(self):
        self.check("Sample app", 36, 41, 31, 3)

    def test_second_set(self):
        self.check("Second set", 17, 30, 11, 0)


    def test_saved_skill_run(self):
        matched, missed, extra = score_skill_run()
        self.assertEqual((len(matched), len(missed), len(extra)), (39, 2, 2))


class SkillInstall(unittest.TestCase):
    """Install the skill into a project as the README says, then run the installed copy."""

    def install(self, root, folder):
        target = root / folder
        shutil.copytree(REPO / "skills/ai-app-security-audit", target)
        for name in ("scan.py", "CHECKLIST.md"):
            shutil.copy(REPO / name, target)
        done = subprocess.run([sys.executable, str(target / "scan.py"), str(root), "--json"], capture_output=True, text=True)
        return json.loads(done.stdout)

    def test_installed_scanner_does_not_report_or_count_itself(self):
        for folder in (".claude/skills/ai-app-security-audit", "tools/ai-app-security-audit"):
            with self.subTest(folder=folder), project({}) as root:
                shutil.copytree(REPO / "sample-app", root, dirs_exist_ok=True)
                before = scan.scan(root)
                after = self.install(root, folder)
                self.assertEqual(after["findings"], [f._asdict() for f in before["findings"]])
                self.assertEqual(after["files"], before["files"])
                self.assertEqual(len(after["skipped"]), 1)

    def test_scanner_copied_into_the_app_skips_only_itself(self):
        with project({"src/a.js": "eval(x)"}) as root:
            shutil.copy(REPO / "scan.py", root / "src")
            done = subprocess.run([sys.executable, str(root / "src/scan.py"), str(root), "--json"], capture_output=True, text=True)
        result = json.loads(done.stdout)
        self.assertEqual([f["file"] for f in result["findings"]], ["src/a.js"])
        self.assertEqual(result["skipped"], ["src/scan.py (this scanner)"])


class Secrets(unittest.TestCase):
    def test_each_key_type_is_found_and_never_printed(self):
        for label, key in KEYS.items():
            for options in ([], ["--json"]):
                with self.subTest(label=label, options=options):
                    code, text = run({"a.ts": f"\nconst k = '{key}';"}, *options)
                    self.assertEqual(code, 1)
                    self.assertIn(label, text)
                    self.assertNotIn(key, text)
                    self.assertNotIn(BODY[:8], text)

    def test_private_key_is_found(self):
        code, text = run({"a.py": "K = '''-----BEGIN " + "PRIVATE KEY-----\n" + BODY + "'''"})
        self.assertEqual(code, 1)
        self.assertNotIn(BODY, text)

    def test_service_role_token_is_found_but_anon_is_not(self):
        code, text = run({"a.ts": f"const k = '{jwt('service_role')}'"})
        self.assertEqual(code, 1)
        self.assertNotIn(BODY, text)
        self.assertEqual(run({"a.ts": f"const k = '{jwt('anon')}'"})[0], 0)

    def test_unknown_password_is_reported_without_its_value(self):
        code, text = run({"a.ts": f"const dbPassword = '{BODY}'"})
        self.assertEqual(code, 0)
        self.assertIn("Looks like a password or key", text)
        self.assertNotIn(BODY, text)

    def test_placeholders_are_ignored(self):
        self.assertEqual(checks({"a.ts": "const k = 'sk_" + "live_your_key_goes_here'"}), set())

    def test_key_in_built_files_is_found(self):
        key = KEYS["Stripe secret key"]
        for path in ("dist/app.js", ".next/static/chunks/app.js"):
            self.assertIn("files sent to visitors", run({path: f"x('{key}')"})[1])
        self.assertEqual(run({"node_modules/x/a.js": f"x('{key}')", "a.js": ""})[0], 0)


    def test_several_keys_on_one_line_are_all_counted(self):
        stripe, aws = KEYS["Stripe secret key"], KEYS["AWS access key"]
        with project({"dist/a.js": f"x('{stripe}','{stripe}9','{stripe}','{aws}')"}) as root:
            found = [f.what for f in scan.scan(root)["findings"]]
        self.assertEqual(len(found), 2)
        self.assertTrue(any("Stripe" in w and "2 different keys on this line" in w for w in found))
        self.assertTrue(any("AWS" in w for w in found))


class SettingsFiles(unittest.TestCase):
    def test_settings_file_saved_in_git(self):
        code, text = run({".env": f"API_KEY={BODY}\n", ".git/index": git_index([".env", "src/a.ts"])})
        self.assertEqual(code, 1)
        self.assertIn("saved in git", text)
        self.assertNotIn(BODY, text)
        self.assertEqual(run({".env": f"API_KEY={BODY}\n", ".git/index": git_index(["src/a.ts"])})[0], 0)

    def test_public_name_is_reported_without_its_value(self):
        code, text = run({".env.local": f"A=1\nVITE_STRIPE_SECRET_KEY={BODY}\n"})
        self.assertEqual(code, 1)
        self.assertIn(".env.local:2", text)
        self.assertNotIn(BODY, text)


    def test_parent_repo_is_checked_when_scanning_a_subfolder(self):
        files = {"web/.env": "A=1\n", ".git/index": git_index(["web/.env"])}
        with project(files) as root:
            self.assertEqual([f.file for f in scan.scan(root / "web")["findings"]], [".env"])
        files[".git/index"] = git_index([".env"])  # a different file with the same name
        with project(files) as root:
            self.assertEqual(scan.scan(root / "web")["findings"], [])

    def test_git_file_we_cannot_read_is_reported(self):
        for index in (b"DIRC" + struct.pack(">II", 4, 0), git_index([".env"])[:-1] + b"?", b""):
            with self.subTest(index=index[:12]):
                self.assertIn("couldn't check if .env is saved in git", run({".env": "A=1\n", ".git/index": index})[1])
        self.assertIn("couldn't check", run({".env": "A=1\n", ".git": "gitdir: /somewhere/else"})[1])
        self.assertNotIn("couldn't check", run({".env": "A=1\n"})[1])

    def test_linked_settings_file_is_not_followed(self):
        with project({"outside/real": "VITE_STRIPE_SECRET_KEY=x\n", "app/a.js": ""}) as root:
            os.symlink(root / "outside/real", root / "app/.env")
            os.symlink(root / "outside", root / "app/linked")
            result = scan.scan(root / "app")
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["files"], 1)
        self.assertEqual(result["skipped"], [".env (not a regular file)", "linked (not a regular file)"])

    def test_named_pipe_does_not_hang(self):
        with project({"a.js": ""}) as root:
            os.mkfifo(root / ".env")
            os.mkfifo(root / "b.js")
            done = subprocess.run([sys.executable, str(HERE.parent / "scan.py"), str(root)], capture_output=True, text=True, timeout=10)
        self.assertEqual(done.returncode, 0)
        self.assertIn("Not read: .env (not a regular file), b.js (not a regular file)", done.stdout)

    def test_line_without_equals_is_never_printed(self):
        code, text = run({".env": "VITE_SECRET_" + BODY + "\n"})
        self.assertEqual(code, 0)
        self.assertNotIn(BODY, text)

    def test_real_key_in_example_file(self):
        for name in (".env.example", ".env.production.sample", "env.template"):
            with self.subTest(name=name):
                code, text = run({name: f"STRIPE={KEYS['Stripe secret key']}\n"})
                self.assertEqual(code, 1)
                self.assertNotIn(BODY, text)
        self.assertEqual(run({".env.example": "STRIPE=sk_" + "live_your_key_goes_here\n"})[0], 0)


class Behavior(unittest.TestCase):
    ROUTE = "export async function DELETE(req) {\n  %s\n  await db.note.delete({ where: { name } });\n}"

    def test_commented_code_is_ignored(self):
        self.assertIn(14, checks({"a.py": "DEBUG = True"}))
        self.assertNotIn(14, checks({"a.py": "# DEBUG = True"}))
        self.assertNotIn(8, checks({"a.js": "/* db.query(`select * from a where b = ${c}`) */"}))

    def test_commented_login_check_does_not_count(self):
        path = "app/api/notes/route.ts"
        self.assertIn(4, checks({path: self.ROUTE % "// await requireUser();"}))
        self.assertNotIn(4, checks({path: self.ROUTE % "await requireUser();"}))

    def test_open_addresses_must_match_a_whole_segment(self):
        def flagged(path, method="POST"):
            code = f"export async function {method}(req) {{\n await db.note.create({{ data: {{ a: 1 }} }});\n}}"
            return 4 in checks({path: code})
        for path in ("contact", "newsletter/subscribe", "auth/register", "auth/[...all]"):
            self.assertFalse(flagged(f"app/api/{path}/route.ts"), path)
        for path in ("contacts", "healthcare-records", "contact/export", "db/reset", "auth/users"):
            self.assertTrue(flagged(f"app/api/{path}/route.ts"), path)
        for method in ("DELETE", "PUT", "PATCH"):
            for path in ("contact", "auth/register", "webhooks/settings"):
                code = f"import {{ createHmac }} from 'crypto';\nexport async function {method}(req) {{ await db.note.delete({{}}); }}"
                self.assertIn(4, checks({f"app/api/{path}/route.ts": code}), (method, path))

    def test_open_addresses_in_other_styles(self):
        self.assertNotIn(4, checks({"a.js": "app.post('/api/contact', (q, r) => db.m.create({ a: 1 }))"}))
        self.assertIn(4, checks({"a.js": "app.post('/api/contacts', (q, r) => db.m.create({ a: 1 }))"}))
        self.assertIn(4, checks({"a.js": "app.delete('/api/contact', (q, r) => db.m.delete({ a: 1 }))"}))
        self.assertIn(4, checks({"pages/api/contact.ts": "export default (q) => { if (q.method === 'DELETE') db.m.delete({}) }"}))
        self.assertNotIn(4, checks({"a.ts": "'use server';\nexport async function signUp() { await db.user.create({ a }) }"}))
        self.assertIn(4, checks({"a.ts": "'use server';\nexport async function resetContacts() { await db.user.create({ a }) }"}))
        self.assertIn(4, checks({"a.py": '@app.route("/contact", methods=["DELETE"])\ndef c():\n  db.session.delete(x)'}))

    def test_limited_ai_endpoint_that_writes_still_needs_a_login(self):
        code = "export async function POST() { await ratelimit.limit(ip); await generateText({}); await db.a.delete({}); }"
        self.assertIn(4, checks({"app/api/x/route.ts": code}))

    def test_firebase_test_mode(self):
        rule = "service cloud.firestore { match /a/{b} { allow read, write: if %s; } }"
        for open_rule in ("request.time < timestamp.date(2027, 1, 18)", "true", "isOwner() || request.time < timestamp.date(2027, 1, 18)"):
            self.assertIn(2, checks({"firestore.rules": rule % open_rule}), open_rule)
        for closed in ("request.auth.uid == b && request.time < timestamp.date(2027, 1, 18)", "isOwner()"):
            self.assertNotIn(2, checks({"firestore.rules": rule % closed}), closed)
        self.assertIn(2, checks({"database.rules.json": '{"rules": {".read": "now < 1800000000000"}}'}))
        self.assertNotIn(2, checks({"database.rules.json": '{"rules": {".read": "$uid === auth.uid && now < 18"}}'}))

    def test_sql_in_strings(self):
        for code in ("q(`select a from b where c = ${d}`)", "q('select a from b where c = ' + d)",
                     "q('select a from b' + ' where c = ' + d)", "q(\"delete from b where c = '\" + d + \"'\")"):
            self.assertIn(8, checks({"a.js": code}), code)
        for code in ("q(sql`select a from b where c = ${d}`)", "q('select a from b' + ' where c = $1', [d])", "q(`select a from b`)"):
            self.assertNotIn(8, checks({"a.js": code}), code)

    def test_long_lines_are_not_slow(self):
        pieces = ["'select a from ", "`select a from ", "\"update a set ", "f'select ", "execute('", "run(", "a=", "a" * 40,
                  "postgres://a:", "eyJaaaaaaaaaaaa-", "VITE_OPENAI_", "console.log(", " ", "'a' + ", "cors({ origin: true, ", "fetch(", "app.use(",
                  "allow_origins=['*'], ", "create policy ", "create view a ", "insert into storage.buckets (a) values ",
                  "allow read, ", "allow read: if "]
        for name in ("app/api/x/route.ts", "a.py", "a.sql", "a.rules"):
            for piece in pieces:
                with self.subTest(name=name, piece=piece):
                    start = time.perf_counter()
                    run({name: "export async function GET() {" + piece * (120_000 // len(piece))})
                    self.assertLess(time.perf_counter() - start, 2)

    def test_thousands_of_endpoints_are_not_slow(self):
        for line in ("app.post('/a', f);\n", "app.post('/webhook', f);\n", "app.post('/login', f);\n"):
            with self.subTest(line=line):
                start = time.perf_counter()
                run({"a.js": "const a = 1;\n" * 20_000 + line * 8_000})
                self.assertLess(time.perf_counter() - start, 2)

    def test_login_for_all_routes_counts_only_after_it_is_set(self):
        route, login = "app.post('/a', () => db.a.delete({}));\n", "app.use(requireAuth);\n"
        self.assertIn(4, checks({"a.js": route + login}))
        self.assertNotIn(4, checks({"a.js": login + route}))

    def test_json_escape_that_does_nothing(self):
        line = "<script dangerouslySetInnerHTML={{ __html: JSON.stringify(d).replace(/</g, '%su003c') }} />"
        self.assertIn(9, checks({"a.tsx": line % "\\"}))
        self.assertNotIn(9, checks({"a.tsx": line % "\\\\"}))

    def test_long_settings_and_comments_are_still_read(self):
        headers = ", ".join(f"'X-Demo-Header-{n}'" for n in range(25))
        cors = "app.use(cors({ origin: true, allowedHeaders: [%s], credentials: true }));"
        self.assertIn(16, checks({"a.js": cors % headers}))
        rule = "match /a/{b} { allow read, // " + "why " * 40 + "\n write: if true; }"
        self.assertIn(2, checks({"firestore.rules": rule}))
        split = "<script dangerouslySetInnerHTML={{ __html: JSON.stringify(d)\n  .replace(/</g, '\\u003C') }} />"
        self.assertIn(9, checks({"a.tsx": split}))

    def test_policy_named_only_in_notes_does_not_count(self):
        config = {"next.config.js": "module.exports = {}"}
        self.assertIn(19, checks({**config, "NOTES.md": "Add a Content-Security-Policy"}))
        self.assertNotIn(19, checks({**config, "server.js": "res.setHeader('Content-Security-Policy', p)"}))

    def test_rls_turned_on_in_another_file(self):
        table = {"supabase/1.sql": "create table public.notes (id int);"}
        self.assertIn(2, checks(table))
        self.assertNotIn(2, checks({**table, "supabase/2.sql": "alter table notes enable row level security;"}))

    def test_fixed_list_of_sites_allows_fetch(self):
        code = "export async function GET(req) {\n const u = new URL(req.url).searchParams.get('u');\n %s\n return fetch(u);\n}"
        self.assertIn(12, checks({"app/api/x/route.ts": code % ""}))
        self.assertNotIn(12, checks({"app/api/x/route.ts": code % "if (!ALLOWED.has(u)) return;"}))

    def test_lockfile(self):
        package = {"package.json": '{"dependencies": {"next": "16.0.0"}}'}
        self.assertIn(17, checks(package))
        self.assertNotIn(17, checks({**package, "package-lock.json": "{}"}))

    def test_accepted_finding_needs_a_reason_and_is_counted(self):
        self.assertEqual(run({"a.js": "eval(x) // audit-ok:"})[0], 1)
        code, text = run({"a.js": "// audit-ok: x is a constant\neval(x)"})
        self.assertEqual(code, 0)
        self.assertIn("not shown: 1", text)

    def test_exit_codes(self):
        self.assertEqual(run({"a.js": "const a = 1"})[0], 0)
        self.assertEqual(run({"a.js": "eval(x)"})[0], 1)
        self.assertEqual(run({"photo.png": "x"})[0], 2)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(scan.main(["/no/such/folder"]), 2)

    def test_odd_files_do_not_crash(self):
        files = {"package.json": "{broken", "a.js": b"\xff\xfe\x00`", "b.sql": "create policy", ".git/index": b"DIRC"}
        self.assertEqual(run(files)[0], 0)

    def test_nothing_is_changed(self):
        sample = HERE.parent / "sample-app"
        before = {p: p.read_bytes() for p in sample.rglob("*") if p.is_file()}
        scan.scan(sample)
        self.assertEqual(before, {p: p.read_bytes() for p in sample.rglob("*") if p.is_file()})

    def test_scanner_has_no_network_or_command_modules(self):
        tree = ast.parse((HERE.parent / "scan.py").read_text())
        used = {n.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for n in node.names}
        used |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        self.assertEqual(used, {"argparse", "base64", "bisect", "hashlib", "json", "os", "re", "stat", "struct", "sys", "collections", "pathlib"})


if __name__ == "__main__":
    unittest.main()
