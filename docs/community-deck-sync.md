# Community deck sync

Builder saves are stored with the user's account. Community Decks searches a separate collection. The sync job copies eligible saved decks into that collection, so running it publishes those decks. It keeps the existing deck validation and composition deduplication rules, never deletes public decks, and preserves their likes. Paper and Alysion decks are deduplicated separately.

## Daily sync

The **Sync Community Decks** GitHub Actions workflow runs daily at 03:17 UTC and can also be started manually from the Actions tab. It syncs all eligible decks. Runs do not overlap and time out after 15 minutes.

Set the app repository's Actions secret `MIGRATION_TOKEN` to the same value configured on the backend, deploy the backend, then run the workflow manually to verify it. Without the secret the script fails before sending any writes.

## Backfill a card

Deploy the backend version that provides `POST /api/migration/decks/sync` before applying a backfill. Run from the app repository with Python and the dependencies in `scripts/python/requirements.txt` installed. Use the same API URL for both the source and destination.

```powershell
$api = 'https://digimoncardapp.backend.takaotaku.de/api'
python -B scripts/python/UpdateUserDecks/UpdateUserDecks.py --api-url $api --card-id BT27-018
```

Review the dry-run counts. For an approved write, inject the server's `MIGRATION_TOKEN` via your secret manager into the process environment and run:

```powershell
python -B scripts/python/UpdateUserDecks/UpdateUserDecks.py --api-url $api --card-id BT27-018 --apply
(Invoke-RestMethod "$api/decks?search=BT27-018&format=paper&limit=1").pagination.totalDecks
```

The card filter checks the main deck and includes alternate arts and errata. A failed write batch produces a nonzero exit code. The job can be rerun after resolving failures; already synced decks are skipped.