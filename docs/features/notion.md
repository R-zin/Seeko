# Notion

Seeko keeps a Notion database in step with its own, through Notion's official MCP server
(`npx -y @notionhq/notion-mcp-server@2`, Notion API 2025-09-03). Changes reach Notion within seconds, and the tracking
fields you edit in Notion come back to Seeko.

## Set it up

1. Create an internal integration at **notion.so/profile/integrations** and copy its token (`ntn_…`).
2. Create a database in Notion (an empty one is fine). Open **•••** → **Connections** and add your integration.
3. In Seeko, **Setup → Notion**: paste the token and the database ID (the 32-character ID in the database's link),
   then **Save & test**.
4. Press **Set up database**. It adds every missing tracker property and never changes or removes properties you
   already have. Then every job is pushed.

Node.js 20+ must be installed: the MCP server runs through `npx`.

## What each page holds

| Property | Type | Direction | From |
| --- | --- | --- | --- |
| Role | title | Seeko → Notion | job title (your database's existing title property is used, whatever its name) |
| Company | text | Seeko → Notion | |
| Status | select (or status) | Seeko → Notion | pipeline status: Scraped, Scored, Tailoring, Tailored, Applying, Needs Review, Applied, Failed, Skipped, Tracked |
| **Application Status** | select (or status) | **two-way** | Not applied, Applied, Assessment, Interviewing, Offer, Accepted, Rejected, Withdrawn, No response, or your own option |
| **Applied Date** | date | **two-way** | |
| **Next Step** | text | **two-way** | |
| **Next Step Date** | date | **two-way** | |
| **Notes** | text | **two-way** | |
| Job Type | select | Seeko → Notion | Job / Internship |
| Location, Remote | text, checkbox | Seeko → Notion | |
| Source, Job URL, Match Score | select, url, number | Seeko → Notion | |
| Employment Type | text | Seeko → Notion | as stated by the posting |
| Discovered, Posted, Apply By, Closed | date | Seeko → Notion | |
| Tailored Summary | text | Seeko → Notion | |
| Seeko ID | text | Seeko → Notion | used to find the page again |

The page body is the full job description.

!!! note "Properties you don't have are skipped"
    A property missing from your database is simply not written, instead of failing the whole page. A `status`-type
    Status works if it has options with these names. The checklist and **Save & test** list what is missing or has a
    different type.

## How syncing works

```mermaid
sequenceDiagram
    participant S as Seeko database
    participant Y as Syncer
    participant N as Notion
    S->>S: a shown field changes → job marked dirty
    S-->>Y: wake up (after the commit)
    Y->>Y: page unchanged since the last push? skip
    Y->>N: create the page (looked up by Seeko ID first) or update it
    loop every NOTION_PULL_INTERVAL_S
        Y->>N: pages edited since the last pull
        N-->>Y: two-way fields
        Y->>S: three-way merge against the last synced value
    end
```

- **Push**: requests are paced to about three per second, and a page that would not change is not sent. A page is
  looked up by its Seeko ID before one is created, so a lost response never creates a duplicate.
- **Pull** (two-way fields only): an edit made in Notion is adopted when Seeko has not changed that field since the
  last sync. When both sides changed it, Seeko's value wins and the conflict is logged. A push never overwrites a Notion
  edit that has not been pulled yet.
- **Custom options**: an Application Status option you create in Notion (e.g. *Phone screen*) is kept as it is.
- **Deleted pages** are not recreated until you press **Resync all**.
- **Failures never block the pipeline.** Outages and rate limits back off globally; an error specific to one job backs
  off that job only. Setup → Notion and the Register's Notion column show the state.

## Controls

| Button | Effect |
| --- | --- |
| Save & test | connects through the MCP server and compares your database with the tracker schema |
| Set up database | adds missing properties, then re-pushes every job |
| Resync all | pushes every job again; recreates pages deleted in Notion |
| Pull edits now | reads two-way edits from Notion immediately |

Set `NOTION_PULL_INTERVAL_S=0` for one-way sync (Seeko → Notion only).
