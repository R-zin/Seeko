# Contacts & referrals

A referral is often the best way in. Seeko keeps the people you know by company, and tells you when a job is at one of them
**before** you apply.

![A contact at the company, with a draft message](../screenshots/people.png){ loading=lazy }

## Add people

=== "LinkedIn connections"

    Ask LinkedIn for your own data: *Settings → Data privacy → Get a copy of your data → Connections*. When the export
    arrives, choose `Connections.csv` under Setup → **Contacts**. Import a newer export any time: job changes are updated,
    and your notes and how you know someone stay. Seeko does not read your connections from LinkedIn itself.

=== "By hand"

    Setup → **Contacts** → *Add one by hand*, or **Add someone** in a job's review.

People are matched to jobs by company name, ignoring case, punctuation and endings such as *Inc.* or *Ltd*. A subsidiary with
another name does not match.

## Ask for a referral

1. The queue shows *you know 1* on the job, and its review suggests asking first.
2. **Draft message** opens a short text to edit. **Copy** it, or open it in your email app. **Seeko never sends it.**
3. Set where it stands: *Asked*, *Agreed to refer*, *Referred you*, *Declined* or *Not asking*. Any choice removes the
   suggestion; asking also appears in the job's timeline.

The draft is a fixed template using what you entered, not written by the model.

!!! info "Full-auto waits for you"
    When you know someone at the company and have not decided about asking, full-auto fills the form but does not submit it.
    With a large LinkedIn import that can be many jobs: set *Not asking* and approve. *Approve all ready* tells you how
    many such jobs it would submit.

## Privacy

Contacts are other people's personal data. They stay in your database (and its [backup](backup.md), if you set one up). They
are never sent to the model, to Notion or in a notification. **Delete** removes a contact and their referral notes; the backup
follows at its next full check, or at once with *Back up now*.
