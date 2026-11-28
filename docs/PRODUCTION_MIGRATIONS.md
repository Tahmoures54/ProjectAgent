# Production database migrations

Project Agent uses Flask-Migrate/Alembic as the only production schema
management mechanism. Application startup must not create tables or execute
manual `ALTER TABLE` statements in production or on Vercel.

## Release procedure

1. Back up the production PostgreSQL database.
2. Deploy the code revision to a migration job/environment with the same
   `DATABASE_URL` (or `POSTGRES_URL`) and required application environment.
3. Run:

   ```bash
   flask --app app db upgrade
   ```

4. Confirm the command exits successfully and inspect the `alembic_version`
   table.
5. Deploy/route traffic to the application revision.

Do not run schema migrations independently from multiple application workers.
For Vercel, run the command from a controlled CI/release job using the Vercel
production environment variables; do not put migration execution in the
serverless request or cold-start path.

## Fresh database

The initial Alembic revision creates the schema from the application's SQLAlchemy
metadata. Later revisions are guarded so they can safely run after the baseline
on clean installations. Existing databases already stamped at the baseline are
not recreated by Alembic.

## Local development

Local development may use `PMS_AUTO_CREATE_DB=1` or the development app
bootstrap for convenience. Never set this flag in production.
