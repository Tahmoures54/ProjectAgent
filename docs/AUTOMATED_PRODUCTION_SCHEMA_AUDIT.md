# Automated production schema audit

This workflow runs the repository's existing read-only schema auditor against
the Vercel Production database. It does not run Alembic, stamp revisions,
create/alter/drop database objects, or read business rows.

## One-time setup

1. Create a Vercel access token scoped to the team/project that owns
   ProjectAgent.
2. In GitHub, open **Settings → Secrets and variables → Actions**.
3. Add a repository secret named `VERCEL_TOKEN` containing that token.
   Never put the token in a workflow file, repository variable, issue, or chat.

The workflow already targets the ProjectAgent Vercel team and project IDs.
It checks out the reviewed `main` branch and pulls only the Production
environment into a temporary file on an ephemeral GitHub-hosted runner.

## Run the audit

1. Open **Actions → Read-only Production Schema Audit**.
2. Select **Run workflow** on the `main` branch.
3. Open the completed run and expand **Run read-only schema audit**.
4. Copy the JSON report from the job log and share it for review.

A successful workflow execution means the audit connected and ran; it does not
mean the schema is ready. Exit code 2 means the report found differences and
is expected to mark the workflow as failed so the issue remains visible.

## Safety boundaries

- The workflow has read-only repository permissions.
- The database auditor only inspects PostgreSQL metadata and Alembic revision
  state; it never queries customer/project business rows.
- Environment values are not printed or uploaded as artifacts.
- The temporary environment file and report file are removed at the end.
- Do not add migration, stamp, downgrade, or database-reset commands to this
  workflow. Schema changes require a separately reviewed and backed-up release.
