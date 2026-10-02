# Historical application reconciliation

The first requested Gmail range is the **last 180 days**, selected explicitly on 2 October 2026. Provider evidence must enter ExternalApplicationEvent staging and existing matching/reconciliation before any canonical update. Import time and original occurrence time remain separate. Full available history must require an explicit request and a safe maximum; the forthcoming connector must report truncation, skipped duplicates, matched jobs, created jobs and review queues rather than assume completeness.

## Verified local backup before changes

On 2 October 2026 at 19:52 Asia/Taipei, `pg_dump -Fc` created a local pre-sync backup outside the repository. Windows ACLs restrict it to the current user, SYSTEM and Administrators. The backup was restored successfully using `pg_restore --no-owner --no-privileges` into a separate local PostgreSQL 16 database. Restored migration: `a812c4e7b901`; counts matched the source: 54 jobs, 54 applications, 107 ApplicationEvents, 26 external events and 62 source-evidence records. No backup, private content or identifiers are tracked by Git.

To reproduce with your own configured database/container, use an explicit path outside the repository:

```sh
docker compose exec -T postgres sh -c 'umask 077; pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/pre-sync.dump'
docker cp <postgres-container>:/tmp/pre-sync.dump /private/backups/pre-sync.dump
# Verify recovery in a separate empty database, never overwrite the personal database.
pg_restore --no-owner --no-privileges --dbname=<disposable-restore-database> /private/backups/pre-sync.dump
```

Protect the host backup directory and file from other users. This PostgreSQL backup does not contain encrypted Gmail credentials or browser sessions; preserve those private stores separately when preparing full recovery. Do not upload these stores to GitHub or use them in CI.

At the foundation checkpoint, personal data and the previous seven approved / fourteen unmatched real Gmail evidence records remain untouched. Wider mailbox scanning, real platform import, post-import duplicate/history verification and the completed reconciliation report are still pending worker integration.
