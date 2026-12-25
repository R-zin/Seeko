# Backup database

Point Seeko at a second PostgreSQL server and it keeps a live copy of every table there: jobs with their descriptions
and tracking, search runs, sightings, rejected pages, logs, the answer bank, contacts and app state.

## Turn it on

Set `BACKUP_DATABASE_URL` in `.env` (it is env-only, like `DATABASE_URL`) and restart Seeko.

=== "Docker"

    ```bash
    docker compose up -d db-backup
    ```

    ```bash title=".env"
    BACKUP_DATABASE_URL=postgresql://seeko:seeko@localhost:5433/seeko
    ```

=== "Hosted PostgreSQL"

    ```bash title=".env"
    BACKUP_DATABASE_URL=postgresql://user:password@db.example.com:5432/seeko_backup
    ```

    A server on another machine also survives losing this one.

=== "Embedded"

    ```bash title=".env"
    BACKUP_DATABASE_URL=embedded
    ```

    A second local PostgreSQL in `data/postgres-backup`. Protects against a damaged database, not against losing the
    disk.

The backup must be a different database from the primary; Seeko refuses to mirror a database onto itself.

## How copying works

- The backup gets the same schema through the same migrations.
- **Full check** at start and every 6 hours: compares (primary key, version) on both sides, copies what differs or is
  missing, and deletes what the primary no longer has.
- **Incremental copy** every `BACKUP_INTERVAL_S` (30 s): rows whose version column moved since the last copy, with a few
  minutes of overlap so a late commit is still caught. Copies are upserts, so repeating one is harmless.
- ID sequences on the backup are moved past the copied rows, so the backup can accept new writes at any time.
- LangGraph checkpoints are not copied; losing them only means an interrupted search cannot be resumed.

Setup → Backup shows when it last copied and how many rows each table holds. **Back up now** runs a full check.

## Switch over or restore

=== "Switch over"

    Point `DATABASE_URL` at the backup and restart. It accepts new writes straight away.

=== "Copy back"

    ```bash
    cd backend
    .venv/bin/python -m jobsearch restore-backup          # into an empty primary
    .venv/bin/python -m jobsearch restore-backup --force  # overwrite: the primary becomes an exact copy
    ```

```bash
.venv/bin/python -m jobsearch backup   # full copy now
.venv/bin/python -m jobsearch db       # which database and backup are in use, row counts
```
