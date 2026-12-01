# Production database migrations

Project Agent uses Flask-Migrate/Alembic as the only production schema
management mechanism. Application startup must not create tables or execute
manual `ALTER TABLE` statements in production or on Vercel.

## Release procedure

1. Take and verify a restorable backup of the production database.
2. Deploy the target code revision to a controlled migration job/environment
   with the same `DATABASE_URL` (or `POSTGRES_URL`) and required application
   environment.
3. Run:

   ```bash
   flask --app app db upgrade
   ```

4. Confirm the command exits successfully and inspect `alembic_version`.
5. Deploy/route traffic to the application revision.

Do not run schema migrations independently from multiple application workers.
For Vercel, run the command from a controlled CI/release job using the Vercel
production environment variables; do not put migration execution in the
serverless request or cold-start path.

## Fresh database

The initial revision creates the complete schema from SQLAlchemy metadata.
It only runs when no application tables exist. Later revisions are guarded
against duplicate tables/columns/indexes. Downgrades intentionally preserve
operational tables and EPC data.

## Existing database without Alembic history (important)

Do not run `flask db upgrade` blindly against an existing, unversioned database.
The baseline now stops with an explicit error if it finds application tables.
This is intentional: SQLAlchemy `create_all(checkfirst=True)` creates missing
tables but does not add missing columns to existing tables, so it cannot prove
that a legacy schema is current.

For a legacy database:

1. Take a verified backup and test restoration.
2. Run the read-only ORM table/column comparison from a controlled environment
   using the production database URL:

   ```bash
   PMS_ENV=production PMS_AUTO_CREATE_DB=0 AUTO_DB_UPGRADE=0 \\
     python scripts/audit_production_schema.py
   ```

   The report never prints credentials or business rows and never mutates the
   database. It compares tables, columns, type affinity/size, and nullability.
   It explicitly does **not** certify indexes, constraints, triggers,
   extensions, defaults, or data integrity; those still require review.
3. Inspect the live schema and compare every table/column/index with the
   application models and all revisions in `migrations/versions`.
4. If and only if the schema is already equivalent to the schema represented
   by the baseline, adopt it with:

   ```bash
   flask --app app db stamp eb596cd712d0
   flask --app app db upgrade
   ```

4. If it is not equivalent, do not stamp it. Prepare and test a dedicated
   forward-only reconciliation migration for that exact database state first.

Never use `stamp` as a repair command or against an unverified production DB.
Do not run `db downgrade` in production as a rollback strategy; restore a
verified backup or deploy a forward fix instead.

## Local development

Local development may use `PMS_AUTO_CREATE_DB=1` or the development app
bootstrap for convenience. Never set this flag in production.
