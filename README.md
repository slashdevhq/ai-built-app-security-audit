<a href="https://slashdev.io/ai-code-security-audit"><img src="assets/banner.jpg" alt="Is your AI-built app safe to launch? 20 checks with fixes, and a free scanner that reads your own code. By Slashdev" width="100%"></a>

# AI-built app security audit: is your app safe to launch?

**You can't know an app is safe just because it works. Before you launch, check that secret keys aren't in the browser, that one customer can't open another customer's data, and that the server checks every admin action and payment.** Those mistakes do the most damage, and you can test for most of them with two accounts of your own.

This is for founders and developers who built an app with Lovable, Bolt, Replit, Cursor, Claude Code or a similar tool. We're not saying those tools are unsafe. Apps built fast tend to miss the same things people miss when they're in a hurry.

**What's inside:** [20 checks with fixes](CHECKLIST.md), a [free scanner](scan.py) for your own code, a [Claude Code skill](skills/ai-app-security-audit/SKILL.md), and a message you can send to a reviewer.

**Last checked: December 19, 2026.**

**On this page:** [10-minute check](#the-10-minute-check) · [What to fix first](#stop-launch-fix-this-week-or-fix-later) · [Run the scanner](#run-the-scanner) · [How well it works](#how-well-does-the-scanner-work) · [Claude Code skill](#use-it-with-claude-code) · [Hire a reviewer](#ask-someone-to-review-your-app) · [Questions](#common-questions)

---

## The 10-minute check

You don't need to read code for this. Use your own app and made-up data.

1. **Make two test accounts,** A and B. Use two different browsers.
2. **Open A's data as B.** As A, create something private, such as a booking or a file. Copy the address from the browser and open it as B. You should not see it.
3. **Try it signed out.** Open the same address in a private window. Do the same with a link to an uploaded file.
4. **Open an admin page as a normal user.** Type the address. A hidden menu item is not a lock.
5. **Look for keys in the browser.** In Chrome, open developer tools, go to Sources, and search all files for `sk_`, `sk-`, `sb_secret_` and `service_role`.
6. **Find your last backup.** Check the date, and whether anyone has ever restored one.

**If step 2, 3, 4 or 5 goes wrong, don't launch yet.** If the app is already live, replace any exposed key first, then fix the access problem.

Passing all six is a good start, not proof that the app is safe.

---

## Stop launch, fix this week, or fix later

<img src="assets/how-it-works.jpg" alt="Four steps before launch. Scan your code with scan.py, test with two users, sort the results into stop launch, fix this week or fix later, then fix one thing and repeat" width="100%">

The numbers link to the full check, with how to test it and a code example.

| | Stop launch | Why |
|---|---|---|
| 1 | [Secret keys in the browser or the code](CHECKLIST.md#1-secret-keys) | Strangers can use your accounts and spend your money |
| 2 | [Database rows anyone can read](CHECKLIST.md#2-database-rows-anyone-can-read) | Customer data may be open to everyone |
| 3 | [No ownership check](CHECKLIST.md#3-ownership) | One customer can open another customer's data |
| 4 | [Admin actions hidden only in the menu](CHECKLIST.md#4-admin-actions) | The address behind the button still works |
| 5 | [Trusting the role or price sent by the browser](CHECKLIST.md#5-trusting-the-browser) | People can change what they pay or who they are |
| 6 | [Webhooks with no signature check](CHECKLIST.md#6-webhooks) | A fake "order paid" message could be believed |
| 7 | [Private files in public storage](CHECKLIST.md#7-open-files) | Anyone with the link can open them |
| 8 | [User text run as SQL or a command](CHECKLIST.md#8-sql-and-commands) | A form field could read or delete your data |
| 9 | [User or AI text shown as HTML](CHECKLIST.md#9-text-shown-as-html) | Someone's script could run in your customers' browsers |
| 10 | [AI tools that act without limits](CHECKLIST.md#10-ai-tools) | Text the AI reads could trigger a refund or a delete |

| | Fix this week | Why |
|---|---|---|
| 11 | [No limits on login or AI](CHECKLIST.md#11-limits-on-login-and-ai) | Password guessing and surprise bills. **Stop launch if your AI works without a login** |
| 12 | [Server fetches any address](CHECKLIST.md#12-fetching-any-address) | It can be pointed at private systems |
| 13 | [Weak passwords, cookies or tokens](CHECKLIST.md#13-passwords-and-sessions) | Accounts are easier to steal. **Stop launch if passwords are stored badly** |
| 14 | [Debug output in public](CHECKLIST.md#14-debug-output) | Errors show strangers how the app is built |
| 15 | [Backups never tested](CHECKLIST.md#15-backups) | One mistake could delete everything |
| 16 | [Any website can use your users' login](CHECKLIST.md#16-other-websites) | Other sites could read their data |
| 17 | [Packages not pinned or checked](CHECKLIST.md#17-packages) | An update can bring in bad code |

| | Fix later | Why |
|---|---|---|
| 18 | [Private data in logs](CHECKLIST.md#18-private-data-in-logs) | Logs get copied and shared |
| 19 | [No browser protections](CHECKLIST.md#19-browser-protections) | A second lock if check 9 fails |
| 20 | [Nobody would notice a problem](CHECKLIST.md#20-noticing-a-problem) | You'd hear it from a customer |

**This is our judgment, not a standard.** If you handle health, payment or children's data, treat more of it as "stop launch" and get a person to review the app.

---

## Run the scanner

You need Python 3.10 or newer. There's nothing to install.

```bash
git clone https://github.com/slashdevhq/ai-built-app-security-audit.git
cd ai-built-app-security-audit
python3 scan.py path/to/your/app
```

Clone it next to your app, not inside it, or the scanner will also report the mistakes in our sample app.

If you used Lovable, Bolt or Replit, get the code onto your computer first. Connect the project to GitHub or download it, if your tool offers that.

**What it does:**

- Reads your code files, and tells you where to look and why.
- Never changes a file, goes online or runs your code.
- Never prints a secret. You get the file, the line and the type of key. It opens `.env` files to read the names, and throws the values away.
- Skips links, other special files, `.claude/skills` and itself, and lists them as "not read".
- Ends with exit code 1 if something needs a look before launch, so you can use it in automated checks.

**Want to see it work first?** Run it on our made-up app, which is unsafe on purpose:

```bash
python3 scan.py sample-app
```

Part of the output:

```text
LOOK BEFORE LAUNCH (24)
  [1] components/ChatBox.tsx:5
      Look at this: NEXT_PUBLIC_OPENAI_API_KEY is copied into the browser. Rename it and use it on the server only
...
Total: 39 to look at (24 look before launch, 13 fix this week, 2 fix later)

A match means look at this, not that anything has gone wrong. No match is not proof of safety.
```

**If a result is fine,** add a short note in the code on that line or the line above, such as `// audit-ok: this list is public`. The scanner then skips it, and tells you how many it skipped. A note with no reason doesn't count.

**Scan the built app too.** Run your build first. The scanner also looks for keys in folders such as `dist` and `.next/static`, which is what your visitors download.

---

## How well does the scanner work?

<img src="assets/scanner-results.jpg" alt="Scanner test on made-up code. Sample app: 36 of 41 planted mistakes caught and 28 of 31 pieces of safe code left alone. Second set, in other frameworks and styles: 17 of 30 caught and 11 of 11 left alone" width="100%">

**It catches common patterns and misses a lot when code is written differently.** We tested it on two sets of made-up code:

| | Sample app | Second set |
|---|---:|---:|
| Planted mistakes caught | **36 of 41** | **17 of 30** |
| Planted mistakes missed | 5 | 13 |
| Safe look-alikes left alone | 28 of 31 | 11 of 11 |
| False alarms | 3 | 0 |

**Trust the second number more.** We wrote the sample app alongside the scanner, so it scores well there. Then we wrote the second set, with the same kinds of mistakes in other frameworks and styles. On the first run it caught 16 of 30. That run showed us one bug, which we fixed, and now it catches 17. We left the other misses in.

A later review found more gaps in the scanner, such as an open delete at an address like `/api/contacts`, and Firebase test mode. We fixed them and added tests. The scores stayed the same, because neither set included those mistakes. That's another reason not to read too much into a score.

We also wrote both sets and the answers, so **this isn't a benchmark and doesn't predict results on your app.**

**What it missed in the sample app:**

| Missed | Why a scanner struggles |
|---|---|
| A database rule that is true for every row | It looks like a real rule |
| A user id that is logged but never compared | The right word is there, but the check isn't |
| An admin role read from a header the visitor controls | There is a role check, but it can be fooled |
| SQL joined together from parts | The risky text is built in steps |
| Web page text placed in an AI's instructions | You have to follow the text across files |

**False alarms:** a public announcements table, a public listing page and a bucket of logos. All three were fine, but only a person could know that.

**In the second set** it also missed ownership checks in Drizzle and FastAPI, a price unpacked from the request first, and an AI tool written in Python. Run `python3 tests/score.py` for the full list.

**It works best on** Next.js, Express, Supabase and Firebase code. It knows less about Python, and very little about PHP, Ruby, Go and mobile apps.

---

## Use it with Claude Code

The [skill](skills/ai-app-security-audit/SKILL.md) runs the scanner, then has Claude read your code for what a scanner can't judge: ownership, roles, database rules, payments and AI tools.

```bash
mkdir -p ~/.claude/skills
cp -R skills/ai-app-security-audit ~/.claude/skills/
cp scan.py CHECKLIST.md ~/.claude/skills/ai-app-security-audit/
```

To use it in one project only, copy the same files to `.claude/skills/ai-app-security-audit/` inside that project. The scanner skips that folder, so it doesn't report on itself.

Open your project in Claude Code and type `/ai-app-security-audit`. It tells Claude to report first, and to change nothing until you ask.

**Telling Claude not to open `.env` is an instruction, not a lock.** The skill asks it not to, and it could still happen. For a stronger limit, add this to `.claude/settings.json` in your project:

```json
{ "permissions": { "deny": ["Read(./.env)", "Read(./.env.*)"] } }
```

That blocks Claude's own file tools, but [a script it runs could still open the file](https://code.claude.com/docs/en/permissions). The safest choice is to keep live keys out of the folder while an AI tool works in it.

**We tried it once on the sample app.** It was one run with one model, Claude Opus 5.5, on December 19, 2026. We removed the answers and the sample app's README first.

| Claude Code skill, one run | Result |
|---|---|
| Planted mistakes found, with the same check and line as our answers | **39 of 41** |
| Found, but filed under another check | 1: the admin role read from a header, as check 5 instead of 4 |
| Merged into the result on the line above | 1: the setting that lets a browser use the AI key |
| The scanner's 3 false alarms | It rejected all three |

**It also found a real mistake in our own "safe" list.** The sample app was meant to escape `<` in a page's structured data, but one missing backslash meant that it did nothing. We fixed the example, and the scanner now looks for that mistake.

**Read this with the same care as the scanner's score.** We wrote the app and the answers, one run isn't an average, and another run could differ. The run also used an earlier version of the instructions. We have since added rules for the two results that didn't match, and we haven't run it again. The findings are in [tests/skill-run.json](tests/skill-run.json), and `python3 tests/score.py` compares them with our answers.

**Claude can miss things and be wrong.** Ask it for the file and line behind each claim. The format follows the [Claude Code skills documentation](https://code.claude.com/docs/en/skills).

**Using another AI tool?** Paste this:

```text
Review this app's code before launch. Don't change anything yet.

List every endpoint, server action, database table, storage bucket and AI
tool. For each one, tell me:
1. Who can call it, and where the server checks that.
2. Whether one customer could read or change another customer's data.
3. Whether a price, role or plan comes from the browser.
4. What outside text reaches an AI prompt, and what the AI can then do.

Give the file and line for every answer. Say "not sure" when you aren't.
Never print a key or password. Sort the results into: stop launch, fix this
week, fix later.
```

---

## Ask someone to review your app

Copy this, fill in the brackets and send it to whoever will do the review:

```text
Subject: Security review before launch

We built [app name] with [tool], and want a security review before launch.

The app
- What it does:
- Who uses it, and the types of user (customer, staff, admin):
- Built with (framework, database, hosting):
- Sensitive data (payments, health, children, ID documents):
- Connected services (payments, email, AI):
- Size: about [number] pages and [number] database tables
- Launch date:

What we need
1. A review of the code, the database rules and the storage settings.
2. Hands-on tests on a test copy, with two customers and one admin.
3. A check that one customer can't reach another customer's data.
4. A review of payments, webhooks and anything our AI can do.
5. A written report: each finding with the file or page, what could
   happen, how serious it is, and how to fix it.
6. A second check after we fix things.

Please tell us
- What is included, and what isn't
- Who does the work, and how much is done by hand
- A sample report with client details removed
- The price, and when you can start and finish
- How you store our code, and when you delete it

How we'll work
- You get read-only access to the code and a test copy with made-up data.
- We'll agree in writing what you may test, and when.
- Please call us the same day if you find something serious.
```

**Don't send** passwords, live keys or a copy of your real database. Never let someone test your live app until the scope and dates are agreed in writing. Your hosting company may have its own rules about testing, so check those too.

---

## Common questions

**I built my app with AI. How do I know it's safe to launch?**
Check it in three ways: run a scanner on the code, try to open one test user's data as another, and have someone read the code for logins, payments and database rules. No single check is enough, and no check proves an app is safe.

**Are apps built with Lovable, Bolt, Replit, Cursor or Claude Code insecure?**
Not because of the tool. We didn't test or compare them. What matters is whether someone checked the access rules, keys and payments, as with any app.

**Is it OK that my Supabase key is in the browser?**
The publishable key, yes. It's [made for that](https://supabase.com/docs/guides/getting-started/api-keys), as long as Row Level Security is on and your policies are right. The secret key or `service_role` key must never be there, because it skips those rules.

**Is my Firebase API key a secret?**
Usually not. Firebase says keys [restricted to Firebase services](https://firebase.google.com/docs/projects/api-keys) don't need to be treated as secrets. Your security rules protect the data. A key that can also call the Gemini API is different, so keep that one on the server.

**What do I do if a secret key was exposed?**
Replace it now, before you fix the code. Then check that service's logs and bills for use you don't recognize. Deleting the key from your code isn't enough, because old versions stay in git and in saved copies of your site.

**Can I ask the same AI to check its own code?**
Yes, and it's worth doing. Start a new session, ask for proof with file and line, and test the important parts yourself. It can miss the same thing twice.

**Is this a penetration test?**
No. In a penetration test, a person tries to break into a running app, with permission. This is a code check and a checklist to do before that.

**Does passing mean we meet SOC 2, HIPAA or PCI rules?**
No. Those cover much more than code. If your app handles patient data, start with our [list of AI vendors that sign a BAA](https://github.com/slashdevhq/hipaa-ai-baa-matrix). This is general information, not legal advice.

**Can I run this on someone else's app?**
Only on code you own or have permission to review. The scanner reads a folder on your computer. It can't scan a website, and that's on purpose.

---

## How we wrote and tested this

- **Sources:** each check links to official pages we opened on December 19, 2026, from Supabase, Firebase, Stripe, Next.js, MDN, OWASP and others. The order and the three groups are our own judgment.
- **Tests:** 41 automated tests cover the scores above, the installed skill, the exit codes, odd files, long lines, and that keys are found but never printed. Run them with `python3 -m unittest discover tests`.
- **Noise:** we ran the scanner on three public open-source starter projects. It read 290 files and listed 16 things to look at. We used that to fix a false alarm, and we didn't check whether the rest are real problems.
- **Fake keys:** every key in this repo is invented and says so.
- **Not tested:** the checklist examples haven't been run together as one app. We ran the database policy, the git commands, the price and address checks and the browser policy on their own, and compared the rest with the official pages. We ran the restore command on a small test database of our own, but we haven't run the Supabase backup and restore against a real project. We also didn't run the npm 12 steps. Try everything on a test copy first. The Claude review was tried once, on our own sample app.

**Found a mistake, a miss or a false alarm?** [Tell us](CONTRIBUTING.md), with made-up code that shows it.

---

## Who makes this

**[Slashdev](https://slashdev.io) is an AI-first software development company.** We review AI-written code before launch, fix what we find, and build and run apps for businesses.

| If you need | Start here |
|---|---|
| A person to review your AI-built app before launch | [AI code security audit](https://slashdev.io/ai-code-security-audit) |
| A penetration test or a cloud security review | [Security services](https://slashdev.io/security-services) |
| To keep each customer's data separate | [Our guide to data isolation](https://slashdev.io/playbooks/multi-tenant-data-isolation-rls-audits-ai-saas) |
| AI that is secure enough for a larger company | [Security for company AI](https://slashdev.io/enterprise-ai/enterprise-ai-security-soc2-vpc-governance) |

Not sure which one fits? **[Book a call](https://slashdev.io/book)**.

---

## License

The guide is under [CC BY 4.0](LICENSE): use it anywhere, with credit and a link to Slashdev. The scanner, tests, sample code, skill and code examples are under the [MIT License](LICENSE-CODE).

Product names are trademarks of their owners. Slashdev is not affiliated with or endorsed by them.
