# Production Release Runbook

This document is the operational release gate for Project Agent. It is intentionally conservative: a green unit-test suite or a successful Vercel build is not, by itself, evidence that a production system is safe for customer data.

## 1. Deployment target

- **Supported production shape:** Docker Compose + PostgreSQL 16 + one-shot Alembic migration + Gunicorn. See `docker-compose.yml`.
- **Vercel:** demo/serverless preview only. Do not store customer/project records there until serverless runtime, connection limits, migrations, backup/restore, and operational support are explicitly qualified.
- **Database:** PostgreSQL is mandatory for production. SQLite is for local development/tests only.
- **TLS:** terminate TLS at the Nginx edge (or a separately managed reverse proxy). Never expose the Gunicorn port directly to the public internet.

## 2. Mandatory environment configuration

Before deployment, set all values in the deployment secret manager or a protected `.env` file:

| Variable | Requirement |
|---|---|
| `PMS_ENV` | `production` |
| `SECRET_KEY` | Unique cryptographically random value, at least 32 characters; never reuse development/test values |
| `POSTGRES_PASSWORD` | Unique strong random password; no default/fallback |
| `OWNER_EMAIL` | Verified platform-owner email |
| `OWNER_EMAILS` | Optional comma-separated owner allowlist |
| `PMS_AUTO_CREATE_DB` | `0`; schema lifecycle is Alembic-only |
| `AUTO_DB_UPGRADE` | `0`; migrations run as a controlled one-shot step |
| `SESSION_COOKIE_SECURE` | `1` behind HTTPS |
| `DATABASE_URL` | Required for Vercel demo; Compose overrides it to the internal Postgres service |

Do not commit `.env`, database URLs, SMS credentials, Stripe credentials, backups, or production exports. Rotate any secret that has ever been committed or shared in logs.

## 3. Pre-release gate

A release is **NO-GO** until every applicable item is evidenced:

- [ ] Review the exact commit SHA intended for release; confirm no unreviewed branch-only changes.
- [ ] CI passes on Python 3.11, 3.12, and 3.13.
- [ ] Run the complete test suite against PostgreSQL 16, not only SQLite.
- [ ] Run `flask db heads` and confirm there is one intended Alembic head.
- [ ] Restore a recent backup into an isolated PostgreSQL database and run smoke tests.
- [ ] Verify all production secrets and owner identity through the deployment environment (never by printing secret values).
- [ ] Confirm TLS certificate chain, HTTP-to-HTTPS redirect, secure session cookies, and proxy headers.
- [ ] Confirm database is not publicly exposed and Gunicorn is bound only to the private/loopback interface.
- [ ] Verify signup, login, logout, password reset, 2FA enrollment/recovery, company isolation, role permissions, and session expiry.
- [ ] Verify one tenant cannot read, mutate, export, or infer another tenant's projects, WBS, contracts, reports, concerns, users, or cost entries.
- [ ] Verify migration from the previous production schema using a copy of production data.
- [ ] Confirm monitoring, log retention, alert routing, backup schedule, restore owner, and incident contact.
- [ ] Obtain business-owner approval for pricing, trial length, manual billing, legal pages, privacy notice, and data-retention policy.

## 4. Controlled deployment

From a reviewed release checkout:

```bash
# 1) Validate configuration without displaying secrets
docker compose config --quiet

# 2) Build and start database + one-shot migration + application
docker compose up -d --build

# 3) Inspect service health and migration logs
docker compose ps
docker compose logs --tail=200 migrate
docker compose logs --tail=200 web

# 4) Check application and database connectivity
curl --fail http://127.0.0.1:5000/health
```

The default Compose web port is bound to host loopback. Put the TLS edge in front of it before public exposure. Use `docker compose --profile edge up -d --build` only after installing valid certificates and switching the Nginx mount to `deploy/nginx/nginx.tls.conf`. Set `SESSION_COOKIE_SECURE=1` only when requests are actually served over HTTPS.

Do not run Alembic concurrently from multiple application workers. The Compose `migrate` service is the intended single migration step.

## 5. Backup and restore

A backup is not proven until a restore has succeeded.

Create an encrypted, access-controlled PostgreSQL custom-format backup:

```bash
mkdir -p backups
docker compose exec -T db pg_dump -U pms -d pms -Fc > backups/project-agent-$(date -u +%Y%m%dT%H%M%SZ).dump
```

Move the backup off the application host, encrypt it at rest, restrict access, and apply a documented retention policy. Do not treat the Docker volume as a backup.

Restore into an isolated database (never overwrite production during a drill):

```bash
createdb -h <restore-host> -U <restore-user> project_agent_restore
pg_restore --no-owner --no-privileges -d project_agent_restore <backup-file>
```

Then verify schema revision, row counts for critical business tables, company boundaries, login, project/WBS pages, daily reports, concerns, baseline history, and actual-cost ledger totals. Record restore duration and any data-loss window. Define RPO/RTO with the business owner before accepting live customers.

## 6. Migration and rollback policy

- Take and verify a backup before every schema-changing release.
- Review the Alembic migration diff and test both upgrade and downgrade on a disposable database.
- Prefer forward-fix migrations for production data; downgrade is not a substitute for restoring a verified backup.
- Deploy application code only after the migration step succeeds.
- If migration fails, stop rollout, preserve logs, inspect the database revision, and restore/repair under an incident procedure. Never run `create_all()` as a production repair.
- Keep the previous application image and release SHA available for rollback, while ensuring its schema compatibility is understood.

## 7. Post-deployment smoke tests

