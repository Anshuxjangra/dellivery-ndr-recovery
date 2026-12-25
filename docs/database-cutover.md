# PostgreSQL cutover

This procedure requires a maintenance window. Existing deployments must set NEON_DATABASE_URL after the copy. Fresh deployments supply it when creating the Blueprint. Never add credentials to Git, screenshots, tickets or chat.

## Prepare

1. Check that the destination account is on Neon Free, has room for the source database and indexes, and has sufficient compute and transfer allowance for the pilot. Confirm the current limits in the console. Keep scale-to-zero enabled. An awake service runs a reminder sweep every 30 seconds, so monitor compute consumption. Avoid uptime pings.
2. Use an empty database in the nearest available region. Choose a direct endpoint with pooling off. Use a URL with `sslmode=verify-full`. The driver validates the server certificate and hostname. If channel binding is mandatory, stop. This asyncpg configuration cannot enforce it.
3. Keep the existing Render service, VAULT_SEED and OPS_TOKEN unchanged. Losing the seed makes ciphertext unreadable. The migration copies ciphertext unchanged and needs no decryption key. Keep the original database available for rollback.
4. Use a private shell on a trusted host with network access to both databases. Keep Render's internal connection inside its private network. For an external connection use a temporary single-IP allowlist and certificate-verified TLS. Use a secret manager to supply the source as DATABASE_URL and destination as NEON_DATABASE_URL to this shell only. Never use the local development database as the source.

## Copy

Create the destination schema before pausing traffic. The placeholder key below is ephemeral and used only for loading Alembic metadata.

```sh
DATABASE_URL="$NEON_DATABASE_URL" SECRET="$(.venv/bin/python -c 'from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())')" .venv/bin/alembic upgrade head
```

Suspend traffic, stop all workers and writers, and verify there are no active write transactions. Keep the old service stopped until cutover. The following command locks source tables during the copy. Locks release on completion, so external quiescence is essential.

```sh
SOURCE_WRITERS_STOPPED=yes .venv/bin/python -m app.db.transfer
```

The transfer requires schema 001, checks for empty target tables, preserves idempotency keys, pending writes, encrypted values, quotas and event IDs, verifies every row in batches and advances the event sequence. Record the counts. If interrupted, inspect both databases before retrying. Never clear a populated target to force a rerun.

## Switch and verify

Only after verification, set NEON_DATABASE_URL on the existing Render service and redeploy. Confirm the running revision, authenticate to the desk, compare counts and open an existing encrypted thread. Test a fresh sandbox shipment through both evaluation endpoints and verify a repeated confirmation causes one action. The health endpoint alone cannot verify the database. Remove temporary network allowances.

Before the old database expires, retire the Blueprint's original database dependency in a separate reviewed sync. Keep the new secret on the service. Do not delete the source during verification. If a rollback is necessary before any destination writes, remove the override and restore the original service. If the destination has accepted writes, including worker events, freeze both sides and reconcile the ledgers and TMS first. Never run two active databases for the same shipments.

## Local Neon CLI setup

The root npm dependencies support `neon.ts`. The React build continues to run in `web/`. Neon CLI stores its link in the ignored .neon file. Its environment pull can replace DATABASE_URL with a pooled endpoint. Back up local settings privately before a pull. Keep the local development DATABASE_URL separate from Neon and never point TEST_DATABASE_URL at either production database.

For the Python client use the direct endpoint with sslmode=verify-full. The app uses the system CA store and verifies the hostname. The generated pooled and unpooled URLs may require channel binding, which asyncpg cannot enforce. Keep those URLs intact for clients that support it. Do not run the local polling worker against production with a development key.
