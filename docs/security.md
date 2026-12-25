# Security & privacy

Seeko runs on your own machine and holds personal data: your résumé, contact details, form answers and application
history. It is built to keep that data local and to act only within limits you set.

## Where your data goes

| Data | Stays local | Leaves your machine to |
| --- | --- | --- |
| Database (jobs, tracking, answers) | `data/postgres` or your `DATABASE_URL` | your backup server, if `BACKUP_DATABASE_URL` is set |
| Résumé, tailored PDFs, cover letters | `data/`, `artifacts/` | job forms you approve |
| Job descriptions, résumé text, form questions | — | your model endpoint (`LLM_BASE_URL`), to score, tailor and map fields |
| Tracked jobs (fields in the Notion table) | — | your Notion database, if connected |
| Email matched to a job (short extracts) | database | your model endpoint, only if you turn on *Let the model read unclear emails* |
| Contacts and referral notes | database | your backup server, if set. Never the model, Notion or your webhook |
| Event summaries (company, title, status) | — | your webhook, if set |
| Browser sign-ins for job boards | `browser_data/` | the job boards themselves |

`data/`, `artifacts/`, `browser_data/` and `.env` are git-ignored. Point `LLM_BASE_URL` at a local server
(Ollama, LM Studio, vLLM) to keep model traffic on your machine too.

## The local API

- The API listens on **127.0.0.1** and has **no login**: it is meant for one person on their own machine.
- **Cross-site writes are refused.** A browser sends an `Origin` header with cross-site requests; Seeko accepts
  state-changing requests only from its own pages (localhost, or `APP_URL`). A malicious web page you visit cannot
  approve applications or change settings through your browser. Scripts and the CLI send no `Origin` and work as usual.
- There is no allow-all CORS.
- Secrets (`notion_token`, `notify_webhook_url`, `imap_password`) are returned to the UI as `***`; sending `***` back means unchanged.

!!! danger "Do not expose the port"
    Don't bind Seeko to `0.0.0.0` or put it behind a public tunnel. If you need it on another device, use a VPN or an
    SSH tunnel and set `APP_URL` to the address you open.

## Your mailbox

The [inbox reader](features/inbox.md) is off until you connect a mailbox.

- **Read-only, enforced in code.** An app password cannot be limited to reading, so every IMAP command passes a check that
  refuses anything but log in, open read-only, search, fetch and log out.
- **TLS only**, with certificate checks. A saved password is never sent to a different server: changing the server means
  entering it again.
- **Email is untrusted input.** It is shown as plain text, links are not opened, and it can only ever produce a suggestion
  that you accept or dismiss. Check the sender before you act on one.
- The app password is stored in `data/settings.json` (readable by your user only), not in the database or its backup.
  The extracts are in the database, so they are in the backup.

## Résumé compilation

Uploaded LaTeX is untrusted input. The compiler:

- refuses shell escape (`\write18`, `\directlua`, `ShellEscape`…) and passes `-no-shell-escape`;
- refuses absolute and `..` paths in `\input`, `\include`, `\includegraphics`;
- compiles in an isolated temporary directory with a timeout and kills the whole process group;
- extracts Overleaf `.zip` uploads safely (no paths outside the archive, size limits).

## Applying

- The **approval gate** is the default: nothing is submitted until you approve it.
- **Full-auto** is opt-in, capped per day, and pauses on CAPTCHA, two-factor prompts, and required questions it cannot
  answer from your data.
- The model **never invents answers**: a field is filled from your profile or answer bank, or left empty and asked.
- Tailoring **never invents facts**: every edit is checked for new numbers, terms and commands.

## Job sites

Seeko searches the way a careful person would: it uses your own signed-in browser profile, keeps per-site daily page
budgets and random delays, never re-reads a known posting, obeys robots.txt on career pages, and **stops at the first
CAPTCHA, login wall or rate limit** — it never tries to get around one. Job boards' terms differ; you are responsible
for how you use automation on them.

## Secrets

- Keep API keys in `.env` (git-ignored) or the Setup page (`data/settings.json`, git-ignored).
- `DATABASE_URL` and `BACKUP_DATABASE_URL` are read from the environment only.
- Rotate a key if it was ever pasted into a chat, an issue or a commit.
