# ProjectAgent — Think-tank execution plan

**Review date:** 2026-12-04  
**Execution branch:** audit/think-tank-execution-20261204  
**Baseline reviewed:** fba1ef5ede48d9702569e8f66715d38df23d29b6

## Executive decision

Preserve the Flask/Jinja server-rendered architecture and the existing project-controls foundation. Do not start a rewrite, add an AI-agent layer, or introduce features that are not tied to a validated project-controls workflow.

The release target remains Docker + PostgreSQL + Gunicorn behind TLS. Vercel remains a demo environment. Production data must not be modified as part of this engineering plan.

## Verified baseline

- CI workflow runs Python 3.11, 3.12 and 3.13 and provisions PostgreSQL 16.
- CI compiles application modules, applies a PostgreSQL migration path and runs the test suite with a PostgreSQL test URL.
- Existing regression coverage includes tenant access/IDOR, authentication/2FA, baselines, EVM, actual-cost ledger, daily-report approval, CPM, Excel security, PostgreSQL and production schema auditing.
- The actual-cost model uses draft/posted states and protects posted entries from ORM update/delete; corrections are represented by reversal entries.
- ScheduleDependency currently constrains relationship_type to FS. The current CPM test suite explicitly rejects SS, so full CPM relationship support is not implemented.
- The capability matrix and release runbook correctly identify multiple production gates and must remain the source of truth for product claims.

## Critical release blockers

1. **Production schema:** the release runbook records the last production audit as database=ok, schema=incomplete, migration_state=unversioned, with missing application tables. Do not run Alembic upgrade or stamp against that database until the live schema has been fully inspected, an off-host backup has been restored successfully, and a reviewed reconciliation plan exists.
2. **Backup/restore evidence:** no verified restore-drill evidence is present in the repository review. A backup command alone is not acceptance evidence.
3. **TLS and operations:** TLS, monitoring, alert routing, retention, RPO/RTO and incident ownership require deployment-specific evidence.
4. **Tenant isolation:** existing tests are a strong base, but release acceptance requires a documented adversarial permission matrix across every tenant-owned object and export/download path.
5. **Branch governance:** the main branch is currently reported by GitHub as unprotected. Require pull requests and successful CI before production merges. This setting must be enabled by a repository administrator in GitHub Settings; this workflow cannot safely change repository administration policy.

## Execution sequence and acceptance criteria

### Gate 0 — Repository and release governance

- [x] Create an isolated execution branch; do not write directly to main.
- [x] Record the reviewed baseline SHA and current production blockers.
- [x] Replace the obsolete, misleading structure.txt tree dump with a curated map of the current application.
- [x] Link this plan from the README.
- [ ] Repository administrator enables branch protection/ruleset for main: require PR, require CI status checks for all three Python matrix jobs, block force-push and deletion, require conversation resolution.
- [ ] Confirm the required check names from a completed PR run before selecting them in branch rules.

### Gate 1 — Production database safety

- [ ] Run the existing Read-only Production Schema Audit workflow after VERCEL_TOKEN is configured.
- [ ] Review its JSON report against every ORM table/column, Alembic revision, constraints, indexes, defaults and extensions.
- [ ] Create an off-host encrypted PostgreSQL backup and complete a restore into an isolated database.
- [ ] Only after the restore and schema comparison pass, prepare a forward-only reconciliation migration for the exact observed schema.
- [ ] Apply migration through a controlled single-run release job; never from web workers or serverless cold starts.
- [ ] Verify /health, exactly one current Alembic head, and schema readiness after deployment.

**Safety rule:** no production migration, stamp, downgrade, reset, seed, or business-row inspection is authorized by this plan.

### Gate 2 — Security and tenancy

- [ ] Maintain negative tests for cross-company project, contract, WBS, daily-report, concern, action-item, baseline, actual-cost, user, attachment and export access.
- [ ] Verify object identifiers cannot bypass tenant and project-membership checks.
- [ ] Verify role matrix for owner, company admin, manager, contractor and viewer on read, create, update, approve, export and delete actions.
- [ ] Verify CSRF, secure cookies behind TLS, session expiry/revocation, 2FA recovery and password-reset token single-use/expiry.
- [ ] Confirm logs never contain credentials, session tokens, full database URLs or sensitive business payloads.

### Gate 3 — Project-controls calculation integrity

- [ ] Validate PV/EV/AC, CPI/SPI, EAC/ETC/VAC/TCPI with independently calculated fixtures and documented formula assumptions.
- [ ] Prove historical reports exclude costs posted after the report cut-off and resolve the baseline effective on the report date.
- [ ] Reject mixed-currency aggregation unless a dated FX conversion is explicit.
- [ ] Test zero, missing and incomplete denominators; unavailable data must not be represented as zero.
- [ ] Test actual-cost draft/post/reversal lifecycle and immutability under both ORM and route-level access.

### Gate 4 — Schedule engine

CPM v2 now supports FS/SS/FF/SF relationships, signed integer lag and calendar-day calculations. Draft baselines capture the dependency graph and approved snapshots remain immutable. Do not advertise a full CPM/Primavera replacement.

- [ ] Define schedule activity identity, status, actual dates, remaining duration and data date.
- [x] Add validated relationship types FS/SS/FF/SF and positive/negative lag semantics.
- [ ] Add working calendars, exceptions and holiday handling.
- [ ] Add constraints, milestones, free float and multiple critical/near-critical paths.
- [x] Capture dependency networks in draft baseline snapshots and preserve approved snapshots as immutable.
- [ ] Add complete schedule-change audit history for working dependency edits.
- [ ] Add schedule update, variance and delay-analysis tests against independently calculated examples.
- [ ] Add resource loading/leveling only after core network calculations are accepted.

### Gate 5 — EPC workflow completion

Prioritize real operational registers, not disconnected menu items:

1. Engineering deliverables register and document revisions/transmittals.
2. Procurement requisitions, purchase orders, expediting and material status.
3. Construction quantities, installed progress and productivity.
4. Quality inspections, ITP, NCR and corrective actions.
5. HSE observations, incidents and corrective actions.
6. Commissioning systems/subsystems, check sheets, punch items and handover dossiers.
7. Change requests, impact assessment, approvals and baseline reforecast.
8. Risk register with scoring, owner, response and escalation.

Each module requires tenant isolation, workflow ownership, audit history, reporting and UAT before being marked complete.

### Gate 6 — Commercial and user experience

- [ ] Review homepage claims against the verified capability matrix.
- [ ] Validate customer dashboard with representative user journeys and mobile viewport.
- [ ] Keep Iranian billing path based on invoice/manual or a reviewed local gateway; Stripe remains disabled by default.
- [ ] Review Persian/Jalali dates, Toman/Rial labels, CSV/Excel encoding and timezone boundaries.
- [ ] Define retention, privacy, terms, support and incident response before onboarding real customers.

## Definition of done

A release is accepted only when all critical gates have evidence attached to a release record: green CI, PostgreSQL migration test, schema audit, verified restore drill, tenant-isolation suite, TLS and operational monitoring, calculation sign-off, smoke tests and owner approval.

A green unit-test run or a successful demo deployment is not a production approval.

## Current execution status

This branch performs documentation/governance corrections only. It deliberately does not alter production data, run migrations, claim that the live schema is repaired, or claim that GitHub branch protection is enabled. The next safe execution action is to run the read-only schema audit and collect the restore-drill evidence.
