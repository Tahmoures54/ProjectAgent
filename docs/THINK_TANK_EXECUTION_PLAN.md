# ProjectAgent — Think-tank execution plan

**Review date:** 2026-12-05  
**Execution branch:** docs/refresh-execution-plan-after-tenant-hardening-20261205  
**Initial baseline reviewed:** fba1ef5ede48d9702569e8f66715d38df23d29b6  
**Current main at this update:** cab16d408bf6211d4b81464c5876184a0f595ba0

## Executive decision

Preserve the Flask/Jinja server-rendered architecture and the existing project-controls foundation. Do not start a rewrite, add an AI-agent layer, or introduce features that are not tied to a validated project-controls workflow.

The release target remains Docker + PostgreSQL + Gunicorn behind TLS. Vercel remains a demo environment. Production data must not be modified as part of this engineering plan.

## Executed changes

The following changes have been merged to main on 2026-12-04:

| PR | Main commit | Delivered |
|---|---|---|
| #47 | 45fc4bb86566 | Curated repository map, execution plan and README corrections |
| #48 | 2761e8f70c5e | CPM v2: FS/SS/FF/SF relationships, signed lag, corrected late-date pass, Persian form, DB migration and baseline snapshot tests |
| #49 | 500e4036b2f5 | One-day baseline PV and S-Curve step calculation with regression tests |
| #50 | 08fcb00cdfe2 | Increased full test-suite timeout from 120 to 240 seconds |
| #51 | 483321815946 | Enforced Project → Contract → ContractItem company consistency |
| #52 | dfcf4840bfff | Prevented cross-tenant project-manager membership from granting managers-only concern access |
| #53 | 05cd770a1d37 | Updated execution plan with delivered work and release gates |
| #54 | 356a024f652e | Refreshed execution evidence with current main CI and Vercel smoke status |
| #56 | d75aee62234c | Hardened item and aggregate TCPI when remaining budget is exhausted/negative; missing actual cost remains unavailable |
| #58 | 863a6f6bacd4 | Scoped project member listing, approval and removal to users belonging to the project tenant |
| #59 | cab16d408bf6 | Scoped action assignee choices and assignment validation to active members of the project tenant |

All implementation PRs #47–#52 and the documentation PRs #53–#54 passed the Python 3.11/3.12/3.13 matrix before merge. PR #56 also passed all three matrix jobs before merge. The PR CI matrices for #58 (run 428) and #59 (run 430) passed on Python 3.11/3.12/3.13. Main push CI after #58 (run 429) passed. Main push CI for #59 merge commit cab16d408bf6211d4b81464c5876184a0f595ba0 is queued as run 431; verify before treating the latest main state as fully green.

## Verified baseline and current capabilities

- CI runs Python 3.11, 3.12 and 3.13 and provisions PostgreSQL 16.
- CI compiles application modules, applies a PostgreSQL migration path and runs the test suite with a PostgreSQL test URL.
- Existing regression coverage includes tenant access/IDOR, authentication/2FA, baselines, EVM, actual-cost ledger, daily-report approval, CPM, Excel security, PostgreSQL and production schema auditing.
- The actual-cost model uses draft/posted states and protects posted entries from ORM update/delete; corrections are represented by reversal entries.
- CPM v2 supports FS/SS/FF/SF relationships and signed integer lag using calendar days. Dependency graphs are captured in baseline snapshots.
- One-day project/item baselines now produce a defined PV step on the scheduled date instead of being marked incomplete.
- Shared resource lookup now enforces company consistency across Project → Contract → ContractItem.
- Project-manager authorization now requires the user's normal project-access predicate before manager membership can grant managers-only concern visibility.

## Critical release blockers

1. **Production schema:** the release runbook records the last production audit as database=ok, schema=incomplete, migration_state=unversioned, with missing application tables. Do not run Alembic upgrade or stamp against that database until the live schema has been fully inspected, an off-host backup has been restored successfully, and a reviewed reconciliation plan exists.
2. **Backup/restore evidence:** no verified restore-drill evidence is present in the repository review. A backup command alone is not acceptance evidence.
3. **TLS and operations:** TLS, monitoring, alert routing, retention, RPO/RTO and incident ownership require deployment-specific evidence.
4. **Tenant isolation:** core project/contract/item, daily-report, concern, action-item and actual-cost cross-tenant regressions exist. A complete adversarial permission matrix is still required for every tenant-owned object, attachment, export/download, and role/action combination.
5. **Branch governance:** main is still reported by GitHub as unprotected. Require pull requests and successful CI before production merges. This setting must be enabled by a repository administrator in GitHub Settings; the available repository workflow integration cannot safely change this administrative policy.
6. **Vercel preview:** some observed preview deployments returned “Resource provisioning failed” before useful build logs were produced. This does not establish an application build defect. The latest main deployment for commit 05cd770 is READY; runtime logs show the public homepage and static assets returning HTTP 200, with no error/fatal function logs in the inspected 30-minute window. This is only a homepage/static smoke check, not an authenticated workflow or database-readiness sign-off. Production target remains Docker/PostgreSQL/Gunicorn.