- [ ] `/health` returns HTTP 200 and database status `ok`.
- [ ] Public homepage, pricing, legal pages, registration, and login render correctly on desktop and mobile.
- [ ] A new company can be registered and its first project created.
- [ ] WBS/CBS, contract, baseline draft/approval, and baseline version history work.
- [ ] EVM shows unknown/incomplete AC or baseline values as unavailable, never as fabricated zero.
- [ ] Daily report draft → submit → review → approve/reject/revision behaves correctly; only approval applies progress.
- [ ] Actual-cost draft → post → reversal preserves audit history and historical cut-off behavior.
- [ ] Excel import/export and Persian/Jalali dates work with real representative files.
- [ ] Tenant isolation and role checks pass with two separate test companies.
- [ ] Error logs contain no secrets, session tokens, passwords, or full database URLs.

## 8. Known product boundaries — do not market as complete without implementation

The current application is a Project Controls platform, not yet a complete Primavera/MS Project replacement. The verified foundation includes WBS/CBS, versioned approved baselines, EVM/S-Curve, dated actual-cost ledger, contracts/items, daily-report approvals, concerns, EPC progress features, tenant-scoped access, and Persian/Jalali UI.

CPM version 2 supports Finish-to-Start (FS), Start-to-Start (SS), Finish-to-Finish (FF) and Start-to-Finish (SF) relationships, signed integer lag, forward/backward pass, ES/EF/LS/LF, total float and cycle detection using calendar days. Draft baselines snapshot the current dependency graph; approved snapshots are immutable. CPM output remains planning analysis and is not yet suitable as a contractual baseline/claims reference. It is not a full Primavera/MS Project replacement: working calendars/holidays, constraints, free float, multiple critical/near-critical path analysis, resource loading/leveling and schedule import/export remain incomplete. A dedicated risk register with quantitative analysis, formal change/claim control, document transmittals/revisions, inspection/NCR workflows, and integrated commissioning/turnover dossiers also require separate implementation and acceptance evidence before they are advertised as production capabilities.

## 9. Release decision record

Complete this for each release:

- Release tag:
- Commit SHA:
- Database revision before/after:
- CI run URL:
- PostgreSQL migration test evidence:
- Backup artifact location and restore drill date:
- Deployment URL/environment:
- Smoke-test owner and result:
- Known limitations:
- Approved by / date:

**Current status:** this runbook is a gate, not a production approval. Do not label a release production-ready until the evidence above is attached to the release record.


## 10. Vercel / Neon controlled migration procedure

Vercel deployments do not automatically run Alembic migrations. A successful PostgreSQL connection is not proof that the schema is current. The application readiness endpoint now compares ORM metadata with actual database tables and returns HTTP 503 when required tables are missing.

For an operator-approved Vercel migration:

1. Use a trusted workstation with the Vercel CLI linked to the correct team and project.
2. Pull only the Production environment into a private local file. Never commit or print it.
3. Prefer the direct/unpooled PostgreSQL URL for schema changes.
4. Create an off-host custom-format backup and perform a restore drill against a separate database. Do not proceed on the strength of a dump file alone.
5. Run the guarded migration script from a reviewed checkout.
6. Verify the migration revision and Production `/health` response.

Example operator shell (do not paste secrets into chat or tickets):

```bash
umask 077
mkdir -p backups
vercel env pull .env.production.local --environment=production
set -a
. ./.env.production.local
set +a

# Prefer the direct connection for DDL; never print this variable.
DIRECT_DATABASE_URL="${DATABASE_URL_UNPOOLED:-${POSTGRES_URL_NON_POOLING:-${DATABASE_URL:-}}}"
test -n "$DIRECT_DATABASE_URL"
export DATABASE_URL="$DIRECT_DATABASE_URL"

# Create the backup, store it off-host, and complete a restore drill first.
pg_dump --format=custom "$DATABASE_URL" > "backups/project-agent-production-$(date -u +%Y%m%dT%H%M%SZ).dump"
pg_restore --list "backups/$(ls -1t backups | head -n 1)" >/dev/null

# The migration CLI requires a strong Flask signing key during app creation.
# This temporary process-only key is not written to Vercel or to the database.
export SECRET_KEY="$(openssl rand -hex 32)"
export PMS_ENV=production
export PMS_BACKUP_VERIFIED=1

./scripts/run_production_migrations.sh
```

After migration, check the Production health endpoint. It must return HTTP 200 with `database=ok`, `schema=ok`, and `migration_state=versioned` with exactly one Alembic revision. Then run authenticated smoke tests for baseline creation/approval, EPC controls, actual-cost posting/reversal, daily-report approval, and tenant isolation.

**Audit snapshot — 2026-12-01:** the connected Vercel PostgreSQL database returned `database=ok`, `schema=incomplete`, `migration_state=unversioned`, and no Alembic revision. The readiness check identified missing tables `project_baselines`, `project_baseline_items`, `project_baseline_dependencies`, `schedule_dependencies`, `actual_cost_entries`, `daily_report_progress`, `action_item_history`, and `stripe_webhook_events`. This is a release blocker. Because the database is unversioned, do not run `flask db upgrade` or stamp it until its complete live schema has been inspected against the models and migration history, a restorable off-host backup has been verified, and the legacy-database adoption procedure in `docs/PRODUCTION_MIGRATIONS.md` has been followed. The health endpoint must report exactly one current Alembic revision and `schema=ok` before production readiness can be reconsidered.

Do not run this procedure against Preview. Preview must use a separate `PREVIEW_DATABASE_URL` / `PREVIEW_POSTGRES_URL`; the application fails closed if no dedicated Preview database is configured.
