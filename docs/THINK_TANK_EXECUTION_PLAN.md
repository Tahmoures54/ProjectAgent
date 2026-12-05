# ProjectAgent — Think-tank execution plan

**Review date:** 2026-12-05  
**Execution branch:** docs/finalize-execution-evidence-20261205  
**Initial baseline reviewed:** fba1ef5ede48d9702569e8f66715d38df23d29b6  
**Current main at this update:** 7e1466e5a930bb0e50f77d00c40cda1105132817

## Executive decision

Preserve the Flask/Jinja server-rendered architecture and the existing project-controls foundation. Do not start a rewrite, add an AI-agent layer, or introduce features that are not tied to a validated project-controls workflow.

The release target remains Docker + PostgreSQL + Gunicorn behind TLS. Vercel remains a demo/preview environment. Production data must not be modified as part of this engineering plan.

## Executed changes

The following changes have been merged to main:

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
| #59 | cab16d408bf6 | Scoped action assignee choices and assignment validation to active members in the project tenant |
| #60 | a93932848fd1 | Refreshed think-tank execution evidence and release gates |
| #61 | 36a6caad56b3 | Scoped action-plan records and WBS links to the owning project tenant; prevented foreign action rows from appearing or being mutated |
| #64 | de22d9f03829 | Enforced company/project consistency in daily-report lists, progress traceability, historical comparisons and Excel export |
| #65 | f3fbda59e0d0 | Scoped project contract lists, WBS item lists and CSV exports to the contract/project tenant |
| #66 | 519d09c0e6eb | Hardened Project.has_member and active_member_count against foreign-company and disabled-user memberships |
| #68 | 7e1466e5a930 | Added an independent aggregate EVM formula fixture and a formula/data-quality reference |

PRs #58, #59, #61, #64, #65 and #66 passed the Python 3.11/3.12/3.13 matrix before merge. Main push CI after #58 (run 429), #59 (run 431), #61 (run 439), #64 (run 444) and #65 (run 446) passed. PR #66 matrix run 447 passed; main push CI for commit 519d09c0e6eb (run 448) passed. PR #68 matrix run 453 passed; main push CI for current main SHA 7e1466e5a930 is run 454 and must be checked before this revision is marked fully green.

PR #62 was superseded by rebased PR #64; PR #63 was superseded by rebased PR #65. The replacement PRs are the merged changes recorded above.

## Verified baseline and current capabilities

- CI runs Python 3.11, 3.12 and 3.13 and provisions PostgreSQL 16.
- CI compiles application modules, applies a PostgreSQL migration path and runs the test suite with a PostgreSQL test URL.
- Existing regression coverage includes tenant access/IDOR, authentication/2FA, baselines, EVM, actual-cost ledger, daily-report approval, CPM, Excel security, PostgreSQL and production schema auditing.
- The actual-cost model uses draft/posted states and protects posted entries from ORM update/delete; corrections are represented by reversal entries.
- CPM v2 supports FS/SS/FF/SF relationships and signed integer lag using calendar days. Dependency graphs are captured in baseline snapshots.
- One-day project/item baselines produce a defined PV step on the scheduled date instead of being marked incomplete.
- TCPI is unavailable when remaining budget is zero or negative; AC-dependent aggregates remain unavailable when required actual cost is missing.
- Project/contract/item shared lookup fails closed when company ownership does not match the project/contract chain.
- Project-member listing and mutations, action assignee choices and action record routes, daily-report/traceability views and exports, contract/WBS lists and exports all have tenant-scoping regression tests.
- Project membership domain helpers now ignore foreign-company and disabled users when calculating membership or active-member counts.

## Critical release blockers

1. **Production schema:** the release runbook records the last production audit as database=ok, schema=incomplete, migration_state=unversioned, with missing application tables. Do not run Alembic upgrade or stamp against that database until the live schema has been fully inspected, an off-host backup has been restored successfully, and a reviewed reconciliation plan exists.
2. **Backup/restore evidence:** no verified restore-drill evidence is present in the repository review. A backup command alone is not acceptance evidence.
3. **TLS and operations:** TLS, monitoring, alert routing, retention, RPO/RTO and incident ownership require deployment-specific evidence.
4. **Tenant isolation:** several important cross-tenant paths now have negative regression tests, but a complete adversarial permission matrix is still required for every tenant-owned object, attachment, export/download, and role/action combination.
5. **Branch governance:** main is still reported by GitHub as unprotected. Require pull requests and successful CI before production merges. This setting must be enabled by a repository administrator in GitHub Settings; the available repository workflow integration cannot safely change this administrative policy.
6. **Production schema audit:** the read-only Production Schema Audit workflow still requires the GitHub Actions secret VERCEL_TOKEN and an administrator-triggered run. The available GitHub integration in this session cannot dispatch workflow_dispatch jobs or inspect GitHub secret values.
7. **Vercel preview:** observed preview deployments returned “Resource provisioning failed” before useful build logs were produced. This does not establish an application build defect. Main deployments for commits 36a6caad, de22d9f0, f3fbda59 and latest main 519d09c0 were READY. Runtime inspection of the latest 519d09c0 production deployment found no runtime error clusters in the inspected 24-hour window and observed requests for the homepage and static assets. This is a homepage/static smoke check, not an authenticated workflow or database-readiness sign-off. Production target remains Docker/PostgreSQL/Gunicorn.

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