## Execution sequence and acceptance criteria

### Gate 0 — Repository and release governance

- [x] Create isolated execution branches and use pull requests rather than writing directly to main.
- [x] Record the reviewed baseline SHA and current production blockers.
- [x] Replace the obsolete structure.txt dump with a curated map of the current application.
- [x] Link this plan from the README and update it as implementation progresses.
- [ ] Repository administrator enables branch protection/ruleset for main: require PR, require CI status checks for all three Python matrix jobs, block force-push and deletion, require conversation resolution.
- [ ] Confirm the required check names from a completed PR run before selecting them in branch rules.

### Gate 1 — Production database safety

- [ ] Run the existing Read-only Production Schema Audit workflow after VERCEL_TOKEN is configured in GitHub Actions.
- [ ] Review its JSON report against every ORM table/column, Alembic revision, constraints, indexes, defaults and extensions.
- [ ] Create an off-host encrypted PostgreSQL backup and complete a restore into an isolated database.
- [ ] Only after the restore and schema comparison pass, prepare a forward-only reconciliation migration for the exact observed schema.
- [ ] Apply migration through a controlled single-run release job; never from web workers or serverless cold starts.
- [ ] Verify /health, exactly one current Alembic head, and schema readiness after deployment.

**Safety rule:** no production migration, stamp, downgrade, reset, seed, or business-row inspection is authorized by this plan.

### Gate 2 — Security and tenancy

- [ ] Maintain negative tests for cross-company project, contract, WBS, daily-report, concern, action-item, baseline, actual-cost, user, attachment and export access.
- [x] Harden shared contract/item lookup to fail closed when company ownership does not match the project/contract chain.
- [x] Require project access before a project-manager membership can grant managers-only concern visibility.
- [x] Scope project-member listing, approval and removal to users in the project tenant.
- [x] Scope action assignee choices and save-time validation to active members in the project tenant.
- [ ] Complete an adversarial permission matrix for owner, company admin, manager, contractor and viewer across read, create, update, approve, export and delete.
- [ ] Verify CSRF, secure cookies behind TLS, session expiry/revocation, 2FA recovery and password-reset token single-use/expiry.
- [ ] Confirm logs never contain credentials, session tokens, full database URLs or sensitive business payloads.

### Gate 3 — Project-controls calculation integrity

- [ ] Validate PV/EV/AC, CPI/SPI, EAC/ETC/VAC/TCPI with independently calculated fixtures and documented formula assumptions.
- [x] Make TCPI unavailable when remaining budget (BAC − AC) is zero or negative, at item and aggregate levels.
- [x] Keep aggregate AC-dependent metrics unavailable when any included item lacks actual cost; do not silently coerce missing AC to zero.
- [x] Cover zero-BAC denominator behavior with regression tests.
- [x] Add regression coverage for one-day baseline PV and S-Curve handling.
- [ ] Prove historical reports exclude costs posted after the report cut-off and resolve the baseline effective on the report date.
- [ ] Reject mixed-currency aggregation unless a dated FX conversion is explicit.
- [ ] Test zero, missing and incomplete denominators; unavailable data must not be represented as zero.
- [ ] Test actual-cost draft/post/reversal lifecycle and immutability under both ORM and route-level access.

### Gate 4 — Schedule engine

CPM v2 supports FS/SS/FF/SF relationships, signed integer lag and calendar-day calculations. Draft baselines capture the dependency graph and approved snapshots remain immutable. Do not advertise a full CPM/Primavera replacement.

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

Implementation has progressed beyond documentation: CPM v2, one-day EVM handling, CI timeout resilience, TCPI denominator/missing-AC hardening, and four tenant-isolation hardenings are merged to main. PRs #58 and #59 and their main push verification after #58 passed the Python 3.11/3.12/3.13 matrix. Main push CI after #59 (run 431, commit cab16d408bf6211d4b81464c5876184a0f595ba0) is queued and must be checked before recording the latest main state as green. The previously inspected Vercel main deployment was READY and the public homepage/static assets returned HTTP 200. The remaining release-critical work is production schema audit and restore evidence, repository branch protection, complete security/role-matrix validation, calendar-aware scheduling, broader EVM formula sign-off, EPC workflows and deployment/operations verification.

No production data has been changed and no production migration has been run. The next safe external actions are the read-only schema audit and verified restore drill, followed by a reviewed reconciliation migration only if the evidence supports it.
