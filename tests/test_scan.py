#!/usr/bin/env python3
"""Tests for scan.py. Run: python3 -m unittest discover tests

Realistic-looking keys are built here at run time, so no key-shaped text is saved in the repo.
"""
import ast
import base64
import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import scan  # noqa: E402
from score import score  # noqa: E402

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
    return data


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
        self.assertEqual(used, {"argparse", "base64", "json", "os", "re", "struct", "sys", "collections", "pathlib"})


if __name__ == "__main__":
    unittest.main()
