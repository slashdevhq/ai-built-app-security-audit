# The 20 checks

Work from the top. The order is our view of what can do the most damage in a typical small web app. Yours may differ.

**Test only your own app, with accounts you made.** Two test accounts, A and B, are enough for most of this. Use made-up data.

The code is for Next.js, Supabase and Stripe because they are common. `requireUser()` and `db` stand for your own login helper and database client. "Scanner" says how much [`scan.py`](scan.py) can see.

**Last checked: December 19, 2026.**

| Stop launch | Fix this week | Fix later |
|---|---|---|
| [1. Secret keys](#1-secret-keys) | [11. Limits on login and AI](#11-limits-on-login-and-ai) | [18. Private data in logs](#18-private-data-in-logs) |
| [2. Database rows](#2-database-rows-anyone-can-read) | [12. Fetching any address](#12-fetching-any-address) | [19. Browser protections](#19-browser-protections) |
| [3. Ownership](#3-ownership) | [13. Passwords and sessions](#13-passwords-and-sessions) | [20. Noticing a problem](#20-noticing-a-problem) |
| [4. Admin actions](#4-admin-actions) | [14. Debug output](#14-debug-output) | |
| [5. Trusting the browser](#5-trusting-the-browser) | [15. Backups](#15-backups) | |
| [6. Webhooks](#6-webhooks) | [16. Other websites](#16-other-websites) | |
| [7. Open files](#7-open-files) | [17. Packages](#17-packages) | |
| [8. SQL and commands](#8-sql-and-commands) | | |
| [9. Text shown as HTML](#9-text-shown-as-html) | | |
| [10. AI tools](#10-ai-tools) | | |

---

## Stop launch

### 1. Secret keys

**Why it matters:** anything in the browser can be read by every visitor, so a secret key there lets strangers use your account.

**Check your app:** build it, then search the built files for `sk_`, `sk-`, `sb_secret_` and `service_role`. Look for secret names that start with `NEXT_PUBLIC_` or `VITE_`. Then check that no `.env` file is, or ever was, saved in git:

```bash
git ls-files ':(top,glob)**/.env*'                  # saved now
git log --all --oneline -- ':(top,glob)**/.env*'    # saved at any time
```

A `.env.example` file is fine, as long as it has no real keys in it.

**Fix:** replace the key first, because deleting it from the code doesn't undo the leak. Then read it on the server only.

```ts
// Wrong: copied into the browser
const key = process.env.NEXT_PUBLIC_OPENAI_API_KEY;

// Right: in a server file, called through your own endpoint
import 'server-only';
const key = process.env.OPENAI_API_KEY;
```

**Some keys are meant to be public:** Supabase publishable keys, Stripe `pk_` keys and most Firebase web keys. They are safe only if your database rules are right. Firebase warns that the key's allowed list should not include the Gemini API.

**Scanner:** good at known key formats, including in `.env.example` files. It can tell you if a `.env` file is saved in git now, but it doesn't read git history.

**Sources:** [Next.js](https://nextjs.org/docs/app/guides/environment-variables), [Vite](https://vite.dev/guide/env-and-mode), [Supabase](https://supabase.com/docs/guides/getting-started/api-keys), [Stripe](https://docs.stripe.com/keys-best-practices), [Firebase](https://firebase.google.com/docs/projects/api-keys)

### 2. Database rows anyone can read

**Why it matters:** with Supabase and Firebase the browser talks to the database directly, so the database rules may be the only thing protecting your customers' data.

**Check your app:** in Supabase, confirm every table in an exposed schema has Row Level Security (RLS) on, then read each policy. In Firebase, read your rules and look for `if true`, and for test mode rules such as `if request.time < ...`, which are open to everyone until that date. Then sign in as test account B and confirm you can't see anything that belongs to A. Repeat it signed out.

**Fix:**

```sql
alter table public.bookings enable row level security;

create policy "read own bookings" on public.bookings
  for select to authenticated
  using ((select auth.uid()) = user_id);
```

```text
match /orders/{orderId} {
  allow read: if request.auth != null && resource.data.userId == request.auth.uid;
}
```

**Watch out:** "signed in" isn't the same as "owner". Database views skip RLS by default in Supabase, so set `security_invoker = true` on Postgres 15 and newer.

**Scanner:** sees missing RLS, open policies, and Firebase rules that are open, in test mode or pass any signed-in user. It can't tell whether a custom rule is right, and it can't see changes made in the dashboard.

**Sources:** [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [Firebase insecure rules](https://firebase.google.com/docs/rules/insecure-rules), [Firestore conditions](https://firebase.google.com/docs/firestore/security/rules-conditions)

### 3. Ownership

**Why it matters:** if the server returns whatever record id it is given, one customer can open another customer's data.

**Check your app:** as account A, create a record and note the id in the address. Sign in as B and open that same address. You should get "not found". Try editing and deleting too.

**Fix:** put the owner in the query itself.

```ts
const user = await requireUser();
const booking = await db.booking.findFirst({
  where: { id, userId: user.id },
});
if (!booking) return new Response('Not found', { status: 404 });
```

**Watch out:** long random ids make guessing harder, but they aren't permission. Ids get shared in links and emails. Also, Prisma treats `undefined` in a filter as "not set", so an empty `user.id` would remove the owner check. Make sure `requireUser()` stops when nobody is signed in.

**Scanner:** partly. It flags some lookups by id with no owner in sight. It can't tell whether the check is right, and it misses many styles.

**Sources:** [Prisma on undefined](https://www.prisma.io/docs/orm/prisma-client/special-fields-and-types/null-and-undefined), [OWASP API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/), [OWASP on record ids](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html)

### 4. Admin actions

**Why it matters:** hiding the admin button doesn't close the admin door, because the server address behind it still works.

**Check your app:** list every admin page and action. Sign in as a normal test user and open each address directly. Then try signed out. Check the data requests too, not only the pages.

**Fix:** check the role on the server, inside every action.

```ts
'use server';

export async function removeMember(memberId: string) {
  const user = await requireUser();
  if (user.role !== 'admin') throw new Error('Not allowed');
  await db.member.delete({ where: { id: memberId, teamId: user.teamId } });
}
```

**Watch out:** Next.js says an exported Server Action can be reached with a direct request, even if nothing in your app uses it. Its docs also say not to rely on Proxy (formerly Middleware), layout or page checks alone.

**Scanner:** partly. It flags admin and write endpoints with no visible check. A check that can be fooled looks fine to it.

**Sources:** [Next.js data security](https://nextjs.org/docs/app/guides/data-security), [Next.js production checklist](https://nextjs.org/docs/app/guides/production-checklist), [OWASP API5:2023](https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/)

### 5. Trusting the browser

**Why it matters:** anyone can change what their browser sends, including the price, the plan and their own role.

**Check your app:** find every place that saves a whole request. Find where the checkout price comes from. Find where the user's role is stored, and ask whether the user can edit it.

**Fix:** pick the fields by name, and look up prices on the server.

```ts
const body = await request.json();

// Only these two fields can ever change, and only if they were sent as text
const data: { displayName?: string; city?: string } = {};
if (typeof body.displayName === 'string') data.displayName = body.displayName;
if (typeof body.city === 'string') data.city = body.city;
await db.user.update({ where: { id: user.id }, data });

// The browser sends which plan, never what it costs
const PRICES: Record<string, number> = { basic: 900, pro: 2900 };
if (!Object.hasOwn(PRICES, body.plan)) return new Response('Unknown plan', { status: 400 });
const price = PRICES[body.plan];
```

**Watch out:** check the plan with `Object.hasOwn`, not `if (PRICES[body.plan])`. Every JavaScript object has built-in names such as `constructor`, and those would pass. In Supabase, users can edit their own `user_metadata`, so never keep a role there.

**Scanner:** partly. It sees the common patterns. Rename the variable and it may miss it.

**Sources:** [MDN Object.hasOwn](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/hasOwn), [OWASP mass assignment](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html), [OWASP input validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security)

### 6. Webhooks

**Why it matters:** a webhook is a message from another service, such as "this order is paid", and without a signature check anyone could send one.

**Check your app:** find each webhook endpoint. Confirm it checks the signature before it reads the message. In your test environment, use the service's own test tool to send a message with the wrong signing secret. It should be refused.

**Fix:** for Stripe, use the raw text of the request. Changing it first makes the check fail.

```ts
const payload = await request.text();
const signature = request.headers.get('stripe-signature') ?? '';
let event;
try {
  event = stripe.webhooks.constructEvent(payload, signature, process.env.STRIPE_WEBHOOK_SECRET!);
} catch {
  return new Response('Bad signature', { status: 400 });
}
```

**Watch out:** Stripe can send the same event more than once, so save the event ids you've handled. And don't unlock a purchase just because someone reached the "thank you" page.

**Scanner:** good when the address or file name contains "webhook".

**Sources:** [Stripe webhooks](https://docs.stripe.com/webhooks), [Stripe fulfillment](https://docs.stripe.com/checkout/fulfillment)

### 7. Open files

**Why it matters:** a file in a public bucket opens for anyone with the link, with no login.

**Check your app:** upload a file as account A. Copy its link and open it in a private window, signed out. Then try it as account B. List every storage bucket and write down which ones should be public.

**Fix:** keep customer files in a private bucket, and make a short-lived link after you check the owner.

```ts
const file = await db.file.findFirst({ where: { id, userId: user.id } });
if (!file) return new Response('Not found', { status: 404 });
const { data, error } = await supabase.storage.from('contracts').createSignedUrl(file.path, 60); // 60 seconds
if (error) return new Response('Not available', { status: 500 });
```

**Also check uploads:** limit the size, allow only the file types you need, and choose the stored file name yourself.

**Scanner:** sees buckets made public in code or SQL. It can't see dashboard settings, and it can't tell a logo from a passport.

**Sources:** [Supabase signed links](https://supabase.com/docs/reference/javascript/storage-from-createsignedurl), [Supabase storage access](https://supabase.com/docs/guides/storage/security/access-control), [Firebase insecure rules](https://firebase.google.com/docs/rules/insecure-rules), [OWASP file upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

### 8. SQL and commands

**Why it matters:** if typed text becomes part of a database query or system command, a visitor can change what it does.

**Check your app:** search for `queryRawUnsafe`, `exec(`, `eval(` and `shell=True`. Look for SQL with `${` inside it or a `+` next to it.

**Fix:** send the value separately.

```ts
// Wrong
await db.$queryRawUnsafe(`SELECT title FROM listings WHERE city = '${city}'`);

// Right: Prisma sends the value separately here
await db.$queryRaw`SELECT title FROM listings WHERE city = ${city}`;
```

```python
subprocess.run(["convert", safe_path, "out.png"], check=True)  # a list, and no shell=True
```

**Watch out:** column names and sort orders can't be sent as values. Compare them with a fixed list.

**Scanner:** good when the value is pasted in directly. It misses SQL that is built up in steps.

**Sources:** [Prisma raw queries](https://www.prisma.io/docs/orm/prisma-client/using-raw-sql/raw-queries), [OWASP SQL injection](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html), [OWASP commands](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html), [Python subprocess](https://docs.python.org/3/library/subprocess.html)

### 9. Text shown as HTML

**Why it matters:** text from a user or an AI can carry a script, and if you show it as HTML the script runs in your other users' browsers.

**Check your app:** search for `dangerouslySetInnerHTML`, `innerHTML`, `v-html` and `{@html`. For each one, ask who can write that text. As a harmless test, save `<b>test</b>` in a name or comment. If it shows in bold, your app is treating text as HTML.

**Fix:** show it as plain text. If you need formatting, clean it first.

```tsx
<p>{comment}</p>

<div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(html) }} />
```

**Scanner:** finds most raw HTML. It can't tell whether the text came from you or from a user, so expect false alarms.

**Sources:** [OWASP XSS](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [MDN innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML)

### 10. AI tools

**Why it matters:** an AI can be talked into things by the text it reads, so every tool you give it is a tool a stranger may get to use. This is called prompt injection.

**Check your app:** list what your AI can do, not only say. For each tool, ask: whose permission does it use, what is the worst result, and can it be undone? Note every place it reads outside text, such as web pages, emails and uploads.

**Fix:** enforce the rules in code, not in the prompt. Act as the signed-in user, and ask a person before anything that costs money, sends a message or deletes data.

```ts
async function refundOrder(orderId: string, user: User) {
  const order = await db.order.findFirst({ where: { id: orderId, userId: user.id } });
  if (!order) throw new Error('Order not found');
  return db.refundRequest.create({ data: { orderId, status: 'waiting_for_approval' } });
}
```

**Watch out:** a line like "never reveal private data" in the prompt isn't a security control.

**Scanner:** weak. It flags tools with risky names and no approval step in JavaScript and TypeScript. Review this one by hand.

**Sources:** [OWASP LLM01 prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/), [OWASP LLM06 excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), [OWASP prevention guide](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

---

## Fix this week

### 11. Limits on login and AI

**Why it matters:** with no limit, a script can guess passwords all night or run up your AI bill.

**Check your app:** list the endpoints for login, sign-up, password reset and AI. Ask what stops the same person calling each one 1,000 times. Look for a spending cap or alert in your AI provider's settings.

**Fix:** limit by user for signed-in pages and by network address for login. Also cap the size of each AI request.

```ts
const user = await requireUser();
const { success } = await limiter.limit(user.id);
if (!success) return new Response('Too many requests', { status: 429 });
const input = String(question).slice(0, 2000);
```

**Move this up to "stop launch"** if your AI endpoint works without a login. Supabase Auth has its own rate limits, which you can review in the dashboard.

**Scanner:** partly. It looks for known AI calls and login addresses.

**Sources:** [OWASP API4:2023](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/), [Supabase production checklist](https://supabase.com/docs/guides/deployment/going-into-prod)

### 12. Fetching any address

**Why it matters:** if your server opens any link it is given, someone can point it at private systems that only your server can reach.

**Check your app:** look for link previews, "import from URL", image proxies and webhook testers. Read the code and find the list of allowed sites.

**Fix:** allow only known sites, and don't follow redirects.

```ts
const ALLOWED = new Set(['https://images.example.com']);
if (!URL.canParse(input) || !ALLOWED.has(new URL(input).origin)) {
  return new Response('Not allowed', { status: 400 });
}
const response = await fetch(input, { redirect: 'error' });
```

If you must accept any site, follow the OWASP guide. It's harder than it looks.

**Scanner:** partly. It follows the address one step.

**Sources:** [MDN fetch options](https://developer.mozilla.org/en-US/docs/Web/API/RequestInit), [OWASP SSRF](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)

### 13. Passwords and sessions

**Why it matters:** a weak password store turns one leaked database into many stolen accounts.

**Check your app:** if you use your platform's login, confirm the app doesn't also keep its own passwords. If it does, find how they are stored. In your browser's developer tools, confirm the login cookie is marked HttpOnly and Secure.

**Fix:** use a well-known login service or library. If you must store passwords, OWASP recommends Argon2id. Never use MD5, SHA-1 or plain SHA-256 for them.

```ts
const cookieStore = await cookies(); // from 'next/headers'
cookieStore.set('session', sessionId, {
  httpOnly: true,
  secure: true,
  sameSite: 'lax',
  maxAge: 60 * 60 * 24 * 7, // 7 days, in seconds
});
```

**Scanner:** partly. It flags fast hashes used on passwords, login cookies without `httpOnly` and tokens in `localStorage`. Some login libraries use `localStorage` by design, and it won't see that.

**Sources:** [Next.js cookies](https://nextjs.org/docs/app/api-reference/functions/cookies), [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP sessions](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

### 14. Debug output

**Why it matters:** detailed errors show strangers how your app is built, and some debug screens let them run code.

**Check your app:** on the live version, open a page that doesn't exist and send a form with a wrong value. You should see a plain message, with no file names or code. Check that debug mode is off.

**Fix:** keep the details in your own logs.

```ts
try {
  return Response.json(await loadReport(id));
} catch (error) {
  console.error('report failed', { id, message: (error as Error).message });
  return Response.json({ error: 'Something went wrong' }, { status: 500 });
}
```

**Scanner:** sees `DEBUG = True`, `debug=True`, error traces sent to visitors and public source maps in Next.js. It can't see settings made on your host.

**Sources:** [OWASP error handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html), [Flask](https://flask.palletsprojects.com/en/stable/debugging/), [Django](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/), [Next.js source maps](https://nextjs.org/docs/app/api-reference/config/next-config-js/productionBrowserSourceMaps)

### 15. Backups

**Why it matters:** one bad command, from you or from an AI tool, can delete everything, and a backup you've never restored may not work.

**Check your app:** find your latest backup and its date. Restore it into a separate test project, never over the live one, and count the rows. Ask what happens to uploaded files.

**Fix:** turn on automatic backups, keep one copy with a different provider, and put a restore test in the calendar. Give AI coding tools a test database, not the live one.

**To make your own copy of a Supabase project,** use the commands from Supabase's guide. You need the Supabase CLI, Docker Desktop and `psql`. Click **Connect** in the dashboard to get the connection string. Use the direct one, or the Session pooler one if your network doesn't support IPv6. Replace its password placeholder with your database password. Then put it where you see `[CONNECTION_STRING]`, inside single quotes, so your terminal doesn't change special characters such as `$`.

```bash
supabase db dump --remote=[CONNECTION_STRING] -f roles.sql --role-only
supabase db dump --remote=[CONNECTION_STRING] -f schema.sql
supabase db dump --remote=[CONNECTION_STRING] -f data.sql --use-copy --data-only -x "storage.buckets_vectors" -x "storage.vector_indexes"
```

**You need all three files.** The second command saves the table structure with none of your data. Keep both `-x` parts, because they leave out two Storage tables that Supabase's guide excludes. Without `--remote`, the tool copies the database on your own computer, not the live one.

**Then test it.** Create a new, empty project. If the old one used database webhooks or extra extensions, turn those on first.

**Close the new project's default permissions before you restore.** Supabase warns that restored tables and functions get the new project's defaults, which can allow more than your old project did. Run this in the new project's SQL editor, and again before any later restore into the same project:

```sql
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated;
```

Then restore, using the **new** project's connection string:

```bash
psql \
  --single-transaction \
  --variable ON_ERROR_STOP=1 \
  --file roles.sql \
  --file schema.sql \
  --command 'SET session_replication_role = replica' \
  --file data.sql \
  --dbname [CONNECTION_STRING]
```

If one step fails, nothing is restored, so you never get half a database. The `session_replication_role` line turns triggers off while the data loads. Compare the number of rows. Sign in as a test user, sign up as a new one, and try to open a private record and a private file as the wrong user. Until you've done that, you don't know that you have a backup.

**The encryption key isn't in these files.** If you use Supabase Vault or pgsodium, the backup holds only the encrypted values, and a new project can't read them until you copy the old project's root key across. Get that key before you pause or delete the old project, and store it like a password, away from the backup. Supabase's guide has the steps.

**These need copying separately too:**

- Uploaded files, Edge Functions, API keys, and sign-in and Realtime settings.
- Triggers and access rules you added to Supabase's own `auth` and `storage` areas, such as a trigger that creates a profile at sign-up, or rules on who can open a file. Supabase's guide shows how, under [Schema changes to auth and storage](https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore).
- Passwords of any database logins you created yourself.

**Watch out:** Supabase says its database backups don't include the files in Storage. It backs up Pro, Team and Enterprise projects daily, and tells Free plan users to export their data regularly. Treat the dump like customer data, and the connection string like a password, because it contains one.

**Scanner:** can't check this.

**Sources:** [Supabase CLI: db dump](https://supabase.com/docs/reference/cli/supabase-db-dump), [Supabase backup and restore with the CLI](https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore), [Supabase backups](https://supabase.com/docs/guides/platform/backups), [Firestore backups](https://firebase.google.com/docs/firestore/backups)

### 16. Other websites

**Why it matters:** browsers normally stop other websites from reading your users' data, and a loose CORS setting switches that off.

**Check your app:** search for `Access-Control-Allow-Origin` and `cors(`. A `*` is fine for public data. It isn't fine to accept every site and login cookies together.

**Fix:**

```js
app.use(cors({ origin: ['https://app.example.com'], credentials: true }));
```

**Scanner:** good at the common versions.

**Sources:** [Express cors](https://expressjs.com/en/resources/middleware/cors.html), [MDN CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS), [MDN Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin)

### 17. Packages

**Why it matters:** your app runs other people's code, and without a lockfile each install can bring in something new.

**Check your app:** confirm the lockfile is saved in git. Run `npm audit`. Look up any package you don't recognize before you trust it, and check the spelling of its name.

**Fix:** install exactly what the lockfile says, and turn off install scripts you don't need.

```bash
npm ci --ignore-scripts
npm audit
```

`npm ci` needs a lockfile, and stops if it doesn't match `package.json`.

**If a package needs its install script,** allow that one only. How depends on your npm version, which `npm --version` shows:

- **npm 11 or older:** run `npm rebuild <package>`.
- **npm 12:** it blocks the install scripts of packages unless you approve them. Run `npm approve-scripts --allow-scripts-pending` to see which ones are waiting. Then run `npm approve-scripts <package>`, which saves your choice in `package.json` for the version you have now, and `npm rebuild <package>`. After that, use `npm ci` without `--ignore-scripts`, because that option overrides your approvals.

Then turn on Dependabot alerts if your code is on GitHub. Update the packages with serious findings first.

**Scanner:** sees missing lockfiles and loose versions. It doesn't look up known flaws, because it never goes online.

**Sources:** [npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci/), [npm audit](https://docs.npmjs.com/cli/v11/commands/npm-audit/), [npm rebuild](https://docs.npmjs.com/cli/v11/commands/npm-rebuild/), [npm approve-scripts](https://docs.npmjs.com/cli/v12/commands/npm-approve-scripts/), [OWASP npm security](https://cheatsheetseries.owasp.org/cheatsheets/NPM_Security_Cheat_Sheet.html), [GitHub Dependabot alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependabot-alerts)

---

## Fix later

Later means after the first two groups, not never.

### 18. Private data in logs

**Why it matters:** logs get copied, shared and kept, so a password in a log is a password in many places.

**Check your app:** sign in with a test account, then search your logs for that email, password and token. Check your error tracking tool too.

**Fix:** log the ids you need, not the whole request.

```ts
console.info('booking created', { bookingId: booking.id, userId: user.id });
```

**Scanner:** partly. It sees whole requests and obvious names.

**Source:** [OWASP logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

### 19. Browser protections

**Why it matters:** a Content Security Policy tells the browser which scripts may run, so it can limit the damage if check 9 goes wrong.

**Check your app:** open your live site, then the Network tab in your browser's developer tools. Click the first request and look for `content-security-policy` in the response headers.

**Fix:** start in report-only mode, so you can see what would break.

```js
// next.config.js
module.exports = {
  async headers() {
    return [{
      source: '/(.*)',
      headers: [
        { key: 'Content-Security-Policy-Report-Only', value: "default-src 'self'; object-src 'none'; frame-ancestors 'self'" },
        { key: 'X-Content-Type-Options', value: 'nosniff' },
      ],
    }];
  },
};
```

**Report-only protects nothing yet.** It lists what it would have blocked in the browser's Console tab. To collect those reports from real visitors, add a `report-to` address. Expect a long list at first, because Next.js uses inline scripts. Its guide shows how to allow them with a nonce, a one-time code. When the list is clean, rename the header to `Content-Security-Policy`. That is when it starts to work.

**Scanner:** tells you if it finds no active policy in a Next.js project. A report-only one doesn't count. Your host may add one.

**Sources:** [MDN report-only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only), [MDN Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy), [Next.js CSP](https://nextjs.org/docs/app/guides/content-security-policy)

### 20. Noticing a problem

**Why it matters:** if nobody is watching, you'll hear about a problem from a customer.

**Check your app:** ask three questions. Who gets an alert if logins suddenly fail or the AI bill jumps? Who can turn off a key on a Sunday? Where is that written down?

**Fix:** log failed logins, refused requests, role changes and deletions. Send alerts to a real person. Keep a one-page plan:

```text
1. Who decides:
2. How we turn off each key (links):
3. How we sign everyone out:
4. Where the logs and backups are:
5. Who tells customers, and who gives us legal advice:
```

**Scanner:** can't check this.

**Source:** [OWASP logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

---

Back to the [README](README.md). By [Slashdev](https://slashdev.io). Text under [CC BY 4.0](LICENSE), code examples under [MIT](LICENSE-CODE).
