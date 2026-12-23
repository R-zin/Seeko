# Inbox reader

Companies answer by email. The inbox reader finds those emails, works out which job each is about, and suggests the
change: *interviewing*, *rejected* and so on. You accept or dismiss it in the Tracker. **It never changes a job by itself.**

![Suggestions from the inbox above the agenda](../screenshots/inbox.png){ loading=lazy }

## Connect a mailbox

Any provider with IMAP over TLS works, if it lets you create an **app password** (a separate password for one app).

=== "Gmail"

    1. Turn on 2-Step Verification for your Google account.
    2. Create an app password at <https://myaccount.google.com/apppasswords>.
    3. Setup → **Inbox**: enter your address and the app password. The server is already `imap.gmail.com`.

    Google does not offer app passwords for many work or school accounts, for accounts with Advanced Protection, or when
    2-Step Verification uses only security keys. Changing your Google password revokes them.

=== "iCloud"

    Create an app-specific password in your Apple Account settings. Server: `imap.mail.me.com`.

=== "Fastmail and others"

    Create an app password in your provider's security settings. Fastmail's server is `imap.fastmail.com`.

=== "Outlook.com"

    Not supported: Microsoft requires OAuth sign-in for IMAP. Turn on automatic forwarding to a mailbox that is supported instead.

Press **Save & test**. The first read goes back `INBOX_LOOKBACK_DAYS` (30) days, then new email is read every
`INBOX_INTERVAL_MIN` (15) minutes while Seeko runs.

## What it can and cannot do

An app password gives full access to a mailbox, so Seeko limits itself in code (`backend/inbox/mailbox.py`):

- It refuses to send any IMAP command except log in, open a folder **read-only**, search, fetch and log out. There is no
  way for it to send, move, delete or flag an email. Emails stay unread.
- It reads the sender, subject and date of new emails, and opens only those that could be about an application: from a
  company you track, from a recruiting system, or with a subject about applications.
- It stores an extract (sender, subject, up to 280 characters, an invite's title and time) only for emails matched to a
  job in Seeko. Everything else is forgotten; Setup shows how many looked like application emails but matched no job.

**Disconnect** forgets the password and deletes every stored extract. Changes you accepted stay. Remove the app password
at your provider as well.

## How an email becomes a suggestion

1. **What it says.** Rules on your machine look for the wording of a receipt, assessment, interview, offer or rejection.
   Sentences about what *might* happen ("if you are selected, we will invite you…") and quoted earlier emails do not count.
2. **Which job.** The company in the sender, subject or text, then the job title. If several jobs fit equally, you pick
   from a list. A job you have not applied to only matches when the email names its title.
3. **Is it news?** A receipt for a job already marked *Applied*, or an email older than what you already know, is only
   added to the job's [timeline](../guide/tracker.md#timeline).

Interview and assessment suggestions have a date and time field. Calendar invites fill them in, converted to your
computer's time zone; for dates written in the text, enter them yourself. *Maybe* marks an email the rules were unsure
about.

### Unclear emails and the model

Off by default. With **Let the model read unclear emails**, an email that matches one of your jobs but leaves the rules
unsure is sent to your [model endpoint](../configuration.md) (sender name, subject, first 3,000 characters). The model can
only answer with one of the five kinds or "other", and the result is still a suggestion.

## Limits

- The rules know **English** wording only.
- One folder is read. If you archive email automatically, set the folder to `[Gmail]/All Mail`.
- Emails about a job that is not in Seeko are not kept. After [adding the job](adding-jobs.md), press **Read the last 30
  days again**.
- Seeko has to be running to read email.