- [x] Harden shared contract/item lookup to fail closed when company ownership does not match the project/contract chain.
- [x] Require project access before a project-manager membership can grant managers-only concern visibility.
- [x] Scope project-member listing, approval and removal to users in the project tenant.
- [x] Scope action assignee choices and save-time validation to active members in the project tenant.
- [x] Scope action-plan list/edit/complete/delete paths and WBS links to the owning project tenant.
- [x] Scope daily-report lists, progress traceability, historical comparisons and spreadsheet exports to consistent company/project ownership.
- [x] Scope contract lists, WBS item lists and CSV exports to the contract/project tenant.
- [x] Scope Project.has_member and active_member_count to active users in the project company.
- [ ] Complete an adversarial permission matrix for owner, company admin, manager, contractor and viewer across read, create, update, approve, export and delete.
- [ ] Verify CSRF, secure cookies behind TLS, session expiry/revocation, 2FA recovery and password-reset token single-use/expiry.
- [ ] Confirm logs never contain credentials, session tokens, full database URLs or sensitive business payloads.

### Gate 3 — Project-controls calculation integrity

- [x] Validate PV/EV/AC, CPI/SPI, EAC/ETC/VAC/TCPI with independently calculated item and aggregate fixtures and documented formula assumptions (see docs/EVM_FORMULA_REFERENCE.md).
- [x] Make TCPI unavailable when remaining budget (BAC − AC) is zero or negative, at item and aggregate levels.
- [x] Keep aggregate AC-dependent metrics unavailable when any included item lacks actual cost; do not silently coerce missing AC to zero.
- [x] Cover zero-BAC denominator behavior with regression tests.
- [x] Add regression coverage for one-day baseline PV and S-Curve handling.
- [x] Verify actual-cost as-of calculations exclude costs posted after the report cut-off; posted corrections are dated reversal entries.
- [ ] Prove historical reports resolve the baseline effective on the report date for every report/export path.
- [x] Reject mixed-currency actual-cost aggregation unless an explicit matching currency is supplied; dated FX conversion remains unimplemented.
- [x] Test zero, missing and incomplete denominators across item and portfolio fixtures; unavailable data must not be represented as zero.
- [x] Test actual-cost draft/post/reversal lifecycle and immutability under ORM and route-level access.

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

Each module requires tenant isolation, workflow ownership, audit history, reporting and UAT before being marked complete. These EPC modules are not claimed as completed by the security work above.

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

The following security hardening is merged: project membership management, action assignees and action records, daily-report/progress traceability and Excel export, contract/WBS lists and exports, and project membership domain helpers. EVM formula assumptions are documented in docs/EVM_FORMULA_REFERENCE.md and an independently calculated aggregate fixture now verifies CV, SV, CPI, SPI, EAC, ETC, VAC and TCPI. PR matrices for #58, #59, #61, #64, #65, #66 and #68 passed on Python 3.11/3.12/3.13. Main push CI after #65 (run 446), #66 (run 448) and the EVM documentation/test merge #68 (run 454, commit 7e1466e5a930bb0e50f77d00c40cda1105132817) are the current verification sequence; run 454 is queued at the time of this documentation update and must be checked before marking current main fully green.

The latest confirmed Vercel production deployment after PR #66 (commit 519d09c0e6eb) was READY. Runtime errors were not observed in the inspected 24-hour window for that exact deployment, and request counts were observed for the homepage and static assets. No authenticated end-to-end workflow or production schema readiness has been signed off.

No production data has been changed and no production migration has been run. The remaining release-critical work is production schema audit and restore evidence, repository branch protection, complete security/role-matrix validation, calendar-aware scheduling, dated FX conversion and historical baseline verification across all report/export paths, EPC workflows and deployment/operations verification.
